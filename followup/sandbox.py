"""Run model-written Python on this Mac under macOS's sandbox, one run folder per run.

new_folder makes an empty run folder under one base in the temporary directory. run_python writes the code to .cell.py in
that folder and runs it with this interpreter under /usr/bin/sandbox-exec, the folder as its working directory, so files
and helper modules saved by one call are there for the next. The interpreter runs with -s -B -u: it skips the user site,
writes no bytecode, and writes its output unbuffered, so what a program printed before a limit stopped it is kept. Its
environment is the ten variables _environment lists, none taken from this process; their PYTHONHASHSEED of 0 makes
string hashing, and with it the order of a set of strings, the same in every run. Without /usr/bin/sandbox-exec,
run_python raises RuntimeError and never runs the code.

The profile allows by default and then denies. The sandbox applies the last rule that matches an operation, as
test_sandbox shows, so each allowance follows the denial it narrows. Denied: every network operation, which covers TCP,
UDP, DNS and local sockets; creating a process; every Mach service lookup, which shuts out the system services that
could open a URL, read the clipboard or the keychain, or search files on the code's behalf; signals and process
information for any process but its own; every write outside the run folder except /dev/null and the code's own stdout
and stderr, and any change to the run folder itself, so the code cannot swap it for a link; and every read, an
existence test included, under /Users, /private/tmp, /private/var/folders, /Volumes and the base of run folders, except
the run folder, sys.prefix, and sys.base_prefix when that lies in one of those areas. The folders above those exceptions
may be stat'ed, nothing more, so the interpreter can resolve its own path. Paths are real paths, as the kernel checks
them: /tmp is /private/tmp and /var is /private/var. run_python replaces .cell.py without following a link the code may
have left in its place.

Limits, set between fork and exec: RLIMIT_CPU of cpu_seconds, at which macOS sends SIGXCPU once, ending a program that
leaves that signal alone; a program that catches or ignores it runs on to the wall limit, where the child's whole
process group, started as a session of its own, is killed. RLIMIT_FSIZE of 64 MB per file, RLIMIT_NOFILE of 256 and no
core files. Memory is not limited: macOS does not enforce RLIMIT_AS, so a program may take what the machine gives it
until a limit ends it. The total size of the run folder is not limited either.

Not prevented: reading files outside the denied areas, such as /etc, /Library, /usr and /opt; and reading the launch
arguments and environment of any process this user runs, through sysctl KERN_PROCARGS2, which no sandbox rule tried here
blocks. A secret must therefore not sit in the environment that any of this user's processes was started with.
"""

from __future__ import annotations

import contextlib
import functools
import os
import resource
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SANDBOX_EXEC = "/usr/bin/sandbox-exec"
CELL = ".cell.py"
DENIED = (Path("/Users"), Path("/private/tmp"), Path("/private/var/folders"), Path("/Volumes"))
DEVICES = (Path("/dev/null"), Path("/dev/fd/1"), Path("/dev/fd/2"))  # the sandbox sees /dev/stdout as /dev/fd/1
FILE_BYTES = 64 * 1024 * 1024
OPEN_FILES = 256
CHUNK = 65536
DRAIN_SECONDS = 1.0  # after a kill, for output already in the pipes


def _base() -> Path:
    return Path(tempfile.gettempdir()) / "engevals-python"


def new_folder() -> Path:
    """A fresh, empty run folder under the one base, by its real path."""
    base = _base()
    base.mkdir(mode=0o700, exist_ok=True)
    return Path(tempfile.mkdtemp(dir=base)).resolve()


def _real(folder: Path) -> Path:
    """The folder's real path, without following a link in its last part."""
    return folder.parent.resolve() / folder.name


def _quote(path: Path) -> str:
    text = str(path)
    if not path.is_absolute() or any(c in '"\\' or not c.isprintable() for c in text):
        raise ValueError(f"{text!r} cannot be written into a sandbox profile")
    return f'"{text}"'


def _filters(kind: str, paths: list[Path] | tuple[Path, ...]) -> str:
    return " ".join(f"({kind} {_quote(p)})" for p in paths)


