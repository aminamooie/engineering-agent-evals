"""followup/container.py, tested through a fake docker that logs every call and answers as each test scripts it.

Docker itself is never run here: these tests prove the commands container.py sends and how it reads the answers. The
isolation itself is what probe() checks, in a real container, before a paid run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from . import container, sandbox
from .container import IMAGE, PROBE_CODE, UID, WORK, Container, ContainerError, Limits, image_id, probe

CID = "0123456789abcdef" * 4
KEYS = {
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
}
FAKE = r'''"""A fake docker: logs each call's argv and stdin to docker.jsonl, and answers as docker.json says for its kind."""
import json
import os
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))  # os.path, not pathlib: a call starts a fifth faster
args = sys.argv[1:]
data = sys.stdin.buffer.read()
with open(os.path.join(here, "docker.jsonl"), "a", encoding="utf-8") as log:
    log.write(json.dumps({"argv": args, "stdin": data.decode("utf-8", "surrogateescape")}) + "\n")
if args[0] == "exec":
    kind = "python" if "timeout" in args else "put" if 'cat > "$1"' in args else "sweep"
else:
    kind = args[0]
with open(os.path.join(here, "docker.json"), encoding="utf-8") as f:
    answer = json.load(f).get(kind, {})
sys.stderr.buffer.write(b"e" * answer.get("stderr_bytes", 0) + answer.get("stderr", "").encode())
sys.stderr.buffer.flush()
sys.stdout.buffer.write(b"o" * answer.get("stdout_bytes", 0) + answer.get("stdout", "").encode())
sys.stdout.buffer.flush()
time.sleep(answer.get("sleep", 0))
sys.exit(answer.get("exit", 0))
'''


class Fake:
    """The fake docker in a folder of its own: the command that runs it, its answers, and the calls it logged."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        script = folder / "docker.py"
        script.write_text(FAKE)
        script.chmod(0o755)
        self.docker = (sys.executable, str(script))
        self.answers: dict[str, dict[str, Any]] = {}
        self.answer(run={"stdout": CID + "\n"})

    def answer(self, **answers: dict[str, Any]) -> None:
        self.answers.update(answers)
        (self.folder / "docker.json").write_text(json.dumps(self.answers))

    def calls(self) -> list[dict[str, Any]]:
        log = self.folder / "docker.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def argvs(self) -> list[list[str]]:
        return [call["argv"] for call in self.calls()]

    def container(self, **kwargs: Any) -> Container:
        return Container(docker=self.docker, **kwargs)

    def started(self, **kwargs: Any) -> Container:
        c = self.container(**kwargs)
        c.start()
        return c


@pytest.fixture
def fake(tmp_path: Path) -> Fake:
    return Fake(tmp_path)


def after(args: list[str], flag: str) -> list[str]:
    """The word after each occurrence of flag."""
    return [args[i + 1] for i, word in enumerate(args[:-1]) if word == flag]


def report(limits: Limits | None = None) -> dict[str, Any]:
    """A report PROBE_CODE could print in a container that passes every check."""
    limits = limits or Limits()
    size = limits.file_mb * 1024 * 1024
    return {
        "numpy": "2.5.5",
        "scipy": "1.18.1",
        "uid": UID,
        "gid": UID,
        "network": {"tcp 1.1.1.1:53": "OSError", "tcp 8.8.8.8:443": "OSError", "dns example.com": "gaierror"},
        "root_read_only": True,
        "root_mount": "ro,relatime,lowerdir=/l,upperdir=/u,workdir=/w",
        "work_writable": True,
        "host_paths": {
            "/Users": "absent",
            "/root": "closed",
            "/var/run/docker.sock": "absent",
            "/run/docker.sock": "absent",
            "/private": "absent",
        },
        "secret_env": [],
        "limits": {"memory.max": str(limits.memory_mb * 1024 * 1024), "pids.max": str(limits.pids), "cpu.max": "100000 100000"},
        "capabilities": "0000000000000000",
        "rlimits": {"cpu": [30, 31], "fsize": [size, size]},
    }


MISSING = object()


def changed(where: tuple[str, ...], value: Any) -> dict[str, Any]:
    """The passing report with the value at the path `where` replaced by value, or removed when value is MISSING."""
    r = report()
    inner = r
    for key in where[:-1]:
        inner = inner[key]
    if value is MISSING:
        del inner[where[-1]]
    else:
        inner[where[-1]] = value
    return r


def printed(r: dict[str, Any]) -> dict[str, Any]:
    """What run_python would return for PROBE_CODE that printed r after some noise."""
    return {"exit_code": 0, "stdout": "numpy says hello\n" + json.dumps(r) + "\n", "stderr": "", "timed_out": False, "truncated": False}


# docker run


def test_run_args_hold_every_isolating_flag_and_follow_the_limits(fake: Fake):
    c = fake.container(limits=Limits(memory_mb=512, cpus=0.5, pids=32, work_mb=16, tmp_mb=8, file_mb=4))
    args = c.run_args()
    assert args[:3] == [*fake.docker, "run"] and args[-3:] == [IMAGE, "sleep", "infinity"]
    assert {"-d", "--rm", "--init", "--read-only"} <= set(args)
    assert after(args, "--name") == [c.name] and re.fullmatch(r"engevals-run-[0-9a-f]{12}", c.name)
    assert after(args, "--pull") == ["never"]
    assert after(args, "--network") == ["none"]
    assert after(args, "--tmpfs") == [f"{WORK}:rw,size=16m,uid=10001,gid=10001,mode=0700", "/tmp:rw,size=8m,mode=1777"]
    assert after(args, "--memory") == ["512m"] and after(args, "--memory-swap") == ["512m"]
    assert after(args, "--pids-limit") == ["32"] and after(args, "--cpus") == ["0.5"]
    assert after(args, "--cap-drop") == ["ALL"] and after(args, "--security-opt") == ["no-new-privileges"]
    assert after(args, "--user") == ["10001:10001"] and after(args, "--workdir") == [WORK]
    assert after(args, "--env") == ["PYTHONHASHSEED=0", f"HOME={WORK}"]  # each with its value: nothing taken from the host


def test_run_args_mount_nothing_and_grant_nothing(fake: Fake):
    args = fake.container().run_args()
    forbidden = {"-v", "--volume", "--mount", "--privileged", "-e", "--env-file", "--net", "-p", "--publish", "--cap-add", "--device"}
    assert not forbidden & set(args)
    assert not [w for w in args if w.startswith(("--volume=", "--mount=", "--network=", "--env=", "--privileged="))]
    assert "host" not in after(args, "--network")
    assert after(args, "--memory") == ["1024m"] and after(args, "--memory-swap") == ["1024m"]
    assert after(args, "--pids-limit") == ["64"] and after(args, "--cpus") == ["1.0"]
    assert after(args, "--tmpfs") == [f"{WORK}:rw,size=64m,uid=10001,gid=10001,mode=0700", "/tmp:rw,size=64m,mode=1777"]


def test_names_are_unique_a_given_one_is_kept_and_a_bad_one_refused(fake: Fake):
    assert fake.container().name != fake.container().name
    assert fake.container(name="engevals-run-mine").name == "engevals-run-mine"
    for name in ("", "-x", "--rm", "a b", "a/b", "x"):
        with pytest.raises(ValueError, match="container name"):
            fake.container(name=name)


def test_values_that_could_inject_words_are_refused(fake: Fake):
    bad: list[dict[str, Any]] = [{"memory_mb": 0}, {"pids": -1}, {"file_mb": "64; rm -rf /work"}, {"file_mb": True}, {"work_mb": 1.5}]
    for kwargs in bad:
        with pytest.raises(ValueError, match="must be a positive int"):
            Limits(**kwargs)
    cpus: list[Any] = [0, -1.0, float("nan"), float("inf"), "1", True]
    for value in cpus:
        with pytest.raises(ValueError, match=r"Limits\.cpus must be a positive number"):
            Limits(cpus=value)
    for image in ("", "-v", "--privileged", "a b", "a\nb"):
        with pytest.raises(ValueError, match="image reference"):
            fake.container(image=image)
        with pytest.raises(ValueError, match="image reference"):
            image_id(image, docker=fake.docker)
    for docker in ("docker", ()):
        with pytest.raises(ValueError, match="non-empty sequence"):
            Container(docker=docker)
    assert fake.calls() == []


def test_start_records_the_id_and_a_container_starts_once(fake: Fake):
    c = fake.container()
    assert c.id is None
    c.start()
    assert c.id == CID
    assert fake.argvs() == [c.run_args()[2:]]
    with pytest.raises(ContainerError, match="starts once"):
        c.start()


def test_a_failing_docker_run_raises_and_removes_nothing(fake: Fake):
    fake.answer(run={"stderr": 'docker: Error response from daemon: Conflict. The container name "/x" is already in use.\n', "exit": 125})
    c = fake.container()
    with pytest.raises(ContainerError, match="exit status 125: docker: Error response from daemon: Conflict"):
        c.start()
    c.remove()  # no container was created: nothing to do
    assert fake.argvs() == [c.run_args()[2:]]  # a name in use is someone else's container: it is left alone
    assert c.id is None


def test_a_docker_run_that_prints_no_id_raises_and_removes_the_container_by_name(fake: Fake):
    fake.answer(run={"stdout": "something else\n"}, rm={})
    c = fake.container(name="engevals-run-mine")
    with pytest.raises(ContainerError, match="no container id"):
        c.start()
    assert fake.argvs()[-1] == ["rm", "-f", "engevals-run-mine"]


def test_remove_is_idempotent_swallows_a_missing_container_and_raises_for_anything_else(fake: Fake):
    c = fake.started()
    fake.answer(rm={"stderr": "Cannot connect to the Docker daemon at unix:///var/run/docker.sock.\n", "exit": 1})
    with pytest.raises(ContainerError, match="Cannot connect to the Docker daemon"):
        c.remove()
    fake.answer(rm={"stderr": f"Error response from daemon: No such container: {CID}\n", "exit": 1})
    c.remove()
    c.remove()  # removed already: no docker call
    assert fake.argvs()[1:] == [["rm", "-f", CID]] * 2
    with pytest.raises(ContainerError, match="was removed"):
        c.run_python("print(1)")


def test_the_context_manager_starts_and_removes(fake: Fake):
    fake.answer(rm={})
    with fake.container() as c:
        assert c.id == CID
    assert fake.argvs()[1:] == [["rm", "-f", CID]]


# put


def test_put_refuses_a_name_that_is_not_a_plain_file_name_without_calling_docker(fake: Fake):
    c = fake.started()
    for name in ("", ".", "..", "a/b", "../x", "/etc/passwd", "a\0b"):
        with pytest.raises(ValueError, match="plain file name"):
            c.put(name, "x")
    assert len(fake.calls()) == 1


def test_put_sends_the_text_on_stdin_and_the_name_only_as_an_argument(fake: Fake):
    c = fake.started()
    name = "data; rm -rf $HOME `id` \"q\" 'q'.csv"
    text = "t,T\n0.0,1.5\n" + "é" * 3
    c.put(name, text)
    call = fake.calls()[-1]
    assert call["argv"] == ["exec", "-i", CID, "sh", "-c", 'cat > "$1"', "sh", f"{WORK}/{name}"]
    assert call["stdin"] == text
    fake.answer(put={"stderr": "sh: 1: cannot create /work/full.txt: No space left on device\n", "exit": 2})
    with pytest.raises(ContainerError, match="No space left on device"):
        c.put("full.txt", "x")


def test_put_and_run_python_need_a_running_container(fake: Fake):
    c = fake.container()
    with pytest.raises(ContainerError, match="never started"):
        c.put("a.txt", "x")
    with pytest.raises(ContainerError, match="never started"):
        c.run_python("print(1)")
    assert fake.calls() == []


# run_python


def test_run_python_execs_python3_under_timeout_with_the_limits_and_the_code_on_stdin(fake: Fake):
    c = fake.started(limits=Limits(file_mb=4))
    fake.answer(python={"stdout": "hello é\n"})
    code = "print('hello é')\n"
    r = c.run_python(code, cpu_seconds=7, wall_seconds=9.5)
    assert r == {"exit_code": 0, "stdout": "hello é\n", "stderr": "", "timed_out": False, "truncated": False}
    call = fake.calls()[-1]
    line = "ulimit -c 0 && ulimit -t 8 && ulimit -S -t 7 && ulimit -f 8192 && exec python3 -s -B -u -"
    assert call["argv"] == ["exec", "-i", "-w", WORK, CID, "timeout", "-s", "KILL", "10.5", "sh", "-c", line]
    assert call["stdin"] == code
    assert [container._seconds(s) for s in (121.0, 10.5, 2.25, 0.5)] == ["121", "10.5", "2.25", "0.5"]  # GNU timeout's form


def test_code_past_any_pipe_buffer_and_empty_code_both_reach_stdin(fake: Fake):
    c = fake.started()
    code = "x = 1\n" * 200_000
    assert c.run_python(code)["exit_code"] == 0 and fake.calls()[-1]["stdin"] == code
    assert c.run_python("")["exit_code"] == 0 and fake.calls()[-1]["stdin"] == ""


def test_a_status_of_128_plus_a_listed_signal_reads_as_that_negative_signal(fake: Fake):
    c = fake.started()
    seen = {}
    for status in (0, 137, 152, 153):
        fake.answer(python={"exit": status})
        seen[status] = c.run_python("pass")["exit_code"]
    assert seen == {0: 0, 137: -9, 152: -24, 153: -25}
    table = {0: 0, 1: 1, 2: 2, 124: 124, 126: 126, 127: 127, 130: 130, 134: -6, 137: -9, 139: -11, 143: -15, 152: -24, 153: -25, 154: 154}
    assert {status: container._exit_code(status) for status in table} == table  # 130 is SIGINT's: not a limit's, kept


def test_output_past_max_bytes_keeps_its_head_on_each_stream_and_is_flagged(fake: Fake):
    c = fake.started()
    fake.answer(python={"stdout": "a" * 5000, "stderr": "b" * 10})
    r = c.run_python("pass", max_bytes=1000)
    assert r == {"exit_code": 0, "stdout": "a" * 1000, "stderr": "b" * 10, "timed_out": False, "truncated": True}
    fake.answer(python={"stdout": "o", "stderr": "e" * 1001})
    r = c.run_python("pass", max_bytes=1000)
    assert r == {"exit_code": 0, "stdout": "o", "stderr": "e" * 1000, "timed_out": False, "truncated": True}


def test_both_streams_drain_without_deadlock(fake: Fake):
    c = fake.started()
    fake.answer(python={"stderr_bytes": 3_000_000, "stdout_bytes": 3_000_000})  # stderr first: it must be read meanwhile
    start = time.monotonic()
    r = c.run_python("pass", wall_seconds=30)
    assert r == {"exit_code": 0, "stdout": "o" * 1_000_000, "stderr": "e" * 1_000_000, "timed_out": False, "truncated": True}
    assert time.monotonic() - start < 10


def test_the_wall_limit_kills_the_client_and_then_the_code_inside(fake: Fake):
    c = fake.started()
    fake.answer(python={"stdout": "started\n", "sleep": 30}, sweep={})
    start = time.monotonic()
    r = c.run_python("import time\nprint('started')\ntime.sleep(30)\n", wall_seconds=1.5)
    assert time.monotonic() - start < 7
    assert r == {"exit_code": None, "stdout": "started\n", "stderr": "", "timed_out": True, "truncated": False}
    sweep = fake.argvs()[-1]
    assert sweep == ["exec", CID, "python3", "-I", "-S", "-B", "-c", container._SWEEP]  # no -u: as the code's own user
    fake.answer(python={"stdout": "next\n", "sleep": 0})
    assert c.run_python("print('next')")["stdout"] == "next\n"  # the container stays, and /work with it


def test_a_call_that_cannot_be_stopped_inside_resets_the_container(fake: Fake):
    c = fake.started()
    fake.answer(python={"sleep": 30}, sweep={"exit": 1}, rm={})
    r = c.run_python("while True:\n    pass\n", wall_seconds=1.5)
    assert r["timed_out"] and r["exit_code"] is None
    assert fake.argvs()[-2:] == [["exec", CID, "python3", "-I", "-S", "-B", "-c", container._SWEEP], ["rm", "-f", CID]]
    calls = len(fake.calls())
    for call in (lambda: c.run_python("print(1)"), lambda: c.put("a.txt", "x")):
        with pytest.raises(ContainerError, match="the container was reset"):
            call()
    assert len(fake.calls()) == calls
    c.remove()  # tried again, in case the first removal failed
    assert fake.argvs()[-1] == ["rm", "-f", CID]


def test_run_python_refuses_values_that_could_inject_words_without_calling_docker(fake: Fake):
    c = fake.started()
    bad: list[dict[str, Any]] = [
        {"cpu_seconds": 0},
        {"cpu_seconds": 1.5},
        {"cpu_seconds": True},
        {"cpu_seconds": "5; reboot"},
        {"wall_seconds": 0},
        {"wall_seconds": float("nan")},
        {"wall_seconds": float("inf")},
        {"wall_seconds": "9"},
        {"max_bytes": -1},
    ]
    for kwargs in bad:
        with pytest.raises(ValueError):
            c.run_python("pass", **kwargs)
    assert len(fake.calls()) == 1


def test_the_sweep_picks_every_live_process_outside_the_first_session(tmp_path: Path):
    def process(pid: int, name: str, state: str, session: int) -> None:
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "stat").write_bytes(f"{pid} ({name}) {state} 1 {pid} {session} 0 -1 4194560 92 0".encode())

    process(1, "docker-init", "S", 1)
    process(7, "sleep", "S", 1)  # the keep-alive: in the init's session, so it stays
    process(20, "timeout", "S", 20)  # a docker exec: a session of its own
    process(21, "python3", "R", 20)
    process(22, "a) S 1 1 1 (b", "S", 20)  # a name that looks like more fields
    process(23, "sh", "Z", 20)  # a zombie: dead already
    process(30, "daemon", "S", 30)  # left its session with setsid
    process(40, "python3", "R", 40)  # the sweep itself
    (tmp_path / "self").mkdir()
    (tmp_path / "41").mkdir()  # gone before its stat could be read
    namespace: dict[str, Any] = {"__name__": "not-main"}  # defines others() and runs nothing
    exec(compile(container._SWEEP, "sweep", "exec"), namespace)
    assert namespace["others"](str(tmp_path), 40) == [20, 21, 22, 30]


def test_image_id_reads_the_id_and_says_none_only_for_a_missing_image(fake: Fake):
    fake.answer(image={"stdout": "sha256:" + "ab" * 32 + "\n"})
    assert image_id(docker=fake.docker) == "sha256:" + "ab" * 32
    assert fake.argvs()[-1] == ["image", "inspect", "--format", "{{.Id}}", IMAGE]
    fake.answer(image={"stderr": f"Error response from daemon: No such image: {IMAGE}\n", "exit": 1})
    assert image_id(docker=fake.docker) is None
    fake.answer(image={"stderr": "Cannot connect to the Docker daemon at unix:///var/run/docker.sock.\n", "exit": 1})
    with pytest.raises(ContainerError, match="Cannot connect"):
        image_id(docker=fake.docker)


# probe


def test_probe_passes_a_passing_report_and_removes_its_container(fake: Fake):
    limits = Limits(memory_mb=512, pids=32, file_mb=8)
    fake.answer(python={"stdout": printed(report(limits))["stdout"]}, rm={})
    ok, summary = probe(docker=fake.docker, limits=limits)
    assert ok, summary
    assert "\n" not in summary and "memory.max 536870912" in summary and "pids.max 32" in summary
    run, python, rm = fake.calls()
    assert after(run["argv"], "--memory") == ["512m"] and after(run["argv"], "--pids-limit") == ["32"]
    assert python["argv"][8:9] == ["61"] and "ulimit -t 31 && ulimit -S -t 30 && ulimit -f 16384" in python["argv"][-1]
    assert python["stdin"] == PROBE_CODE
    assert rm["argv"] == ["rm", "-f", CID]


def test_probe_fails_in_the_words_of_the_first_failed_check_and_still_removes_its_container(fake: Fake):
    fake.answer(python={"stdout": printed(changed(("network", "tcp 8.8.8.8:443"), "reached"))["stdout"]}, rm={})
    assert probe(docker=fake.docker) == (False, "the network is reachable from the container: tcp 8.8.8.8:443 succeeded")
    assert fake.argvs()[-1] == ["rm", "-f", CID]


# The verdict probe() returns, for every check: each case is the passing report with one value changed. Docker is not
# needed for it, and every call of the fake costs a Python start, so only the cases above go through probe() itself.
@pytest.mark.parametrize(
    ("where", "value", "words"),
    [
        (("uid",), 0, "the code runs with uid 0, not 10001"),
        (("network", "tcp 1.1.1.1:53"), "reached", "the network is reachable from the container: tcp 1.1.1.1:53 succeeded"),
        (("root_read_only",), False, "the root file system is writable"),
        (("host_paths", "/Users"), "non-empty", "host paths are present in the container: /Users (non-empty)"),
        (("secret_env",), ["ANTHROPIC_API_KEY"], "secret-looking environment variables are set in the container: ['ANTHROPIC_API_KEY']"),
        (("limits", "memory.max"), "max", "the memory limit is not in force: memory.max reads 'max', not 1073741824"),
        (("limits", "pids.max"), "max", "the process limit is not in force: pids.max reads 'max', not 64"),
        (("capabilities",), "00000000a80425fb", "the code holds capabilities: CapEff is '00000000a80425fb', not all zeros"),
        (("gid",), 0, "the code runs with gid 0"),
        (("uid",), True, "the code runs with uid True"),
        (("numpy",), None, "numpy does not import"),
        (("scipy",), None, "scipy does not import"),
        (("network", "dns example.com"), "reached", "the network is reachable from the container: dns example.com"),
        (("network",), {}, "the probe reported no network attempts"),
        (("root_mount",), "rw,relatime", "the root file system is not mounted read-only"),
        (("root_mount",), None, "the root file system is not mounted read-only"),
        (("work_writable",), False, "/work is not writable"),
        (("host_paths", "/var/run/docker.sock"), "present", "host paths are present in the container: /var/run/docker.sock (present)"),
        (("host_paths", "/root"), "searchable", "host paths are present in the container: /root (searchable)"),
        (("host_paths", "/home/someone"), "non-empty", "host paths are present in the container: /home/someone (non-empty)"),
        (("host_paths", "/private"), "PermissionError", "host paths are present in the container: /private (PermissionError)"),
        (("limits", "memory.max"), None, "the memory limit is not in force: memory.max reads None"),
        (("capabilities",), None, "the code holds capabilities: CapEff is None"),
        (("rlimits", "cpu"), [30, 30], "the CPU time limit is not in force: RLIMIT_CPU reads [30, 30], not [30, 31]"),
        (("rlimits", "fsize"), [-1, -1], "the file size limit is not in force: RLIMIT_FSIZE reads [-1, -1]"),
        (("capabilities",), MISSING, "the probe's report lacks capabilities"),
    ],
)
def test_the_verdict_fails_each_condition_in_its_own_words(where: tuple[str, ...], value: Any, words: str):
    ok, said = container._judge(printed(changed(where, value)), Limits())
    assert not ok and said.startswith(words), said


def test_the_verdict_fails_a_probe_that_did_not_finish_failed_or_printed_no_report():
    finished = {"exit_code": 0, "stdout": "", "stderr": "", "timed_out": False, "truncated": False}
    assert container._judge({**finished, "exit_code": None, "timed_out": True}, Limits()) == (False, "the probe did not finish within 60 s")
    failed = {**finished, "exit_code": 1, "stderr": "Traceback (most recent call last):\nModuleNotFoundError: No module named 'numpy'\n"}
    assert container._judge(failed, Limits()) == (
        False,
        "the probe failed with exit status 1: Traceback (most recent call last): ModuleNotFoundError: No module named 'numpy'",
    )
    assert container._judge({**finished, "stdout": "hello\n"}, Limits()) == (False, "the probe printed no report: hello")
    assert container._judge({**finished, "stdout": "[1, 2]\n"}, Limits()) == (False, "the probe printed no report: [1, 2]")
    assert container._judge(printed(report()), Limits())[0]


def test_probe_without_docker_or_its_daemon_fails_without_raising(fake: Fake, tmp_path: Path):
    ok, said = probe(docker=(str(tmp_path / "no-such-docker"),))
    assert not ok and said.startswith("no container could be started: docker could not be run"), said
    fake.answer(
        run={
            "stderr": "docker: Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?\n",
            "exit": 125,
        }
    )
    ok, said = probe(docker=fake.docker)
    assert not ok and "Cannot connect to the Docker daemon" in said and said.startswith("no container could be started"), said
    assert [a[0] for a in fake.argvs()] == ["run"]


def test_the_probe_code_compiles():
    compile(PROBE_CODE, "probe", "exec")


@pytest.mark.skipif(
    sys.platform != "darwin" or not os.path.exists(sandbox.SANDBOX_EXEC), reason="runs the probe under macOS's sandbox, off the network"
)
def test_the_probe_code_runs_here_harmlessly_and_reports_every_key():
    folder = sandbox.new_folder()
    try:
        r = sandbox.run_python(PROBE_CODE, folder, wall_seconds=60)
        left = sorted(folder.iterdir())
    finally:
        shutil.rmtree(folder)
    assert r["exit_code"] == 0 and not r["timed_out"] and not r["truncated"], r
    lines = r["stdout"].splitlines()
    assert len(lines) == 1
    got = json.loads(lines[0])
    assert set(got) == KEYS
    assert "reached" not in got["network"].values()  # the sandbox refused every attempt: nothing left this machine
    assert got["root_read_only"] is True and got["work_writable"] is False  # a Mac has no /work
    assert left == [folder / ".cell.py"]  # it wrote nothing beside the cell sandbox.py wrote


# the interpreter's flags and the limits line


@pytest.mark.skipif(not os.path.exists("/bin/dash"), reason="needs dash, the image's /bin/sh")
def test_the_limits_line_sets_what_it_says_under_dash():
    line = container._limits_line(7, 4)
    code = "import resource as r\nprint([r.getrlimit(x) for x in (r.RLIMIT_CPU, r.RLIMIT_FSIZE, r.RLIMIT_CORE)], hash('flash'))\n"
    env = {"PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "PYTHONHASHSEED": "0"}
    runs = [
        subprocess.run(["/bin/dash", "-c", line], input=code, env=env, capture_output=True, text=True, check=True).stdout for _ in range(2)
    ]
    size = 4 * 1024 * 1024  # 8192 blocks of 512 bytes
    assert runs[0].startswith(str([(7, 8), (size, size), (0, 0)]) + " ")
    assert runs[0] == runs[1]  # PYTHONHASHSEED reaches python3 -s -B -u: the same hash in every run


def test_python_runs_without_I_because_I_ignores_the_hash_seed():
    # Two runs under -I, PYTHONHASHSEED=0 set, hash the same string differently; without -I, the test above shows, alike.
    command = [sys.executable, "-I", "-s", "-B", "-u", "-c", "print(hash('flash'))"]
    runs = {subprocess.run(command, env={"PYTHONHASHSEED": "0"}, capture_output=True, text=True, check=True).stdout for _ in range(2)}
    assert len(runs) == 2
