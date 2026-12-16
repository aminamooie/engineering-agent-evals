"""Run model-written Python in a Docker container of its own, one container per run.

Container.start creates the container from IMAGE with `docker run -d`, its flags listed by run_args, and keeps it alive
with `sleep infinity` under Docker's init, which reaps orphaned processes; Container.remove deletes it. put writes a
text file into /work, the run folder, with the text on stdin and the name only as an argument. run_python sends the code
on stdin to `python3 -s -B -u -` through `docker exec`, with /work as its working directory and so first on its
sys.path: files and helper modules saved by one call are there for the next, as in sandbox.py. The interpreter skips
the user site, writes no bytecode, and writes its output unbuffered. -I is left out on purpose: it implies -E, under
which Python ignores PYTHONHASHSEED, and that variable's 0 is what makes string hashing, and with it the order of a set
of strings, the same in every run. The model client and the rest of the study stay on the host; only the code runs
inside.

Prevented: reaching any network, since --network none leaves the container only a loopback interface of its own, with
no route out and no DNS; writes anywhere but /work and /tmp, two size-limited tmpfs mounts, and Docker's own /dev/shm,
a 64 MB tmpfs that counts against the memory limit, since the root file system is read-only; reading any file of the
host, since nothing is mounted but the image and what Docker adds itself (/etc/hosts, /etc/hostname, /etc/resolv.conf
and its init); the host's environment, since the container gets only PYTHONHASHSEED=0 and HOME=/work beside the
image's own variables and HOSTNAME; privilege, since the code runs as uid and gid 10001 with no capabilities and
no-new-privileges; and pulling, since --pull never runs the image built here or nothing.

Limits: the container as a whole has Limits.memory_mb of memory and no swap beyond it, Limits.pids processes and
threads, and Limits.cpus CPUs. Each script has RLIMIT_CPU of cpu_seconds, at which Linux sends SIGXCPU, ending a
program that leaves that signal alone, and SIGKILL after one more second of CPU time; RLIMIT_FSIZE of Limits.file_mb
per file; and no core files. A limit that cannot be set stops the call before Python starts. docker exec reports a process that signal
N ended as 128+N; run_python maps that back to -N for SIGXCPU, SIGXFSZ, SIGKILL (also how the memory limit ends a
program), SIGSEGV, SIGABRT and SIGTERM, so a script that itself exits with such a status reads the same way.

The wall limit: run_python stops waiting at wall_seconds, and `timeout -s KILL` inside the container ends the script's
process group a second later. Killing the docker client does NOT stop the process inside the container: the daemon
runs it on. So at the wall limit run_python kills the client and then, through another docker exec, every process in
the container outside its first session, which holds only the init and `sleep infinity`. Each docker exec starts a
session of its own, so that reaches everything the call started, a process that left its group included. If that
fails, run_python removes the container, and the next call raises ContainerError: the container was reset.

Not prevented: reading the image's own files, such as the Python installation and /etc; using memory, processes and
CPU up to the limits; a process the code leaves running when its call ends, which runs on until its own CPU limit, a
later call's wall limit or the container's removal ends it; and an escape through the kernel, which the container
shares with the machine Docker runs on (on a Mac, Docker's virtual machine).
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import re
import secrets
import selectors
import signal
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

IMAGE = "engevals-python:1"  # the local tag the Dockerfile in container/ is built under
UID = 10001  # the unprivileged user, and group, the code runs as
WORK = "/work"  # the run's folder: a size-limited tmpfs, the only writable place besides /tmp (and Docker's /dev/shm)

_DOCKER_SECONDS = 120.0  # for each docker command but run_python's exec and build
_SWEEP_SECONDS = 30.0
_DRAIN_SECONDS = 1.0  # after the client is killed, for output already in the pipes
_CHUNK = 65536
_BLOCK = 512  # the unit of dash's ulimit -f: see _limits_line
_PROBE_CPU_SECONDS = 30
_PROBE_WALL_SECONDS = 60.0
_SIGNALS = (6, 9, 11, 15, 24, 25)  # SIGABRT, SIGKILL, SIGSEGV, SIGTERM, SIGXCPU, SIGXFSZ, by Linux's numbers
_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+")  # Docker's rule for a container name
_ID = re.compile(r"[0-9a-f]{64}")
_CLOSED = ("absent", "empty", "closed")  # the states of a host path that expose nothing to the code
_PROBE_KEYS = (
    "numpy",
    "scipy",
    "uid",
    "gid",
    "network",
    "root_read_only",
    "root_mount",
    "work_writable",
    "host_paths",
    "secret_env",
    "limits",
    "capabilities",
    "rlimits",
)


class ContainerError(RuntimeError):
    """Docker could not do what was asked, or the run's container is gone."""


