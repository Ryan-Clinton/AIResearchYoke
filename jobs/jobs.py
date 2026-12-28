#!/usr/bin/env python3
"""Every long job's record, its queue, and the progress report, for any project.

    cj run NAME [--after JOB[:ended|:released|:MILESTONE]] [--needs cpu[:N],gpu,...]
               [--kind finite|service|routine|remote] [--why WORDS] [--wait] -- COMMAND ...
                                start COMMAND as a job, now or once what it waits for is done
    cj status                   the progress report: what needs the agent, what runs, waits and
                                is queued, and the computer (--all: every session's)
    cj tail NAME [N]            one job's last lines
    cj watch                    one line for each event that needs the agent, nothing else
    cj ack EVENT WORDS          what was done about an event ("all" for every open one)
    cj busy-until 08:00 WORDS   the owner asked for work until then: an idle event when none is done
                                (--standing: for every session of the project, until `off --standing`)
    cj stop JOB | cj requeue JOB | cj state JOB

A job is one run of a command, kept in the project's jobs folder (JOBS_HOME,
or "home" in the project's .claude/jobs.json, or PROJECT/.jobs, kept out of
git): process.json (the launcher's alone), progress.json and heartbeat (the
job's own), events.jsonl (the job's own), log.txt (what it printed, as it
printed it). The reader decides from those whether it is queued, running,
waiting, done, failed, stalled or vanished. Each job records the Claude Code
session that started it, so a session's report is its own work.

In Python: `import jobs` (this jobs/ folder on sys.path), then
`with jobs.job("name", steps=[...]) as job:` and job.step(), job.expect(),
job.milestone(), job.waiting(), job.reading(), job.result(); or
`jobs.run_as("name", work)`. Any other language: run through `cj run`.

A project's own resources (a camera, a mount) come from its adapter, named
in .claude/jobs.json ("adapter": "path/to/file.py", defining
holders() -> {resource: who}, RESOURCES, and report_lines(held) -> [str]).

Began as a telescope-control project's job reporting (November 2026) and was made
general for any project. Moves nothing itself: a queued command keeps every protection of its own.
"""
import argparse
import atexit
import contextlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

# A console program started with no window of its own: from a process without a
# console (cj's launcher on Windows) each one otherwise flashes a window on the desktop.
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW


class host:
    WINDOWS = sys.platform == "win32"

    @staticmethod
    def alive(pid):
        """Whether a process is running (on Windows without signal 0, which is Ctrl-C there)."""
        try:
            pid = int(pid)
        except (TypeError, ValueError):
            return False
        if host.WINDOWS:
            import ctypes
            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, pid)
            if not handle:
                return ctypes.GetLastError() == 5
            try:
                code = ctypes.c_ulong()
                return bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
            finally:
                kernel.CloseHandle(handle)
        try:
            os.kill(pid, 0)
        except PermissionError:
            return True
        except OSError:
            return False
        return True


class records:
    @staticmethod
    def write(path, record, indent=1, private=False):
        """JSON written whole or not at all."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".part")
        with open(partial, "w", encoding="utf-8") as f:
            if private and not host.WINDOWS:
                os.chmod(partial, 0o600)
            f.write(json.dumps(record, indent=indent))
            f.flush()
            os.fsync(f.fileno())
        # On Windows a file another process has open cannot be replaced: a
        # reader (cj status) holds it for a moment, so try again for up to 5 s.
        for attempt in range(50):
            try:
                partial.replace(path)
                break
            except PermissionError:
                if not host.WINDOWS or attempt == 49:
                    raise
                time.sleep(0.1)
        return record

    @staticmethod
    def read(path, empty=None):
        path = Path(path)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty

    @staticmethod
    @contextlib.contextmanager
    def locked(path):
        """NAME.lock held while the block runs: one process at a time."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path.with_name(path.name + ".lock"), "a+b") as f:
            if host.WINDOWS:
                import msvcrt
                f.seek(0)
                while True:
                    try:
                        msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                        break
                    except OSError:
                        continue
                try:
                    yield
                finally:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)


REDACTIONS = [
    (re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"), "***"),                    # a Telegram bot's token
    (re.compile(r"--?(token|key|api[-_]?key|password|passwd|secret|auth|bearer)(=|\s+)(\S+)", re.I),
     lambda m: f"{m.group(0)[:-len(m.group(3))]}***"),
    (re.compile(r"(?<![-\w])(token|key|password|secret)\s*=\s*(?!\*\*\*)\S+", re.I), lambda m: m.group(1) + " = ***"),
    (re.compile(r"(?<![\w-])([A-Z][A-Z0-9_]{2,})=\S+"), r"\1=***"),             # SOME_TOKEN=...
    (re.compile(r"(https?://[^\s?'\"]+)\?[^\s'\"]+"), r"\1?***"),           # query strings
]

HEARTBEAT_S = 30            # how often a job's heartbeat file is touched
NOT_RESPONDING_S = 180      # a heartbeat this old in a live process: hung (a library call holding it)
QUIET_S = 600               # no output or progress for this long, with no deadline given: stalled
DEADLINE_MARGIN = (1.2, 60)  # a deadline is overrun past deadline x 1.2 + 60 s
QUEUE_EVERY_S = 5           # a queued job looks this often whether it can start
CPU_DEFAULT = 2             # threads a job asking for "cpu" reserves; "cpu:N" asks for N
CPU_SPARE = 2               # of the computer's cores, never reserved: the desktop and its sessions
MEM_SPARE_GB = 2            # of the Linux side's available memory, never reserved
MEM_SETTLE_S = 600          # a job's memory counts as reserved until it has loaded, after which the measure has it
CPU_STAGGER_S = 45          # between two cpu jobs starting on this computer, so the measure catches up
# What caps a job's threads to what it reserved, unless whoever started it set them already
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS", "POLARS_MAX_THREADS")
KEEP_DAYS = {"routine": 2}  # a finished job's folder is kept this long (30 days otherwise)
LOG_CAP_MB, LOG_CAP_LOW_MB, LOW_DISK_GB = 20, 2, 5
IDLE_AFTER_S = 120          # nothing running for this long, while busy-until stands: idle
REOPEN_S = 1800             # an acked waiting, stall or idle still there this long after: open again,
                            # then after twice as long each time (30, 60, 120 min...)
EXCLUSIVE_BUILT_IN = ("gpu",)          # the adapter's own resources are exclusive too
KINDS = ("finite", "service", "routine", "remote")
CURRENT = None              # this process's job, once it has one
SCHEMA = 1                  # the shape of the records; readers accept older ones
CORE = "2026-12-05.1"       # this core's revision; telescopeyoke's copy names the one it carries


def project():
    """The project's folder: JOBS_PROJECT, Claude Code's project, or the git
    checkout the command runs in (else the folder it runs in)."""
    given = os.environ.get("JOBS_PROJECT") or os.environ.get("CLAUDE_PROJECT_DIR")
    if given:
        return Path(given)
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=5, creationflags=NO_WINDOW).stdout.strip()
        if top:
            return Path(top)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path.cwd()


SCRIPT_SUFFIXES = (".py", ".sh", ".bash", ".js", ".mjs", ".ts", ".rb", ".pl", ".ps1")
SHELLS = ("bash", "sh", "zsh", "dash")
TOOLKIT = Path(__file__).resolve().parents[1]     # this checkout (AIResearchYoke): its code is kept code too
# Other checkouts of shared tools whose scripts count as kept code: CJ_KEPT_ROOTS (separated by os.pathsep),
# else ~/common where it exists, since projects run its scripts by path.
KEPT_ROOTS = (TOOLKIT, *(Path(r).expanduser().resolve() for r in
                         os.environ.get("CJ_KEPT_ROOTS", str(Path.home() / "common")).split(os.pathsep)
                         if r and Path(r).expanduser().is_dir()))


def python_given_text(args):
    """Whether Python's own options hand it code as text (-c, also joined as in -Ic, or - for stdin). They end at
    the script's name or -m: a -c after that is the script's own."""
    args = iter(args)
    for word in args:
        if word == "-":
            return True
        if not word.startswith("-"):
            return False
        if word.startswith("--"):
            if word == "--check-hash-based-pycs":
                next(args, None)
            continue
        for at, letter in enumerate(word[1:], 1):
            if letter == "c":
                return True
            if letter == "m":
                return False
            if letter in "WX":                   # takes a value: the rest of this word, or the next one
                if at == len(word) - 1:
                    next(args, None)
                break
    return False


def scratch_code(command, cwd=None):
    """What in a job's command is code the project does not keep, else None: a script outside its checkout (or
    KEPT_ROOTS) or
    git-ignored inside it (.cache/ and the like), or Python handed in as text (python -c, python - <<EOF).
    A shell's -c string is looked into. Kept code reports its progress through jobs.job and can be read again
    later; a scratch script does neither (telescopeyoke, 18 Nov to 2 Dec 2026: four times after being told)."""
    import shlex
    root, here = project().resolve(), Path(cwd or os.getcwd())
    todo, seen = [list(command)], 0
    while todo and seen < 20:
        words, seen = todo.pop(), seen + 1
        for i, word in enumerate(words):
            name = Path(word).name.lower().removesuffix(".exe")
            after = words[i + 1:]
            if name in SHELLS and "-c" in after[:2]:
                string = after[after.index("-c") + 1:][:1]
                for line in string:
                    try:
                        todo.append(shlex.split(line, comments=False))
                    except ValueError:
                        todo.append(line.split())
            if re.fullmatch(r"python[\d.]*", name):
                if python_given_text(after):
                    return f"Python given as text ({' '.join(words[i:i + 2])} ...)"
            if not word.lower().endswith(SCRIPT_SUFFIXES):
                continue
            path = Path(word).expanduser()
            path = path if path.is_absolute() else here / path
            if not path.is_file():
                continue
            home = next((r for r in (root, *KEPT_ROOTS) if path.resolve().is_relative_to(r)), None)
            if home is None:
                return f"{word} (outside {root})"
            try:
                ignored = subprocess.run(["git", "-C", str(home), "check-ignore", "-q", str(path.resolve())],
                                         capture_output=True, timeout=5, creationflags=NO_WINDOW).returncode == 0
            except (OSError, subprocess.SubprocessError):
                ignored = False
            if ignored:
                return f"{word} (git-ignored scratch)"
    return None


def settings():
    """The project's .claude/jobs.json, or {}."""
    try:
        return json.loads((project() / ".claude" / "jobs.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_HOME = None


def home():
    """Where this project's jobs are kept: JOBS_HOME, the settings' "home"
    (relative to the project), or PROJECT/.jobs, which is kept out of git."""
    global _HOME
    if _HOME is not None:
        return _HOME
    given = os.environ.get("JOBS_HOME") or settings().get("home")
    _HOME = Path(given) if given and Path(given).is_absolute() else project() / (given or ".jobs")
    keep_out_of_git(_HOME)
    return _HOME


def keep_out_of_git(folder):
    """A jobs folder inside a git checkout is added to its exclude file (a
    worktree's too), so its logs and commands are never committed; a
    failure is said, not passed over."""
    try:
        here = folder.parent if not folder.exists() else folder
        top = subprocess.run(["git", "-C", str(here), "rev-parse", "--show-toplevel", "--git-path", "info/exclude"],
                             capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW)
        if top.returncode != 0:
            return                      # not in a checkout
        root, exclude = top.stdout.splitlines()[:2]
        # git gives the exclude file relative to the folder it ran in, not to the checkout's top
        exclude = Path(exclude) if Path(exclude).is_absolute() else Path(here) / exclude
        rel = os.path.relpath(folder, root)
        if rel.startswith(".."):
            return                      # outside the checkout
        line = rel.replace(os.sep, "/").rstrip("/") + "/"
        if not exclude.exists() or line not in exclude.read_text().splitlines():
            exclude.parent.mkdir(parents=True, exist_ok=True)
            with open(exclude, "a") as f:
                f.write(f"\n{line}\n")
    except (OSError, subprocess.SubprocessError, ValueError) as problem:
        print(f"jobs: could not keep {folder} out of git ({problem}): add it to .gitignore", file=sys.stderr)


_ADAPTER = False


def adapter():
    """The project's own resources, from the file the settings name, or None."""
    global _ADAPTER
    if _ADAPTER is not False:
        return _ADAPTER
    _ADAPTER = None
    named = settings().get("adapter")
    if named:
        try:
            spec = importlib.util.spec_from_file_location("jobs_adapter", project() / named)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _ADAPTER = module
            ADAPTER_STATE.update(state="loaded", why=None)
        except Exception as problem:
            ADAPTER_STATE.update(state="failed to load", why=f"{type(problem).__name__}: {problem}")
            print(f"jobs: the adapter {named} would not load ({problem})", file=sys.stderr)
    return _ADAPTER


ADAPTER_STATE = {"state": "not configured", "why": None}   # loaded, failed to load, unknown


def resources():
    """What a job may need: cpu and gpu, and the project's own (an adapter's RESOURCES)."""
    return ["cpu", "gpu", *getattr(adapter(), "RESOURCES", [])]


def folder(job_id):
    return home() / job_id


def new_id(name):
    clean = "".join(c if c.isalnum() or c in "-_" else "-" for c in name)[:40] or "job"
    return f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{clean}-{secrets.token_hex(3)}"


def started_at(pid):
    """The process's start time as the system counts it (Linux's /proc,
    Windows' process times), so a process number given to another process
    since is not taken for this one."""
    if host.WINDOWS:
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, int(pid))     # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return None
            try:
                times = [ctypes.c_ulonglong() for _ in range(4)]
                if kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                    return str(times[0].value)
            finally:
                kernel.CloseHandle(handle)
        except Exception:
            return None
        return None
    try:
        return Path(f"/proc/{int(pid)}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, ValueError, IndexError):
        return None


def boot_id():
    """This boot of the computer: Linux's boot ID; on Windows the boot time
    to the minute, from how long it has been up."""
    if host.WINDOWS:
        try:
            import ctypes
            up = ctypes.windll.kernel32.GetTickCount64() / 1000
            return f"boot-{int((time.time() - up) // 60)}"
        except Exception:
            return None
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return None


def running(pid, start=None, boot=None):
    """Whether the process recorded (its number, start time and the boot it
    ran in) is the one running now."""
    if boot and boot_id() and boot != boot_id():
        return False            # recorded before the computer restarted
    if not pid or not host.alive(pid):
        return False
    try:
        if Path(f"/proc/{int(pid)}/stat").read_text().rsplit(")", 1)[1].startswith(" Z"):
            return False        # ended, not yet reaped
    except (OSError, ValueError):
        pass
    # A start time recorded must match. One that cannot be read now means the
    # number is not ours: our own launcher is always readable to us, and on
    # Windows a reused number held by a system process refuses the query
    # (17 Dec 2026: a dead launcher's number, taken by SearchProtocolHost,
    # kept a job "queued" and cj stop tried to kill it).
    return start is None or started_at(pid) == start


# ---------------------------------------------------------------- this computer's reservations
# The reservation protocol (version 1), the same in common's jobs.py and
# telescopeyoke's, so every project on a computer, in WSL or native Windows,
# sees what the others hold. The register is a folder: held/JOB.json, one a
# job, written under one lock (a folder made with mkdir, which is atomic on
# Linux, WSL's view of C: and Windows alike, broken when older than
# LOCK_STALE_S). A reservation is alive while its launcher's process is,
# judged by its number, start time and boot on the same system, and by its
# heartbeat (`beat`, every RESERVE_BEAT_S) from the other one: neither system
# can see the other's processes.
REGISTER = 1
RESERVE_BEAT_S = 30
RESERVE_DEAD_S = 120         # a reservation not beaten for this long, from the other system: gone
LOCK_STALE_S = 120


def _system():
    return "windows" if host.WINDOWS else "linux"


def in_wsl():
    """Whether this is WSL: by its variable, or by its kernel where the
    variable is not passed on (a session over ssh to the desktop's WSL got
    a register of its own and 16 cores, 26 November 2026)."""
    if host.WINDOWS:
        return False
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def machine():
    """This computer's register, shared by every project on it and, on the
    PC, by WSL and native Windows: JOBS_MACHINE; else, in WSL, the Windows
    user's .local/state/common-jobs (through /mnt/c), so both systems use
    the one; else ~/.local/state/common-jobs."""
    given = os.environ.get("JOBS_MACHINE")
    if given:
        return Path(given)
    if in_wsl():
        windows = _windows_home()
        if windows:
            return windows / ".local" / "state" / "common-jobs"
    state = os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
    return Path(state) / "common-jobs"


def _windows_home():
    """The Windows user's folder as WSL sees it (/mnt/c/Users/NAME), asked
    of Windows once and kept."""
    kept = Path.home() / ".local" / "state" / "common-jobs-windows-home"
    try:
        found = Path(kept.read_text().strip())
        if found.is_dir():
            return found
    except OSError:
        pass
    try:
        win = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], capture_output=True, text=True,
                             timeout=10, cwd="/mnt/c").stdout.strip()
        unix = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True, timeout=5).stdout.strip()
        if unix and Path(unix).is_dir():
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(unix)
            return Path(unix)
    except (OSError, subprocess.SubprocessError):
        pass
    return None


