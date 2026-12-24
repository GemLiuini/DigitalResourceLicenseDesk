#!/bin/zsh
set -e
cd -- "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -x .venv/bin/python ]]; then
    for candidate in python3.11 python3.12 python3.13 python3.14 python3; do
        if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
            "$candidate" -m venv .venv
            break
        fi
    done
fi
if [[ ! -x .venv/bin/python ]]; then
    echo "请先安装 Python 3.11 或更新版本，再重新双击启动。"
    exit 1
fi
if ! .venv/bin/python -c 'import django,waitress,whitenoise' 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python run.py --open
