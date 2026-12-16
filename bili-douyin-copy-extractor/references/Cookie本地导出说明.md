# Cookie 本地导出说明

只在错误明确提示 `403 / cookies / login` 时考虑。B站普通视频和公开收藏夹通常免登录；抖音、B站高清可能要求登录态。

## 路径

- Windows：`%APPDATA%\bili-douyin-copy-extractor\cookies.txt`
- macOS：`~/Library/Application Support/bili-douyin-copy-extractor/cookies.txt`
- Linux：`${XDG_CONFIG_HOME:-~/.config}/bili-douyin-copy-extractor/cookies.txt`

也可用 `--cookies "<路径>"` 指定；不要放在 Skill 或结果目录里。

## 做法

1. 用户在浏览器自行登录 `https://www.douyin.com` 或 `https://www.bilibili.com`。
2. 用可信的本地扩展（如 `Get cookies.txt LOCALLY`）导出 **Netscape 格式**，只导出本次需要的站点，不合并全量 Cookie。
3. 保存到上面的默认路径或私有路径后重试。

如果完整 Cookie 仍返回 403，说明 yt-dlp 当前抓取该站受限，不要继续重试；改用用户授权的浏览器页面回退，或让用户提供本地视频。

## 安全

Cookie 等同登录态：不打印、复述、截图，不写进对话、日志、结果、Git 或共享目录，不上传或发给他人；只用可信来源的扩展，尽量只保留必要 Cookie。退出登录不一定让旧文件立即失效；不再需要时删除，怀疑泄露时立即退出所有会话/改密。
