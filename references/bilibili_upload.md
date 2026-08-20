# 哔哩哔哩上传说明

本 skill 用自带的 `qrcode_login.py` 生成登录二维码、等用户扫码并保存登录信息，再用 `biliup` 上传视频。
登录信息保存在本地文件里，之后无需重复登录。

## 一、登录（每台电脑只需做一次）

1. 安装依赖：`pip install qrcode biliup`
2. 生成二维码并等待扫码：`python scripts/bilibili.py login --qr qrcode.png --cookie cookies.json`
3. 把生成的 `qrcode.png` 发给要登录的人，用手机哔哩哔哩 App 扫码并在手机上确认。
4. 脚本检测到确认后，会把登录信息写入 `cookies.json`。

登录信息就是你的 B 站账号凭证，**不要提交到 git，不要发给别人**。建议把它放在 skill 目录之外，
例如 `~/.config/md-to-bilibili/cookies.json`，并通过 `--cookie` 参数或环境变量 `BILI_COOKIE_FILE` 指定。

## 二、上传视频

用本 skill 自带的封装脚本（推荐）：

```bash
python scripts/bilibili.py upload 成片.mp4 \
  --title "视频标题" \
  --desc "视频简介" \
  --tag "标签1,标签2" \
  --cover cover.jpg \
  --tid 201 \
  --cookie ~/.config/md-to-bilibili/cookies.json
```

也可以直接调用 biliup：

```bash
biliup upload 成片.mp4 --title "标题" --desc "简介" --tag "a,b" --cover cover.jpg --tid 201 -u cookies.json
```

常用参数：

- `--title` 视频标题（必填）
- `--desc` 简介
- `--tag` 标签，逗号分隔
- `--cover` 封面图路径
- `--tid` 投稿分区 id
- `--copyright` 1=自制，2=转载
- `--no-reprint` 0=允许转载，1=禁止转载

加 `--dry-run` 只会打印命令、不真正执行，适合先检查参数。

## 五、证书过期的兜底上传

如果 biliup 报 `*.bilivideo.com` 证书过期导致上传失败，改用本 skill 的兜底脚本（跳过证书校验）：

```bash
python scripts/upload_fallback.py 成片.mp4 --cookie cookies.json \
  --title "标题" --desc "简介" --tag "标签" --cover cover.jpg --tid 201
```

它复用 biliup 的 Python 上传逻辑，只是关闭 TLS 证书校验，用于绕过 B 站 CDN 的临时证书问题。

## 三、投稿分区 tid 速查表

大区：生活 160、游戏 4、娱乐 5、知识 36、影视 181、音乐 3、动画 1、时尚 155、美食 211、
汽车 223、运动 234、科技 188、动物圈 217、舞蹈 129、国创 167、鬼畜 119、纪录片 177、
番剧 13、电视剧 11、电影 23。

常用小区：

- 知识区：科学科普 201、社科·法律·心理 124、人文历史 228、财经商业 207、校园学习 208、职业职场 209、设计·创意 229
- 科技区：数码 95、软件应用 230、计算机技术 231、工业·工程·机械 232、极客DIY 233
- 生活区：搞笑 138、日常 21、手工 161、绘画 162、家居房产 239
- 娱乐区：综艺 71、明星 137
- 纪录片：人文·历史 37、科学·探索·自然 178、军事 179、社会·美食·旅行 180
- 音乐区：音乐综合 130、翻唱 31、原创音乐 28、演奏 59、电音 194

文字内容做成的视频，通常选「科学科普 201」或「校园学习 208」或对应主题的小区。
完整列表见 <https://biliup.github.io/tid-ref.html>，实际以 B 站当前分区为准。

## 四、常见问题

- **提示登录失效**：重新执行 `biliup login`，或执行 `biliup renew` 刷新登录信息。
- **上传失败**：先确认 `--cover` 是有效的 jpg/png 文件、视频是标准 mp4；网络不稳时可加 `--submit web`。
- **分区选错**：改 `--tid` 重新投稿。