@contextlib.contextmanager
def machine_lock(wait_s=60):
    """The register's lock, the same for WSL and Windows: a folder made with
    mkdir. One left by a process that died is broken after LOCK_STALE_S."""
    lock = machine() / "lock.d"
    lock.parent.mkdir(parents=True, exist_ok=True)
    until = time.time() + wait_s
    while True:
        try:
            os.mkdir(lock)
            break
        except (FileExistsError, PermissionError, FileNotFoundError):
            # PermissionError: Windows, for a folder another process is just removing (WinError 5). It probably
            # ended a queued job's launcher (12 December 2026); a real refusal still ends at wait_s.
            # FileNotFoundError: WSL's mount of C:, for the same race seen from the other side (14 December 2026).
            lock.parent.mkdir(parents=True, exist_ok=True)
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE_S:
                    os.rmdir(lock)
                    continue
            except OSError:
                pass
            if time.time() > until:
                raise TimeoutError(f"this computer's job register is locked ({lock})") from None
            time.sleep(0.2)
    try:
        yield
    finally:
        for _ in range(10):
            try:
                os.rmdir(lock)
                break
            except FileNotFoundError:
                break
            except OSError:                      # Windows: another process is looking at it
                time.sleep(0.05)


def _held_file(job_id):
    return machine() / "held" / f"{job_id}.json"


def reserve(job_id, name, held, pid, cpus=0, mem=0):
    """This job's exclusive needs, and the threads it runs (cpus), in the
    register, before it starts. Raises OSError when it cannot be kept: the
    job must not start then."""
    if not held and not cpus and not mem:
        return
    records.write(_held_file(job_id),
                  {"register": REGISTER, "job": job_id, "name": name, "project": project_name(),
                   "resources": list(held), "cpus": int(cpus or 0), "mem": float(mem or 0), "system": _system(), "host": _hostname(),
                   "pid": pid,
                   "pid_start": started_at(pid), "boot": boot_id(), "session": session(),
                   "at": time.time(), "beat": time.time()}, indent=None)


def _held_change(job_id, how):
    """Change a job's reservation under the register's lock (its launcher
    beats it, the job itself may release part of it)."""
    try:
        with machine_lock():
            f = _held_file(job_id)
            r = _read(f)
            if not r:
                return
            how(r)
            if r.get("resources") or r.get("cpus"):
                records.write(f, r, indent=None)
            else:
                f.unlink()
    except (OSError, TimeoutError):
        pass


def beat_reservation(job_id):
    _held_change(job_id, lambda r: r.update(beat=time.time()))


def release_reservation(job_id, what):
    def let_go(r):
        r.update(resources=[x for x in r.get("resources", []) if x not in what])
        if "cpu" in what:
            r["cpus"] = 0
    _held_change(job_id, let_go)


def unreserve(job_id):
    try:
        with machine_lock():
            _held_file(job_id).unlink()
    except (OSError, TimeoutError):
        pass


def _touch(path):
    try:
        path.touch()
    except OSError:
        pass


def _launcher_alive(p, d, now):
    """Whether a job's launcher lives: by its process on the system that
    started it, and from the other system (WSL or native Windows, which
    cannot see each other's processes) by the beat it writes every
    RESERVE_BEAT_S. A record from before records named their system is
    judged by its process, as before."""
    if p.get("system") and p["system"] != _system():
        beat = _mtime(d / "launcher_beat")
        return bool(beat) and now - beat < RESERVE_DEAD_S, True
    return None, False


def _reservation_alive(r, now):
    if r.get("system") == _system() and r.get("host") == _hostname():
        return running(r.get("pid"), r.get("pid_start"), r.get("boot"))
    return now - (r.get("beat") or 0) < RESERVE_DEAD_S


def machine_holds(now=None):
    """{resource: who} from the register, every project's on this computer
    (WSL's and Windows' alike); a reservation found dead is cleared."""
    now = now or time.time()
    held = {}
    try:
        entries = list((machine() / "held").glob("*.json"))
    except OSError:
        return held
    for f in entries:
        r = _read(f, {}) or {}
        if not _reservation_alive(r, now):
            try:
                f.unlink()
            except OSError:
                pass
            continue
        for resource in r.get("resources") or []:
            held.setdefault(resource, f"{r.get('project')}'s job {r.get('name')} ({r.get('system')})")
    return held


def cpu_threads(needs):
    """The threads a job reserves: N for "cpu:N", CPU_DEFAULT for "cpu", else 0."""
    for n in needs or ():
        word, _, count = str(n).partition(":")
        if word == "cpu":
            return max(1, int(count)) if count.isdigit() else CPU_DEFAULT
    return 0


def machine_cores():
    """The whole computer's logical processors: in WSL, Windows' count (WSL
    may be given fewer, and Windows' jobs run on the rest), asked once and
    kept; elsewhere this system's."""
    if in_wsl():
        kept = Path.home() / ".local" / "state" / "common-jobs-windows-cores"
        try:
            return int(kept.read_text().strip())
        except (OSError, ValueError):
            pass
        try:
            got = subprocess.run(["cmd.exe", "/c", "echo %NUMBER_OF_PROCESSORS%"], capture_output=True, text=True,
                                 timeout=10, cwd="/mnt/c").stdout.strip()
            if got.isdigit():
                kept.parent.mkdir(parents=True, exist_ok=True)
                kept.write_text(got)
                return int(got)
        except (OSError, subprocess.SubprocessError):
            pass
    return os.cpu_count() or 2


def _cpu_ticks():
    """(busy, total) CPU time of this system so far, all cores: /proc/stat
    on Linux (busy is everything but idle and iowait, so processes stuck in
    D state do not count, as they do in the load average), GetSystemTimes
    on Windows (the whole computer, WSL's virtual machine included)."""
    try:
        if host.WINDOWS:
            import ctypes
            from ctypes import wintypes
            idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel),
                                                         ctypes.byref(user)):
                return None
            t = [(x.dwHighDateTime << 32) | x.dwLowDateTime for x in (idle, kernel, user)]
            total = t[1] + t[2]             # kernel time includes idle
            return total - t[0], total
        fields = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total = sum(fields[:8])
        return total - idle, total
    except (OSError, ValueError, AttributeError, IndexError):
        return None


_CPU_SAMPLE = {}


def busy_cores(fresh=False):
    """This system's cores busy since the last look (a queued job looks every
    QUEUE_EVERY_S), or over a moment now with fresh; None on a first look."""
    now = time.time()
    got = _cpu_ticks()
    if got is None:
        return None
    if fresh:
        time.sleep(0.5)
        again = _cpu_ticks()
        if again is None:
            return None
        before, got = got, again
    else:
        before = _CPU_SAMPLE.get("ticks") if 0.5 < now - _CPU_SAMPLE.get("at", 0) < 120 else None
        _CPU_SAMPLE.update(ticks=got, at=now)
        if before is None:
            return None
    spent = got[1] - before[1]
    return round((got[0] - before[0]) / spent * (os.cpu_count() or 1), 1) if spent > 0 else None


def machine_cpu(now=None):
    """The threads reserved on this computer, every project's in WSL and
    Windows alike: in all, on this system, and by whom; and the budget."""
    now = now or time.time()
    out = {"budget": max(1, machine_cores() - CPU_SPARE), "reserved": 0, "here": 0, "by": []}
    try:
        entries = list((machine() / "held").glob("*.json"))
    except OSError:
        return out
    for f in entries:
        r = _read(f, {}) or {}
        if not r.get("cpus") or not _reservation_alive(r, now):
            continue
        out["reserved"] += r["cpus"]
        if r.get("system") == _system():
            out["here"] += r["cpus"]
        out["by"].append({"project": r.get("project"), "name": r.get("name"), "system": r.get("system"),
                          "cpus": r["cpus"]})
    return out


def mem_gb(needs):
    """The memory a job reserves, in GB: N for "mem:N", else 0."""
    for n in needs or ():
        word, _, count = str(n).partition(":")
        if word == "mem":
            try:
                return max(0.0, float(count))
            except ValueError:
                return 0.0
    return 0.0


_MEM_SAMPLE = {}