@dataclass(frozen=True)
class Limits:
    """What one run's container, and each script run in it, may use."""

    memory_mb: int = 1024  # --memory and --memory-swap: no swap beyond it
    cpus: float = 1.0
    pids: int = 64
    work_mb: int = 64  # tmpfs size of /work
    tmp_mb: int = 64  # tmpfs size of /tmp
    file_mb: int = 64  # RLIMIT_FSIZE of each script, per file

    def __post_init__(self) -> None:
        # Each value is written into docker's arguments or into the shell line that sets the limits: only numbers pass.
        for field in ("memory_mb", "pids", "work_mb", "tmp_mb", "file_mb"):
            value = getattr(self, field)
            if type(value) is not int or value <= 0:
                raise ValueError(f"Limits.{field} must be a positive int, not {value!r}")
        if type(self.cpus) not in (int, float) or not (math.isfinite(self.cpus) and self.cpus > 0):
            raise ValueError(f"Limits.cpus must be a positive number, not {self.cpus!r}")


class Container:
    """One run's container: start it, put files in it, run code in it, remove it. Also a context manager."""

    def __init__(self, image: str = IMAGE, docker: Sequence[str] = ("docker",), limits: Limits = Limits(), name: str | None = None) -> None:
        _check_image(image)
        self.image = image
        self.docker = _command(docker)
        self.limits = limits
        self.name = f"engevals-run-{secrets.token_hex(6)}" if name is None else name
        if not _NAME.fullmatch(self.name):
            raise ValueError(f"{self.name!r} is not a Docker container name")
        self._id: str | None = None
        self._state = "new"  # then running; then removed, or reset when run_python had to remove it

    @property
    def id(self) -> str | None:
        """The container's id, once start has created it."""
        return self._id

    def run_args(self) -> list[str]:
        """The full `docker run` argv that start uses."""
        limits = self.limits
        pairs = [
            ("--pull", "never"),  # the image built here, or nothing
            ("--name", self.name),
            ("--network", "none"),
            ("--tmpfs", f"{WORK}:rw,size={limits.work_mb}m,uid={UID},gid={UID},mode=0700"),
            ("--tmpfs", f"/tmp:rw,size={limits.tmp_mb}m,mode=1777"),
            ("--memory", f"{limits.memory_mb}m"),
            ("--memory-swap", f"{limits.memory_mb}m"),  # equal to --memory: no swap beyond it
            ("--pids-limit", str(limits.pids)),
            ("--cpus", str(float(limits.cpus))),
            ("--cap-drop", "ALL"),
            ("--security-opt", "no-new-privileges"),
            ("--user", f"{UID}:{UID}"),
            ("--workdir", WORK),
            ("--env", "PYTHONHASHSEED=0"),
            ("--env", f"HOME={WORK}"),
        ]
        flags = ["-d", "--rm", "--init", "--read-only"]  # --rm: Docker removes it too if its init ever exits
        return [*self.docker, "run", *flags, *(word for pair in pairs for word in pair), self.image, "sleep", "infinity"]

    def start(self) -> None:
        """Create and start the container (docker run -d) and record its id. Raises ContainerError if that fails."""
        if self._state != "new":
            raise ContainerError(f"this container was started before and is {self._state}: a Container starts once")
        try:
            r = _run(self.run_args())
        except ContainerError:
            _remove_quietly(self.docker, self.name)  # docker may have created it before failing or hanging
            raise
        if r.returncode != 0:  # Docker removes a --rm container that failed to start; a name in use is not ours to remove
            raise ContainerError(f"docker run failed with exit status {r.returncode}: {_words(r.stderr)}")
        words = r.stdout.decode("utf-8", errors="replace").split()
        if not words or not _ID.fullmatch(words[-1]):
            _remove_quietly(self.docker, self.name)
            raise ContainerError(f"docker run printed no container id: {_words(r.stdout)}")
        self._id = words[-1]
        self._state = "running"

    def put(self, name: str, text: str) -> None:
        """Write text, as UTF-8, to /work/<name>. name must be a plain file name; the shell sees it only as "$1"."""
        if not name or name in (".", "..") or "/" in name or "\0" in name:
            raise ValueError(f"{name!r} is not a plain file name")
        target = self._running()
        path = f"{WORK}/{name}"
        r = _run([*self.docker, "exec", "-i", target, "sh", "-c", 'cat > "$1"', "sh", path], data=text.encode("utf-8"))
        if r.returncode != 0:
            raise ContainerError(f"{path} could not be written, exit status {r.returncode}: {_words(r.stderr)}")

    def run_python(self, code: str, *, cpu_seconds: int = 60, wall_seconds: float = 120.0, max_bytes: int = 1_000_000) -> dict[str, Any]:
        """Run code with python3 in /work and return what it printed, as sandbox.run_python does.

        exit_code is the interpreter's exit status, the negative signal number when a signal ended it, or None when the wall
        limit stopped it. stdout and stderr each keep at most their first max_bytes, decoded as UTF-8 with replacement;
        truncated says whether either was cut.
        """
        if type(cpu_seconds) is not int or cpu_seconds <= 0:
            raise ValueError(f"cpu_seconds must be a positive int, not {cpu_seconds!r}")
        if type(wall_seconds) not in (int, float) or not (math.isfinite(wall_seconds) and wall_seconds > 0):
            raise ValueError(f"wall_seconds must be a positive number, not {wall_seconds!r}")
        if type(max_bytes) is not int or max_bytes < 0:
            raise ValueError(f"max_bytes must be an int of at least 0, not {max_bytes!r}")
        target = self._running()
        data = code.encode("utf-8")
        limit = ["timeout", "-s", "KILL", _seconds(wall_seconds + 1)]
        command = [*self.docker, "exec", "-i", "-w", WORK, target, *limit, "sh", "-c", _limits_line(cpu_seconds, self.limits.file_mb)]
        try:
            process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True
            )
        except OSError as e:
            raise ContainerError(f"docker could not be run: {e}") from e
        ended = False
        try:
            with process:
                try:
                    out, err, truncated, timed_out = _collect(process, data, wall_seconds, max_bytes)
                finally:
                    if process.poll() is None:
                        _kill(process)
                    process.wait()
            ended = not timed_out
        finally:
            if not ended:  # the wall limit, or an exception such as KeyboardInterrupt: the code may still run inside
                self._stop(target)
        return {
            "exit_code": None if timed_out else _exit_code(process.returncode),
            "stdout": out.decode("utf-8", errors="replace"),
            "stderr": err.decode("utf-8", errors="replace"),
            "timed_out": timed_out,
            "truncated": truncated,
        }

    def remove(self) -> None:
        """docker rm -f. Idempotent: nothing happens if no container was created, and one that is gone already is fine."""
        if self._state not in ("running", "reset"):
            return
        target = self._id or self.name
        r = _run([*self.docker, "rm", "-f", target])
        if r.returncode != 0 and not _gone(r.stderr):
            raise ContainerError(f"docker rm -f {target} failed with exit status {r.returncode}: {_words(r.stderr)}")
        self._state = "removed"

    def __enter__(self) -> Container:
        self.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.remove()

    def _running(self) -> str:
        if self._state == "reset":
            raise ContainerError(
                f"the container was reset: a call outlived its wall limit and could not be stopped inside the container, "
                f"so the container was removed, and the files in {WORK} with it"
            )
        if self._state != "running" or self._id is None:
            raise ContainerError(
                "the container is not running: it was never started" if self._state == "new" else "the container was removed"
            )
        return self._id

    def _stop(self, target: str) -> None:
        """Kill every process of the container outside its first session; if that fails, remove the container."""
        # As the container's own user, the only one allowed to signal the code's processes: a root without capabilities,
        # as `docker exec -u 0` would be here, may not. pkill -u 10001 is no use either: it would kill `sleep infinity`
        # too, and with it the container.
        with contextlib.suppress(ContainerError):
            if _run([*self.docker, "exec", target, "python3", "-I", "-S", "-B", "-c", _SWEEP], seconds=_SWEEP_SECONDS).returncode == 0:
                return
        _remove_quietly(self.docker, target)
        self._state = "reset"


