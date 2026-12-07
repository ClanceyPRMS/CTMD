#!/usr/bin/env bash
# CTMD · Linux / macOS 启动脚本
#
# 为什么不是一句 `exec python3 ctmd.py`：
# 有些 Python 发行版（uv 下载的 cpython、Hermes 自带的那份）其 Tk 没编译 Xft，
# `tk::pkgconfig get fontsystem` 返回 x11，字体族只剩 fixed，
# 界面上的中文会**整段消失**（不是方块，是直接不显示）。
# 所以这里优先挑一个「Tk 真的有 Xft」的解释器，找不到再退回默认。
set -eu

cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")"

# 该解释器是否装了 tkinter 且字体后端是 xft（headless 下 Tk() 会失败，也算不合格）
tk_ok() {
    [ -n "$1" ] || return 1
    command -v "$1" >/dev/null 2>&1 || return 1
    "$1" - <<'PYEOF' >/dev/null 2>&1
import sys, tkinter
try:
    r = tkinter.Tk()
except Exception:
    sys.exit(1)
ok = str(r.tk.call("tk::pkgconfig", "get", "fontsystem")).lower() == "xft"
r.destroy()
sys.exit(0 if ok else 1)
PYEOF
}

PY=""
for cand in ${PYTHON:-} /usr/bin/python3 python3 python; do
    if tk_ok "$cand"; then PY="$cand"; break; fi
done

if [ -z "$PY" ]; then
    # 没有 Xft 也别直接死：CLI 模式不需要图形界面，退回任意可用的 python3，
    # GUI 启动时会自己弹窗说明字体问题（见 plat.font_warning()）
    for cand in ${PYTHON:-} /usr/bin/python3 python3 python; do
        if [ -n "$cand" ] && command -v "$cand" >/dev/null 2>&1 \
           && "$cand" -c 'import tkinter' >/dev/null 2>&1; then
            PY="$cand"; break
        fi
    done
fi

if [ -z "$PY" ]; then
    echo "找不到带 tkinter 的 Python 3。Arch: sudo pacman -S python tk" >&2
    exit 1
fi

exec "$PY" ctmd.py "$@"
