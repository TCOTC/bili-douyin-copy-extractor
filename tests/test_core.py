#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线单元/桩测试：不联网、不装包、不调用付费 API、不下载模型。

运行（用本技能自己的 venv）：
  <venv>/Scripts/python.exe -m unittest discover -s tests -p "test_*.py" -v
或系统 Python（仅纯逻辑测试也可运行，但需要环境中有依赖的用例以 mock 跳过）：
  python -m unittest discover -s tests -p "test_*.py" -v
"""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "bili-douyin-copy-extractor"
SCRIPTS = SKILL_ROOT / "scripts"


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / rel)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


m = _load("extract_media_copy.py", "emc_under_test")
inst = _load("install_skill.py", "install_under_test")


class CoreTests(unittest.TestCase):
    def test_share_text_and_bv_parsing(self):
        self.assertEqual(
            m.extract_urls_from_text("7.83 复制打开抖音，看看【某人的作品】 https://v.douyin.com/abc123/ 0@0.com :8pm"),
            ["https://v.douyin.com/abc123/"],
        )
        self.assertEqual(
            m.extract_urls_from_text("BV1xx411c7mD"),
            ["https://www.bilibili.com/video/BV1xx411c7mD"],
        )
        urls = m.extract_urls_from_text(
            "https://www.bilibili.com/video/BV1xx411c7mD https://v.douyin.com/abc123/"
        )
        self.assertEqual(len(urls), 2)
        # 没有协议头的抖音短链不猜测（避免把普通文本误识别）
        self.assertEqual(m.extract_urls_from_text("v.douyin.com/abc123/"), [])

    def test_favorite_id_fid_and_media_id(self):
        self.assertEqual(m.parse_bilibili_fav_id("https://space.bilibili.com/123/favlist?fid=456"), "456")
        self.assertEqual(m.parse_bilibili_fav_id("https://space.bilibili.com/123/favlist?media_id=789"), "789")
        self.assertIsNone(m.parse_bilibili_fav_id("https://www.bilibili.com/video/BV1xx411c7mD"))

    def test_excel_formula_injection_is_neutralized(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "summary.csv"
            m.save_summary_csv(
                [
                    {
                        "platform": "B站",
                        "title": "=1+1",
                        "author": "+cmd|' /C calc'!A0",
                        "views": 123,
                        "transcript_preview": "@SUM(1,1)",
                        "transcript_chars": 0,
                        "url": "https://example.com",
                        "folder": "",
                        "status": "failed",
                        "error_stage": "download",
                        "error_message": "模拟错误",
                    },
                    {
                        "platform": "B站",
                        "title": "普通标题",
                        "author": "-作者",
                        "views": 1,
                        "transcript_preview": "普通预览",
                        "status": "ok",
                    },
                ],
                p,
            )
            self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
            with p.open(encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[1][1], "'=1+1")
            self.assertEqual(rows[1][2], "'+cmd|' /C calc'!A0")
            self.assertEqual(rows[1][4], "123")
            self.assertEqual(rows[1][9], "'@SUM(1,1)")
            self.assertEqual(rows[1][12], "failed")
            self.assertEqual(rows[1][14], "模拟错误")
            self.assertEqual(rows[2][1], "普通标题")
            self.assertEqual(rows[2][2], "'-作者")

    def test_cookie_default_is_outside_skill_source(self):
        self.assertNotIn(SKILL_ROOT.resolve(), Path(m.DEFAULT_COOKIES_FILE).resolve().parents)
        self.assertEqual(Path(m.DEFAULT_COOKIES_FILE).name, "cookies.txt")

    def test_write_transcript_files_srt_json(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            segs = [
                {"id": 1, "start": 0.0, "end": 1.25, "text": "第一句"},
                {"id": 2, "start": 1.25, "end": 2.0, "text": "第二句"},
            ]
            m.write_transcript_files(d, "第一句\n第二句", segs, "faster-whisper（测试，自动转写待校对）")
            txt = (d / "纯文案逐字稿.txt").read_text(encoding="utf-8")
            srt = (d / "口播分段.srt").read_text(encoding="utf-8")
            data = json.loads((d / "口播分段.json").read_text(encoding="utf-8"))
            self.assertIn("第一句", txt)
            self.assertIn("00:00:00,000 --> 00:00:01,250", srt)
            self.assertEqual(data["segments"][1]["end"], 2.0)
            self.assertEqual(data["review_status"], "自动识别，待校对")

    def test_installer_self_target_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td)
            target_root = fake_home / ".agents" / "skills"
            installed = target_root / m.APP_NAME
            shutil.copytree(SKILL_ROOT, installed)
            marker = installed / "SKILL.md"
            before = marker.read_bytes()
            result = inst.install_skill(src=installed, target_root=target_root)
            self.assertEqual(result["status"], "already_in_place")
            self.assertTrue(marker.is_file())
            self.assertEqual(marker.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in target_root.iterdir()), [m.APP_NAME])

    def test_installer_linked_source_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = tmp / "source_skill"
            shutil.copytree(SKILL_ROOT, src)
            target_root = tmp / ".agents" / "skills"
            target_root.mkdir(parents=True)
            installed = target_root / m.APP_NAME
            try:
                if os.name == "nt":
                    import _winapi
                    _winapi.CreateJunction(str(src), str(installed))
                else:
                    os.symlink(src, installed, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"cannot create directory link here: {exc}")
            marker = src / "SKILL.md"
            before = marker.read_bytes()
            result = inst.install_skill(src=src, target_root=target_root)
            self.assertEqual(result["status"], "already_in_place")
            self.assertTrue(os.path.samefile(installed, src))
            self.assertTrue(marker.is_file())
            self.assertEqual(marker.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in target_root.iterdir()), [m.APP_NAME])
            self.assertFalse((tmp / ".agents" / "skill-backups").exists())

    def test_installer_backup_and_sensitive_exclusion(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = tmp / "source_skill"
            shutil.copytree(SKILL_ROOT, src)
            (src / "cookies.txt").write_text("SECRET SHOULD NOT BE COPIED", encoding="utf-8")
            (src / "some.mp4").write_bytes(b"media")
            (src / "提取结果").mkdir()
            (src / "提取结果" / "x.txt").write_text("result", encoding="utf-8")
            (src / "__pycache__").mkdir(exist_ok=True)
            (src / "__pycache__" / "x.pyc").write_bytes(b"pyc")
            target_root = tmp / "skills"
            existing = target_root / m.APP_NAME
            existing.mkdir(parents=True)
            (existing / "OLD_VERSION_MARKER.txt").write_text("old version", encoding="utf-8")

            result = inst.install_skill(src=src, target_root=target_root)
            self.assertEqual(result["status"], "installed")
            self.assertTrue((existing / "SKILL.md").is_file())
            self.assertFalse((existing / "cookies.txt").exists())
            self.assertFalse((existing / "some.mp4").exists())
            self.assertFalse((existing / "提取结果").exists())
            self.assertFalse((existing / "__pycache__").exists())
            backup = result["backup"]
            self.assertIsNotNone(backup)
            self.assertTrue((backup / "OLD_VERSION_MARKER.txt").is_file())
            self.assertNotIn(target_root.resolve(), backup.resolve().parents)
            self.assertEqual([p.name for p in target_root.iterdir() if p.name.startswith(".")], [])

    def _meta(self):
        return {
            "platform": "B站",
            "url": "https://www.bilibili.com/video/BV1xx411c7mD",
            "id": "BV1xx411c7mD",
            "title": "模拟视频",
            "author": "模拟UP",
            "desc": "",
            "cover_url": "",
            "views": 0,
            "likes": 0,
            "favorites": 0,
            "builtin_subtitle": "",
            "builtin_segments": [],
        }

    def test_copy_mode_requests_audio_not_video(self):
        seen = {}

        def fake_ytdlp(url, work_dir, need_media, cookies_file, media_kind="video"):
            seen.update(need_media=need_media, media_kind=media_kind)
            return {"ok": True, "info": {}, "video_file": None, "thumb_file": None,
                    "sub_text": "", "subtitle_file": None}

        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(m, "fetch_bilibili_public_meta", return_value=self._meta()),
                mock.patch.object(m, "run_ytdlp_download", side_effect=fake_ytdlp),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                row = m.process_single_target(
                    1, self._meta()["url"], Path(td), keep_video=False, keep_audio=False,
                    need_copy=True, cookies_file=None, whisper_model="auto", language="zh", device="cpu",
                )
            self.assertTrue(seen.get("need_media"))
            self.assertEqual(seen.get("media_kind"), "audio")
            self.assertEqual(row["status"], "failed")  # 模拟下载器空结果，不应被当成功

    def test_ytdlp_failure_is_failed_status_not_success(self):
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(m, "fetch_bilibili_public_meta", return_value=self._meta()),
                mock.patch.object(
                    m,
                    "run_ytdlp_download",
                    return_value={"ok": False, "error": "simulated network failure", "error_stage": "download",
                                  "info": {}, "video_file": None, "thumb_file": None, "sub_text": ""},
                ),
                contextlib.redirect_stdout(buf),
            ):
                row = m.process_single_target(
                    1, self._meta()["url"], Path(td), keep_video=True, keep_audio=False,
                    need_copy=True, cookies_file=None, whisper_model="auto", language="zh", device="cpu",
                )
            self.assertEqual(row["status"], "failed")
            self.assertEqual(row["error_stage"], "download")
            self.assertIn("simulated network failure", row["error_message"])
            self.assertEqual(row["transcript_chars"], 0)
            self.assertNotIn("本条完成", buf.getvalue())
            self.assertIn("✗", buf.getvalue())
            cards = list(Path(td).rglob("文案与信息卡.md"))
            self.assertEqual(len(cards), 1)
            card = cards[0].read_text(encoding="utf-8")
            self.assertIn("失败", card)
            self.assertNotIn("01_复制给AI的话", card)

    def test_asr_failure_with_saved_video_is_partial_not_ok(self):
        def fake_download(url, work_dir, need_media, cookies_file, media_kind="video"):
            f = work_dir / "media.mp4"
            f.write_bytes(b"fake video for mocked test")
            return {"ok": True, "info": {}, "video_file": f, "thumb_file": None,
                    "sub_text": "", "subtitle_file": None}

        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(m, "fetch_bilibili_public_meta", return_value=self._meta()),
                mock.patch.object(m, "run_ytdlp_download", side_effect=fake_download),
                mock.patch.object(m, "extract_16k_wav", return_value=True),
                mock.patch.object(m, "transcribe_audio_local", return_value=("", "", [], "模拟 ASR 失败")),
                contextlib.redirect_stdout(buf),
            ):
                row = m.process_single_target(
                    1, self._meta()["url"], Path(td), keep_video=True, keep_audio=False,
                    need_copy=True, cookies_file=None, whisper_model="auto", language="zh", device="cpu",
                )
            self.assertEqual(row["status"], "partial")
            self.assertTrue(row["video_path"].endswith("视频.mp4"))
            self.assertIn("asr", row["error_stage"] + row["error_message"].lower())
            self.assertEqual(row["transcript_chars"], 0)
            self.assertIn("部分成功", buf.getvalue())

    def test_main_nonzero_exit_when_any_item_not_ok(self):
        failed = m.failed_row(
            platform="B站", url="https://www.bilibili.com/video/BV1xx411c7mD",
            title="失败样例", error_stage="download", error_message="网络失败",
        )
        with tempfile.TemporaryDirectory() as td:
            argv = [
                "extract_media_copy.py", "--text", "https://www.bilibili.com/video/BV1xx411c7mD",
                "--out-dir", td, "--mode", "video_copy",
            ]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(m, "require_runtime"),
                mock.patch.object(m, "process_single_target", return_value=failed),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                with self.assertRaises(SystemExit) as cm:
                    m.main()
            self.assertEqual(cm.exception.code, 1)
            self.assertTrue((Path(td) / "作品汇总表.csv").is_file())

    def test_doctor_report_runs_without_side_effects(self):
        # 在带依赖的 venv 中应通过；在无依赖系统 Python 中只应报告缺包，不应抛异常/安装。
        rep = m.runtime_report(need_asr=False)
        self.assertIn("packages", rep)
        self.assertIn("yt_dlp", rep["packages"])
        self.assertIsInstance(rep["issues"], list)


if __name__ == "__main__":
    unittest.main(verbosity=2)