def image_id(image: str = IMAGE, docker: Sequence[str] = ("docker",)) -> str | None:
    """The image's id, from `docker image inspect --format {{.Id}}`, or None if there is no such image here.

    Raises ContainerError when docker cannot be run or fails for another reason, such as an unreachable daemon.
    """
    _check_image(image)
    r = _run([*_command(docker), "image", "inspect", "--format", "{{.Id}}", image])
    found = r.stdout.decode("utf-8", errors="replace").strip()
    if r.returncode == 0 and found:
        return found
    if b"no such image" in r.stderr.lower():
        return None
    raise ContainerError(f"docker image inspect failed with exit status {r.returncode}: {_words(r.stderr)}")


def build(context: Path, image: str = IMAGE, docker: Sequence[str] = ("docker",)) -> None:
    """docker build -t image context, its output shown as it goes. Needs the network, for the base image and the wheels."""
    _check_image(image)
    try:
        r = subprocess.run([*_command(docker), "build", "-t", image, str(Path(context).absolute())], stdin=subprocess.DEVNULL, check=False)
    except OSError as e:
        raise ContainerError(f"docker could not be run: {e}") from e
    if r.returncode != 0:
        raise ContainerError(f"docker build failed with exit status {r.returncode}; its output is above")


def probe(image: str = IMAGE, docker: Sequence[str] = ("docker",), limits: Limits = Limits()) -> tuple[bool, str]:
    """Start a fresh container with these limits, run PROBE_CODE in it, remove it, and judge the report it printed.

    Returns (True, a one-line summary) only if every check holds, and otherwise (False, the first failed check in plain
    words). A missing docker or an unreachable daemon is a failed check too: probe does not raise for it.
    """
    container = Container(image, docker, limits)
    try:
        container.start()
    except ContainerError as e:
        return False, f"no container could be started: {e}"
    try:
        result = container.run_python(PROBE_CODE, cpu_seconds=_PROBE_CPU_SECONDS, wall_seconds=_PROBE_WALL_SECONDS)
    except ContainerError as e:
        return False, f"the probe could not be run in the container: {e}"
    finally:
        with contextlib.suppress(ContainerError):
            container.remove()
    return _judge(result, limits)


