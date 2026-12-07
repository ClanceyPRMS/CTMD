"""平台差异层：所有与操作系统相关的判断集中在这里。

为什么单独一层：原来的 Windows 假设散落在 java.py（`java.exe` / `C:\\Program Files`）、
gui.py（`os.startfile`、`.ico` 窗口图标、YaHei 字体）、instance.py（`Path.drive` 判断同盘）。
这些在 Linux 上**不报错、只是静默退化**——最典型的是「Java 检测永远为空」
「点了打开文件夹没反应」「中文全是方块」，排查成本极高。

以后新增平台相关逻辑一律往这里加，别在业务模块里写 `os.name == "nt"`。
"""

from __future__ import annotations

import os
import platform as _platform
import shutil
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = not IS_WINDOWS and not IS_MACOS

__all__ = [
    "IS_WINDOWS", "IS_MACOS", "IS_LINUX",
    "name", "arch", "real_arch",
    "open_path", "same_device", "enable_dpi",
    "java_home_candidates", "java_bin_names",
    "ui_font", "set_window_icon", "asset_dir",
]


# ---------------------------------------------------------------- 身份

def name() -> str:
    """Mojang 规则里的 os.name：windows / osx / linux。"""
    if IS_WINDOWS:
        return "windows"
    if IS_MACOS:
        return "osx"
    return "linux"


def arch() -> str:
    """Mojang 规则里的 os.arch：只有 x86 / x64 两种语义。

    注意这跟本机真实架构不是一回事——aarch64 上 Mojang 的规则仍然按 x64 走
    （原生库要另外换 lwjgl），所以这里只返回 rules 认识的两个值。
    """
    if real_arch() in ("x86", "i386", "i686"):
        return "x86"
    return "x64"


def real_arch() -> str:
    """本机真实架构，如 x86_64 / aarch64。"""
    m = _platform.machine().lower()
    return m or "unknown"


# ---------------------------------------------------------------- 文件系统

def open_path(p: "str | Path") -> bool:
    """用系统文件管理器打开路径（成功返回 True）。

    Windows 用 os.startfile；macOS 用 open；Linux 优先 xdg-open，
    没有就退 gio open。**在任何平台都不抛异常**，调用方不必 try。
    """
    target = os.fspath(p)
    if not target:
        return False
    try:
        if IS_WINDOWS:
            os.startfile(target)  # type: ignore[attr-defined]
            return True
        cmd = ["open", target] if IS_MACOS else None
        if cmd is None:
            if shutil.which("xdg-open"):
                cmd = ["xdg-open", target]
            elif shutil.which("gio"):
                cmd = ["gio", "open", target]
            else:
                return False
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except Exception:
        return False


def _existing_ancestor(p: Path) -> Path:
    cur = Path(p).expanduser()
    cur = cur if cur.is_absolute() else Path.cwd() / cur
    for _ in range(64):
        if cur.exists():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return cur


def same_device(a: "str | Path", b: "str | Path") -> bool:
    """两个路径是否在同一块磁盘上（硬链接的前提）。

    Windows 上用盘符，类 Unix 上用 st_dev——注意 Linux 上 `Path.drive`
    永远是空字符串，所以「两个空字符串相等」会误判成同盘。
    """
    pa, pb = Path(a), Path(b)
    if IS_WINDOWS:
        da = os.path.splitdrive(os.path.abspath(os.fspath(pa)))[0].upper()
        db = os.path.splitdrive(os.path.abspath(os.fspath(pb)))[0].upper()
        return bool(da) and da == db
    try:
        return os.stat(_existing_ancestor(pa)).st_dev == os.stat(_existing_ancestor(pb)).st_dev
    except OSError:
        return False


# ---------------------------------------------------------------- 界面

def enable_dpi() -> None:
    """高分屏适配。Windows 要显式声明 DPI 感知；其他平台交给 Tk/桌面环境。"""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return
        try:
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            windll.user32.SetProcessDPIAware()
    except Exception:  # noqa: BLE001
        pass


