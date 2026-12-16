#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
install_skill.py —— 安全安装技能到单个 Agent 的 skills 目录（不安装依赖、不改系统 Python）。

- 默认只安装到 ~/.agents/skills（DSH/Codex 等通用 skills 根）。
- 安装前先复制到临时目录；目标已存在时先改名为时间戳备份，再原子替换。
- 如果运行的就是已安装副本（源 == 目标），或技能目录是指向同一源码目录的
  链接（符号链接/junction），直接跳过，不会自覆盖/自毁，也不会把链接拆成副本。
- 明确排除 cookies、.env、结果、媒体、缓存、venv 等敏感/不需要的文件。

依赖与模型由 scripts/run_skill.py --setup 在独立用户级 venv 中管理。
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import sys
import uuid
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SKILL_NAME = "bili-douyin-copy-extractor"

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".runtime",
    "提取结果",
    "outputs",
    "node_modules",
}
EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".mp4",
    ".mkv",
    ".webm",
    ".mov",
    ".flv",
    ".m4v",
    ".avi",
    ".mp3",
    ".wav",
    ".m4a",
    ".aac",
    ".flac",
    ".ogg",
    ".opus",
    ".part",
    ".tmp",
    ".incomplete",
}


def get_skill_src() -> Path:
    here = Path(__file__).resolve().parent
    if (here.parent / "SKILL.md").is_file():
        return here.parent
    candidate = here.parent / SKILL_NAME
    if (candidate / "SKILL.md").is_file():
        return candidate
    raise FileNotFoundError("未找到 SKILL.md 目录")


def _ignore_sensitive(dirpath: str, names: list[str]) -> set[str]:
    ignored: set[str] = set()
    for n in names:
        low = n.lower()
        p = Path(dirpath) / n
        if p.is_dir() and (low in EXCLUDED_DIRS or n in EXCLUDED_DIRS):
            ignored.add(n)
        elif p.is_file() and (
            p.suffix.lower() in EXCLUDED_SUFFIXES
            or low == "cookies.txt"
            or low.endswith(".cookies.txt")
            or low.startswith(".env")
            or low.startswith("cookies")
        ):
            ignored.add(n)
    return ignored


def install_skill(src: Path | None = None, target_root: Path | None = None, dry_run: bool = False) -> dict:
    src = (src or get_skill_src()).resolve()
    if not (src / "SKILL.md").is_file():
        raise FileNotFoundError(f"源目录中没有 SKILL.md：{src}")
    target_root = (target_root or (Path.home() / ".agents" / "skills")).expanduser().resolve()
    dst = target_root / SKILL_NAME

    if src == dst or (dst.exists() and os.path.samefile(src, dst)):
        return {"status": "already_in_place", "target": dst, "backup": None}
    if dry_run:
        return {"status": "would_install", "target": dst, "backup": None}

    target_root.mkdir(parents=True, exist_ok=True)
    tmp = target_root / f".{SKILL_NAME}.installing-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    shutil.copytree(src, tmp, ignore=_ignore_sensitive)

    backup: Path | None = None
    if dst.exists():
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        # 备份放在 skills 根目录之外，避免 Agent 把备份目录也扫描成重复 Skill。
        backup_root = target_root.parent / "skill-backups"
        backup_root.mkdir(parents=True, exist_ok=True)
        backup = backup_root / f"{SKILL_NAME}-{stamp}"
        suffix = 1
        while backup.exists():
            backup = backup_root / f"{SKILL_NAME}-{stamp}-{suffix}"
            suffix += 1
        os.replace(dst, backup)
    try:
        os.replace(tmp, dst)
    except Exception:
        if backup is not None and backup.exists() and not dst.exists():
            os.replace(backup, dst)
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {"status": "installed", "target": dst, "backup": backup}


def main() -> int:
    ap = argparse.ArgumentParser(description="安全安装 bili-douyin-copy-extractor 到单个 skills 根")
    ap.add_argument(
        "--target",
        default=str(Path.home() / ".agents" / "skills"),
        help="skills 根目录（默认 ~/.agents/skills；只装这一个目标）",
    )
    ap.add_argument("--dry-run", action="store_true", help="只显示将安装到哪里，不写文件")
    args = ap.parse_args()

    result = install_skill(target_root=Path(args.target), dry_run=args.dry_run)
    status = result["status"]
    if status == "already_in_place":
        print(f"✓ 已经是安装位置，无需自复制：{result['target']}")
    elif status == "would_install":
        print(f"[dry-run] 将安装到：{result['target']}")
    else:
        print(f"✓ 已安装到：{result['target']}")
        if result.get("backup"):
            print(f"  旧版本已备份到：{result['backup']}")
    print("下一步（如尚未准备运行环境）：python scripts/run_skill.py --setup")
    print("说明：安装器不会安装 Python 包，也不会自动覆盖其他 Agent 的 skills 目录。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
