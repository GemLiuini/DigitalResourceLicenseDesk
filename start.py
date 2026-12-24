"""Prepare the project-local runtime with the standard library, then run LicenseDesk."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"


def environment_python(directory, platform):
    if platform == "win32":
        return directory / "Scripts" / "python.exe"
    return directory / "bin" / "python"


def launch(args):
    if sys.version_info < (3, 11):  # noqa: UP036 - run before the project environment exists
        print("请安装 Python 3.11 或更新版本。", file=sys.stderr)
        return 1
    python = environment_python(VENV, sys.platform)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONNOUSERSITE": "1"}
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)

    def execute(interpreter, *arguments):
        subprocess.run([str(interpreter), *arguments], cwd=ROOT, env=env, check=True)

    try:
        if not python.is_file():
            print("首次启动，正在创建项目专用 Python 环境…", flush=True)
            execute(sys.executable, "-m", "venv", str(VENV))
        print("正在检查依赖，首次安装需要联网…", flush=True)
        # pip checks the existing packages locally. A pull that changes the pins also updates them.
        execute(
            python,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-input",
            "--quiet",
            "-r",
            "requirements.txt",
        )
        execute(python, "run.py", *args)
    except KeyboardInterrupt:
        return 0
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"启动失败。请检查上方信息和 README 的常见问题。\n{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(launch(sys.argv[1:]))
