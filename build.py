"""打包 CTMD 成单个可执行文件。

用法：
    python build.py            # 默认：单文件 + 无控制台窗口（双击即用）
    python build.py --console  # 带控制台，命令行输出可见（排错用）

产物：Windows → dist\\CTMD.exe；Linux / macOS → dist/CTMD

注意：
- config.json / store / instances 会创建在 **可执行文件所在目录**（见 ctmd.py 的 frozen 判断），
  所以别把产物塞进 Program Files（没写权限），放 D:\\ctmd 这类目录即可。
- PyInstaller 的 build/ 中间产物和 dist/ 都在项目里，不想要可以删。
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from ctmd import plat  # noqa: E402

ENTRY = ROOT / "ctmd.py"
NAME = "CTMD"
ICON_ICO = ROOT / "assets" / "ctmd.ico"
ICON_PNG = ROOT / "assets" / "ctmd.png"


def artifact_name() -> str:
    """Windows 的产物带 .exe，其他平台是不带扩展名的可执行文件。"""
    return f"{NAME}.exe" if plat.IS_WINDOWS else NAME


def tk_fontsystem() -> str:
    """当前 Python 的 Tk 用什么字体系统（xft / x11 / win32 / 空）。

    这一条决定打包后中文能不能显示：x11 后端不读 fontconfig，
    families() 只剩 `fixed`，界面上所有中文会**整段消失**。
    Windows 和 macOS 自己的 Tk 没问题，只看类 Unix。
    """
    try:
        import tkinter
        r = tkinter.Tk()
        try:
            return str(r.tk.call("tk::pkgconfig", "get", "fontsystem"))
        finally:
            r.destroy()
    except Exception:
        return ""


def check_tk_xft() -> int:
    """非 Windows 平台上，Tk 没有 Xft 就拒绝打包（返回 1）。"""
    if plat.IS_WINDOWS or "--allow-no-xft" in sys.argv:
        return 0
    fs = tk_fontsystem()
    if fs and fs.lower() != "xft":
        print(f"拒绝打包：当前 Python 的 Tk 字体后端是 {fs!r}，不是 xft。", file=sys.stderr)
        print(f"用它打出来的程序在 Linux 上中文会整段消失（字体族只剩 fixed）。", file=sys.stderr)
        print(f"当前解释器：{sys.executable}", file=sys.stderr)
        print("改用系统 Python 打包：/usr/bin/python3 build.py", file=sys.stderr)
        print("（确实要打就说 --allow-no-xft）", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    if not ENTRY.exists():
        print(f"找不到入口文件：{ENTRY}", file=sys.stderr)
        return 1

    bad = check_tk_xft()
    if bad:
        return bad

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile",
        "--name", NAME,
        # tkinter 的界面模块在函数里延迟导入，静态分析可能漏，显式声明
        "--hidden-import", "ctmd.gui",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
    ]
    # --add-data 的分隔符：Windows 是 ';'，类 Unix 是 ':'
    sep = os.pathsep
    if plat.IS_WINDOWS:
        if ICON_ICO.exists():
            cmd += ["--icon", str(ICON_ICO)]
            # tkinter 的窗口图标不走 exe 资源，得把 .ico 一起打进去，运行时手动设置
            cmd += ["--add-data", f"{ICON_ICO}{sep}assets"]
    else:
        # 非 Windows 上 --icon 只认 .xpm/.png 且容易报错，干脆不传；
        # 窗口图标由 gui 里 plat.set_window_icon() 用 iconphoto 读 assets/ctmd.png
        if ICON_PNG.exists():
            cmd += ["--add-data", f"{ICON_PNG}{sep}assets"]
    if "--console" not in sys.argv:
        cmd.append("--windowed")
    cmd.append(str(ENTRY))

    print("执行：", " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("打包失败。", file=sys.stderr)
        return r.returncode

    exe = ROOT / "dist" / artifact_name()
    if exe.exists():
        size = exe.stat().st_size / 1024 / 1024
        print(f"\n✓ 打包完成：{exe}  ({size:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