def linux_available_gb(now=None):
    """MemAvailable of the computer's Linux side, in GB: this system's on Linux; on Windows, WSL's (where the
    research workers of every project run), asked through wsl.exe. None when it cannot be read. Kept 20 s."""
    now = now or time.time()
    kept = machine() / "mem_sample.json"
    if not _MEM_SAMPLE or now - _MEM_SAMPLE["at"] >= 20:   # shared by every waiting job on the computer
        got = _read(kept, {}) or {}
        if got.get("at") and now - got["at"] < 20:
            _MEM_SAMPLE.update(got)
    if _MEM_SAMPLE and now - _MEM_SAMPLE["at"] < 20:
        return _MEM_SAMPLE["gb"]
    try:
        if host.WINDOWS:
            # No console window: queued jobs ask often, and each wsl.exe flashed one on the desktop (14 Dec 2026)
            text = subprocess.run(["wsl.exe", "-e", "cat", "/proc/meminfo"], capture_output=True, text=True,
                                  timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        else:
            text = Path("/proc/meminfo").read_text()
        kb = next(int(line.split()[1]) for line in text.splitlines() if line.startswith("MemAvailable:"))
    except (OSError, subprocess.SubprocessError, StopIteration, ValueError, IndexError):
        return None
    _MEM_SAMPLE.update(at=now, gb=kb / 1048576)
    try:
        records.write(kept, dict(_MEM_SAMPLE), indent=None)
    except OSError:
        pass
    return _MEM_SAMPLE["gb"]


def mem_room(n, now=None):
    """Whether a job reserving n GB may start now: the Linux side's available memory, less what jobs started in
    the last MEM_SETTLE_S reserved (not yet loaded, so not yet in the measure), must hold n and MEM_SPARE_GB; and
    no other memory job started on the computer in the last CPU_STAGGER_S. Several projects checking free memory
    only at their own start each saw the same room and together took it twice (14 Dec 2026, 2 GB left).
    Returns True, or why not."""
    now = now or time.time()
    last = _mtime(machine() / "mem_last_start")
    if last and now - last < CPU_STAGGER_S:
        return "another memory job started under a minute ago"
    avail = linux_available_gb(now)
    if avail is None:
        return "measuring memory"
    pending = 0.0
    try:
        entries = list((machine() / "held").glob("*.json"))
    except OSError:
        entries = []
    for f in entries:
        r = _read(f, {}) or {}
        if r.get("mem") and now - (r.get("at") or 0) < MEM_SETTLE_S and _reservation_alive(r, now):
            pending += float(r["mem"])
    if avail - pending < n + MEM_SPARE_GB:
        return f"{avail:.1f} GB available, {pending:g} GB reserved by jobs still loading"
    return True


def cpu_room(n, now=None):
    """Whether a job of n threads may start now: what is reserved on the
    computer and on this system, with n, within their cores, counting the
    busy CPU nothing reserved (work started outside cj) on this system; and
    no other cpu job started on the computer in the last CPU_STAGGER_S. A
    job asking more than there is runs once there is that much free, or the
    whole of it. Returns True, or why not."""
    now = now or time.time()
    last = _mtime(machine() / "cpu_last_start")
    if last and now - last < CPU_STAGGER_S:
        return "another cpu job started under a minute ago"
    c = machine_cpu(now)
    if c["budget"] - c["reserved"] < min(n, c["budget"]):
        return f"{c['reserved']} of the computer's {c['budget']} threads reserved"
    cores = os.cpu_count() or 2
    # On Windows the measure is the whole computer's, so every reservation is
    # in it; in WSL only WSL's own.
    mine = c["reserved"] if host.WINDOWS else c["here"]
    busy = busy_cores()
    if busy is None:
        return "measuring the CPU"
    outside = max(0.0, busy - mine)
    if cores - mine - outside < min(n, max(1, cores - CPU_SPARE)):
        return f"{busy:g} of {cores} cores busy here, {mine} reserved"
    return True


def project_name():
    return project().name


def stamp():
    """What every record carries: the record's shape, this core's revision,
    the project and the computer."""
    return {"schema": SCHEMA, "core": CORE, "project": project().name, "host": _hostname()}


def session():
    """The Claude Code session this process works for, or None (a person at
    a terminal, a timer, anything no session started). The agent's commands
    carry it (CLAUDE_CODE_SESSION_ID); where they do not, the hook that runs
    with each message has recorded which session its Claude Code process is
    (machine()/sessions/PID), and CLAUDE_PID names that process."""
    given = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if given:
        return given
    pid = os.environ.get("CLAUDE_PID")
    if pid:
        kept = _read(machine() / "sessions" / f"{pid}.json", {}) or {}
        # The same process (its start time and the boot), not one given its number since.
        if kept.get("session") and running(pid, kept.get("start"), kept.get("boot")):
            return kept["session"]
    return None


def remember_session(sid, pids):
    """Called by the hooks: which session these Claude Code processes are,
    each kept with its start time and the boot."""
    if not sid:
        return
    for pid in pids:
        try:
            records.write(machine() / "sessions" / f"{pid}.json",
                          {"session": sid, "start": started_at(pid), "boot": boot_id(), "at": time.time()},
                          indent=None)
        except OSError:
            pass


def ancestors(most=5):
    """This process's parents, nearest first (Linux's /proc; Windows' process
    snapshot): the hooks find Claude Code's process among them."""
    pids, pid = [], os.getppid()
    parents = {}
    if host.WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes

            class Entry(ctypes.Structure):
                _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                            ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                            ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                            ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                            ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_char * 260)]
            kernel = ctypes.windll.kernel32
            snap = kernel.CreateToolhelp32Snapshot(0x2, 0)
            entry = Entry()
            entry.dwSize = ctypes.sizeof(Entry)
            ok = kernel.Process32First(snap, ctypes.byref(entry))
            while ok:
                parents[entry.th32ProcessID] = entry.th32ParentProcessID
                ok = kernel.Process32Next(snap, ctypes.byref(entry))
            kernel.CloseHandle(snap)
        except Exception:
            parents = {}
    for _ in range(most):
        if pid <= 1:
            break
        pids.append(pid)
        if host.WINDOWS:
            pid = parents.get(pid, 0)
        else:
            try:
                pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                break
    return pids


def exclusive():
    return (*EXCLUSIVE_BUILT_IN, *getattr(adapter(), "RESOURCES", []))


def mine(j, sid, strict=False):
    """Whether a job is this session's to answer for: its own, and (unless
    strict) the house's, which no session started. With no session (a
    person at a terminal) every job is."""
    if sid is None:
        return True
    owner = j.get("session")
    return owner == sid or (not strict and owner is None)


def redact(words):
    text = str(words or "")
    for pattern, replacement in REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _read(path, empty=None):
    try:
        return records.read(path, empty)
    except (OSError, ValueError):
        return empty


def _lines(path):
    out = []
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def _mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return None


def _append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


# ---------------------------------------------------------------- the job's own side

class Job:
    """One job, from inside the process doing it. Every method is safe to
    call from the main thread; none raises (a record lost is never the
    work's failure)."""

    def __init__(self, name, steps=None, expect_s=None, kind="finite", lazy_s=None):
        launcher = os.environ.get("JOBS_ADOPT")
        adopt = launcher and launcher == str(os.getppid()) and os.environ.get("JOBS_JOB")
        os.environ.pop("JOBS_ADOPT", None)
        self.parent = None if adopt else os.environ.get("JOBS_JOB")
        self.id = adopt or new_id(name)
        self.launched = bool(adopt)
        self.dir = folder(self.id)
        self.name, self.kind = name, kind if kind in KINDS else "finite"
        self.count = len(_lines(self.dir / "events.jsonl"))
        self._lock = threading.Lock()
        now = time.time()
        steps = [str(s) for s in steps] if steps else None
        self.progress = {"name": name, "kind": self.kind if kind != "finite" else None, "steps": steps, "step": None, "of": len(steps) if steps else None,
                         "text": "", "operation": None, "deadline_s": None, "operation_since": None,
                         "waiting": None, "holds": [], "reading": None, "result": None,
                         "last_progress": now, "last_output": now, "started": now,
                         "expect_end": now + expect_s if expect_s else None}
        self._beating = None
        self._ended = False
        # lazy_s: kept only once it has run this long, so a quick look run by
        # hand leaves no record and no event (a launched job is always kept).
        self._shown = not (lazy_s and not adopt)
        self._lazy_s = lazy_s or 0
        self._buffered = []

    # -- starting and ending
    def __enter__(self):
        global CURRENT
        try:
            for stream in (sys.stdout, sys.stderr):
                if hasattr(stream, "reconfigure"):
                    stream.reconfigure(line_buffering=True)
            os.environ["JOBS_JOB"] = self.id          # what this starts is this job's child
            if self._shown:
                self._show(first=True)
            self._beating = threading.Thread(target=self._heart, daemon=True)
            self._beating.start()
            atexit.register(self._at_exit)
        except Exception:
            pass
        CURRENT = self
        return self

    def __exit__(self, kind, error, tb):
        global CURRENT
        if kind is None or (kind is SystemExit and error.code in (None, 0)):
            self._end(0, self.progress.get("result") or "done")
        elif kind is SystemExit and isinstance(error.code, str):
            self._end(1, f"failed: {error.code}")
        elif kind is KeyboardInterrupt:
            self._end(130, "stopped by hand")
        else:
            last = "".join(traceback.format_exception_only(kind, error)).strip().splitlines()
            self._end(1, f"failed: {last[-1] if last else kind.__name__}")
        CURRENT = None
        return False

    def _at_exit(self):
        self._end(0, self.progress.get("result") or "done")

    def _show(self, first=False):
        """Write the job's record for the first time (at once, or once a
        lazy job has run long enough)."""
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            if not self.launched:
                self._process(phase="running", exit_code=None)
            self._shown = True
            for row in self._buffered:
                _append(self.dir / "events.jsonl", row)
            self._buffered = []
        self._save()
        self._beat()

    def _end(self, code, result):
        if self._ended:
            return
        self._ended = True
        if not self._shown:
            return              # a quick run: nothing was kept, nothing to end
        self.progress["result"] = result
        self.progress["waiting"] = None
        self.progress["holds"] = []
        self._save()
        if not self.launched:
            self._process(phase="exited", exit_code=code, ended=time.time())

    def _process(self, **fields):
        # Only a job no launcher started writes its own process record.
        record = _read(self.dir / "process.json", {}) or {}
        if not record:
            record = {"id": self.id, "name": self.name, "kind": self.kind, "own": True,
                      "command": redact(" ".join(sys.argv)), "host": _hostname(), "system": _system(), "pid": os.getpid(),
                      "pid_start": started_at(os.getpid()), "boot": boot_id(), "parent": self.parent,
                      "after": [], "needs": [], "why": None, "queued": None, "started": time.time(),
                      "session": session(), **stamp()}
        record.update(fields)
        try:
            records.write(self.dir / "process.json", record, indent=None)
        except Exception:
            pass

    def _heart(self):
        while not self._ended:
            if not self._shown and time.time() - self.progress["started"] >= self._lazy_s:
                try:
                    self._show()
                except Exception:
                    pass
            self._beat()
            time.sleep(HEARTBEAT_S if self._shown else min(HEARTBEAT_S, max(1, self._lazy_s / 4)))

    def _beat(self):
        if not self._shown:
            return
        try:
            (self.dir / "heartbeat").touch()
        except OSError:
            pass

    def _save(self):
        if not self._shown:
            return
        try:
            with self._lock:
                records.write(self.dir / "progress.json", self.progress, indent=None)
        except Exception:
            pass

    def _event(self, kind, words, wake=False, **extra):
        try:
            with self._lock:
                self.count += 1
                row = {"id": f"{self.id}:{self.count}", "job": self.id, "kind": kind, "words": str(words),
                       "wake": wake, "at": time.time(), **extra}
                if self._shown:
                    _append(self.dir / "events.jsonl", row)
                else:
                    self._buffered.append(row)
        except Exception:
            pass

    def _progressed(self):
        self.progress["last_progress"] = self.progress["last_output"] = time.time()

    # -- what the job says
    def say(self, line):
        """A line for the log only."""
        print(line, flush=True)
        self.progress["last_output"] = time.time()

    def step(self, k, text=""):
        """Step k of the job's steps (1 = the first)."""
        self.progress.update(step=k, text=str(text))
        self._progressed()
        self._save()

    def expect(self, seconds, operation):
        """What it is doing now and the longest that should take: past it
        (with a margin) and nothing done, the job has stalled."""
        self.progress.update(operation=str(operation), deadline_s=float(seconds), operation_since=time.time())
        self._progressed()
        self._save()

    def reading(self, text):
        """A measurement (the sensor at -6.2 °C): progress only when it changes."""
        if text != self.progress.get("reading"):
            self.progress["reading"] = str(text)
            self._progressed()
            self._save()

    def note(self, words):
        """A line saying what the process is doing, kept as the operation's text."""
        if words != self.progress.get("operation"):
            # A new description keeps the deadline expect() gave: only
            # expect() sets or ends one.
            self.progress["operation"] = str(words)
            self._progressed()
            self._save()

    def milestone(self, words, name=None, wake=True):
        """A point a plan may go on from: wakes the agent (unless `wake` is
        False: an imaging run's blocks); a queued job `--after ID:NAME`
        starts from it."""
        self._progressed()
        self._save()
        self._event("milestone", words, wake=wake, name=name)

    def waiting(self, why, ask=None, holds=(), most_s=None):
        """Waiting on a person or another command, from now: wakes the agent,
        saying what ends the wait and what it holds meanwhile."""
        self.progress.update(waiting={"why": str(why), "ask": ask, "since": time.time(), "most_s": most_s},
                             holds=list(holds))
        self._save()
        self._event("waiting", why, wake=True, ask=ask, holds=list(holds))

    def resumed(self, words=""):
        self.progress.update(waiting=None)
        self._progressed()
        self._save()
        self._event("resumed", words)

    def release(self, *what):
        """Lets go of what a queued job may need (camera, mount)."""
        self.progress["holds"] = [h for h in self.progress.get("holds", []) if h not in what]
        self.progress["released"] = sorted(set(self.progress.get("released") or []) | set(what))
        self._save()
        release_reservation(self.id, what)      # the computer's register too
        self._event("released", ", ".join(what), released=list(what))

    def result(self, words):
        """The job's answer in one line, kept for the end."""
        self.progress["result"] = str(words)
        self._save()


def job(name, steps=None, expect_s=None, kind="finite", lazy_s=None):
    """This process's job (the one already open, if any)."""
    return CURRENT if CURRENT is not None else Job(name, steps, expect_s, kind, lazy_s)


def run_as(name, work, lazy_s=60):
    """work() as this process's job, kept only if it runs a minute or more:
    for scripts whose long runs said nothing until the end, without a
    record for every quick look at them."""
    with job(name, lazy_s=lazy_s):
        return work()


class _NoJob:
    """Stands in when no job is open: every call does nothing."""

    def __getattr__(self, _name):
        return lambda *args, **kwargs: None


def current():
    """This process's job, or one that ignores every call: code deep in a
    script reports through this without being handed the job."""
    return CURRENT if CURRENT is not None else _NoJob()


def _hostname():
    try:
        import socket
        return socket.gethostname()
    except Exception:
        return None


# ---------------------------------------------------------------- the launcher and the queue

