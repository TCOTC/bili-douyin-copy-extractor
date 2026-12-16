#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
setup_runtime.py —— 在用户级独立 venv 中安装本技能依赖（不碰系统 Python）。

只在用户同意下载时运行。优先用 uv（能自动使用已安装的 Python 3.12）；
没有 uv 时使用当前 Python (3.10–3.13) 的 venv + pip。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_common import runtime_root, venv_dir, venv_python  # noqa: E402


def find_uv() -> str | None:
    found = shutil.which("uv")
    if found:
        return found
    for candidate in [
        Path.home() / ".local" / "bin" / ("uv.exe" if sys.platform == "win32" else "uv"),
        Path.home() / ".cargo" / "bin" / ("uv.exe" if sys.platform == "win32" else "uv"),
    ]:
        if candidate.is_file():
            return str(candidate)
    return None


def run(cmd: list[str]) -> None:
    print("$ " + " ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="创建独立运行环境并安装固定版本依赖")
    ap.add_argument("--force-venv", action="store_true", help="重建 venv（仅影响本技能自己的运行环境）")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    requirements = root / "requirements.txt"
    if not requirements.is_file():
        print(f"✗ 找不到依赖清单：{requirements}", file=sys.stderr)
        return 2

    uv = find_uv()
    venv = venv_dir()
    py = venv_python()

    if args.force_venv and venv.exists():
        shutil.rmtree(venv)
    if not py.is_file():
        venv.parent.mkdir(parents=True, exist_ok=True)
        if uv:
            print(f"[1/2] 用 uv 创建独立环境（Python 3.12）：{venv}", flush=True)
            run([uv, "venv", "--python", "3.12", str(venv)])
        else:
            ver = sys.version_info[:2]
            if not ((3, 10) <= ver <= (3, 13)):
                print(
                    "✗ 未找到 uv，且当前 Python 不在 3.10–3.13。"
                    "请安装 uv 或 Python 3.12 后重试。",
                    file=sys.stderr,
                )
                return 2
            print(f"[1/2] 创建独立环境：{venv}", flush=True)
            run([sys.executable, "-m", "venv", str(venv)])
    else:
        print(f"[1/2] 复用已有独立环境：{venv}", flush=True)

    if not py.is_file():
        print("✗ venv 创建失败：找不到解释器", file=sys.stderr)
        return 2

    if uv:
        print("[2/2] 安装固定版本依赖（只写入独立 venv）...", flush=True)
        rc = subprocess.run([uv, "pip", "install", "--python", str(py), "-r", str(requirements)]).returncode
    else:
        print("[2/2] 安装固定版本依赖（只写入独立 venv）...", flush=True)
        rc = subprocess.run([str(py), "-m", "pip", "install", "-r", str(requirements)]).returncode
    if rc != 0:
        print(f"✗ 依赖安装失败（退出码 {rc}）。未修改系统 Python；可检查网络/代理后重试。", file=sys.stderr)
        return rc

    print("\n✓ 独立运行环境已就绪：", flush=True)
    print(f"  {venv}", flush=True)
    print("  （模型会在首次转写时按需下载到当前用户的缓存目录，不会放进 Skill 源码目录。）", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
