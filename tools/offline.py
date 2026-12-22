"""Install and exercise the wheel in a temporary environment with a network guard."""

import email
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv
import zipfile

ROOT = Path(__file__).resolve().parent.parent
GUARD = """
import os, sys
from pathlib import Path

def audit(event, args):
    if event.startswith("socket.") and event != "socket.__new__":
        # On Windows asyncio creates its internal wakeup pipe via a local
        # socket pair. Limit the exemption to that stdlib function and address.
        caller = sys._getframe(1)
        if (event in ("socket.bind", "socket.connect")
                and caller.f_globals.get("__name__") == "socket"
                and caller.f_code.co_name in ("_fallback_socketpair", "socketpair")
                and args[1][0] in ("127.0.0.1", "::1")):
            return
        with open(os.environ["ATTEMPTS"], "a") as stream:
            stream.write(event + "\\n")
        raise RuntimeError("Network disabled")
    if event == "open" and isinstance(args[0], (str, bytes)):
        flags = args[2]
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(Path(sys.prefix)) or path.is_relative_to(Path.home()):
                raise PermissionError("Read-only environment")
sys.addaudithook(audit)
"""


def check(work):
    wheel, = (ROOT / "dist").glob("errorbuddy_offline-*.whl")
    with zipfile.ZipFile(wheel) as archive:
        metadata, = (item for item in archive.namelist() if item.endswith(".dist-info/METADATA"))
        message = email.message_from_bytes(archive.read(metadata))
        assert not message.get_all("Requires-Dist")
        assert message["Name"] == "errorbuddy-offline"
        assert message["License-Expression"] == "MIT"
        assert message["Requires-Python"] == ">=3.10"
        assert message["Description-Content-Type"].startswith("text/markdown")
        assert any(name.endswith(".dist-info/licenses/LICENSE") for name in archive.namelist())
    prefix = work / "venv"
    venv.EnvBuilder(with_pip=False).create(prefix)
    python = prefix / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([sys.executable, "-m", "pip", "--isolated", "--disable-pip-version-check",
                    "--python", str(python), "install", "--no-index", "--no-deps", str(wheel)],
                   cwd=work, check=True)
    examples = prefix / "share" / "errorbuddy" / "examples"
    assert (examples.parent / "README.md").is_file()
    attempts = work / "attempts"
    attempts.touch()
    home = work / "unwritable"
    home.touch()  # No directory can be created below this file.
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONPATH=str(work),
               PYTHONDONTWRITEBYTECODE="1", ATTEMPTS=str(attempts), PYTHONIOENCODING="utf-8")
    (work / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    # Child interpreters in runner tests replace PYTHONPATH. Install the same
    # audit hook in the disposable site-packages for those processes.
    site = subprocess.check_output([python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                                   cwd=work, text=True).strip()
    shutil.copy(work / "sitecustomize.py", site)
    package = Path(site) / "errorbuddy"
    for path in package.rglob("*.py"):
        path.chmod(0o444)
    if os.name != "nt":
        package.chmod(0o555)

    def run(*args, status=0, contains=""):
        result = subprocess.run([python, *args], env=env, cwd=work, capture_output=True,
                                encoding="utf-8", timeout=120)
        output = result.stdout + result.stderr
        if result.returncode != status or contains not in output or "Error in sitecustomize" in output:
            raise RuntimeError(output)
        return output

    try:
        run("-c", "import sitecustomize, errorbuddy, sys; from importlib.metadata import version; "
            "assert errorbuddy.__file__.startswith(sys.prefix); "
            "assert version('errorbuddy-offline') == errorbuddy.__version__")
        run("-m", "errorbuddy", "--version", contains=message["Version"])
        run(examples / "manual.py", contains="ERR-03")
        run(examples / "automatic.py", status=1, contains="ERR-02")
        run(examples / "production.py", contains="DB-05")
        run("-m", "errorbuddy", examples / "automatic.py", status=1, contains="Possible fix")
        shutil.copytree(ROOT / "tests", work / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        print(run("-m", "unittest", "discover", contains="OK"))
        assert not attempts.read_text(), attempts.read_text()
        print(f"{wheel.name}: no runtime dependencies, all examples passed, no network attempts")
    finally:
        package.chmod(0o755)
        for path in package.rglob("*.py"):
            path.chmod(0o644)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory).resolve())