def launch(name, command, after=(), needs=(), kind="finite", why=None, wait=False, cwd=None, log=None, replaces=None,
           quiet_s=None):
    """Start COMMAND as a job; returns its ID (or its exit code with wait).
    `log`: a file of its own for its lines (a session's patrol.log, which
    others read), instead of the job's log.txt."""
    if not command:
        raise SystemExit("no command given after --")
    if os.environ.get("CLAUDECODE") and not session():
        # Started by an agent that did not say which session it is: the job
        # would pass for the house's, and isolation would fail silently.
        print("ty bg: this agent's session is not known (no CLAUDE_CODE_SESSION_ID): the job is kept "
              "as the house's, shown to every session", file=sys.stderr)
    prune()
    remember_home()
    job_id = new_id(name)
    folder(job_id).mkdir(parents=True, exist_ok=True)
    if quiet_s:
        # How long it may run without a line (--quiet), written before it
        # starts, so a foreground (--wait) or queued-again job keeps it too.
        records.write(folder(job_id) / "quiet.json", {"seconds": float(quiet_s)})
    argv = [sys.executable, str(Path(__file__).resolve()), "_supervise", job_id, name, kind,
            ",".join(after), ",".join(needs), why or "", "1" if wait else "0", "--", *command]
    if wait:
        return supervise(job_id, name, kind, list(after), list(needs), why, True, command, log)
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
               "cwd": str(cwd or os.getcwd()),
               "env": dict(os.environ, JOBS_LOG=str(log or ""), JOBS_REPLACES=replaces or "",
                           JOBS_HOME=str(home()), JOBS_PROJECT=str(project()))}
    if host.WINDOWS:
        options["creationflags"] = 0x00000008 | 0x00000200      # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    subprocess.Popen(argv, **options)
    for _ in range(50):
        if (folder(job_id) / "process.json").exists():
            break
        time.sleep(0.1)
    return job_id


class Recorded:
    """A job whose process its parent starts itself, kept in the same
    records: the console, whose Stop must kill the very process holding the
    mount's port. The parent is the one writer of process.json; the child
    adopts the job (its env()). Never raises: the record is a help."""

    def __init__(self, name, command, kind="finite", why=None):
        self.id = new_id(name)
        self.dir = folder(self.id)
        self.log = None
        self.record = {"id": self.id, "name": name, "kind": kind, "own": False,
                       "command": redact(" ".join(map(str, command))), "host": _hostname(), "system": _system(),
                       "boot": boot_id(),
                       "supervisor": os.getpid(), "supervisor_start": started_at(os.getpid()),
                       "parent": os.environ.get("JOBS_JOB"), "after": [], "needs": [], "why": why,
                       "pid": None, "pid_start": None, "queued": time.time(), "started": None,
                       "phase": "running", "exit_code": None, "ended": None, "blocked": None,
                       "log": str(self.dir / "log.txt"), "session": session(), **stamp()}
        self.lines = 0
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.log = open(self.dir / "log.txt", "ab", buffering=0)
        except OSError:
            pass

    def env(self, base=None):
        return dict(base or os.environ, JOBS_JOB=self.id, JOBS_ADOPT=str(os.getpid()), PYTHONUNBUFFERED="1")

    def _put(self, **fields):
        self.record.update(fields)
        try:
            records.write(self.dir / "process.json", self.record, indent=None)
        except Exception:
            pass

    def started(self, pid):
        self._put(pid=pid, pid_start=started_at(pid), started=time.time())

    def line(self, text):
        try:
            if self.log:
                self.log.write((str(text).rstrip("\n") + "\n").encode("utf-8", "replace"))
                self.lines += 1
                if self.lines % 500 == 0:
                    cap(self.dir / "log.txt")     # this process is the log's one writer
        except OSError:
            pass

    def ended(self, code):
        self._put(phase="exited", exit_code=code, ended=time.time())
        try:
            if self.log:
                self.log.close()
        except OSError:
            pass


def supervise(job_id, name, kind, after, needs, why, wait, command, log_path=None):
    """The launcher's own process: the one writer of process.json. Waits
    for what the job is queued behind, starts it, keeps its log, records
    how it ended."""
    d = folder(job_id)
    d.mkdir(parents=True, exist_ok=True)
    record = {"id": job_id, "name": name, "kind": kind if kind in KINDS else "finite", "own": False,
              "command": redact(" ".join(command)), "host": _hostname(), "system": _system(), "boot": boot_id(),
              "supervisor": os.getpid(), "supervisor_start": started_at(os.getpid()),
              "parent": os.environ.get("JOBS_JOB"), "after": after, "needs": needs, "why": why or None,
              "pid": None, "pid_start": None, "queued": time.time(), "started": None,
              "phase": "queued", "exit_code": None, "ended": None, "blocked": None,
              "log": str(log_path or d / "log.txt"), "session": session(), "cwd": os.getcwd(), **stamp(),
              "replaces": os.environ.pop("JOBS_REPLACES", "") or None}
    log_path = Path(record["log"])

    def put(**fields):
        record.update(fields)
        try:
            records.write(d / "process.json", record, indent=None)
        except Exception:
            pass

    try:
        # The command in full, readable by this user only, for --requeue
        # after a restart (process.json keeps only the redacted words).
        records.write(d / "argv.json", {"argv": list(command)}, private=True)
    except Exception:
        pass
    put()

    def taken_off(_number, _frame):
        # ./ty jobs --stop on a job still queued: cancelled, not vanished.
        put(phase="cancelled", ended=time.time())
        raise SystemExit(0)
    try:
        signal.signal(signal.SIGTERM, taken_off)
    except (OSError, ValueError):
        pass
    env = dict(os.environ, PYTHONUNBUFFERED="1", JOBS_JOB=job_id, JOBS_ADOPT=str(os.getpid()),
               JOBS_HOME=str(home()), JOBS_PROJECT=str(project()))
    if command and Path(command[0]).name == "ssh" and len(command) > 2 and not command[-1].startswith("-"):
        # SSH does not carry the environment: the other computer's Python
        # would hold its output back, and the job here look stalled while
        # it worked (24 November 2026: clip12b, an hour "stalled" on the
        # desktop at 100% of four cores). The session goes too, so a job
        # started there is the same session's.
        owner = f" CLAUDE_CODE_SESSION_ID={session()}" if session() else ""
        command = [*command[:-1], f"export PYTHONUNBUFFERED=1{owner}; {command[-1]}"]
        if "-t" not in command and "-tt" not in command:
            # A terminal at the far end, so a stop (or a dropped link) hangs
            # the remote command up too: without one, a stopped job's
            # colour.py ran on for ten minutes on the desktop, sharing the GPU
            # with its replacement (24 November 2026). A remote job meant to
            # outlive its link runs under nohup (remote.py), which ignores it.
            command = [command[0], "-tt", *command[1:]]
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "ab", buffering=0)
    child = tree = None
    told = None
    while child is None:
        # Deciding and starting under one lock, the job running before the
        # lock is let go: two queued jobs never take one camera at once.
        # This computer's lock, not the project's: two projects never take
        # the one GPU at once.
        try:
            with machine_lock(wait_s=300):
                verdict = ready(job_id, after, needs, record["queued"])
                if isinstance(verdict, str):
                    put(phase="blocked", blocked=verdict, ended=time.time())
                    return 1
                if verdict is True:
                    exclusive_needs = [n for n in needs if n in exclusive()]
                    cpus = cpu_threads(needs)
                    mem = mem_gb(needs)
                    try:
                        # Reserved before it starts, under the lock, in the name of
                        # this launcher (alive as long as the workload): if the
                        # reservation cannot be kept, the job does not start.
                        reserve(job_id, name, exclusive_needs, os.getpid(), cpus, mem)
                        if cpus:
                            _touch(machine() / "cpu_last_start")
                        if mem:
                            _touch(machine() / "mem_last_start")
                    except OSError as problem:
                        put(phase="blocked", blocked=f"could not reserve {', '.join(exclusive_needs)}: {problem}",
                            ended=time.time())
                        return 1
                    try:
                        # The output always comes through here: this process is
                        # the log's one writer, so it can cap it safely. Its own
                        # process group (POSIX), so its workers are seen to the end.
                        if cpus:
                            # Its threads capped to what it reserved: numpy and the
                            # like take every core otherwise (26 November 2026: six
                            # jobs, each 40 s a window where one alone took 14).
                            env["JOBS_CPUS"] = str(cpus)
                            for var in THREAD_VARS:
                                if var not in os.environ:
                                    env[var] = str(cpus)
                        # No window of its own on Windows: the launcher has no console,
                        # so a console command (powershell, cmd, python) would open one
                        # on the desktop for as long as it ran (26 November 2026).
                        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, env=env,
                                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                 start_new_session=not host.WINDOWS,
                                                 creationflags=0x08000000 if host.WINDOWS else 0)   # CREATE_NO_WINDOW
                    except OSError as problem:
                        log.write(f"could not start: {problem}\n".encode())
                        put(phase="exited", exit_code=127, started=time.time(), ended=time.time())
                        unreserve(job_id)
                        return 127
                    if host.WINDOWS:
                        try:
                            tree = _windows_job_object(job_id, child)
                        except (OSError, AttributeError, ValueError):
                            tree = None     # stopped then by taskkill /T, as before job objects
                    put(phase="running", pid=child.pid, pid_start=started_at(child.pid), started=time.time())
                    try:
                        signal.signal(signal.SIGTERM, signal.SIG_DFL)
                    except (OSError, ValueError):
                        pass
        except OSError as problem:
            # The register busy, or a file of it read as it changed: asked again at the next poll. A launcher
            # that died here read as a job vanished, and blocked all that was queued behind it.
            if child is None and str(problem) != told:
                told = str(problem)
                log.write(f"still queued: {type(problem).__name__}: {problem}\n".encode())
        except Exception:
            if child is None:
                log.write(("the launcher failed while queued:\n" + traceback.format_exc()).encode())
                put(phase="exited", exit_code=70, ended=time.time())
                unreserve(job_id)
                return 70
        if child is None:
            time.sleep(QUEUE_EVERY_S)
    beating = threading.Event()

    def beat():
        while not beating.wait(RESERVE_BEAT_S):
            beat_reservation(job_id)
            _touch(folder(job_id) / "launcher_beat")
    _touch(folder(job_id) / "launcher_beat")
    threading.Thread(target=beat, daemon=True).start()
    if wait:
        # Run in the foreground (a timer, the console, a parent job): the
        # output goes to the log and on to whoever started it, and a stop
        # sent to this launcher goes on to the command, as if it were the
        # command itself (a schedule's step stopped by its runner).
        for sig in (signal.SIGTERM, signal.SIGINT, getattr(signal, "SIGHUP", None)):
            # One ignored already (nohup: a job on another computer that must
            # outlive its SSH connection) stays ignored.
            if sig is not None and signal.getsignal(sig) is not signal.SIG_IGN:
                try:
                    signal.signal(sig, lambda number, _frame: _signal_group(child, number, job_id))
                except (OSError, ValueError):
                    pass
    written = 0
    for line in child.stdout:
        log.write(line)
        written += len(line)
        if written > 1_000_000:
            written = 0
            cap(log_path)
        if wait:
            try:
                sys.stdout.buffer.write(line)
                sys.stdout.flush()
            except (OSError, ValueError):
                pass
    child.wait()
    cap(log_path)
    log.close()
    put(phase="exited", exit_code=child.returncode, ended=time.time())
    # A workload's workers may outlive the command that started them: its
    # reservation stands until the last of its process group has gone.
    if exclusive_needs and not host.WINDOWS:
        until = time.time() + 12 * 3600
        while _group_alive(child.pid) and time.time() < until:
            time.sleep(QUEUE_EVERY_S)
    beating.set()
    unreserve(job_id)
    return child.returncode


def _signal_group(child, number, job_id=None):
    """A stop sent to the launcher, on to the command and its workers."""
    try:
        if host.WINDOWS:
            _end_windows_tree(job_id, child.pid)
        else:
            os.killpg(child.pid, number)
    except OSError:
        pass


def _job_object_name(job_id):
    return f"Local\\cj-job-{job_id}"


def _windows_job_object(job_id, child):
    """The command and every process it starts, in one Windows job object that
    ends them all when its last handle closes (the launcher's, kept open for
    the job's life) or when cj stop terminates it by name. TerminateProcess on
    the command alone left a ProcessPoolExecutor's workers computing, holding
    19 of 30 threads for up to 7 hours (20 Dec 2026)."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.windll.kernel32
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    job = kernel.CreateJobObjectW(None, _job_object_name(job_id))
    if not job:
        return None

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Io(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount",
                    "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", Io), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))   # Extended limits
            and kernel.AssignProcessToJobObject(job, wintypes.HANDLE(int(child._handle)))):
        kernel.CloseHandle(job)
        return None
    return job


def _end_windows_tree(job_id, pid):
    """Every process of a job on Windows: its job object by name, or for a job
    started before there was one, the tree under its command (taskkill /T)."""
    import ctypes
    kernel = ctypes.windll.kernel32
    kernel.OpenJobObjectW.restype = ctypes.c_void_p
    job = kernel.OpenJobObjectW(0x0008, False, _job_object_name(job_id))    # JOB_OBJECT_TERMINATE
    if job:
        try:
            if kernel.TerminateJobObject(ctypes.c_void_p(job), 1):
                return
        finally:
            kernel.CloseHandle(ctypes.c_void_p(job))
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, timeout=30,
                   creationflags=0x08000000)


def _group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def remember_home():
    """This project's jobs folder, in the computer's list, for cj status --host."""
    try:
        homes = machine() / "homes"
        homes.mkdir(parents=True, exist_ok=True)
        import hashlib
        key = hashlib.sha1(str(home()).encode()).hexdigest()[:8]
        (homes / f"{project().name}-{key}").write_text(str(home()))
    except OSError:
        pass


def _wsl_distros():
    """The WSL distributions' names, from the registry (the //wsl.localhost
    share itself cannot be listed)."""
    import winreg
    names = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Lxss") as key:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(key, i)
                except OSError:
                    break
                with winreg.OpenKey(key, sub) as one:
                    names.append(winreg.QueryValueEx(one, "DistributionName")[0])
                i += 1
    except OSError:
        pass
    return names


def _reachable_home(text):
    """A jobs folder as the other system recorded it (native Windows or WSL),
    as this one reaches it: a drive path (C:...) is /mnt/c/... in WSL, and a
    /home/... path is reached through //wsl.localhost/DISTRO on Windows. One
    register serves both, so each sees the other's projects."""
    text = text.strip()
    back = chr(92)
    drive = re.match(r"^([A-Za-z]):(.*)$", text)
    if drive and not host.WINDOWS:
        rest = drive.group(2).replace(back, "/").lstrip("/")
        return Path(f"/mnt/{drive.group(1).lower()}") / rest
    if host.WINDOWS and text.startswith("/"):
        for distro in _wsl_distros():
            there = Path(f"//wsl.localhost/{distro}{text}")
            try:
                if there.exists():
                    return there
            except OSError:
                pass
    return Path(text)