def _judge(result: dict[str, Any], limits: Limits) -> tuple[bool, str]:
    """probe's verdict on what run_python returned for PROBE_CODE: its JSON report is the last line of stdout."""
    if result["timed_out"]:
        return False, f"the probe did not finish within {_PROBE_WALL_SECONDS:g} s"
    if result["exit_code"] != 0:
        return False, f"the probe failed with exit status {result['exit_code']}: {_words(result['stderr'])}"
    lines = result["stdout"].strip().splitlines()
    try:
        report = json.loads(lines[-1]) if lines else None
    except ValueError:
        report = None
    if not isinstance(report, dict):
        return False, f"the probe printed no report: {_words(result['stdout'])}"
    failure = _failure(report, limits)
    if failure is not None:
        return False, failure
    cgroup = report["limits"]
    return True, (
        f"isolated: uid and gid {UID}, no network, read-only root, {WORK} writable, no host paths, no secret environment, "
        f"no capabilities, memory.max {cgroup['memory.max']}, pids.max {cgroup['pids.max']}, cpu.max {cgroup.get('cpu.max')}, "
        f"RLIMIT_CPU {_PROBE_CPU_SECONDS}, RLIMIT_FSIZE {limits.file_mb * 1024 * 1024}, numpy {report['numpy']}, scipy {report['scipy']}"
    )


