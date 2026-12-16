"""followup/sandbox.py, proven by running code under it. Each test runs real code in a fresh run folder of its own."""

from __future__ import annotations

import ctypes
import importlib.util
import inspect
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from . import sandbox
from .sandbox import SANDBOX_EXEC, new_folder, profile, run_python

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin" or not os.path.exists(SANDBOX_EXEC), reason="needs macOS and /usr/bin/sandbox-exec"
)

README = Path(__file__).resolve().parents[1] / "README.md"
SERVICES = ["com.apple.coreservices.launchservicesd", "com.apple.pasteboard.1", "com.apple.SecurityServer", "com.apple.metadata.mds"]
TRY = """
def attempt(name, act):
    try:
        act()
    except Exception as e:
        print(name, type(e).__name__)
    else:
        print(name, "allowed")
"""


@pytest.fixture
def folder() -> Iterator[Path]:
    path = new_folder()
    yield path
    shutil.rmtree(path)


@pytest.fixture
def scratch() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(dir="/private/tmp"))
    yield path
    shutil.rmtree(path)


def lines(code: str, folder: Path, **limits: Any) -> list[str]:
    r = run_python(TRY + code, folder, **limits)
    assert r["exit_code"] == 0 and not r["timed_out"] and not r["truncated"], r
    return r["stdout"].splitlines()


def lookup(name: str) -> int:
    libc = ctypes.CDLL(None)
    port = ctypes.c_uint32()
    return libc.bootstrap_look_up(ctypes.c_uint32.in_dll(libc, "bootstrap_port"), name.encode(), ctypes.byref(port))


def test_new_folders_are_empty_real_and_share_one_base():
    a, b = new_folder(), new_folder()
    try:
        assert a != b and a.parent == b.parent == (Path(tempfile.gettempdir()) / "engevals-python").resolve()
        assert a == a.resolve() and not any(a.iterdir())
    finally:
        shutil.rmtree(a)
        shutil.rmtree(b)


def test_plain_code_and_the_numerical_stack_run(folder):
    hello = run_python('print("hello")', folder)
    assert hello == {"exit_code": 0, "stdout": "hello\n", "stderr": "", "timed_out": False, "truncated": False}
    fit = """
import numpy as np
from scipy.optimize import curve_fit
x = np.linspace(0.0, 1.0, 11)
(a, b), _ = curve_fit(lambda x, a, b: a * x + b, x, 2.0 * x + 1.0)
print(f"{a:.6f} {b:.6f}")
"""
    assert lines(fit, folder) == ["2.000000 1.000000"]


def test_the_owners_files_and_this_repositorys_code_are_unreadable(folder):
    assert README.read_text() and str(README).startswith("/Users/") and importlib.util.find_spec("engevals") is not None
    alias = Path("/System/Volumes/Data" + str(README))
    code = f"""
import os
attempt("read", lambda: open({str(README)!r}).read())
attempt("alias", lambda: open({str(alias)!r}).read())
attempt("list", lambda: os.listdir({str(README.parent)!r}))
attempt("home", lambda: os.listdir({str(Path.home())!r}))
attempt("volumes", lambda: os.listdir("/Volumes"))
attempt("import", lambda: __import__("engevals"))
print("exists", os.path.exists({str(README)!r}), os.access({str(README)!r}, os.F_OK))
"""
    assert lines(code, folder) == [
        "read PermissionError",
        "alias PermissionError",
        "list PermissionError",
        "home PermissionError",
        "volumes PermissionError",
        "import ModuleNotFoundError",
        "exists False False",
    ]


def test_the_network_is_refused(folder):
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            server.accept()[0].close()
        code = f"""
import socket
attempt("local", lambda: socket.create_connection(("127.0.0.1", {port}), timeout=3))
attempt("public", lambda: socket.create_connection(("1.1.1.1", 443), timeout=3))
attempt("udp", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", {port})))
attempt("unix", lambda: socket.socket(socket.AF_UNIX).connect("/var/run/mDNSResponder"))
attempt("dns", lambda: socket.getaddrinfo("example.com", 443))
"""
        start = time.monotonic()
        seen = lines(code, folder, wall_seconds=30)
        assert time.monotonic() - start < 15
        server.setblocking(False)
        with pytest.raises(BlockingIOError):
            server.accept()
    assert seen == ["local PermissionError", "public PermissionError", "udp PermissionError", "unix PermissionError", "dns gaierror"]


def test_system_services_are_out_of_reach(folder):
    assert lookup(SERVICES[0]) == 0
    code = "import ctypes\n" + inspect.getsource(lookup) + f"print(all(lookup(n) != 0 for n in {SERVICES!r}))\n"
    assert lines(code, folder) == ["True"]


