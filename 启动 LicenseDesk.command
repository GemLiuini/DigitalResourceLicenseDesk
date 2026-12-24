#!/bin/zsh
set -e
cd -- "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONUTF8=1
unset PYTHONHOME PYTHONPATH
for candidate in .venv/bin/python python3.11 python3.12 python3.13 python3.14 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
        exec "$candidate" start.py --open "$@"
    fi
done
echo "请先安装 Python 3.11 或更新版本，再重新双击启动。"
exit 1