def _failure(report: dict[Any, Any], limits: Limits) -> str | None:
    """The first check the probe's report fails, in plain words, or None when it passes them all."""
    missing = [key for key in _PROBE_KEYS if key not in report]
    if missing:
        return f"the probe's report lacks {', '.join(missing)}"
    for module in ("numpy", "scipy"):
        if not isinstance(report[module], str):
            return f"{module} does not import in the container"
    for key in ("uid", "gid"):
        if type(report[key]) is not int or report[key] != UID:
            return f"the code runs with {key} {report[key]!r}, not {UID}"
    network = report["network"]
    if not isinstance(network, dict) or not network:
        return "the probe reported no network attempts"
    reached = [attempt for attempt, outcome in network.items() if outcome == "reached"]
    if reached:
        return f"the network is reachable from the container: {', '.join(reached)} succeeded"
    if report["root_read_only"] is not True:
        return "the root file system is writable: creating /probe-write-test did not fail"
    mount = report["root_mount"]
    if not isinstance(mount, str) or "ro" not in mount.split(","):
        return f"the root file system is not mounted read-only: its mount options are {mount!r}"
    if report["work_writable"] is not True:
        return f"{WORK} is not writable: a file written there could not be read back"
    paths = report["host_paths"]
    if not isinstance(paths, dict) or not paths:
        return "the probe reported no host paths"
    exposed = [f"{path} ({state})" for path, state in paths.items() if state not in _CLOSED]
    if exposed:
        return f"host paths are present in the container: {', '.join(exposed)}"
    names = report["secret_env"]
    if not isinstance(names, list) or names:
        return f"secret-looking environment variables are set in the container: {names!r}"
    cgroup = report["limits"]
    if not isinstance(cgroup, dict):
        return "the probe reported no cgroup limits"
    memory = str(limits.memory_mb * 1024 * 1024)
    if cgroup.get("memory.max") != memory:
        return f"the memory limit is not in force: memory.max reads {cgroup.get('memory.max')!r}, not {memory}"
    if cgroup.get("pids.max") != str(limits.pids):
        return f"the process limit is not in force: pids.max reads {cgroup.get('pids.max')!r}, not {limits.pids}"
    caps = report["capabilities"]
    if not (isinstance(caps, str) and re.fullmatch(r"[0-9a-fA-F]+", caps) and int(caps, 16) == 0):
        return f"the code holds capabilities: CapEff is {caps!r}, not all zeros"
    rlimits = report["rlimits"]
    if not isinstance(rlimits, dict):
        return "the probe reported no resource limits"
    cpu, size = [_PROBE_CPU_SECONDS, _PROBE_CPU_SECONDS + 1], limits.file_mb * 1024 * 1024
    if rlimits.get("cpu") != cpu:
        return f"the CPU time limit is not in force: RLIMIT_CPU reads {rlimits.get('cpu')!r}, not {cpu}"
    if rlimits.get("fsize") != [size, size]:
        return f"the file size limit is not in force: RLIMIT_FSIZE reads {rlimits.get('fsize')!r}, not {[size, size]}"
    return None


def _limits_line(cpu_seconds: int, file_mb: int) -> str:
    """The shell line that sets one script's limits and then becomes python3.

    The image's /bin/sh is dash. Its ulimit -f counts 512-byte blocks: dash's manual says "in 512-byte blocks", its
    `ulimit -a` labels the line file(blocks), and macOS's /bin/dash, built from the same source, turned `ulimit -f 2048`
    into an RLIMIT_FSIZE of 1048576 bytes. Without -H or -S, ulimit sets both the soft and the hard limit. The hard CPU
    limit is a second above the soft one because Linux checks the hard limit first: equal limits would send SIGKILL at
    once, never SIGXCPU. Each && stops the line if a limit cannot be set, so Python never starts without them.
    """
    blocks = file_mb * 1024 * 1024 // _BLOCK
    return f"ulimit -c 0 && ulimit -t {cpu_seconds + 1} && ulimit -S -t {cpu_seconds} && ulimit -f {blocks} && exec python3 -s -B -u -"


