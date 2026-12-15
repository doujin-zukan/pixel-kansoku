#!/usr/bin/env python3
"""FTP差分同期デプロイ。

site-build/dist/ の中身を、FTPアカウントの接続先
(pixelドキュメントルート) 直下へ同期する。
前回デプロイ時のハッシュ一覧 data/deploy-manifest.json と
比較し、変更・追加ファイルだけをアップロードする。
マニフェストにあってローカルから消えたファイルは削除するが、
保護対象 (.user.ini / default_page.png) は決して触らない。

高速化・堅牢化 (2026-12-06、run #8 の30分タイムアウトを受けて):
- アップロードをスレッドプールで並列化 (既定4並列、FTP_WORKERSで変更)。
  ワーカーごとに専用接続を持ち、接続は使い回す。
- ファイル単位でリトライ (既定3回、FTP_RETRIESで変更)。
  失敗時は接続を張り直してから再試行する。
- 進捗を定期的にログ出力し、マニフェストを途中でも保存する
  (チェックポイント)。ジョブが途中で止まっても、成功済みファイルは
  マニフェストに記録されるため、次回は残りだけを送ればよい。
- 全ファイル成功でなくても、成功分はマニフェストに保存してから
  終了コード1で失敗を伝える。

堅牢化 (2026-12-12、daily-update 失敗を受けて):
- 並列アップロードで失敗したファイルは、直列・新規接続・長めの
  バックオフで救済パスを1回回す (同時接続数制限や一時的な接続断で
  ジョブ全体を落とさない)。救済でも失敗したものだけを失敗とする。
- 削除対象がリモートに既に無い場合 (550) は「消えている＝目的達成」
  として成功扱いにする。従来はマニフェストに残り続け、毎回同じ
  削除で失敗し続ける状態になり得た。削除も接続を張り直して再試行する。

接続情報は環境変数 FTP_HOST / FTP_USER / FTP_PASSWORD
(GitHub Actions Secrets) から読む。任意で FTP_REMOTE_DIR
(既定 "." = 接続先直下)、FTP_TLS=0 で平文FTPに切替。
--dry-run は接続せず差分だけ表示する。
"""
import argparse
import ftplib
import hashlib
import json
import os
import posixpath
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(BASE, "site-build", "dist")
MANIFEST = os.path.join(BASE, "data", "deploy-manifest.json")
PROTECTED = {".user.ini", "default_page.png"}
CHECKPOINT_EVERY = 25  # この件数の成功ごとにマニフェストを保存する


def local_files():
    out = {}
    for root, _dirs, files in os.walk(DIST):
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, DIST).replace(os.sep, "/")
            h = hashlib.sha256()
            with open(full, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            out[rel] = h.hexdigest()
    return out


def load_manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_manifest(state):
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    tmp = MANIFEST + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, sort_keys=True, indent=0)
        f.write("\n")
    os.replace(tmp, MANIFEST)


def env_int(name, default, lo, hi):
    try:
        v = int(os.environ.get(name, "") or default)
    except ValueError:
        v = default
    return max(lo, min(hi, v))


class FtpClient:
    """1スレッド専用のFTP接続。失敗したら張り直す。"""

    def __init__(self, host, user, password, use_tls):
        self.host = host
        self.user = user
        self.password = password
        self.use_tls = use_tls
        self.ftp = None
        self.cwd_done = False

    def connect(self):
        self.close()
        self.cwd_done = False
        if self.use_tls:
            ftp = ftplib.FTP_TLS(self.host, timeout=60)
        else:
            ftp = ftplib.FTP(self.host, timeout=60)
        ftp.login(self.user, self.password)
        if isinstance(ftp, ftplib.FTP_TLS):
            ftp.prot_p()
        ftp.set_pasv(True)
        self.ftp = ftp
        return ftp

    def get(self):
        if self.ftp is None:
            self.connect()
        return self.ftp

    def close(self):
        self.cwd_done = False
        if self.ftp is not None:
            try:
                self.ftp.quit()
            except Exception:
                try:
                    self.ftp.close()
                except Exception:
                    pass
            self.ftp = None