def host_report(now=None):
    """Every project's jobs on this computer, counted: what runs, waits and
    is queued in each, and the resources reserved."""
    global _HOME
    now = now or time.time()
    saved, rows = _HOME, []
    try:
        for f in sorted((machine() / "homes").glob("*")):
            path = _reachable_home(f.read_text())
            if not path.exists():
                continue
            _HOME = path
            listing = look_all(now)
            counts = {}
            for j in listing:
                if j["phase"] in ("running", "waiting", "stalled", "queued", "blocked"):
                    counts[j["phase"]] = counts.get(j["phase"], 0) + 1
            if counts:
                rows.append({"project": f.name.rsplit("-", 1)[0], "home": str(path), "jobs": counts,
                             "names": [j["name"] for j in listing if j["phase"] in ("running", "waiting", "stalled")]})
    except OSError:
        pass
    finally:
        _HOME = saved
    return {"projects": rows, "held": machine_holds(), "cpu": machine_cpu(now), "computer": computer()}


def cap(path):
    """A log past its cap keeps its newer half (the cap is smaller when the
    disk is low: 2 November 2026 it filled)."""
    try:
        free = shutil.disk_usage(path.parent).free / 1e9
        limit = (LOG_CAP_LOW_MB if free < LOW_DISK_GB else LOG_CAP_MB) * 1e6
        size = path.stat().st_size
        if size <= limit:
            return
        with open(path, "r+b") as f:
            f.seek(size - int(limit / 2))
            kept = f.read()
            f.seek(0)
            f.write(b"(older lines dropped: the log was over its cap)\n" + kept)
            f.truncate()
    except OSError:
        pass


def find(word):
    """A job by its ID, or the newest job with that name."""
    if (folder(word) / "process.json").exists():
        return word
    # The name exactly: YYYYMMDD-HHMMSS-NAME-xxxxxx (on 24 November "keeper"
    # found "keeper-stop", and the videos queued behind the keeper waited on it).
    try:
        named = sorted((p.name for p in home().iterdir() if p.is_dir() and p.name[16:-7] == word), reverse=True)
    except OSError:
        return None
    return named[0] if named else None


def holds_now(listing=None):
    """{need: who holds it}: the project's own (its adapter's holders()) and
    the jobs that say they hold something or were started needing it."""
    held = dict(machine_holds())
    if settings().get("adapter") and adapter() is None:
        # Configured but not loaded: its resources are not known, so none is free.
        for resource in settings().get("resources", []):
            held.setdefault(resource, "unknown (the adapter would not load)")
    try:
        held.update(getattr(adapter(), "holders", dict)() or {})
    except Exception as problem:
        ADAPTER_STATE.update(state="unknown", why=f"holders() failed: {type(problem).__name__}: {problem}")
        # Not known is not free: each of the project's resources counts as held.
        for resource in getattr(adapter(), "RESOURCES", []):
            held.setdefault(resource, f"unknown (the adapter failed: {type(problem).__name__})")
    for j in listing if listing is not None else look_all():
        if j["phase"] in ("running", "waiting", "stalled"):
            # What it said it holds, and what it was started needing: a job
            # just started holds its resource before it takes it itself.
            released = set(j["progress"].get("released") or [])
            for h in (j.get("holds") or []) + [n for n in (j.get("needs") or []) if n in exclusive()
                                               and n not in released]:
                held.setdefault(h, f"job {j['name']}")
    return held


def after_ok(after):
    """True when every condition a job is queued behind holds, a reason when
    one never will, else None."""
    for condition in after:
        word, _, what = condition.partition(":")
        other = find(word)
        if other is None:
            return f"no job {word}"
        o = look(other)
        for _ in range(3):
            # Ended a moment ago, its launcher may be writing that down: what is said here is final, so it is looked at again
            # (28 December 2026: a half-second job was "vanished", and the build behind it was dropped).
            if o["phase"] != "vanished":
                break
            time.sleep(1)
            o = look(other)
        if o["phase"] == "vanished":
            # Lost with a restart and queued again (--requeue): its replacement
            # stands in for it, so a chain rebuilt job by job carries on.
            stand_in = replacement(other)
            if stand_in != other:
                o = look(stand_in)
        if what == "ended":
            if o["phase"] in ("done", "failed", "vanished", "blocked", "cancelled"):
                continue
            return None
        if what == "released":
            if o["phase"] == "done" or any(e["kind"] == "released" for e in o["events"]):
                continue
        elif what:
            if any(e["kind"] == "milestone" and e.get("name") == what for e in o["events"]):
                continue
        elif o["phase"] == "done":
            continue
        if o["phase"] in ("failed", "vanished", "blocked", "cancelled") or (o["phase"] == "done" and what):
            return f"{o['name']} {o['phase']} before {condition}"
        return None
    return True


def ready(job_id, after, needs, queued_at):
    """True when the job may start, a reason when it never will, else None."""
    waits = after_ok(after)
    if waits is not True:
        return waits
    if needs:
        listing = look_all()
        held = holds_now(listing)       # a running, waiting or stalled job keeps what it needs
        if any(n in held for n in needs if n in exclusive()):
            return None
        if cpu_threads(needs) and cpu_room(cpu_threads(needs)) is not True:
            return None
        if mem_gb(needs) and mem_room(mem_gb(needs)) is not True:
            return None
        # First come, first served among jobs queued for the same thing, of
        # those that could start now: one still waiting on its own
        # dependencies, or on another thing it needs (a camera in use), never
        # holds up a later one that could run.
        if any(j["phase"] == "queued" and j["id"] != job_id and (j.get("queued") or 0) < queued_at
               and set(j.get("needs") or []) & set(needs) & set(exclusive())
               and after_ok(j.get("after") or []) is True
               and not any(n in held for n in (j.get("needs") or []) if n in exclusive()) for j in listing):
            return None
    return True


def wanted(need):
    """Whether any queued job waits for `need` (a hold can end early for it)."""
    return any(j["phase"] == "queued" and need in (j.get("needs") or []) for j in look_all())


def owned(j, force=False):
    """A job this session may stop or queue again: its own or the house's;
    another session's only with --force (the person's say)."""
    sid = session()
    if force or j.get("session") in (None, sid):
        return
    if sid is None and not os.environ.get("CLAUDECODE"):
        return                  # the person at a terminal
    # An agent whose session is not known gets no more than any other session.
    raise SystemExit(f"{j['name']} is another session's job ({str(j.get('session'))[:8]}): "
                     "leave it to that session, or --force if the person says so")


def stop(word, force=False):
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    j = look(job_id)
    owned(j, force)
    if j["phase"] == "queued" and j.get("supervisor"):
        os.kill(int(j["supervisor"]), signal.SIGTERM)
        _cancelled(job_id)
        return f"{j['name']} taken off the queue"
    if j["phase"] == "vanished" and _cancelled(job_id, wait_s=0):
        return f"{j['name']} had lost its launcher while queued: marked cancelled"
    if j["phase"] not in ("running", "waiting", "stalled") or not j.get("pid"):
        return f"{j['name']} is {j['phase']}: nothing to stop"
    # The whole process group, the command and every worker it started: a
    # job's command leads its own session, and a pool's workers left running
    # after their parent had gone held 11 GB until killed by hand (6 Dec 2026).
    if host.WINDOWS:
        _end_windows_tree(job_id, int(j["pid"]))
    else:
        try:
            os.killpg(int(j["pid"]), signal.SIGTERM)
        except OSError:
            os.kill(int(j["pid"]), signal.SIGTERM)
    return f"{j['name']} told to stop (PID {j['pid']} and its workers); its own ending runs"


def _cancelled(job_id, wait_s=5):
    """Mark a queued job cancelled once its launcher is gone. On Windows
    os.kill is TerminateProcess, so the launcher's own handler never runs
    and its record would stay "queued" for good."""
    path = folder(job_id) / "process.json"
    until = time.time() + wait_s
    while True:
        p = _read(path, {}) or {}
        if p.get("phase") != "queued":
            return False
        if not running(p.get("supervisor"), p.get("supervisor_start"), p.get("boot")):
            break
        if time.time() >= until:
            return False
        time.sleep(0.2)
    p.update(phase="cancelled", ended=time.time())
    records.write(path, p, indent=None)
    return True


def prune(now=None):
    """Finished jobs' folders past their keep (30 days; routine 2), and
    never one with an event still open."""
    now = now or time.time()
    try:
        acked = _acked()
        for d in home().iterdir():
            if not d.is_dir():
                continue
            p = _read(d / "process.json", {}) or {}
            ended = p.get("ended") or (_mtime(d) if p.get("phase") not in ("queued", "running") else None)
            days = KEEP_DAYS.get(p.get("kind"), 30)
            if not ended or now - ended < days * 86400:
                continue
            j = look(d.name, now)
            if j["phase"] in ("queued", "running", "waiting", "stalled"):
                continue
            if any(e["id"] not in acked for e in wake_events(j, now)):
                continue
            shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


# ---------------------------------------------------------------- reading

def look(job_id, now=None):
    """One job as it stands: its records, its phase, and why."""
    now = now or time.time()
    d = folder(job_id)
    p = _read(d / "process.json", {}) or {}
    g = _read(d / "progress.json", {}) or {}
    events = _lines(d / "events.jsonl")
    log_path = Path(p.get("log") or d / "log.txt")
    beat, logged = _mtime(d / "heartbeat"), _mtime(log_path)
    j = {**p, "id": job_id, "name": p.get("name") or g.get("name") or job_id, "kind": g.get("kind") or p.get("kind", "finite"),
         "progress": g, "events": events, "holds": g.get("holds") or [], "heartbeat": beat,
         "last_output": max(filter(None, (logged, g.get("last_output"))), default=None),
         "last_progress": max(filter(None, (g.get("last_progress"), g.get("operation_since"))), default=None),
         "stall": None, "log": str(log_path), "quiet_s": (_read(d / "quiet.json", {}) or {}).get("seconds")}
    handed = _read(d / "owner.json")
    if handed:
        # Released or adopted: owner.json, not process.json, whose one writer is the launcher.
        j["session"], j["handed"] = handed.get("session"), bool(handed.get("handed"))
        j["handed_by"] = handed.get("by")
    phase = p.get("phase")
    other_alive, other = _launcher_alive(p, d, now)
    alive = other_alive if other else running(p.get("pid"), p.get("pid_start"), p.get("boot"))
    supervised = other_alive if other else running(p.get("supervisor"), p.get("supervisor_start"), p.get("boot"))
    j["system"] = p.get("system")
    if phase == "queued":
        phase = "queued" if supervised else "vanished"
    elif phase in ("blocked", "cancelled"):
        pass
    elif p.get("exit_code") is not None:
        failed = p["exit_code"] != 0 or str(g.get("result") or "").startswith("failed")
        phase = "failed" if failed else "done"
    elif phase == "running" and alive:
        phase = "waiting" if g.get("waiting") else "running"
    elif phase == "running" and p.get("own") and g.get("result") and not alive:
        phase = "failed" if str(g["result"]).startswith("failed") else "done"
    elif phase == "running" and not p.get("pid") and supervised:
        phase = "running"     # the launcher is starting it this moment
    else:
        phase = "vanished" if p or g else "unknown"
    j["phase"] = phase
    if phase == "running":
        j["stall"] = stalled(j, now)
        if j["stall"]:
            j["phase"] = "stalled"
    elif phase == "waiting":
        w = g["waiting"]
        if w.get("most_s") and now - w["since"] > w["most_s"]:
            j["stall"] = f"waiting {_ago(now - w['since'])}, longer than its {_ago(w['most_s'])}"
    return j


def stalled(j, now):
    """Why a live job has stopped making progress, or None."""
    g = j["progress"]
    if j["heartbeat"] and now - j["heartbeat"] > NOT_RESPONDING_S and (g or not j.get("pid")):
        return f"not responding: no heartbeat for {_ago(now - j['heartbeat'])}"
    if j["kind"] == "service":
        return None
    if g.get("deadline_s"):
        # The operation's own deadline, from when expect() began it: new
        # words or changing readings do not move it (a sensor wobbling round
        # its target without reaching it is alive, and still overdue).
        began = g.get("operation_since") or j.get("started") or now
        limit = g["deadline_s"] * DEADLINE_MARGIN[0] + DEADLINE_MARGIN[1]
        if now - began > limit:
            return f"\"{g.get('operation')}\" has taken {_ago(now - began)}, past its {_ago(g['deadline_s'])}"
    # Apart from any deadline: no output and no progress at all for QUIET_S,
    # or the quiet the job was started with (cj bg --quiet: a step known to
    # run that long without a line), so a quiet job does not wake its session.
    last = max(filter(None, (j["last_output"], j["last_progress"], j.get("started"))), default=now)
    if now - last > (j.get("quiet_s") or QUIET_S):
        return f"no output or progress for {_ago(now - last)}"
    return None


def look_all(now=None):
    try:
        names = sorted(p.name for p in home().iterdir() if p.is_dir())
    except OSError:
        return []
    return [look(n, now) for n in names]


