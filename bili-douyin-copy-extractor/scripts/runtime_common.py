#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""共享的只读运行环境路径工具（只用标准库，系统 Python 也可导入）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "bili-douyin-copy-extractor"


def runtime_root() -> Path:
    """独立运行环境根目录（不放在 Skill 源码目录内，安装器也不会复制它）。"""
    override = os.environ.get("BILI_COPY_RUNTIME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_NAME / "runtime"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / APP_NAME / "runtime"
    return Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / APP_NAME / "runtime"


def venv_dir() -> Path:
    return runtime_root() / "venv"


def venv_python() -> Path:
    if os.name == "nt":
        return venv_dir() / "Scripts" / "python.exe"
    return venv_dir() / "bin" / "python"


def skill_root_from(file: str | os.PathLike[str]) -> Path:
    """scripts/ 下文件的上一级就是 Skill 根目录。"""
    return Path(file).resolve().parent.parent
