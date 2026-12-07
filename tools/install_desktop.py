"""安装 CTMD 的桌面快捷方式（纯标准库）。

用法：python3 tools/install_desktop.py

做的事：
1. 确保 assets/ctmd.png 存在（没有就调 tools/make_icon.py 生成）；
2. 把 packaging/ctmd.desktop 里的 __ROOT__ 换成本项目绝对路径；
3. 写到 ~/.local/share/applications/ctmd.desktop 并 chmod 644。

不会自动跑桌面数据库刷新命令（那属于改用户环境的操作，留给你自己决定）。
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

TEMPLATE = ROOT / "packaging" / "ctmd.desktop"
ICON = ROOT / "assets" / "ctmd.png"
DEST = Path.home() / ".local" / "share" / "applications" / "ctmd.desktop"


def ensure_icon() -> Path:
    """图标不在就现生成一个。"""
    if not ICON.exists():
        import make_icon
        make_icon.png_file(ICON)
        print(f"✓ 已生成图标：{ICON}")
    return ICON


def main() -> int:
    if not TEMPLATE.exists():
        print(f"找不到模板：{TEMPLATE}", file=sys.stderr)
        return 1

    ensure_icon()
    text = TEMPLATE.read_text(encoding="utf-8").replace("__ROOT__", str(ROOT))
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(text, encoding="utf-8")
    os.chmod(DEST, 0o644)
    print(f"✓ 已写入：{DEST}（权限 644）")
    print(f"  项目根目录：{ROOT}")
    print("提示：如果图标不显示，跑一下 desktop-file-update "
          "~/.local/share/applications（部分桌面环境需要）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