def wake_events(j, now=None):
    """The events of one job that need the agent, each with a lasting ID."""
    now = now or time.time()
    out = [dict(e, name=j["name"]) for e in j["events"] if e.get("wake")]
    if j["phase"] in ("done", "failed", "vanished", "blocked"):
        if not (j["phase"] == "done" and (j["kind"] == "routine" or j.get("parent"))):
            result = j["progress"].get("result") or j.get("blocked") or _last_line(j["log"]) or ""
            words = {"done": "", "failed": f"exit {j.get('exit_code')}",
                     "vanished": "its process is gone and no ending was recorded"
                                 + (f" (a restart?); cj requeue {j['id']} queues it again"
                                    if (folder(j["id"]) / "argv.json").exists() else ""),
                     "blocked": "what it was queued behind will not happen"}[j["phase"]]
            out.append({"id": f"{j['id']}:end", "job": j["id"], "name": j["name"], "kind": j["phase"],
                        "words": "; ".join(w for w in (words, result) if w) or "finished", "wake": True,
                        "at": j.get("ended") or j["last_output"] or now})
    if j["stall"]:
        since = int(j["progress"].get("operation_since") or j["last_progress"] or j["last_output"] or 0)
        out.append({"id": f"{j['id']}:stall:{since}", "job": j["id"], "name": j["name"], "kind": "stalled",
                    "words": j["stall"], "wake": True, "at": now})
    return out


STANDING = "standing"     # busy_file's name for the project's own commitment, held for every session in it


def busy_file(sid):
    return home() / f"busy-{sid or 'owner'}.json"


def busy(sid=None):
    """The owner's ask for work until a time: as this session recorded it, else the project's standing one
    (`cj busy-until done WORDS --standing`), shown so a new session sees it; only a session's own makes it idle."""
    own = _read(busy_file(sid))
    return own if committed(own) else (_read(busy_file(STANDING)) or own)


def productive(listing):
    """Whether any of these jobs is getting work done: a finite or remote
    job running, or one queued behind a job that is running (the videos
    behind the keeper cooling). Waiting, stalled and blocked jobs are not
    work getting done, however much they hold."""
    running_ids = {j["id"] for j in listing if j["phase"] == "running"}
    if any(j["phase"] == "running" and j["kind"] in ("finite", "remote") for j in listing):
        return True
    return any(j["phase"] == "queued" and any(find(c.partition(":")[0]) in running_ids for c in j.get("after") or [])
               for j in listing)


def committed(b, now=None):
    """Whether a busy-until stands: until a time, or until done (ended
    only by `cj --busy-until off`)."""
    now = now or time.time()
    return bool(b) and (bool(b.get("done")) or now <= (b.get("until") or 0))


def until_words(b):
    return "until it is all done" if b.get("done") else f"until {_clock(b.get('until'))}"


def idle_event(listing, now=None, sid=None):
    """An idle event while the owner's busy-until that this session holds
    stands and none of its work is getting done. Only the session's own: the
    project's standing ask is shown to every session but makes none of them
    idle, since a project-wide ask is not every session's work (14 Dec 2026:
    Tradingbots' audit session, its round handed over, inherited the research
    ask and took up research for three hours)."""
    now = now or time.time()
    b = _read(busy_file(sid))
    if not committed(b, now):
        return None
    own = [j for j in listing if mine(j, sid, strict=True)]
    if productive(own):
        return None
    since = max([b.get("set", 0)] + [j.get("ended") or 0 for j in own])
    if now - since < IDLE_AFTER_S:
        return None
    # A live job that has gone quiet already has its own stall event: idle
    # is for nothing running at all, not a second alarm for the same quiet.
    if any(j["phase"] == "stalled" for j in own):
        return None
    stuck = [j for j in own if j["phase"] in ("waiting", "stalled", "queued", "blocked")]
    held = f"; {len(stuck)} job{'s' if len(stuck) != 1 else ''} waiting, stalled or queued, none moving" if stuck else ""
    return {"id": f"idle:{sid or 'owner'}:{int(since)}", "job": None, "name": "idle", "kind": "idle", "wake": True,
            "at": now, "condition": True,
            "words": f"no work getting done for {_ago(now - since)}{held}, and the owner asked for work "
                     f"{until_words(b)} ({b.get('why') or 'no reason given'})"}


def _acked():
    """The latest ack of each event, with how many times it has been acked:
    each ack of a condition still there doubles the wait before it reopens."""
    out = {}
    for a in _lines(home() / "acks.jsonl"):
        e = a.get("event")
        out[e] = dict(a, count=(out.get(e) or {}).get("count", 0) + 1)
    return out


def _condition(e, listing):
    """Whether an event's condition is still there (a job still waiting, still
    stalled; idle is judged afresh), so an ack has not resolved it."""
    if e["kind"] == "waiting":
        return any(j["id"] == e.get("job") and j["phase"] == "waiting" for j in listing)
    return e["kind"] in ("stalled", "idle")


def open_events(listing=None, now=None, sid=None, strict=False, acked_too=False):
    """The events that need this session (`strict`: only its own jobs').
    An acked waiting, stall or idle that is still there REOPEN_S after its
    ack is open again: an ack says what was done, not that it worked."""
    now = now or time.time()
    listing = look_all(now) if listing is None else listing
    acked = _acked()
    ours = [j for j in listing if mine(j, sid, strict)]
    out = []
    for e in [e for j in ours for e in wake_events(j, now)] + [i for i in [idle_event(listing, now, sid)] if i]:
        a = acked.get(e["id"])
        if a is None:
            out.append(e)
        elif _condition(e, listing) and now - a.get("at", now) > REOPEN_S * 2 ** (a.get("count", 1) - 1):
            # Reopened REOPEN_S after the first ack, then twice as long after
            # each ack after it (30, 60, 120 min...): counted by acks, since an
            # ack resets the time (25 November 2026: by the time alone, a
            # session acking each reminder still had one every 30 minutes).
            n = a.get("count", 1)
            out.append(dict(e, id=f"{e['id']}:still:{n}",
                            words=f"still, {_ago(now - a['at'])} after it was acked ({a.get('words')}): {e['words']}"))
        elif acked_too and _condition(e, listing):
            out.append(dict(e, acked=a.get("words")))
    # A timer's routine run that keeps failing is one event, its newest, not one every ten minutes.
    routine = {j["id"] for j in listing if j["kind"] == "routine"}
    newest = {}
    for e in out:
        if e.get("job") in routine:
            newest[e["name"]] = e
    out = [e for e in out if e.get("job") not in routine or newest.get(e["name"]) is e]
    return sorted(out, key=lambda e: e.get("at") or 0)


def canonical(event_id):
    """An event's lasting ID: a reopened one (ID:still:N) is the same event."""
    return event_id.split(":still:")[0]


def ack(event, words, sid=None):
    """What was done about an event; only one this session can see (its own
    jobs' and the house's), "all" being every one of those open."""
    if not words:
        raise SystemExit("say what was done about it: cj ack EVENT \"started the Moon video\"")
    seen = [e["id"] for e in open_events(sid=sid)]
    targets = seen if event == "all" else [event]
    if event != "all" and event not in seen:
        raise SystemExit(f"{event} is not an open event of this session's (cj status)")
    # Every session writes here: one at a time, under the file's lock.
    with records.locked(home() / "acks.jsonl"):
        for t in targets:
            _append(home() / "acks.jsonl", {"event": canonical(t), "words": words, "at": time.time(),
                                            "session": sid})
    return len(targets)


def requeue(word, force=False):
    """A job lost with a restart (or ended), queued again as it was asked:
    the same command, conditions and needs. A person's or the agent's
    choice, never done by itself: a command for the camera or the mount
    keeps every protection of its own."""
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    owned(look(job_id), force)
    p = _read(folder(job_id) / "process.json", {}) or {}
    argv = (_read(folder(job_id) / "argv.json", {}) or {}).get("argv")
    if not argv:
        raise SystemExit(f"{word}: its command was not kept, so it cannot be queued again")
    return launch(p.get("name") or word, argv, p.get("after") or [], p.get("needs") or [], p.get("kind", "finite"),
                  p.get("why"), cwd=p.get("cwd"), log=p.get("log") if p.get("log", "").endswith("patrol.log") else None,
                  replaces=job_id, quiet_s=(_read(folder(job_id) / "quiet.json", {}) or {}).get("seconds"))


LIVE = ("running", "waiting", "stalled", "queued")
ENDED = ("done", "failed", "vanished", "blocked", "cancelled")


def _hand(job_id, sid, handed, by):
    records.write(folder(job_id) / "owner.json", {"session": sid, "handed": handed, "by": by,
                                                   "at": time.time()}, indent=None)


def _uncommitted():
    """The project's files git has not got: changed, staged or untracked."""
    try:
        out = subprocess.run(["git", "-C", str(project()), "status", "--porcelain"], capture_output=True,
                             text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return [ln for ln in out.stdout.splitlines() if ln.strip()] if out.returncode == 0 else None


def leftovers(sid=None, now=None):
    """What a session still holds or has left behind, for `cj close`: its jobs
    still going, its open events, its own commitment, jobs released for anyone
    to take, other sessions' ended jobs whose events nobody answered, and the
    project's uncommitted files. A tidy-up is done when this is empty or each
    item has a named owner (26 Dec 2026: a session handed the telescope over
    and reported itself tidy while the mount's services were still its own)."""
    now = now or time.time()
    listing = look_all(now)
    acked = _acked()
    own = [j for j in listing if mine(j, sid, strict=True)] if sid else []
    released = [j for j in listing if j.get("handed") and j.get("session") is None
                and (j["phase"] in LIVE or any(e["id"] not in acked for e in wake_events(j, now)))]
    stranded = [j for j in listing if sid and j.get("session") not in (None, sid) and j["phase"] in ENDED
                and any(e["id"] not in acked for e in wake_events(j, now))]
    b = _read(busy_file(sid)) if sid else None
    return {"session": sid,
            "running": [{"id": j["id"], "name": j["name"], "phase": j["phase"]} for j in own if j["phase"] in LIVE],
            "open_events": [{"id": e["id"], "name": e["name"], "words": e["words"]}
                            for e in open_events(listing, now, sid, strict=True)
                            if e["kind"] != "idle"] if sid else [],
            "commitment": b.get("why") if b and committed(b, now) else None,
            "handed_over": [{"id": j["id"], "name": j["name"], "phase": j["phase"]} for j in released],
            "stranded": [{"id": j["id"], "name": j["name"], "phase": j["phase"],
                          "session": str(j.get("session"))[:8]} for j in stranded],
            "uncommitted": _uncommitted()}


def close_text(r):
    parts = []
    if r["session"] is None:
        parts.append("No session is known for this command, so only the project's own leftovers are listed.")
    sections = [("Still this session's, going (stop it, or cj handover it to the session taking over)",
                 [f"{j['name']} ({j['id']}) {j['phase']}" for j in r["running"]]),
                ("Open events of this session's (act on each, then cj ack)",
                 [f"{e['id']}  {e['words']}" for e in r["open_events"]]),
                ("Handed over, for another session to take (cj adopt)",
                 [f"{j['name']} ({j['id']}) {j['phase']}" for j in r["handed_over"]]),
                ("Other sessions' ended jobs with events nobody answered (cj adopt, then act and ack)",
                 [f"{j['name']} ({j['id']}) {j['phase']}, session {j['session']}" for j in r["stranded"]]),
                ("Uncommitted in the project (commit it, or find whose it is and get it closed)",
                 r["uncommitted"] or [])]
    if r["commitment"]:
        sections.append(("This session's commitment (cj busy-until off WORDS once it is met or handed on)",
                         [r["commitment"]]))
    count = 0
    for title, rows in sections:
        if rows:
            count += len(rows)
            parts.append(f"{title}:\n" + "\n".join(f"  {row}" for row in rows))
    if r["uncommitted"] is None:
        parts.append("Uncommitted files: git could not be asked, so this is not known.")
    parts.append(f"{count} left: not tidy until each is done or has a named owner." if count
                 else "Nothing left: nothing running, owed or uncommitted.")
    return "\n\n".join(parts), count


def handover(word, sid):
    """Give this session's jobs up for the session taking over (cj adopt):
    nothing is stopped, only who answers for them changes."""
    if word == "all" and not sid:
        # With no session every job counts as this one's (mine()), so "all" would hand over every session's.
        raise SystemExit("cj handover all needs the session handing over (CLAUDE_CODE_SESSION_ID); name each job")
    listing = look_all()
    acked = _acked()
    if word == "all":
        targets = [j for j in listing if mine(j, sid, strict=True)
                   and (j["phase"] in LIVE or any(e["id"] not in acked for e in wake_events(j)))]
    else:
        job_id = find(word)
        if not job_id:
            raise SystemExit(f"no job {word}")
        j = look(job_id)
        owned(j)
        targets = [j]
    for j in targets:
        owned(j)
        _hand(j["id"], None, True, sid)
    return [j["name"] for j in targets]


def adopt(word, sid, force=False, source=None):
    """Take jobs over: ones handed over (cj handover), another session's ended
    jobs (nothing runs, only events wait), or with --force (the person's say)
    another session's jobs still going. With `source` (a session id or its
    start), "all" takes only what that session handed over: two sessions of one
    project resuming at once otherwise take each other's (27 December 2026)."""
    if not sid:
        raise SystemExit("cj adopt needs the session taking over (CLAUDE_CODE_SESSION_ID)")
    listing = look_all()
    acked = _acked()

    def free(j):
        return j.get("handed") and j.get("session") is None or j["phase"] in ENDED

    if word == "all" and source:
        targets = [j for j in listing if j.get("handed") and j.get("session") is None
                   and str(j.get("handed_by") or "").startswith(source)]
    elif word == "all":
        targets = [j for j in listing if j.get("session") != sid
                   and (j.get("handed") and j.get("session") is None
                        or j.get("session") is not None and j["phase"] in ENDED
                        and any(e["id"] not in acked for e in wake_events(j)))]
    else:
        job_id = find(word)
        if not job_id:
            raise SystemExit(f"no job {word}")
        j = look(job_id)
        if j.get("session") not in (None, sid) and not free(j) and not force:
            raise SystemExit(f"{j['name']} is another session's job and still {j['phase']}: its session hands "
                             "it over (cj handover), or --force if the person says so")
        targets = [j]
    for j in targets:
        _hand(j["id"], sid, False, sid)
    return [j["name"] for j in targets]


def replacement(job_id):
    """The job queued again in place of one lost (--requeue), newest first,
    followed to the end of the chain."""
    seen = set()
    while job_id not in seen:
        seen.add(job_id)
        later = sorted((d.name for d in home().iterdir() if d.is_dir()
                        and (_read(d / "process.json", {}) or {}).get("replaces") == job_id), reverse=True)
        if not later:
            return job_id
        job_id = later[0]
    return job_id


def _last_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 4000))
            lines = [ln for ln in f.read().decode("utf-8", "replace").splitlines() if ln.strip()]
        return lines[-1].strip()[:200] if lines else None
    except OSError:
        return None