def ensure_cwd(client, remote_dir):
    """接続ごとに1回だけ remote_dir へ移動する。

    毎ファイル cwd すると、2件目以降は移動先の中で同名ディレクトリを
    作って入れ子へ送ってしまうため、接続単位で実施済みを覚える。
    """
    ftp = client.get()
    if remote_dir in ("", ".") or client.cwd_done:
        return ftp
    try:
        ftp.cwd(remote_dir)
    except ftplib.error_perm:
        ensure_remote_dir(ftp, remote_dir)
        ftp.cwd(remote_dir)
    client.cwd_done = True
    return ftp


def ensure_remote_dir(ftp, remote_dir):
    if remote_dir in ("", "."):
        return
    parts = remote_dir.strip("/").split("/")
    cur = ""
    for p in parts:
        cur = posixpath.join(cur, p) if cur else p
        try:
            ftp.mkd(cur)
        except ftplib.error_perm:
            pass  # 既存ならOK


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not os.path.isdir(DIST):
        print("deploy: dist not found: %s" % DIST, file=sys.stderr)
        return 1

    local = local_files()
    manifest = load_manifest()
    to_upload = sorted(p for p, h in local.items()
                       if manifest.get(p) != h)
    # PDCA 2026-12-15: manifestと本番実物のズレで旧版が残る事故
    # （デジモンXperiaリンク残存・404修正未反映）防止のため、
    # トップと.htaccessは毎回必ずアップロードする。
    for p in ("index.html", ".htaccess"):
        if p in local and p not in to_upload:
            to_upload.append(p)
    to_upload.sort()
    to_delete = sorted(p for p in manifest
                       if p not in local and p not in PROTECTED)
    print("deploy: local=%d upload=%d delete=%d"
          % (len(local), len(to_upload), len(to_delete)), flush=True)
    if args.dry_run:
        for p in to_upload[:20]:
            print("  upload %s" % p)
        if len(to_upload) > 20:
            print("  ... and %d more" % (len(to_upload) - 20))
        for p in to_delete:
            print("  delete %s" % p)
        return 0

    host = os.environ.get("FTP_HOST", "")
    user = os.environ.get("FTP_USER", "")
    password = os.environ.get("FTP_PASSWORD", "")
    remote_dir = os.environ.get("FTP_REMOTE_DIR", ".")
    if not (host and user and password):
        print("deploy: FTP_HOST/FTP_USER/FTP_PASSWORD not set",
              file=sys.stderr)
        return 1
    use_tls = os.environ.get("FTP_TLS", "1") != "0"
    workers = env_int("FTP_WORKERS", 4, 1, 8)
    retries = env_int("FTP_RETRIES", 3, 1, 5)
    print("deploy: workers=%d retries=%d" % (workers, retries), flush=True)

    # マニフェストの作業コピー。成功したファイルだけを反映し、
    # 途中でも保存する (次回実行は残りから再開できる)。
    state = dict(manifest)
    state_lock = threading.Lock()
    progress = {"done": 0, "since_save": 0}
    started = time.time()

    def note_success(rel, digest):
        with state_lock:
            if digest is None:
                state.pop(rel, None)
            else:
                state[rel] = digest
            progress["done"] += 1
            progress["since_save"] += 1
            if progress["since_save"] >= CHECKPOINT_EVERY:
                progress["since_save"] = 0
                save_manifest(state)
                print("deploy: progress %d done (%.0fs)"
                      % (progress["done"], time.time() - started),
                      flush=True)

    # リモートのディレクトリは並列化の前に単独接続で作り切る
    # (MKD の競合を避ける)。
    dirs = set()
    for rel in to_upload:
        d = posixpath.dirname(rel)
        while d:
            dirs.add(d)
            d = posixpath.dirname(d)
    if remote_dir not in ("", "."):
        dirs.add(remote_dir)
    setup = FtpClient(host, user, password, use_tls)
    try:
        ftp = setup.connect()
        for d in sorted(dirs):
            ensure_remote_dir(ftp, d)
    finally:
        setup.close()
    # ワーカーは接続先直下を起点に相対パスで送る。FTP_REMOTE_DIR が
    # 指定された場合は各ワーカー接続でそのディレクトリへ移動する。

    thread_local = threading.local()

    def worker_client():
        client = getattr(thread_local, "client", None)
        if client is None:
            client = FtpClient(host, user, password, use_tls)
            thread_local.client = client
        return client

    def upload_one(rel, client=None, attempts=None, backoff=2):
        digest = local[rel]
        if client is None:
            client = worker_client()
        if attempts is None:
            attempts = retries
        last_err = None
        for attempt in range(1, attempts + 1):
            try:
                ftp = ensure_cwd(client, remote_dir)
                with open(os.path.join(DIST, rel), "rb") as f:
                    ftp.storbinary("STOR " + rel, f, blocksize=65536)
                note_success(rel, digest)
                return None
            except Exception as e:  # 接続断・タイムアウト等は張り直す
                last_err = e
                client.close()
                if attempt < attempts:
                    time.sleep(min(backoff * attempt, 30))
        return (rel, last_err)

    failures = []
    if to_upload:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(upload_one, rel) for rel in to_upload]
            for fut in as_completed(futures):
                result = fut.result()
                if result is not None:
                    failures.append(result)
                    print("deploy: FAILED %s (%s); will retry serially"
                          % result, file=sys.stderr, flush=True)
        # スレッドローカルの接続はプール終了時に破棄されるため、
        # 明示的な後片付けは不要 (プロセス終了で閉じる)。

    # 救済パス: 並列で失敗した分を直列・新規接続・長めのバックオフで
    # 再試行する。同時接続数制限や一時的な接続断はここで吸収する。
    if failures:
        print("deploy: serial rescue pass for %d file(s)"
              % len(failures), flush=True)
        rescue_client = FtpClient(host, user, password, use_tls)
        still_failed = []
        try:
            for rel, _err in failures:
                result = upload_one(rel, client=rescue_client,
                                    attempts=retries + 2, backoff=5)
                if result is not None:
                    still_failed.append(result)
                    print("deploy: FAILED after rescue %s (%s)" % result,
                          file=sys.stderr, flush=True)
        finally:
            rescue_client.close()
        failures = still_failed

    # 削除は直列で十分 (通常は少数)。既に無い (550) は目的達成として
    # 成功扱いにする (マニフェストに残って毎回失敗し続けるのを防ぐ)。
    if to_delete:
        client = FtpClient(host, user, password, use_tls)
        try:
            for rel in to_delete:
                last_err = None
                for attempt in range(1, retries + 1):
                    try:
                        ftp = ensure_cwd(client, remote_dir)
                        ftp.delete(rel)
                        last_err = None
                        break
                    except ftplib.error_perm as e:
                        if str(e).startswith("550"):
                            last_err = None
                            break
                        last_err = e
                        client.close()
                    except Exception as e:
                        last_err = e
                        client.close()
                    if attempt < retries:
                        time.sleep(min(2 * attempt, 10))
                if last_err is None:
                    note_success(rel, None)
                else:
                    failures.append((rel, last_err))
                    print("deploy: delete failed %s (%s)" % (rel, last_err),
                          file=sys.stderr, flush=True)
        finally:
            client.close()

    with state_lock:
        save_manifest(state)
    elapsed = time.time() - started
    if failures:
        print("deploy: %d file(s) failed in %.0fs; manifest saved with "
              "successful files only, rerun to resume"
              % (len(failures), elapsed), file=sys.stderr, flush=True)
        return 1
    print("deploy: done, manifest updated (%d files) in %.0fs"
          % (len(local), elapsed), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
