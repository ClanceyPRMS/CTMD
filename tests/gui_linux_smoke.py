"""Linux GUI 冒烟测试：真的把主窗口开起来，断言字体/图标，然后自动退出。

为什么要这个脚本：Tk 的「能 import」不代表「能显示中文」——
某些打包的 Python（含 Hermes 自带的 3.14.9）其 Tk 没编译 Xft，
字体族只有 fixed，`Font.measure("中文")` 会返回 0，界面全是方块。
所以这里的判据是**真的量出中文宽度**。

用法：
    DISPLAY=:0 /usr/bin/python3 tests/gui_linux_smoke.py [保持秒数]

退出码：0 = 全部断言通过；1 = 有断言失败。
"""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tkinter import messagebox  # noqa: E402

# 模态框会把脚本卡死，全部换成无副作用的 lambda
for _name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _name, lambda *a, **k: None)
messagebox.askyesno = lambda *a, **k: False
messagebox.askokcancel = lambda *a, **k: False
messagebox.askretrycancel = lambda *a, **k: False

from ctmd import gui as gui_mod  # noqa: E402
from ctmd.config import Config  # noqa: E402

HOLD = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
failures: list = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"{'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def main() -> int:
    gui_mod.enable_dpi()
    cfg = Config(ROOT)
    app = gui_mod.App(cfg)

    def probe() -> None:
        import tkinter.font as tkfont
        fam = gui_mod.FONT
        families = set(tkfont.families(app.root))
        check("字体族存在", fam in families, f"FONT={fam!r} 家族数={len(families)}")
        f = tkfont.Font(root=app.root, family=fam, size=12)
        w_zh = f.measure("中文字体测试")
        w_en = f.measure("abcdef")
        check("中文可度量", w_zh > 0, f"measure(中文)={w_zh}")
        check("西文可度量", w_en > 0, f"measure(abc)={w_en}")
        check("窗口图标已设置", bool(getattr(app.root, "_ctmd_icon", None))
              or gui_mod.plat.IS_WINDOWS, "iconphoto" if not gui_mod.plat.IS_WINDOWS else "ico")
        check("标题栏", gui_mod.__version__ in app.root.title(), app.root.title())
        print(f"· 平台 {gui_mod.plat.name()}/{gui_mod.plat.real_arch()}  "
              f"Java {gui_mod.java.summary_line()}")
        app.root.update_idletasks()
        print(f"· 窗口 {app.root.winfo_width()}x{app.root.winfo_height()}"
              f" 位置 +{app.root.winfo_rootx()}+{app.root.winfo_rooty()}")

    app.root.after(600, probe)
    app.root.after(int(HOLD * 1000), app.root.destroy)
    app.run()
    print("GUI 已正常退出" if not failures else f"失败 {len(failures)} 项", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
