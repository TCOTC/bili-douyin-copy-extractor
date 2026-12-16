#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_skill.py —— 用本技能自己的独立 Python 运行环境执行 extract_media_copy.py。

用法：
  python scripts/run_skill.py --setup          # 创建/更新独立运行环境（需用户同意下载）
  python scripts/run_skill.py --doctor         # 只读体检
  python scripts/run_skill.py --text "<链接/分享口令>" --mode video_copy --out-dir "./提取结果"

这个入口只用 Python 标准库；不会向系统 Python 安装/升级任何包。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_common import venv_python  # noqa: E402


def main() -> int:
    scripts = Path(__file__).resolve().parent
    args = sys.argv[1:]
    if "--setup" in args:
        setup = scripts / "setup_runtime.py"
        extra = [a for a in args if a != "--setup"]
        return subprocess.run([sys.executable, str(setup), *extra]).returncode

    py = venv_python()
    if not py.is_file():
        print(
            "✗ 还没有独立运行环境。请先让用户确认下载后运行：\n"
            f'    "{sys.executable}" "{scripts / "run_skill.py"}" --setup',
            file=sys.stderr,
        )
        return 2

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if not env.get("HF_ENDPOINT") and not env.get("BILI_COPY_DISABLE_MODELSCOPE"):
        # 模型默认从 ModelScope 下载；未知/自定义 HuggingFace 模型才用 HF。国内网络可走镜像。
        env.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        env.setdefault("HF_HUB_DISABLE_XET", "1")
    return subprocess.run([str(py), "-u", str(scripts / "extract_media_copy.py"), *args], env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
