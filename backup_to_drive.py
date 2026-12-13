# -*- coding: utf-8 -*-
"""
rili 本机配置/凭据/资源 → Google Drive 加密备份（独立脚本，不进主程序）。

走 Google Drive 桌面端同步：打包 zip → Fernet(AES) 加密 → 写入本地同步目录，
由桌面客户端自动上传云端；不调用服务账号 Drive API。

用法：
  python backup_to_drive.py                # 备份一份并轮转旧版本
  python backup_to_drive.py --list         # 列出同步目录内已有备份
  python backup_to_drive.py --restore <enc> <输出目录>

同步目录 / 备份密码存本机 backup_secret.json（不进 git、不进备份包）。
"""
import os
import io
import json
import glob
import zipfile
import secrets
import base64
import argparse
import datetime

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

BASE = os.path.dirname(os.path.abspath(__file__))
SECRET_FILE = os.path.join(BASE, "backup_secret.json")
KEEP_DEFAULT = 5
ENC_SUFFIX = ".enc"

# 纳入备份的单文件（相对 BASE）
BACKUP_FILES = [
    "gcp-key.json",
    "config.json",
    "config.runtime.json",
    "config.json.bak",
    "macro_cache.json",
    "macro_cal.json",
    "create.py.bak_except",
    "remind.wav",
    "backup_to_drive.py",
]
# 纳入备份的目录（相对 BASE）；构建产物 build/dist 不备份
BACKUP_DIRS = ["backup_prebuild", "_bak", "close-price", "diag", "dist_backup"]
EXCLUDE_DIRS = {"build", "dist", ".git", "__pycache__"}


# ---------------- 密钥与加解密 ----------------

def _derive(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=200000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


def encrypt(data: bytes, password: str) -> bytes:
    salt = secrets.token_bytes(16)
    token = Fernet(_derive(password, salt)).encrypt(data)
    return salt + token


def decrypt(blob: bytes, password: str) -> bytes:
    salt, token = blob[:16], blob[16:]
    return Fernet(_derive(password, salt)).decrypt(token)


# ---------------- 打包 ----------------

def _collect():
    entries = []
    for rel in BACKUP_FILES:
        p = os.path.join(BASE, rel)
        if os.path.exists(p):
            entries.append((p, rel.replace(os.sep, "/")))
    for d in BACKUP_DIRS:
        dabs = os.path.join(BASE, d)
        if not os.path.isdir(dabs):
            continue
        for root, dirs, files in os.walk(dabs):
            dirs[:] = [x for x in dirs if x not in EXCLUDE_DIRS]
            for f in files:
                ap = os.path.join(root, f)
                rel = os.path.relpath(ap, BASE).replace(os.sep, "/")
                entries.append((ap, rel))
    return entries


def build_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for ap, rel in _collect():
            z.write(ap, rel)
    return buf.getvalue()


# ---------------- 配置 ----------------

def _load_secret() -> dict:
    if not os.path.exists(SECRET_FILE):
        raise SystemExit("缺少 backup_secret.json：参照 backup_secret.example.json 填写 sync_dir")
    with open(SECRET_FILE, encoding="utf-8") as f:
        sec = json.load(f)

    sync_dir = sec.get("sync_dir") or ""
    if not sync_dir:
        raise SystemExit("backup_secret.json 未填 sync_dir（Drive 本地同步目录）")
    if not os.path.isdir(sync_dir):
        raise SystemExit(
            f"同步目录不存在：{sync_dir}\n"
            "请确认 Google Drive 桌面端已登录并挂盘（如 H:\\ 或 G:\\），目录已在网盘内创建。"
        )

    if not sec.get("password"):
        # 首次自动生成强密码，写入本机 secret；密码需另行妥善备份，否则崩溃后无法解密
        sec["password"] = secrets.token_urlsafe(24)
        with open(SECRET_FILE, "w", encoding="utf-8") as f:
            json.dump(sec, f, ensure_ascii=False, indent=2)
        print("!! 已自动生成备份密码并写入 backup_secret.json，请另存到密码管理器或纸质记录；")
        print("!! 若本机连同该文件一起丢失，云端备份将无法解密。")
    return sec


def _backup_files(sync_dir: str):
    pattern = os.path.join(sync_dir, f"rili-backup-*{ENC_SUFFIX}")
    files = glob.glob(pattern)
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files


def prune(sync_dir: str, keep: int):
    files = _backup_files(sync_dir)
    for p in files[keep:]:
        try:
            os.remove(p)
            print("pruned:", os.path.basename(p))
        except OSError as e:
            print("prune failed:", os.path.basename(p), e)


def backup(sec: dict):
    sync_dir = sec["sync_dir"]
    keep = int(sec.get("keep", KEEP_DEFAULT))
    zip_bytes = build_zip()
    enc = encrypt(zip_bytes, sec["password"])
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"rili-backup-{ts}{ENC_SUFFIX}"
    out_path = os.path.join(sync_dir, name)
    with open(out_path, "wb") as f:
        f.write(enc)
    print("saved:", out_path, f"({len(enc)} bytes)")
    prune(sync_dir, keep)


def list_remote(sec: dict):
    files = _backup_files(sec["sync_dir"])
    if not files:
        print("（同步目录内暂无备份）")
        return
    for p in files:
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M:%S")
        print(mt, os.path.basename(p), f"{os.path.getsize(p)} bytes")


def restore(enc_path: str, out_dir: str, password: str):
    with open(enc_path, "rb") as f:
        blob = f.read()
    zip_bytes = decrypt(blob, password)
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        z.extractall(out_dir)
    print("restored to", out_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--restore", nargs=2, metavar=("ENC", "OUTDIR"))
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    sec = _load_secret()
    if a.restore:
        restore(a.restore[0], a.restore[1], sec["password"])
    elif a.list:
        list_remote(sec)
    else:
        backup(sec)


if __name__ == "__main__":
    main()
