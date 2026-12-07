"""ctmd/plat.py 平台差异层的单元测试（不联网、不需要显示器）。

运行：
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ctmd import plat  # noqa: E402


class IdentityTests(unittest.TestCase):
    def test_name(self):
        self.assertIn(plat.name(), ("windows", "osx", "linux"))

    def test_arch(self):
        self.assertIn(plat.arch(), ("x86", "x64"))

    def test_real_arch_is_a_string(self):
        self.assertIsInstance(plat.real_arch(), str)
        self.assertTrue(plat.real_arch())


class SameDeviceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ctmd-plat-"))
        self.sub = self.tmp / "sub"
        self.sub.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_same_dir_and_subdir(self):
        self.assertIs(plat.same_device(self.tmp, self.sub), True)

    def test_other_device(self):
        # /proc 在 Linux 上是另一个设备；用 st_dev 动态判断，不写死结论
        other = Path("/proc")
        if not other.exists():
            self.skipTest("本机没有 /proc")
        if os.stat(other).st_dev == os.stat(self.tmp).st_dev:
            self.skipTest("/proc 与临时目录在同一设备上，跳过")
        self.assertIs(plat.same_device(self.tmp, other), False)


class JavaTests(unittest.TestCase):
    def test_bin_names(self):
        names = plat.java_bin_names()
        self.assertEqual(len(names), 2)
        if not plat.IS_WINDOWS:
            self.assertEqual(names[0], "java")
            self.assertEqual(names[1], "java")

    def test_home_candidates_not_empty(self):
        cands = plat.java_home_candidates()
        self.assertTrue(cands)
        for c in cands:
            self.assertIsInstance(c, Path)


class UiTests(unittest.TestCase):
    def test_ui_font_non_empty(self):
        font = plat.ui_font()
        self.assertIsInstance(font, str)
        self.assertTrue(font.strip())

    def test_open_path_empty_is_false(self):
        self.assertIs(plat.open_path(""), False)

    def test_asset_dir_is_under_project(self):
        self.assertEqual(plat.asset_dir(), ROOT / "assets")


if __name__ == "__main__":
    unittest.main()