def _ago(seconds):
    seconds = max(0, round(seconds))
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 5400:
        return f"{round(seconds / 60)} min"
    return f"{seconds / 3600:.1f} h"


def _clock(t):
    return time.strftime("%H:%M UT", time.gmtime(t)) if t else "?"


# ---------------------------------------------------------------- the report

def computer():
    out = {}
    try:
        c = machine_cpu()
        out["cpu_reserved"], out["cpu_budget"] = c["reserved"], c["budget"]
    except Exception:
        pass
    try:
        out["load"] = round(os.getloadavg()[0], 1)
        out["cores"] = os.cpu_count()
    except (OSError, AttributeError):
        pass
    try:
        info = {ln.split(":")[0]: int(ln.split()[1]) / 2 ** 20 for ln in open("/proc/meminfo")}
        out["memory_free_gb"], out["memory_gb"] = round(info["MemAvailable"], 1), round(info["MemTotal"], 1)
    except (OSError, KeyError, ValueError):
        pass
    try:
        out["disk_free_gb"] = round(shutil.disk_usage(home() if home().exists() else project()).free / 1e9, 1)
    except OSError:
        pass
    tool = shutil.which("nvidia-smi")
    if tool:
        try:
            got = subprocess.run([tool, "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW).stdout.split(",")
            out["gpu_pct"], out["gpu_mem_mb"] = float(got[0]), float(got[1])
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass
    return out


def underused(c, b, now=None):
    """While the owner's busy-until stands: the CPU or GPU mostly idle, said
    so the session can queue more. A note, not a scheduler: what runs where
    is the session's (and desktopqueue's) to decide."""
    now = now or time.time()
    if not committed(b, now):
        return []
    out = []
    if c.get("load") is not None and c.get("cores") and c["load"] < 0.25 * c["cores"]:
        out.append(f"CPU: load {c['load']} on {c['cores']} cores")
    if c.get("gpu_pct") is not None and c["gpu_pct"] < 10:
        out.append(f"GPU: {c['gpu_pct']:.0f}%")
    return out


def project_lines(held):
    """The adapter's own lines for the report (a camera's temperature)."""
    try:
        return list(getattr(adapter(), "report_lines", lambda h: [])(held) or [])
    except Exception:
        return []


def report(now=None, sid=None):
    """The progress report for one session: its own jobs and the house's,
    its events and its busy-until; the computer and the project's resources,
    which every session shares; and how many jobs other sessions have going."""
    now = now or time.time()
    everything = look_all(now)
    held = holds_now(everything)
    listing = [j for j in everything if mine(j, sid)]
    others = [j for j in everything if not mine(j, sid) and j["phase"] in ("running", "stalled", "waiting", "queued")]

    def brief(j):
        g = j["progress"]
        return {"id": j["id"], "name": j["name"], "kind": j["kind"], "phase": j["phase"],
                "step": g.get("step"), "of": g.get("of"), "text": g.get("text") or None,
                "operation": g.get("operation"), "deadline_s": g.get("deadline_s"), "reading": g.get("reading"),
                "waiting": g.get("waiting"), "holds": j["holds"], "stall": j["stall"],
                "last_line": _last_line(j["log"]),
                "last_output_s": round(now - j["last_output"]) if j["last_output"] else None,
                "expect_end": g.get("expect_end"), "started": j.get("started"), "ended": j.get("ended"),
                "after": j.get("after") or [], "needs": j.get("needs") or [], "blocked": j.get("blocked"),
                "result": g.get("result"), "log": j["log"]}

    active = [brief(j) for j in listing if j["phase"] in ("running", "stalled", "waiting", "queued", "blocked")
              and not (j["phase"] == "blocked" and (j.get("ended") or 0) < now - 86400)]
    recent = [brief(j) for j in listing if j["phase"] in ("done", "failed", "vanished")
              and not (j["kind"] == "routine" and j["phase"] == "done")
              and (j.get("ended") or j["last_output"] or 0) > now - 12 * 3600]
    events = open_events(everything, now, sid, acked_too=True)
    return {"open_events": [{k: e.get(k) for k in ("id", "name", "kind", "words", "at", "ask")}
                            for e in events if "acked" not in e],
            "acked_unresolved": [{"id": e["id"], "name": e["name"], "kind": e["kind"], "words": e["words"],
                                  "acked": e["acked"]} for e in events if "acked" in e],
            "other_sessions": len(others),
            "jobs": active, "recent": recent, "computer": computer(),
            "held": held, "project_lines": project_lines(held), "adapter": dict(ADAPTER_STATE),
            "busy_until": busy(sid), "underused": underused(computer(), _read(busy_file(sid)), now),
            "unarmed": (len(active_own(everything, sid)) if sid and active_own(everything, sid)
                        and not armed(sid, now) else 0)}


def text(r, now=None):
    now = now or time.time()
    lines = []
    if r["open_events"]:
        lines.append("Needs the agent (ack each: cj ack EVENT \"what was done\"):")
        for e in r["open_events"]:
            ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
            lines.append(f"  ! {_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask}  [{e['id']}]")
    for e in r.get("acked_unresolved") or []:
        lines.append(f"  acked, not resolved: {e['name']} {e['kind']}: {e['words'][:100]} (acked: {e['acked']})")
    groups = (("running", ("running", "stalled")), ("waiting", ("waiting", "blocked")), ("queued", ("queued",)))
    for title, phases in groups:
        rows = [j for j in r["jobs"] if j["phase"] in phases]
        if not rows:
            continue
        lines.append(f"{title.capitalize()}:")
        for j in rows:
            bits = [f"  {j['name']} ({j['phase']})"]
            if j["step"] is not None:
                bits.append(f"step {j['step']} of {j['of']}" + (f" {j['text']}" if j["text"] else ""))
            if j["operation"]:
                bits.append(j["operation"] + (f" (up to {_ago(j['deadline_s'])})" if j["deadline_s"] else ""))
            if j["reading"]:
                bits.append(j["reading"])
            if j["stall"]:
                bits.append(f"STALLED: {j['stall']}")
            if j["waiting"]:
                w = j["waiting"]
                bits.append(f"waiting {_ago(now - w['since'])}: {w['why']}" + (f"; ends with {w['ask']}" if w.get("ask") else ""))
            if j["holds"]:
                bits.append(f"holds {', '.join(j['holds'])}")
            if j["phase"] == "queued":
                bits.append("after " + ", ".join(j["after"]) if j["after"] else "")
                bits.append("needs " + ", ".join(j["needs"]) if j["needs"] else "")
            if j["blocked"]:
                bits.append(j["blocked"])
            if j["expect_end"]:
                bits.append(f"ends about {_clock(j['expect_end'])}")
            if j["last_line"] and j["phase"] != "queued":
                bits.append(f"last line {_ago(j['last_output_s'] or 0)} ago: {j['last_line'][:120]}")
            lines.append(" · ".join(b for b in bits if b))
    if r["recent"]:
        lines.append("Finished in the last 12 h:")
        for j in r["recent"]:
            said = (j["result"] or j["last_line"] or "")[:150]
            when = j["ended"] or (now - j["last_output_s"] if j["last_output_s"] is not None else None)
            lines.append(f"  {j['name']} {j['phase']} at {_clock(when)}" + (f": {said}" if said else ""))
    c = r["computer"]
    if c:
        parts = []
        if "load" in c:
            parts.append(f"load {c['load']} on {c['cores']} cores")
        if "cpu_reserved" in c:
            parts.append(f"{c['cpu_reserved']} of {c['cpu_budget']} threads reserved")
        if "memory_free_gb" in c:
            parts.append(f"memory {c['memory_free_gb']} of {c['memory_gb']} GB free")
        if "disk_free_gb" in c:
            parts.append(f"disk {c['disk_free_gb']} GB free")
        if "gpu_pct" in c:
            parts.append(f"GPU {c['gpu_pct']:.0f}%")
        lines.append("Computer: " + ", ".join(parts))
    a = r.get("adapter") or {}
    if a.get("state") in ("failed to load", "unknown"):
        lines.append(f"ADAPTER {a['state'].upper()}: {a.get('why')}; its resources count as held")
    lines.extend(r.get("project_lines") or [])
    if r.get("held") and not r.get("project_lines"):
        lines.append("Held: " + "; ".join(f"{k} by {v}" for k, v in r["held"].items()))
    b = r["busy_until"]
    if committed(b, now) and b.get("session") == STANDING:
        lines.append(f"The project's standing ask, held by the session whose work it is (it takes it with "
                     f"`cj busy-until done WORDS --standing`): {b.get('why')}")
    elif committed(b, now):
        lines.append(f"Busy {until_words(b)}: {b.get('why')}")
    if r.get("unarmed"):
        lines.append(f"NOTHING ARMED to wake this session for its {r['unarmed']} job(s) going: run "
                     f"`cj --wait-event` in the background (or a Monitor on `cj --watch`)")
    for word in r.get("underused") or []:
        lines.append(f"Underused: {word}")
    if r.get("other_sessions"):
        lines.append(f"Other sessions have {r['other_sessions']} job{'s' if r['other_sessions'] != 1 else ''} "
                     "going (cj status --all).")
    if not r["jobs"] and not r["open_events"]:
        lines.insert(0, "No job of this session's running, waiting or queued.")
    return "\n".join(lines)


TERMINAL = ("done", "failed", "vanished", "blocked", "cancelled")


def _code_stamp():
    try:
        return Path(__file__).resolve().stat().st_mtime
    except OSError:
        return None


def _code_changed(stamp, what):
    """True, said, when this file has changed since the waiter started: an
    old one goes on running the old code and may misread new records (24
    November 2026: a watch from before "until done" raised on every pass).
    Its ending wakes the session, which starts it again on the new code."""
    if stamp is None or _code_stamp() == stamp:
        return False
    if not host.WINDOWS:
        # Start again on the new code in the same process, so the session is not woken for nothing: each change
        # woke every waiting session, and each woken one repeated whatever it was waiting on (14 Dec 2026).
        os.execv(sys.executable, [sys.executable, os.path.abspath(sys.argv[0]), *sys.argv[1:]])
    print(f"jobs {what}: the job system's code has changed since this started: start it again "
          f"(cj {'--watch' if what == 'watch' else '--wait-event'})", flush=True)
    return True
WAITER_BEAT_S = 10


def _waiter(kind, sid):
    """Mark this process as something armed to wake the session (a
    --wait, --wait-event or --watch that the harness is tracking): a file
    with its process, beaten every WAITER_BEAT_S, gone when it ends."""
    folder = home() / "waiters"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{sid or 'owner'}-{os.getpid()}.json"
    record = {"session": sid, "kind": kind, "pid": os.getpid(), "start": started_at(os.getpid()), "boot": boot_id(),
              "since": time.time()}

    def beat():
        while True:
            try:
                records.write(f, dict(record, beat=time.time()), indent=None)
            except OSError:
                pass
            time.sleep(WAITER_BEAT_S)
    threading.Thread(target=beat, daemon=True).start()
    atexit.register(lambda: f.unlink(missing_ok=True))
    return f


def armed(sid, now=None):
    """Whether something tracked by the harness is waiting to wake this
    session: a --wait, --wait-event or --watch of its own still beating."""
    now = now or time.time()
    try:
        files = list((home() / "waiters").glob("*.json"))
    except OSError:
        return False
    for f in files:
        w = _read(f, {}) or {}
        if not running(w.get("pid"), w.get("start"), w.get("boot")) or now - (w.get("beat") or 0) > 3 * WAITER_BEAT_S:
            try:
                f.unlink()
            except OSError:
                pass
            continue
        if w.get("session") == sid:
            return True
    return False


def active_own(listing, sid):
    """This session's jobs still going (running, waiting, stalled, queued)."""
    return [j for j in listing if mine(j, sid, strict=True) and j["phase"] in ("running", "waiting", "stalled", "queued")]


def wait_job(word, every=5):
    """Block until the job has ended, by the reader's own phases (a finished
    job is "done": 24 November 2026, a waiter grepping for "exited" never
    ended on a success); print its ending; exit 0 only for done."""
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    _waiter("wait", session())
    while True:
        j = look(job_id)
        if j["phase"] in TERMINAL:
            said = j["progress"].get("result") or j.get("blocked") or _last_line(j["log"]) or ""
            print(f"{j['name']} {j['phase']}" + (f": {said}" if said else ""), flush=True)
            sys.exit(0 if j["phase"] == "done" else 1)
        time.sleep(every)


def wait_event(sid=None, every=10):
    """Block until an event needs this session, print it and exit: run in
    the background, its ending is what wakes the session. One open already
    is printed at once."""
    _waiter("wait-event", sid)
    stamp = _code_stamp()
    while True:
        if _code_changed(stamp, "wait-event"):
            return
        try:
            events = open_events(sid=sid)
        except Exception:
            events = []
        if events:
            for e in events:
                ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
                print(f"{_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask} [{e['id']}]", flush=True)
            return
        time.sleep(every)


def watch(every=15, sid=None):
    """One line per event that needs this session, the ones open now first;
    nothing else, ever. It counts as armed while it runs (a Monitor)."""
    _waiter("watch", sid)
    stamp = _code_stamp()
    shown = set()
    while True:
        if _code_changed(stamp, "watch"):
            return
        try:
            for e in open_events(sid=sid):
                if e["id"] in shown:
                    continue
                shown.add(e["id"])
                ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
                print(f"{_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask} [{e['id']}]", flush=True)
        except Exception as problem:     # the watch never ends on a bad record
            print(f"jobs watch: {type(problem).__name__}: {problem}", file=sys.stderr, flush=True)
        time.sleep(every)


def until_time(words, now=None):
    """HH:MM (UT, the next one) or a number of hours."""
    now = now or time.time()
    if ":" in words:
        import calendar
        hour, minute = (int(x) for x in words.split(":"))
        day = time.gmtime(now)
        t = calendar.timegm((day.tm_year, day.tm_mon, day.tm_mday, hour, minute, 0))
        return t + 86400 if t <= now else t
    return now + float(words) * 3600


def tail(word, count):
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    path = folder(job_id) / "log.txt"
    try:
        with open(path, "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 200 * count))
            print("\n".join(f.read().decode("utf-8", "replace").splitlines()[-count:]))
    except OSError:
        print(f"(no log yet: {path})")


def attach():
    """The job this process runs inside (JOBS_JOB), for cj's progress words
    from a script in any language. Its records written as the job's own."""
    job_id = os.environ.get("JOBS_JOB")
    if not job_id or not (folder(job_id) / "process.json").exists():
        raise SystemExit("not inside a job: run the script with cj run NAME -- COMMAND")
    j = Job.__new__(Job)
    j.id, j.dir, j.launched, j.parent = job_id, folder(job_id), True, None
    p = _read(j.dir / "process.json", {}) or {}
    j.name, j.kind = p.get("name", job_id), p.get("kind", "finite")
    j.count = len(_lines(j.dir / "events.jsonl"))
    j._lock = threading.Lock()
    now = time.time()
    j.progress = _read(j.dir / "progress.json", {}) or {"name": j.name, "kind": None, "steps": None, "step": None,
                                                         "of": None, "text": "", "operation": None,
                                                         "deadline_s": None, "operation_since": None,
                                                         "waiting": None, "holds": [], "reading": None,
                                                         "result": None, "last_progress": now,
                                                         "last_output": now, "started": now, "expect_end": None}
    j._shown, j._lazy_s, j._buffered, j._ended, j._beating = True, 0, [], False, None
    j._beat()
    # Keep beating while this process lives: one touch here would leave a script whose single step runs
    # longer than NOT_RESPONDING_S reported as not responding.
    j._beating = threading.Thread(target=j._heart, daemon=True)
    j._beating.start()
    return j


PROGRESS_WORDS = ("step", "expect", "reading", "milestone", "waiting", "resumed", "release", "result", "heartbeat")


def progress_word(argv):
    """cj step K [TEXT] [--of N] | expect SECONDS TEXT | reading TEXT |
    milestone TEXT [--name NAME] | waiting WHY [--ask WHAT] [--holds R,..] |
    resumed [TEXT] | release R.. | result TEXT | heartbeat"""
    word, rest = argv[0], argv[1:]
    ap = argparse.ArgumentParser(prog=f"cj {word}")
    j = attach()
    if word == "step":
        ap.add_argument("k", type=int)
        ap.add_argument("text", nargs="*")
        ap.add_argument("--of", type=int)
        a = ap.parse_args(rest)
        if a.of:
            j.progress["of"] = a.of
        j.step(a.k, " ".join(a.text))
    elif word == "expect":
        ap.add_argument("seconds", type=float)
        ap.add_argument("text", nargs="+")
        a = ap.parse_args(rest)
        j.expect(a.seconds, " ".join(a.text))
    elif word in ("reading", "result"):
        ap.add_argument("text", nargs="+")
        a = ap.parse_args(rest)
        getattr(j, word)(" ".join(a.text))
    elif word == "milestone":
        ap.add_argument("text", nargs="+")
        ap.add_argument("--name")
        a = ap.parse_args(rest)
        j.milestone(" ".join(a.text), name=a.name)
    elif word == "waiting":
        ap.add_argument("why", nargs="+")
        ap.add_argument("--ask")
        ap.add_argument("--holds", default="")
        a = ap.parse_args(rest)
        j.waiting(" ".join(a.why), ask=a.ask, holds=[h for h in a.holds.split(",") if h])
    elif word == "resumed":
        j.resumed(" ".join(rest))
    elif word == "release":
        j.release(*rest)
    # heartbeat: attach() has touched it


WORDS = {"status": [], "watch": ["--watch"], "ack": ["--ack"], "busy-until": ["--busy-until"],
         "stop": ["--stop"], "requeue": ["--requeue"], "state": ["--state"], "host": ["--host"],
         "wait": ["--wait"], "wait-event": ["--wait-event"], "close": ["--close"], "adopt": ["--adopt"],
         "handover": ["--handover"]}


def main():
    argv = sys.argv[1:]
    if argv[:1] and argv[0] in PROGRESS_WORDS:
        return progress_word(argv)
    if argv[:1] == ["--version"]:
        print(f"common jobs core {CORE}, records schema {SCHEMA}")
        return
    if argv[:1] == ["run"]:
        argv = ["bg"] + argv[1:]
    elif argv[:1] == ["tail"]:
        argv = [argv[1], "--tail", argv[2] if len(argv) > 2 else "20"] if len(argv) > 1 else ["--help"]
    elif argv[:1] and argv[0] in WORDS:
        argv = WORDS[argv[0]] + argv[1:]
    if argv[:1] == ["_supervise"]:
        cut = argv.index("--")
        job_id, name, kind, after, needs, why, wait = argv[1:cut]
        sys.exit(supervise(job_id, name, kind, [a for a in after.split(",") if a],
                           [n for n in needs.split(",") if n], why, wait == "1", argv[cut + 1:],
                           os.environ.pop("JOBS_LOG", "") or None))
    if argv[:1] == ["bg"]:
        cut = argv.index("--") if "--" in argv else len(argv)
        ap = argparse.ArgumentParser(prog="cj run", description="Start a command as a job.")
        ap.add_argument("name")
        ap.add_argument("--after", action="append", default=[],
                        help="JOB (done), JOB:ended (however it ended), JOB:released (it let go of what "
                             "it held), JOB:MILESTONE")
        ap.add_argument("--needs", default="", help=f"comma-separated: {', '.join(resources())}; cpu:N for "
                                                     f"N threads (cpu alone is {CPU_DEFAULT}); mem:N for N GB of the "
                                                     "Linux side's memory")
        ap.add_argument("--kind", default="finite", choices=KINDS)
        ap.add_argument("--why", help="what it is for (the person's ask)")
        ap.add_argument("--quiet", type=float, metavar="MINUTES",
                        help="how long a step may run without a line before it counts as stalled (default "
                             f"{QUIET_S // 60} min)")
        ap.add_argument("--wait", action="store_true", help="run in the foreground, its output passed on too")
        args = ap.parse_args(argv[1:cut])
        needs = [n for n in args.needs.split(",") if n]
        unknown = [n for n in needs if n not in resources() and not (n.startswith("cpu:") and n[4:].isdigit()
                                                                     and int(n[4:]) > 0)
                   and not (n.startswith("mem:") and n[4:].replace(".", "", 1).isdigit() and float(n[4:]) > 0)]
        if unknown:
            ap.error(f"unknown needs: {', '.join(unknown)} (this project's: {', '.join(resources())})")
        loose = scratch_code(argv[cut + 1:]) if os.environ.get("CLAUDECODE") else None
        if loose:
            # December 2026: a rule alone did not keep agents from running scratch scripts; a refusal did.
            raise SystemExit(f"cj run: {loose} is code the project does not keep. Write it as a script in the "
                             "project (tracked, reporting its steps through jobs.job), then run that.")
        result = launch(args.name, argv[cut + 1:], args.after, needs, args.kind, args.why, args.wait,
                        quiet_s=args.quiet * 60 if args.quiet else None)
        if args.wait:
            sys.exit(result)
        j = look(result)
        print(f"{result} {j['phase']}  log: {j['log']}")
        return
    ap = argparse.ArgumentParser(prog="cj", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="?", help="a job, for --tail")
    ap.add_argument("--tail", type=int)
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--wait", metavar="JOB", help="block until the job has ended (done, failed, vanished, blocked, "
                                                  "cancelled); exit 0 only for done")
    ap.add_argument("--wait-event", action="store_true",
                    help="block until an event needs this session, print it and exit: run it in the background "
                         "so its ending wakes the session")
    ap.add_argument("--ack", nargs=2, metavar=("EVENT", "WORDS"))
    ap.add_argument("--busy-until", nargs=2, metavar=("TIME", "WORDS"))
    ap.add_argument("--standing", action="store_true",
                    help="with busy-until: the project's own commitment, held for every session of it")
    ap.add_argument("--stop", metavar="JOB")
    ap.add_argument("--state", metavar="JOB", help="one job's phase and last line, as JSON")
    ap.add_argument("--requeue", metavar="JOB", help="queue a job lost with a restart again, as it was asked")
    ap.add_argument("--close", action="store_true",
                    help="what this session still holds or left behind: jobs going, open events, its commitment, "
                         "released and stranded jobs, uncommitted files; exit 1 while anything is left")
    ap.add_argument("--handover", metavar="JOB", help="JOB or all: give this session's jobs up for another to adopt")
    ap.add_argument("--adopt", metavar="JOB", help="JOB or all: take over handed-over jobs and other sessions' ended "
                                                   "ones (still-going ones of another session need --force)")
    ap.add_argument("--from", dest="source", metavar="SESSION",
                    help="with --adopt all: only the jobs that SESSION (its id, or the start of it) handed over")
    ap.add_argument("--all", action="store_true", help="every session's jobs and events in this project")
    ap.add_argument("--host", action="store_true", help="every project's jobs on this computer, counted, and what is reserved")
    ap.add_argument("--force", action="store_true", help="with --stop or --requeue: another session's job, on the person's say")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sid = None if args.all else session()
    if args.host:
        r = host_report()
        if args.json:
            print(json.dumps({"ok": True, "command": "jobs.host", "data": r}, indent=1, default=str))
            return
        for row in r["projects"]:
            counts = ", ".join(f"{v} {k}" for k, v in row["jobs"].items())
            print(f"{row['project']}: {counts}" + (f" ({', '.join(row['names'])})" if row["names"] else ""))
        print("Reserved: " + ("; ".join(f"{k} by {v}" for k, v in r["held"].items()) or "nothing"))
        c = r["cpu"]
        print(f"CPU: {c['reserved']} of {c['budget']} threads reserved"
              + (" (" + "; ".join(f"{b['project']} {b['name']} {b['cpus']} on {b['system']}" for b in c["by"]) + ")"
                 if c["by"] else ""))
        return
    if args.watch:
        return watch(sid=sid)
    if args.requeue:
        print(f"queued again as {requeue(args.requeue, args.force)}")
        return
    if args.ack:
        n = ack(*args.ack, sid=session())       # an ack is always this session's, --all or not
        print(f"{n} event{'s' if n != 1 else ''} marked dealt with")
        return
    if args.busy_until and args.standing:
        # The project's standing ask is recorded for every session to see, and held by the session recording it:
        # a later session whose work it is takes it the same way.
        if args.busy_until[0] != "off" and sid:
            home().mkdir(parents=True, exist_ok=True)
            records.write(busy_file(sid), {"until": None, "done": True, "why": args.busy_until[1],
                                           "set": time.time(), "session": sid})
        sid = STANDING
    if args.busy_until and args.busy_until[0] == "off":
        busy_file(sid).unlink(missing_ok=True)
        print("the commitment is ended: " + args.busy_until[1])
        return
    if args.busy_until and args.busy_until[0] == "done":
        home().mkdir(parents=True, exist_ok=True)
        records.write(busy_file(sid), {"until": None, "done": True, "why": args.busy_until[1], "set": time.time(),
                                       "session": sid})
        print("busy until it is all done: an idle event whenever no work is getting done, until "
              "cj --busy-until off WORDS")
        return
    if args.wait:
        return wait_job(args.wait)
    if args.wait_event:
        return wait_event(sid=session())
    if args.busy_until:
        until = until_time(args.busy_until[0])
        home().mkdir(parents=True, exist_ok=True)
        records.write(busy_file(sid), {"until": until, "why": args.busy_until[1], "set": time.time(), "session": sid})
        print(f"busy until {_clock(until)}: an idle event whenever no work is getting done before then")
        return
    if args.close:
        r = leftovers(session())
        if args.json:
            print(json.dumps({"ok": True, "command": "jobs.close", "data": r}, indent=1, default=str))
        words, count = close_text(r)
        if not args.json:
            print(words)
        return 1 if count else 0
    if args.handover:
        sid = session()
        names = handover(args.handover, sid)
        print(f"handed over, for another session to adopt: {', '.join(names) or 'nothing'}")
        if names and sid:
            print(f"the session taking over: cj adopt all --from {sid}")
        return
    if args.adopt:
        names = adopt(args.adopt, session(), args.force, args.source)
        print(f"now this session's: {', '.join(names) or 'nothing'}")
        return
    if args.stop:
        print(stop(args.stop, args.force))
        return
    if args.state:
        found = find(args.state)
        j = look(found) if found else {"phase": "unknown", "log": ""}
        print(json.dumps({"phase": j["phase"], "last_line": _last_line(j["log"]) if j["log"] else None}))
        return
    if args.name:
        return tail(args.name, args.tail or 20)
    if args.json:
        print(json.dumps({"ok": True, "command": "jobs", "data": report(sid=sid)}, indent=1, default=str))
        return
    print(text(report(sid=sid)))


if __name__ == "__main__":
    sys.exit(main())
