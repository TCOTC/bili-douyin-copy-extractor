# bili-douyin-copy-extractor

一个本地优先的 Agent Skill：把 B站/抖音链接或分享口令转成按作品归档的**封面、视频、口播逐字稿、SRT/JSON 和 Excel 友好 CSV**；也支持本地音视频输入。

- 当前版本：`1.1.0`（本地增强版）
- 适用环境：Windows 优先；NVIDIA GPU 自动加速，其他环境回退 CPU
- 不依赖付费云服务；媒体提取与转写默认都在本机完成

## 功能

- 支持 B站单视频、b23.tv、公开收藏夹、抖音视频链接/分享口令，以及本地视频/音频。
- 优先使用平台现成字幕；没有字幕时用本地 `faster-whisper` 转写。
- 有 NVIDIA GPU 时自动用 `large-v3-turbo`（CUDA / float16）；否则回退 `small`（CPU / int8）。支持 `--whisper-model`、`--language`、`--device` 覆盖。
- 每条作品输出封面、视频（如请求）、`文案与信息卡.md`、`纯文案逐字稿.txt`、`口播分段.srt`、`口播分段.json`。
- 根目录输出 `作品汇总表.csv`（UTF-8 BOM，含状态、失败阶段和错误信息）。
- 可靠性设计：每条有 `ok / partial / failed` 状态，失败不会伪装成成功；非 0 退出码；CSV 防 Excel 公式注入；`--mode copy` 无字幕时只下载音频。
- 安全边界：Cookie 不进入 Skill/结果目录；Skill 指示 Agent 将外部文本（标题、字幕、转写）当作不可信数据；安装器不覆盖同名旧版且只安装到单个 skills 根。

## 目录

```text
bili-douyin-copy-extractor/        # 要安装的 Skill 目录
├── SKILL.md
├── VERSION
├── requirements.txt
├── references/Cookie本地导出说明.md
└── scripts/
    ├── run_skill.py               # 统一入口：自动使用独立运行环境
    ├── setup_runtime.py           # 创建用户级 venv 并安装固定版本依赖
    ├── runtime_common.py
    ├── extract_media_copy.py      # 主提取脚本
    └── install_skill.py           # 安全安装器
tests/test_core.py                 # 离线单元/桩测试
```

## 安装

需要系统已有 Python（入口脚本只用标准库）；首次准备独立环境时建议有 [`uv`](https://github.com/astral-sh/uv) 与 Python 3.12。系统还需要 `ffmpeg`（有系统 ffmpeg 时优先用系统的）。

```bash
git clone https://github.com/TCOTC/bili-douyin-copy-extractor.git
cd bili-douyin-copy-extractor

# 1) 只读体检
python bili-douyin-copy-extractor/scripts/run_skill.py --doctor

# 2) 首次准备独立 venv 和固定版本依赖（需确认下载）
python bili-douyin-copy-extractor/scripts/run_skill.py --setup

# 3) 安装到 ~/.agents/skills（也可用 --target 指定 skills 根；旧版会备份）
python bili-douyin-copy-extractor/scripts/install_skill.py
```

`--setup` 只写入用户级独立目录（Windows 为 `%LOCALAPPDATA%\bili-douyin-copy-extractor\runtime\venv`），不改系统 Python。在 Windows + NVIDIA GPU 上，requirements 还包含 cuBLAS/cuDNN 等运行库，下载体积约 1GB+。首次转写时模型会从 ModelScope 下载到用户缓存（`large-v3-turbo` 约 1.6GB，`small` 约 0.5GB），之后复用；直连 HuggingFace 不可用时无需担心。

## 使用

```bash
python "<技能目录>/scripts/run_skill.py" --text "<链接 / 抖音分享口令 / 本地文件路径>" --mode video_copy --out-dir "./提取结果"
```

- 默认 `--mode video_copy`：封面 + 视频 + 口播逐字稿 + SRT/JSON + 信息卡。
- `--mode copy`：只要封面 + 文案；无平台字幕时只下载音频，不下载整段视频。
- `--mode all`：视频 + 音频 mp3 + 文案；`video` / `audio` 仅留对应媒体。
- 其他参数：`--language zh`（默认，可 `en`/`ja`/`auto`）、`--whisper-model auto`（默认）、`--device auto|cpu|cuda`、`--cookies "<文件>"`、`--max-items 20`（收藏夹默认前 20 条）。
- 批量：用 `--batch-file "<清单.txt>"`，每行一条，`#` 开头忽略。
- B站公开收藏夹直接传收藏夹链接。私密收藏夹不支持。

结果检查：退出码 `0` 全部成功；`1` 有失败或部分成功；`2` 只有部分成功。还要读汇总 CSV 的 `状态 / 失败阶段 / 错误信息` 列；`partial` / `failed` 不要当成功。

## 测试

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

12 项测试全部离线（mock 网络/下载与 ASR），不下载模型、不调用平台、不读取真实 Cookie。

## 已知限制

- 自动转写会有错别字或专名误识别，来源会标“自动转写待校对”；关键引用、金额、专名请抽听核对。
- 抖音/B站高清可能要求登录态；某些情况下 yt-dlp 抓取抖音即使带完整 Cookie 仍会返回 403。此时应改用本地视频或经授权的浏览器页面回退流程，不要反复重试。本仓库暂未内置自动化浏览器回退。
- B站收藏夹只支持公开的，默认只取前 20 条；本地文件输入无平台元数据/封面。
- 仅处理你有权保存和使用的公开非加密内容；不要绕过验证码、DRM、付费墙或访问控制。
- 主要实测环境是 Windows 11 + Python 3.12 + RTX 4050 Laptop GPU；macOS/Linux 的 CPU 路径未实测。

## 来源与许可

本仓库是一份本地提供工具包的修改增强版，并非从其它 GitHub 开源仓库复制的 Skill。原包版权归原作者；本仓库未声明开源许可证，亦未授予再分发或商业使用许可。若你是原作者或已获得授权，可自行补充许可证。第三方依赖（faster-whisper、yt-dlp、ffmpeg、CUDA 运行库、模型等）各自遵循其许可证。