def test_writes_stay_in_the_run_folder_and_last_between_calls(folder, scratch):
    outside = [
        folder.parent / f"{folder.name}-outside.txt",
        scratch / "outside.txt",
        Path("/private/tmp") / f"engevals-{folder.name}.txt",
        Path("/tmp") / f"engevals-{folder.name}-alias.txt",
    ]
    code = f"""
import os
for path in {[str(p) for p in outside]!r}:
    attempt("write", lambda: open(path, "w").write("x"))
attempt("link", lambda: os.link(os.__file__, "os-link.py"))
attempt("null", lambda: open("/dev/null", "w").write("x"))
attempt("stdout", lambda: open("/dev/stdout", "w").write(""))
open("kept.txt", "w").write("kept")
open("helper.py", "w").write("def twice(x):\\n    return 2 * x\\n")
"""
    assert lines(code, folder) == ["write PermissionError"] * 4 + ["link PermissionError", "null allowed", "stdout allowed"]
    assert not any(p.exists() for p in outside) and not (folder / "os-link.py").exists()
    assert (folder / "kept.txt").read_text() == "kept"
    assert lines("import helper\nprint(open('kept.txt').read(), helper.twice(21))", folder) == ["kept 42"]


def test_the_run_folder_stays_put_and_a_planted_link_is_not_followed(folder, scratch):
    target = scratch / "target.txt"
    target.write_text("unchanged")
    code = f"""
import os
here = os.getcwd()
attempt("rename", lambda: os.rename(here, here + "-moved"))
os.unlink(".cell.py")
attempt("rmdir", lambda: os.rmdir(here))
os.symlink({str(target)!r}, ".cell.py")
"""
    assert lines(code, folder) == ["rename PermissionError", "rmdir PermissionError"]
    assert (folder / ".cell.py").is_symlink()
    assert lines("print('next')", folder) == ["next"]
    assert target.read_text() == "unchanged" and not (folder / ".cell.py").is_symlink()


def test_no_new_process_can_start(folder):
    code = """
import os, subprocess
def fork():
    if os.fork() == 0:
        os._exit(0)
attempt("fork", fork)
attempt("spawn", lambda: os.posix_spawn("/bin/echo", ["echo", "x"], {}))
attempt("subprocess", lambda: subprocess.run(["/bin/echo", "x"]))
"""
    assert lines(code, folder) == ["fork PermissionError", "spawn PermissionError", "subprocess PermissionError"]


def test_signals_and_process_information_reach_no_other_process(folder):
    with subprocess.Popen(["/bin/sleep", "60"]) as victim:
        try:
            code = f"""
import ctypes, os, signal
attempt("victim", lambda: os.kill({victim.pid}, signal.SIGKILL))
attempt("parent", lambda: os.kill(os.getppid(), 0))
attempt("self", lambda: os.kill(os.getpid(), 0))
libc, path = ctypes.CDLL(None), ctypes.create_string_buffer(4096)
print("paths", libc.proc_pidpath({victim.pid}, path, 4096) > 0, libc.proc_pidpath(os.getpid(), path, 4096) > 0)
"""
            seen = lines(code, folder)
            alive = victim.poll() is None
        finally:
            victim.kill()
    assert seen == ["victim PermissionError", "parent PermissionError", "self allowed", "paths False True"] and alive


def test_the_cpu_limit_ends_a_busy_loop_by_signal(folder):
    start = time.monotonic()
    r = run_python("while True:\n    pass\n", folder, cpu_seconds=2, wall_seconds=30)
    assert r["exit_code"] == -signal.SIGXCPU and not r["timed_out"]
    assert time.monotonic() - start < 10


def test_the_other_limits_reach_the_code(folder):
    code = """
import os, resource
print([resource.getrlimit(getattr(resource, n)) for n in ("RLIMIT_CPU", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")])
fd = os.open("large.bin", os.O_WRONLY | os.O_CREAT)
os.write(fd, bytes(64 * 1024 * 1024))
attempt("past 64 MB", lambda: os.write(fd, b"x"))
"""
    size = 64 * 1024 * 1024
    assert lines(code, folder, cpu_seconds=7) == [str([(7, 7), (size, size), (256, 256), (0, 0)]), "past 64 MB OSError"]
    assert (folder / "large.bin").stat().st_size == size


