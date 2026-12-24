"""Check desktop launchers without opening a browser or writing to the real installation."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

import start


def test_runtime_paths_are_platform_specific():
    win = PureWindowsPath(r"D:\小组项目 LicenseDesk\.venv")
    mac = PurePosixPath("/tmp/小组项目 LicenseDesk/.venv")
    assert start.environment_python(win, "win32") == win / "Scripts" / "python.exe"
    assert start.environment_python(mac, "darwin") == mac / "bin" / "python"
    assert start.environment_python(mac, "linux") == mac / "bin" / "python"


def test_setup_uses_the_local_environment_and_forwards_options(tmp_path, monkeypatch):
    project = tmp_path / "测试项目 LicenseDesk"
    environment = project / ".venv"
    python = start.environment_python(environment, sys.platform)
    monkeypatch.setattr(start, "ROOT", project)
    monkeypatch.setattr(start, "VENV", environment)
    monkeypatch.setenv("PYTHONPATH", "external-project")
    commands = []

    def capture(command, *, cwd, env, check):
        assert cwd == project and check
        assert "PYTHONPATH" not in env
        assert env["PYTHONUTF8"] == "1"
        commands.append(command)

    monkeypatch.setattr(subprocess, "run", capture)
    options = ["--open", "--port", "8810"]
    assert start.launch(options) == 0
    assert commands[0] == [sys.executable, "-m", "venv", str(environment)]
    assert commands[1][:4] == [str(python), "-m", "pip", "install"]
    assert commands[1][-2:] == ["-r", "requirements.txt"]
    assert commands[2] == [str(python), "run.py", *options]
    python.parent.mkdir(parents=True)
    python.touch()
    commands.clear()
    assert start.launch([]) == 0
    assert len(commands) == 2


def test_setup_stops_if_dependency_installation_fails(tmp_path, monkeypatch):
    environment = tmp_path / ".venv"
    python = start.environment_python(environment, sys.platform)
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(start, "VENV", environment)

    def fail(command, **kwargs):
        assert command[1:4] == ["-m", "pip", "install"]
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", fail)
    assert start.launch([]) == 1


@pytest.mark.skipif(sys.platform not in {"win32", "darwin"}, reason="Desktop launcher")
def test_native_double_click_entry_point(tmp_path):
    # Run the actual wrapper of this OS. Replace only the Python payload with a recorder.
    folder = tmp_path / "课程 项目 (G5)"
    folder.mkdir()
    windows = sys.platform == "win32"
    wrapper = "start.bat" if windows else "启动 LicenseDesk.command"
    shutil.copy2(start.ROOT / wrapper, folder / wrapper)
    (folder / "start.py").write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "Path('args.json').write_text(json.dumps(sys.argv[1:]))\n",
        encoding="utf-8",
    )
    command = [str(folder / wrapper), "--port", "8810"]
    if windows:
        # Keep the quoted path after CALL, so cmd does not strip its outer quotes.
        command = [os.environ["COMSPEC"], "/d", "/c", "call", *command]
    subprocess.run(command, cwd=tmp_path, check=True, stdin=subprocess.DEVNULL, timeout=30)
    assert json.loads((folder / "args.json").read_text(encoding="utf-8")) == [
        "--open",
        "--port",
        "8810",
    ]


def test_windows_script_can_be_read_by_cmd():
    script = (Path(start.ROOT) / "start.bat").read_bytes()
    assert script.isascii() and script.startswith(b"@echo off")
    assert b'pushd "%~dp0"' in script and b'".venv\\Scripts\\python.exe"' in script