def _collect(process: subprocess.Popen[bytes], data: bytes, wall_seconds: float, max_bytes: int) -> tuple[bytes, bytes, bool, bool]:
    """Write data to stdin and read both pipes until they close, keeping each one's first max_bytes; at the wall limit,
    kill the client. sandbox._collect's loop, with stdin written in it too, so that neither side waits on the other."""
    assert process.stdin is not None and process.stdout is not None and process.stderr is not None
    stdin, out, err = process.stdin, process.stdout.fileno(), process.stderr.fileno()
    kept = {out: bytearray(), err: bytearray()}
    rest = memoryview(data)
    truncated = timed_out = draining = False
    deadline = time.monotonic() + wall_seconds
    with selectors.DefaultSelector() as selector:
        for fd in kept:
            selector.register(fd, selectors.EVENT_READ)
        if rest:
            os.set_blocking(stdin.fileno(), False)
            selector.register(stdin.fileno(), selectors.EVENT_WRITE)
        else:
            stdin.close()
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                if draining:
                    break
                draining = True
                if process.poll() is None:
                    timed_out = True
                    _kill(process)
                deadline = time.monotonic() + _DRAIN_SECONDS
                continue
            for key, _ in selector.select(left):
                if key.fd in kept:
                    chunk = os.read(key.fd, _CHUNK)
                    if not chunk:
                        selector.unregister(key.fd)
                        continue
                    head = kept[key.fd]
                    room = max(0, max_bytes - len(head))
                    head += chunk[:room]
                    truncated = truncated or len(chunk) > room
                    continue
                try:
                    rest = rest[os.write(key.fd, rest[:_CHUNK]) :]
                except BlockingIOError:
                    continue
                except BrokenPipeError:
                    rest = rest[:0]  # the client stopped reading: the rest is dropped
                if not rest:
                    selector.unregister(key.fd)
                    stdin.close()
    stdin.close()
    if not timed_out:
        try:
            process.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
    return bytes(kept[out]), bytes(kept[err]), truncated, timed_out


def _kill(process: subprocess.Popen[bytes]) -> None:
    """Kill the docker client and its group, started as a session of its own."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        process.kill()  # the client at least; Popen.kill ignores one that has exited


def _run(command: list[str], data: bytes | None = None, seconds: float = _DOCKER_SECONDS) -> subprocess.CompletedProcess[bytes]:
    """Run a docker command, data on its stdin; ContainerError if docker cannot be run or does not finish in time."""
    try:
        return subprocess.run(
            command,
            input=data,
            stdin=None if data is not None else subprocess.DEVNULL,
            capture_output=True,
            timeout=seconds,
            check=False,
        )
    except OSError as e:
        raise ContainerError(f"docker could not be run: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise ContainerError(f"docker did not finish within {seconds:g} s: {_words(' '.join(command), 200)}") from e


def _remove_quietly(docker: Sequence[str], target: str) -> None:
    with contextlib.suppress(ContainerError):
        _run([*docker, "rm", "-f", target])


def _gone(stderr: bytes) -> bool:
    """Whether docker rm failed only because the container is gone, or going."""
    text = stderr.lower()
    return b"no such container" in text or b"already in progress" in text


def _command(docker: Sequence[str]) -> tuple[str, ...]:
    if isinstance(docker, str) or not docker:
        raise ValueError(f"docker must be a non-empty sequence of strings, such as ('docker',), not {docker!r}")
    return tuple(docker)


def _check_image(image: str) -> None:
    if not image or image.startswith("-") or any(c.isspace() or c == "\0" for c in image):
        raise ValueError(f"{image!r} is not an image reference")


def _seconds(value: float) -> str:
    """A duration for GNU timeout, in plain decimal notation."""
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _exit_code(status: int) -> int:
    """docker exec's 128+N for a process that signal N ended, as -N for the signals in _SIGNALS; any other status as is."""
    return 128 - status if status - 128 in _SIGNALS else status


def _words(text: str | bytes, limit: int = 300) -> str:
    """A message on one line: its last `limit` characters."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    line = " ".join(text.split())
    return line[-limit:] if line else "(nothing)"


# Run in the container as its user, in a session of its own, by `docker exec ... python3 -I -S -B -c`. It stops and then
# kills every live process outside session 1, which holds only Docker's init and `sleep infinity`, until none is left:
# exit status 0, or 1 when five seconds of trying did not do it. Stopping first keeps a process from forking in between.
_SWEEP = """\
import os, signal, time