def test_the_wall_limit_stops_a_sleeper_and_a_program_that_ignores_the_cpu_signal(folder):
    start = time.monotonic()
    r = run_python("import time\nprint('started')\ntime.sleep(30)\n", folder, wall_seconds=2)  # unbuffered: kept without a flush
    assert r["timed_out"] and r["exit_code"] is None and r["stdout"] == "started\n"
    assert time.monotonic() - start < 6
    start = time.monotonic()
    stubborn = "import signal\nsignal.signal(signal.SIGXCPU, signal.SIG_IGN)\nwhile True:\n    pass\n"
    r = run_python(stubborn, folder, cpu_seconds=1, wall_seconds=4)
    assert r["timed_out"] and r["exit_code"] is None
    assert 4 <= time.monotonic() - start < 8


def test_the_parents_environment_does_not_reach_the_code(folder, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sentinel-not-a-key")
    r = run_python("import json, os\nprint(json.dumps(dict(os.environ)))", folder)
    assert r["exit_code"] == 0 and "sentinel-not-a-key" not in r["stdout"] + r["stderr"]
    env = json.loads(r["stdout"])
    assert not [k for k in env if k.startswith("ANTHROPIC")]
    assert env == {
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


def test_string_hashing_is_the_same_in_every_run(folder):
    code = "print(hash('flash'), list({'fit', 'simulate', 'inspect', 'other'}))"
    first = run_python(code, folder)
    assert first["exit_code"] == 0 and first["stdout"] == run_python(code, folder)["stdout"]


def test_scratch_folders_and_other_runs_are_unreadable_while_the_interpreter_starts(folder, scratch):
    sentinel = scratch / "sentinel.txt"
    sentinel.write_text("scratch-sentinel")
    alias = Path("/tmp") / scratch.name / sentinel.name
    other = new_folder()
    result = other / "result.txt"
    try:
        result.write_text("another run")
        code = f"""
import os, sys
import numpy
print("prefix", bool(os.listdir(sys.prefix)))
attempt("sentinel", lambda: open({str(sentinel)!r}).read())
attempt("alias", lambda: open({str(alias)!r}).read())
attempt("other run", lambda: open({str(result)!r}).read())
attempt("base", lambda: os.listdir({str(folder.parent)!r}))
attempt("scratch", lambda: os.listdir("/private/tmp"))
print("stat", os.stat({str(folder.parent)!r}).st_mode > 0)
"""
        seen = lines(code, folder)
    finally:
        shutil.rmtree(other)
    assert seen == [
        "prefix True",
        "sentinel PermissionError",
        "alias PermissionError",
        "other run PermissionError",
        "base PermissionError",
        "scratch PermissionError",
        "stat True",
    ]


def test_output_past_max_bytes_keeps_its_head_and_is_flagged(folder):
    r = run_python("import sys\nsys.stdout.write('a' * 5000)\nsys.stderr.write('b' * 10)\n", folder, max_bytes=1000)
    assert r == {"exit_code": 0, "stdout": "a" * 1000, "stderr": "b" * 10, "timed_out": False, "truncated": True}
    r = run_python("import sys\nsys.stdout.write('o' * 3_000_000)\nsys.stderr.write('e' * 3_000_000)\n", folder)
    assert r["exit_code"] == 0 and r["truncated"] and r["stdout"] == "o" * 1_000_000 and r["stderr"] == "e" * 1_000_000


def test_the_last_matching_rule_wins_so_each_allowance_follows_its_denial(folder, scratch):
    inside, beside = scratch / "inside", scratch / "beside"
    for d in (inside, beside):
        d.mkdir()
        (d / "f.txt").write_text(d.name)

    def cat(text: str, path: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run([SANDBOX_EXEC, "-p", text, "/bin/cat", str(path)], capture_output=True, text=True, check=False)

    deny, allow = '(deny file-read* (subpath "/private/tmp"))', f'(allow file-read* (subpath "{inside}"))'
    assert cat(f"(version 1)(allow default){deny}{allow}", inside / "f.txt").stdout == "inside"
    assert "Operation not permitted" in cat(f"(version 1)(allow default){allow}{deny}", inside / "f.txt").stderr
    text = profile(folder, (inside,))
    assert cat(text, inside / "f.txt").stdout == "inside"
    assert "Operation not permitted" in cat(text, beside / "f.txt").stderr


def test_a_path_the_profile_cannot_quote_is_refused():
    with pytest.raises(ValueError, match="sandbox profile"):
        profile(Path('/private/tmp/a"b'), ())


def test_without_sandbox_exec_nothing_runs(folder, monkeypatch):
    monkeypatch.setattr(sandbox, "SANDBOX_EXEC", "/nonexistent/sandbox-exec")
    with pytest.raises(RuntimeError, match="never run without the sandbox"):
        run_python("open('ran.txt', 'w').write('x')", folder)
    assert not any(folder.iterdir())
