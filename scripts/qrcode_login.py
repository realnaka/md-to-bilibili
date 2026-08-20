#!/usr/bin/env python3
"""生成 B 站登录二维码，等待用户扫码后保存登录信息。

产出与 biliup 兼容的 cookies.json，供后续 `bilibili.py upload` 使用。
不需要提前安装 biliup，也不需要任何 key。

用法：
  python3 scripts/qrcode_login.py --out cookies.json --qr qrcode.png
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request


APPKEY = "4409e2ce8ffd12b8"
SECRET = "59b43e04ad6965f34319062b478f83dd"
AUTH_URL = "https://passport.bilibili.com/x/passport-tv-login/qrcode/auth_code"
POLL_URL = "https://passport.bilibili.com/x/passport-tv-login/qrcode/poll"


def _sign(params):
    return hashlib.md5((urllib.parse.urlencode(params) + SECRET).encode()).hexdigest()


def _post(url, params, timeout=15):
    body = urllib.parse.urlencode(params).encode()
    request = urllib.request.Request(url, data=body, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


def get_qrcode():
    params = {"appkey": APPKEY, "local_id": "0", "ts": int(time.time())}
    params["sign"] = _sign(params)
    result = _post(AUTH_URL, params)
    if result.get("code") != 0 or not result.get("data"):
        raise RuntimeError(f"获取二维码失败：{result}")
    return result["data"]


def save_qr_png(url, path):
    import qrcode

    image = qrcode.make(url)
    image.save(path)


def poll(auth_code, timeout=180):
    """轮询扫码结果，成功返回 data，超时抛 TimeoutError。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(2)
        params = {
            "appkey": APPKEY,
            "auth_code": auth_code,
            "local_id": "0",
            "ts": int(time.time()),
        }
        params["sign"] = _sign(params)
        result = _post(POLL_URL, params)
        if result.get("code") == 0:
            return result["data"]
        # 86038 未扫码，86090 已扫码未确认；两者都继续等待
        if result.get("code") not in (86038, 86090):
            raise RuntimeError(f"扫码登录失败：{result}")
    raise TimeoutError("二维码已超时，请重新运行本脚本。")


def main():
    parser = argparse.ArgumentParser(description="生成 B 站登录二维码并等待扫码。")
    parser.add_argument("--out", default="cookies.json", help="登录信息保存路径")
    parser.add_argument("--qr", default="qrcode.png", help="二维码图片输出路径")
    parser.add_argument("--timeout", type=int, default=180, help="等待扫码秒数")
    args = parser.parse_args()

    data = get_qrcode()
    save_qr_png(data["url"], args.qr)
    print(f"二维码已生成：{os.path.abspath(args.qr)}")
    print("请用手机 B 站 App 扫码，并在手机上确认登录。")

    try:
        result = poll(data["auth_code"], timeout=args.timeout)
    except TimeoutError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)

    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    print(f"登录成功，登录信息已保存到：{os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
