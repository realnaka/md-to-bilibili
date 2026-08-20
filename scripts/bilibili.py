#!/usr/bin/env python3
"""登录并投稿视频到哔哩哔哩（基于 biliup）。"""
import argparse
import os
import shutil
import subprocess
import sys


def find_biliup():
    path = os.environ.get("BILIUP_BIN")
    if path and os.path.exists(path):
        return path
    found = shutil.which("biliup")
    if found:
        return found
    raise SystemExit(
        "未找到 biliup。请先安装：pip install biliup"
    )


def default_cookie():
    return os.environ.get("BILI_COOKIE_FILE") or "cookies.json"


def run(cmd, dry_run=False):
    if dry_run:
        print(" ".join(cmd))
        return
    subprocess.run(cmd, check=False)


def cmd_login(args):
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qrcode_login.py")
    cmd = [
        sys.executable, script,
        "--out", args.cookie or default_cookie(),
        "--qr", args.qr,
        "--timeout", str(args.timeout),
    ]
    run(cmd, args.dry_run)


def cmd_upload(args):
    biliup = find_biliup()
    cmd = [biliup]
    if args.cookie:
        cmd += ["-u", args.cookie]
    cmd += ["upload"]
    cmd.extend(args.video)
    cmd += [
        "--title", args.title,
        "--desc", args.desc,
        "--tag", args.tag,
        "--cover", args.cover,
        "--tid", str(args.tid),
        "--copyright", str(args.copyright),
        "--no-reprint", str(args.no_reprint),
        "--submit", args.submit,
    ]
    if args.line:
        cmd += ["--line", args.line]
    run(cmd, args.dry_run)


def main():
    parser = argparse.ArgumentParser(description="登录并投稿视频到 B 站。")
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="生成二维码并扫码登录一次，保存登录信息")
    login.add_argument("--cookie", default=None, help="登录信息保存路径（默认 cookies.json）")
    login.add_argument("--qr", default="qrcode.png", help="二维码图片输出路径")
    login.add_argument("--timeout", type=int, default=180, help="等待扫码秒数")
    login.add_argument("--dry-run", action="store_true")
    login.set_defaults(func=cmd_login)

    upload = sub.add_parser("upload", help="投稿视频")
    upload.add_argument("video", nargs="+", help="一个或多个视频文件路径")
    upload.add_argument("--title", required=True, help="视频标题")
    upload.add_argument("--desc", default="", help="视频简介")
    upload.add_argument("--tag", default="", help="标签，逗号分隔")
    upload.add_argument("--cover", default="", help="封面图片路径")
    upload.add_argument("--tid", type=int, default=201, help="投稿分区 id（默认 201=科学科普）")
    upload.add_argument("--copyright", type=int, default=1, help="1=自制，2=转载")
    upload.add_argument("--no-reprint", type=int, default=0, help="0=允许转载，1=禁止转载")
    upload.add_argument("--submit", default="web", choices=["web", "app", "b-cut-android"])
    upload.add_argument("--line", default=None, help="上传线路（一般不用指定）")
    upload.add_argument("--cookie", default=None, help="登录信息文件路径")
    upload.add_argument("--dry-run", action="store_true", help="只打印命令不执行")
    upload.set_defaults(func=cmd_upload)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
