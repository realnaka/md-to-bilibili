#!/usr/bin/env python3
"""跳过证书校验的 B 站投稿兜底方式。

当 biliup 因 B 站 CDN 的 TLS 证书过期而无法上传时，用这个脚本投稿：
它复用 biliup 的 Python 上传逻辑，只关闭 TLS 证书校验。

用法：
  python3 scripts/upload_fallback.py 成片.mp4 --cookie cookies.json \
    --title "标题" --desc "简介" --tag "标签1,标签2" --cover cover.jpg --tid 201
"""
import argparse
import json
import os
import shutil
import tempfile

import aiohttp
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import biliup.plugins.bili_webup as bw  # noqa: E402
from biliup.plugins.bili_webup import BiliBili, Data  # noqa: E402


def _patch_tls():
    """让 requests 与 aiohttp 都跳过 TLS 证书校验。"""
    orig_init = BiliBili.__init__

    def patched_init(self, video):
        orig_init(self, video)
        self._BiliBili__session.verify = False

    BiliBili.__init__ = patched_init

    orig_session = aiohttp.ClientSession

    def insecure_session(*args, **kwargs):
        kwargs.setdefault("connector", aiohttp.TCPConnector(ssl=False))
        return orig_session(*args, **kwargs)

    aiohttp.ClientSession = insecure_session
    bw.aiohttp = aiohttp


def upload(video_paths, cookie_file, title, desc, tags, cover_path, tid=201, copyright=1, line="bda2"):
    _patch_tls()

    # 复制一份 cookie 文件，避免 biliup 回写污染原文件
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tmp:
        tmp.write(open(cookie_file, encoding="utf-8").read())
        tmp_cookie = tmp.name

    try:
        video = Data()
        video.title = title[:80]
        video.desc = desc
        video.copyright = copyright
        video.tid = tid
        video.set_tag(tags)
        with BiliBili(video) as bili:
            bili.login(None, tmp_cookie)
            for path in video_paths:
                part = bili.upload_file(path, line, 3)
                part["title"] = part["title"][:80]
                video.append(part)
            if cover_path and os.path.exists(cover_path):
                video.cover = bili.cover_up(cover_path).replace("http:", "")
            return bili.submit("web")
    finally:
        if os.path.exists(tmp_cookie):
            os.remove(tmp_cookie)


def main():
    parser = argparse.ArgumentParser(description="跳过证书校验投稿到 B 站。")
    parser.add_argument("video", nargs="+", help="一个或多个视频文件路径")
    parser.add_argument("--cookie", required=True, help="登录信息文件路径")
    parser.add_argument("--title", required=True, help="视频标题")
    parser.add_argument("--desc", default="", help="视频简介")
    parser.add_argument("--tag", default="", help="标签，逗号分隔")
    parser.add_argument("--cover", default="", help="封面图片路径")
    parser.add_argument("--tid", type=int, default=201, help="投稿分区 id")
    parser.add_argument("--copyright", type=int, default=1, help="1=自制，2=转载")
    parser.add_argument("--line", default="bda2", help="上传线路")
    args = parser.parse_args()

    tags = [t.strip() for t in args.tag.split(",") if t.strip()]
    ret = upload(
        args.video,
        args.cookie,
        args.title,
        args.desc,
        tags,
        args.cover,
        tid=args.tid,
        copyright=args.copyright,
        line=args.line,
    )
    print(json.dumps(ret, ensure_ascii=False))


if __name__ == "__main__":
    main()