def profile(folder: Path, readable: tuple[Path, ...]) -> str:
    """The SBPL text for one run folder. Each allowance comes after the denial it narrows: the last matching rule wins."""
    folder = _real(folder)
    readable = tuple(dict.fromkeys(p.resolve() for p in readable))
    ancestors = sorted({a for p in (*readable, folder) for a in p.parents if a != a.parent})
    rules = [
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        "(deny process-fork)",
        "(deny mach-lookup)",
        "(deny signal)",
        "(allow signal (target self))",
        "(deny process-info*)",
        "(allow process-info* (target self))",
        "(deny file-write*)",
        f"(allow file-write* {_filters('subpath', [folder])} {_filters('literal', DEVICES)})",
        f"(deny file-write* {_filters('literal', [folder])})",
        f"(deny file-read* file-test-existence {_filters('subpath', [*DENIED, _base().resolve()])})",
        f"(allow file-read* file-test-existence {_filters('subpath', [*readable, folder])})",
    ]
    if ancestors:
        rules.append(f"(allow file-read-metadata file-test-existence {_filters('literal', ancestors)})")
    return "\n".join(rules) + "\n"


def _interpreter() -> tuple[Path, ...]:
    """sys.prefix, and sys.base_prefix as well when it lies in a denied area."""
    prefix, base = Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve()
    return (prefix, base) if base != prefix and any(base.is_relative_to(d) for d in DENIED) else (prefix,)


def _environment(folder: Path) -> dict[str, str]:
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(folder),
        "TMPDIR": str(folder),
        "LANG": "en_US.UTF-8",
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
        "MPLBACKEND": "Agg",
    }


def _limit(cpu_seconds: int) -> None:
    """Runs in the child between fork and exec."""
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (OPEN_FILES, OPEN_FILES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _write_cell(folder: Path, code: str) -> None:
    """Replace .cell.py, following no link that earlier code left at the folder or at the file."""
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(CELL, dir_fd=directory)
        fd = os.open(CELL, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        with open(fd, "w", encoding="utf-8") as f:
            f.write(code)
    finally:
        os.close(directory)


def _kill(process: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def _collect(process: subprocess.Popen[bytes], wall_seconds: float, max_bytes: int) -> tuple[bytes, bytes, bool, bool]:
    """Read both pipes until they close, keeping each one's first max_bytes, and kill the group at the wall limit."""
    assert process.stdout is not None and process.stderr is not None
    out, err = process.stdout.fileno(), process.stderr.fileno()
    kept = {out: bytearray(), err: bytearray()}
    truncated = timed_out = draining = False
    deadline = time.monotonic() + wall_seconds
    with selectors.DefaultSelector() as selector:
        for fd in kept:
            selector.register(fd, selectors.EVENT_READ)
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                if draining:
                    break
                draining = True
                if process.poll() is None:
                    timed_out = True
                    _kill(process)
                deadline = time.monotonic() + DRAIN_SECONDS
                continue
            for key, _ in selector.select(left):
                chunk = os.read(key.fd, CHUNK)
                if not chunk:
                    selector.unregister(key.fd)
                    continue
                head = kept[key.fd]
                room = max(0, max_bytes - len(head))
                head += chunk[:room]
                truncated = truncated or len(chunk) > room
    if not timed_out:
        try:
            process.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
    return bytes(kept[out]), bytes(kept[err]), truncated, timed_out


def run_python(
    code: str, folder: Path, *, cpu_seconds: int = 60, wall_seconds: float = 120.0, max_bytes: int = 1_000_000
) -> dict[str, Any]:
    """Run code as .cell.py in its run folder under the sandbox and return what it printed.

    exit_code is the interpreter's exit status, the negative signal number when a signal ended it, or None when the wall
    limit stopped it. stdout and stderr each keep at most their first max_bytes, decoded as UTF-8 with replacement;
    truncated says whether either was cut.
    """
    if not os.access(SANDBOX_EXEC, os.X_OK):
        raise RuntimeError(f"{SANDBOX_EXEC} is missing: the code was not run, and it is never run without the sandbox")
    folder = _real(folder)
    command = [SANDBOX_EXEC, "-p", profile(folder, _interpreter()), sys.executable, "-s", "-B", "-u", CELL]
    _write_cell(folder, code)
    with subprocess.Popen(
        command,
        cwd=folder,
        env=_environment(folder),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        preexec_fn=functools.partial(_limit, cpu_seconds),
    ) as process:
        try:
            out, err, truncated, timed_out = _collect(process, wall_seconds, max_bytes)
        finally:
            if process.poll() is None:
                _kill(process)
            process.wait()
    return {
        "exit_code": None if timed_out else process.returncode,
        "stdout": out.decode("utf-8", errors="replace"),
        "stderr": err.decode("utf-8", errors="replace"),
        "timed_out": timed_out,
        "truncated": truncated,
    }