_FONT_CANDIDATES = {
    "windows": ("Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "Segoe UI"),
    "osx": ("PingFang SC", "Hiragino Sans GB", "Heiti SC", "Helvetica Neue"),
    "linux": ("Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC",
              "Sarasa Gothic SC", "WenQuanYi Micro Hei", "Noto Sans", "DejaVu Sans"),
}
_FONT_CACHE: dict = {}
_FONT_WARNING = ""


def ui_font(root=None) -> str:
    """挑一个本机真实存在、且能显示中文的界面字体族名。

    为什么不能把字体名写死：`Microsoft YaHei UI` 在 Linux 上不存在，
    Tk 会静默退到 `fixed`，中文会**整段消失**（不是方块，是直接不显示）。

    更隐蔽的一层：某些发行的 Python（uv 下载的 cpython-3.12、Hermes 自带的 3.14.9）
    其 Tk 9.0 没编译 Xft，`tk::pkgconfig get fontsystem` 回 `x11`，
    `families()` 只有 `fixed` 一个，`measure("中文")` 返回 0。
    这种情况这里探测不出中文字体，就退到可用字体并把原因写进 `font_warning()`，
    让界面显示出来（至少西文和数字是对的），而不是假装正常。
    """
    global _FONT_WARNING
    key = name()
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    families = set()
    if root is not None:
        try:
            import tkinter.font as tkfont
            families = set(tkfont.families(root))
        except Exception:
            families = set()

    chosen = ""
    candidates = _FONT_CANDIDATES.get(key, ())
    if families:
        for fam in candidates:
            if fam in families:
                chosen = fam
                break
        if not chosen:
            for fam in ("DejaVu Sans", "fixed"):
                if fam in families:
                    chosen = fam
                    break
            if not chosen:
                chosen = sorted(families)[0]
            _FONT_WARNING = (
                f"这个 Tk 找不到中文字体（只有 {len(families)} 个字体族），"
                "中文会显示不出来——通常是该 Python 的 Tk 没编译 Xft。"
                "改用系统 Python 运行：/usr/bin/python3 ctmd.py gui"
            )
    else:
        chosen = next(iter(candidates or ("TkDefaultFont",)))
    _FONT_CACHE[key] = chosen
    return chosen


def font_warning() -> str:
    """中文字体探测失败时的说明（空串 = 一切正常）。"""
    return _FONT_WARNING


def asset_dir() -> Path:
    """随程序分发的资源目录（源码运行 = 项目根/assets；PyInstaller = _MEIPASS/assets）。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets"


def set_window_icon(root) -> bool:
    """设置窗口/任务栏图标。

    Windows 只认 .ico（iconbitmap），X11 只认 PNG/GIF（iconphoto）。
    资源缺失时静默失败，不影响启动。
    """
    adir = asset_dir()
    try:
        if IS_WINDOWS:
            ico = adir / "ctmd.ico"
            if ico.exists():
                root.iconbitmap(default=str(ico))
                return True
            return False
        import tkinter as tk
        png = adir / "ctmd.png"
        if png.exists():
            img = tk.PhotoImage(file=str(png))
            root.iconphoto(True, img)
            root._ctmd_icon = img      # 必须留引用，否则被 GC 后图标消失
            return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------- Java

def java_bin_names() -> tuple:
    """Java 可执行文件名：(用于跑控制台输出, 用于启动无控制台窗口)。"""
    if IS_WINDOWS:
        return ("java", "javaw")
    return ("java", "java")


def java_home_candidates() -> list:
    """常见的 JDK/JRE 安装根目录候选（只给「可能含多个版本」的父目录）。"""
    out = []
    env = os.environ.get("JAVA_HOME")
    if env:
        out.append(Path(env))
    home = Path.home()

    if IS_WINDOWS:
        local = Path(os.environ.get("LOCALAPPDATA") or home)
        appdata = Path(os.environ.get("APPDATA") or home / "AppData/Roaming")
        out += [
            Path(r"C:\Program Files\Java"),
            Path(r"C:\Program Files\Eclipse Adoptium"),
            Path(r"C:\Program Files\Microsoft"),
            Path(r"C:\Program Files\Zulu"),
            Path(r"C:\Program Files\Amazon Corretto"),
            Path(r"C:\Program Files\BellSoft"),
            local / "Programs",
            appdata / ".minecraft" / "runtime",
        ]
    elif IS_MACOS:
        out += [
            Path("/Library/Java/JavaVirtualMachines"),
            home / "Library/Java/JavaVirtualMachines",
            home / ".sdkman/candidates/java",
            home / "Library/Application Support/minecraft/runtime",
        ]
    else:
        out += [
            Path("/usr/lib/jvm"),
            Path("/usr/lib64/jvm"),
            Path("/usr/java"),
            Path("/opt/java"),
            home / ".sdkman/candidates/java",
            home / ".jdks",
            home / ".gradle/jdks",
            home / ".local/share/minecraft/runtime",
            home / ".minecraft/runtime",
        ]
    return [p for p in out if p]


def java_install_hint(major: int = 17) -> str:
    """缺 Java 时给用户的一句安装建议（按平台给可直接粘的命令）。"""
    if IS_WINDOWS:
        return f"装 Temurin JDK {major}：https://adoptium.net/temurin/releases/"
    if IS_MACOS:
        return f"brew install --cask temurin@{major}"
    if shutil.which("pacman"):
        return "sudo pacman -S jre-openjdk jdk-openjdk"
    if shutil.which("apt"):
        return f"sudo apt install openjdk-{major}-jre"
    if shutil.which("dnf"):
        return f"sudo dnf install java-{major}-openjdk"
    return f"用系统包管理器装 OpenJDK {major}，或从 https://adoptium.net/ 下载"