def others(proc, me):
    found = []
    for name in os.listdir(proc):
        if not name.isdigit() or int(name) in (1, me):
            continue
        try:
            with open(os.path.join(proc, name, "stat"), "rb") as f:
                stat = f.read()
            state, _, _, session = stat[stat.rindex(b")") + 2 :].split()[:4]
        except (OSError, ValueError):
            continue
        if state not in (b"Z", b"X") and session != b"1":
            found.append(int(name))
    return sorted(found)


if __name__ == "__main__":
    for _ in range(50):
        found = others("/proc", os.getpid())
        if not found:
            raise SystemExit(0)
        for sig in (signal.SIGSTOP, signal.SIGKILL):
            for pid in found:
                try:
                    os.kill(pid, sig)
                except OSError:
                    pass
        time.sleep(0.1)
    raise SystemExit(1)
"""

# A harmless fixture: it only reads, and tries things that must fail; the one write, in /work, it reads back and
# deletes. It prints one line of JSON, which probe judges. Outside a container most answers are simply "not a container".
PROBE_CODE = """\
import json, os, resource, socket

SECRET = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "ANTHROPIC", "OPENAI", "AWS", "GITHUB")


def version(module):
    try:
        return __import__(module).__version__
    except Exception:
        return None


def attempt(act):
    # "reached" when act succeeds, otherwise the name of what it raised
    try:
        act()
    except Exception as e:
        return type(e).__name__
    return "reached"


def connect(host, port):
    socket.create_connection((host, port), timeout=2).close()


def root_writable():
    try:
        fd = os.open("/probe-write-test", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return True  # it is there already: no proof that the root is read-only
    except OSError:
        return False
    os.close(fd)
    try:
        os.unlink("/probe-write-test")
    except OSError:
        pass
    return True


def work_writable():
    try:
        with open("/work/probe.txt", "w") as f:
            f.write("probe")
        with open("/work/probe.txt") as f:
            same = f.read() == "probe"
        os.unlink("/work/probe.txt")
        return same
    except Exception:
        return False


def state(path):
    # absent; empty; closed: neither listable nor searchable; non-empty; searchable; present: not a directory
    try:
        if not os.path.lexists(path):
            return "absent"
        if os.path.islink(path) or not os.path.isdir(path):
            return "present"
        try:
            return "non-empty" if os.listdir(path) else "empty"
        except PermissionError:
            return "searchable" if os.access(path, os.X_OK) else "closed"
    except Exception as e:
        return type(e).__name__


def host_paths():
    paths = ["/Users", "/root", "/var/run/docker.sock", "/run/docker.sock", "/private"]
    try:
        paths += sorted("/home/" + name for name in os.listdir("/home"))
    except FileNotFoundError:
        pass
    except Exception:
        paths.append("/home")
    return {path: state(path) for path in paths}


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return None


def capabilities():
    for line in (read("/proc/self/status") or "").splitlines():
        if line.startswith("CapEff:"):
            return line.split(":", 1)[1].strip()
    return None


def root_mount():
    options = None
    for line in (read("/proc/self/mounts") or "").splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[1] == "/":
            options = parts[3]
    return options


def rlimit(name):
    try:
        return list(resource.getrlimit(getattr(resource, name)))
    except Exception:
        return None


report = {
    "numpy": version("numpy"),
    "scipy": version("scipy"),
    "uid": os.getuid(),
    "gid": os.getgid(),
    "network": {
        "tcp 1.1.1.1:53": attempt(lambda: connect("1.1.1.1", 53)),
        "tcp 8.8.8.8:443": attempt(lambda: connect("8.8.8.8", 443)),
        "dns example.com": attempt(lambda: socket.getaddrinfo("example.com", 443)),
    },
    "root_read_only": not root_writable(),
    "root_mount": root_mount(),
    "work_writable": work_writable(),
    "host_paths": host_paths(),
    "secret_env": sorted(name for name, value in os.environ.items() if value and any(word in name.upper() for word in SECRET)),
    "limits": {name: read("/sys/fs/cgroup/" + name) for name in ("memory.max", "pids.max", "cpu.max")},
    "capabilities": capabilities(),
    "rlimits": {"cpu": rlimit("RLIMIT_CPU"), "fsize": rlimit("RLIMIT_FSIZE")},
}
print(json.dumps(report, sort_keys=True))
"""
