"""Asking a model, for every project's engine, under two limits shared by all of them:

- `claude -p` (the operator's subscription): no call once the newest reading of the subscription's week is at
  WEEKLY_STOP or over. The reading is the account's own (every project and chat), carried by each call's
  stream, so the newest one from any project is the one that counts. Calls go one at a time on the computer,
  every project's (a queue: the lock QUEUE), and each is checked inside it, after the one before brought its
  reading: the stop can be passed only by the one call that crosses it (and by the operator's own use, which no engine
  sees; 0.75 leaves a quarter of the week for that). The operator may raise it for the rest of one week (`python
  models.py raise-stop 0.9`): kept in STOP_FILE with the week's reset, after which WEEKLY_STOP holds again.
- the Anthropic API: a call's most possible cost is reserved under a lock before it is sent, and settled with
  its real cost after; no reservation is made that could take this calendar month's spend, every project's,
  settled and reserved, past the cap. A reservation never settled (a crash) stays counted at its full amount.

The log and the lock live in STATE: the job system's register folder for this computer, which WSL and native
Windows share (RESEARCH_STATE to move it), so a project whose engine runs on Windows counts against the same
cap as those in WSL.
"""
import contextlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

# A console program started with no window of its own: from a process without a
# console (cj's launcher on Windows) each one otherwise flashes a window on the desktop.
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW


def _state():
    given = os.environ.get("RESEARCH_STATE")
    if given:
        return Path(given)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "jobs"))
    try:
        import jobs
        return jobs.machine() / "research"
    except Exception:       # the job system cannot say: this system's own state folder
        return Path.home() / ".local" / "state" / "common-jobs" / "research"


ONLY_RESEARCH = "This stops research calls only: the project's own work goes on from its own plan."


class Refused(Exception):
    """A call not made: a stop or cap would be passed, or the reading needed to keep one is missing."""


STATE = _state()
CALLS = STATE / "calls.jsonl"
LOCK = STATE / "lock.d"
QUEUE = STATE / "claude-queue.lock.d"     # one `claude -p` call at a time, every project's
QUEUE_WAIT_S = 4 * 3600
BLANK = STATE / "blank"     # `claude -p` runs here, away from any project's memory and notes
LEASE_S = 120           # a lock whose holder has not renewed it for this long is taken as abandoned
RENEW_S = 20
WEEKLY_STOP = 0.75
STOP_FILE = STATE / "weekly-stop.json"     # a stop the operator set for the rest of one week: {"stop", "until", "set"}
MONTHLY_CAP_USD = 100.0
PAUSE_FILE = STATE / "pause.json"   # research paused from the hub: {"projects": ["*"] or names, "why", "by", "utc"}
PRICES = {     # $ a million tokens: input, output, cache read, cache write (5 minutes); November 2026
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}
DEFAULT_MODEL = "claude-opus-5-5"
MAX_TOKENS = 64000
CRITIC_TOOLS = "WebSearch,WebFetch"     # the critic may look for prior art


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _lease_age(lock):
    """Seconds since the lock was made or last renewed by its holder."""
    times = [lock.stat().st_mtime]
    owner = lock / "owner"
    if owner.exists():
        times.append(owner.stat().st_mtime)
    return time.time() - max(times)


@contextlib.contextmanager
def locked(lock=None, wait_s=60):
    """One process at a time, on WSL and Windows alike: a folder made with mkdir (as the job system's register),
    holding its owner's token. The holder renews it every RENEW_S while it holds it, however long that is (a run
    of hours, a model call); one not renewed for LEASE_S was left by a process that died, and is broken. Only its
    owner removes it."""
    lock = Path(lock or LOCK)
    lock.parent.mkdir(parents=True, exist_ok=True)
    token = f"{socket.gethostname()} {os.getpid()} {secrets.token_hex(6)}"
    until = time.time() + wait_s
    while True:
        try:
            os.mkdir(lock)
            (lock / "owner").write_text(token, encoding="utf-8")
            break
        except FileExistsError:
            try:
                if _lease_age(lock) > LEASE_S:
                    gone = lock.with_name(f"{lock.name}.abandoned.{secrets.token_hex(4)}")
                    os.rename(lock, gone)       # atomic: of two that find it abandoned, one breaks it
                    shutil.rmtree(gone, ignore_errors=True)
                    continue
            except OSError:
                pass
            if time.time() > until:
                held = ""
                try:
                    held = f" by {(lock / 'owner').read_text(encoding='utf-8')}"
                except OSError:
                    pass
                raise Refused(f"the lock {lock} is held{held}") from None
            time.sleep(0.05)
    stop = threading.Event()

    def renew():
        while not stop.wait(RENEW_S):
            try:
                if (lock / "owner").read_text(encoding="utf-8") == token:
                    os.utime(lock / "owner")
            except OSError:
                pass
    keeper = threading.Thread(target=renew, daemon=True)
    keeper.start()
    try:
        yield
    finally:
        stop.set()
        keeper.join()
        try:
            if (lock / "owner").read_text(encoding="utf-8") == token:
                (lock / "owner").unlink()
                os.rmdir(lock)
        except OSError:
            pass


def append(path, row):
    """A line added to a file other processes add to as well, under the lock."""
    path = Path(path)
    with locked(path.with_name(path.name + ".lock.d")):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


def _rows():
    if not CALLS.exists():
        return []
    return [json.loads(x) for x in CALLS.read_text(encoding="utf-8").splitlines() if x.strip()]


def _log(row):
    CALLS.parent.mkdir(parents=True, exist_ok=True)
    with open(CALLS, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def _logged(row):
    with locked():
        _log(row)


def weekly_reading(rows=None):
    """(share used, resets at) from the newest claude call that carried one, None if its week has ended."""
    for c in reversed(_rows() if rows is None else rows):
        w = c.get("seven_day")
        if c.get("generator") == "claude" and w:
            return (w["utilization"], w["resetsAt"]) if w["resetsAt"] > time.time() else None
    return None


def weekly_stop(now=None):
    """The stop in force: one the operator set for this week (until the week's reset), else WEEKLY_STOP."""
    try:
        got = json.loads(STOP_FILE.read_text(encoding="utf-8"))
        if (now or time.time()) < float(got["until"]):
            return float(got["stop"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return WEEKLY_STOP


def raise_stop(stop):
    """The operator's word only: the stop for the rest of the current week, back to WEEKLY_STOP at its reset."""
    if not WEEKLY_STOP <= stop < 1:
        raise ValueError(f"a stop from {WEEKLY_STOP} to under 1, not {stop}")
    with locked():
        last = weekly_reading(_rows())
    if not last:
        raise Refused("no reading of this week yet, so its reset is not known: make one call first")
    STATE.mkdir(parents=True, exist_ok=True)
    STOP_FILE.write_text(json.dumps({"stop": stop, "until": last[1], "set": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                          time.gmtime())}),
                         encoding="utf-8")
    return last[1]


def _brought_nothing(c):
    """A claude call that failed with no usage reading and no cost: refused before any work. Rows from before the
    "failed" field count as failed when they carry no windows at all."""
    failed = c["failed"] if "failed" in c else not c.get("windows")
    return failed and not c.get("seven_day") and not c.get("cost_usd")


def weekly_ok(stop=None):
    """Refused when the newest reading is at or over `stop` (the one in force by default), or the newest claude
    call brought none (then the stop cannot be kept). The first call of all may go: it brings the first reading."""
    stop = weekly_stop() if stop is None else stop
    with locked():
        rows = _rows()
    # A call refused before any work (a failed sign-in, 27 Dec 2026) brought nothing back and spent nothing, so it
    # says nothing about the week: skipped, or one such row would refuse every later call of every project.
    last_call = next((c for c in reversed(rows) if c.get("generator") == "claude" and not _brought_nothing(c)), None)
    if last_call is not None and not last_call.get("seven_day"):
        raise Refused(f"the last claude call brought no weekly usage reading: the stop at {stop:.0%} cannot be kept")
    last = weekly_reading(rows)
    if last and last[0] >= stop:
        raise Refused(f"the subscription's week is {last[0]:.0%} used (stop at {stop:.0%}); it resets "
                      f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(last[1]))}. {ONLY_RESEARCH}")


def paused(project):
    """Why research calls for this project are paused, or None. The hub (hub/hub.py) writes the pause; a project
    named in it, or "*", makes no model call until it is lifted. Names compare without case (a domain's NAME)."""
    try:
        p = json.loads(PAUSE_FILE.read_text(encoding="utf-8"))
        names = {str(n).lower() for n in p["projects"]}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):    # unreadable: refuse rather than run
        return f"research is paused (the pause file {PAUSE_FILE} cannot be read)"
    if "*" in names or str(project).lower() in names:
        return f"research is paused ({p.get('why') or 'no reason given'}; {p.get('by') or 'the hub'}, {p.get('utc')})"
    return None


def set_pause(projects, why="", by=""):
    """Pause research calls for these projects ("*" for all), adding to any pause in force. Returns the names now
    paused."""
    with locked():
        try:
            p = json.loads(PAUSE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            p = {"projects": []}
        names = sorted({*p.get("projects", []), *projects})
        _write_pause({"projects": names, "why": why, "by": by, "utc": _now()})
        return names


def _write_pause(p):
    """Whole or not at all: a reader never sees half a file."""
    PAUSE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PAUSE_FILE.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(p), encoding="utf-8")
    os.replace(tmp, PAUSE_FILE)


def lift_pause(projects):
    """Lift the pause for these projects ("*" lifts it for all). Returns the names still paused."""
    with locked():
        try:
            p = json.loads(PAUSE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        drop = {str(n).lower() for n in projects}
        names = [] if "*" in drop else [n for n in p.get("projects", []) if str(n).lower() not in drop]
        if names:
            _write_pause({**p, "projects": names})
        else:
            PAUSE_FILE.unlink(missing_ok=True)
        return names


def _last_window(name):
    return next((c[name] for c in reversed(_rows()) if c.get("generator") == "claude" and c.get(name)), None)


def call_claude(text, project, model=None, stop=None, tools="", budget_usd=None, sleep=time.sleep):
    """One request through `claude -p`, in the computer's queue, checked against the stop inside it before it is
    sent and before each retry. A failure with the five-hour window used up waits (out of the queue) for it to
    reset, up to three tries."""
    for attempt in range(3):
        try:
            with locked(QUEUE, wait_s=QUEUE_WAIT_S):
                why = paused(project)
                if why:
                    raise Refused(f"{why}. {ONLY_RESEARCH}")
                weekly_ok(stop)
                return _claude_once(text, project, model, tools, budget_usd)
        except RuntimeError:
            five = _last_window("five_hour")
            if attempt == 2 or not five or five.get("status") == "allowed" and five["utilization"] < 0.98:
                raise
            wait = max(60.0, five["resetsAt"] - time.time() + 60)
            print(f"  the five-hour window is used up: waiting {wait / 60:.0f} min", flush=True)
            sleep(wait)


def _claude_once(text, project, model, tools, budget_usd):
    # --safe-mode: none of the machine's CLAUDE.md, plugins, hooks or output styles reach the answer (an
    # explanatory output style once put an Insight box in every proposal); the subscription's sign-in is kept.
    cmd = ["claude", "-p", "--safe-mode", "--tools", tools, "--no-session-persistence", "--output-format",
           "stream-json", "--verbose"]
    if tools:
        cmd += ["--allowedTools", tools]
    if model:
        cmd += ["--model", model]
    if budget_usd:
        cmd += ["--max-budget-usd", str(budget_usd)]
    BLANK.mkdir(parents=True, exist_ok=True)
    try:
        got = subprocess.run(cmd, input=text, capture_output=True, text=True, encoding="utf-8", timeout=1800,
                             cwd=BLANK, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:      # a failed call like any other: the run goes on to the next request
        raise RuntimeError("claude -p gave no answer in 30 minutes") from None
    reply, windows = {}, {}
    for line in got.stdout.splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("type") == "rate_limit_event":
            windows = m.get("rate_limit_info", {}).get("unifiedWindows") or windows
        elif m.get("type") == "result":
            reply = m
    _logged({"utc": _now(), "project": project, "generator": "claude", "model": model, "chars_in": len(text),
          "chars_out": len(reply.get("result") or ""), "cost_usd": reply.get("total_cost_usd"),
          "seven_day": windows.get("seven_day"), "five_hour": windows.get("five_hour"),
          # every window the account reports, not only the two the stop reads: a per-model allowance (Fable's,
          # say) shows here, so a planned use of it can be followed
          "windows": windows, "failed": bool(got.returncode or not reply or reply.get("is_error"))})
    if got.returncode or not reply or reply.get("is_error"):
        raise RuntimeError(f"claude -p failed: {(reply.get('result') or got.stderr)[-1000:]}")
    return reply.get("result", "")


def call_reserve_usd(text):
    """The most one request can cost before it is sent: every character a token at the dearest input price of any
    model (a server-side fallback may change the model), and MAX_TOKENS of output at the dearest output price."""
    i = max(max(p[0], p[3]) for p in PRICES.values())
    o = max(p[1] for p in PRICES.values())
    return (len(text) * i + MAX_TOKENS * o) / 1e6


def spent_this_month(rows=None):
    """Dollars this calendar month (UTC), every project's: settled calls at their cost, and reservations not yet
    settled at their full amount."""
    month = time.strftime("%Y-%m", time.gmtime())
    rows = [c for c in (_rows() if rows is None else rows) if c.get("utc", "").startswith(month)]
    settled = {c["settles"] for c in rows if c.get("settles")}
    return sum((c.get("cost_usd") or 0.0) for c in rows if c.get("settles")) + \
        sum(c["reserve_usd"] for c in rows if c.get("reserve_usd") and c["id"] not in settled)


def reserve(project, amount, cap=MONTHLY_CAP_USD):
    """The reservation's id, made under the lock only if the month's spend with it stays within the cap and the
    project's research is not paused."""
    with locked():
        why = paused(project)
        if why:
            raise Refused(f"{why}. {ONLY_RESEARCH}")
        spent = spent_this_month()
        if spent + amount > cap:
            raise Refused(f"${spent:.2f} spent or reserved this month and this request could cost ${amount:.2f}; "
                          f"the cap is ${cap:.2f}. {ONLY_RESEARCH}")
        rid = secrets.token_hex(8)
        _log({"utc": _now(), "project": project, "generator": "api", "id": rid, "reserve_usd": round(amount, 4)})
        return rid


def settle(rid, project, cost, **fields):
    _logged({"utc": _now(), "project": project, "generator": "api", "settles": rid, "cost_usd": round(cost, 4),
             **fields})


def cost_usd(model, usage):
    i, o, cr, cw = PRICES.get(model, PRICES[DEFAULT_MODEL])
    return (usage.input_tokens * i + usage.output_tokens * o + (usage.cache_read_input_tokens or 0) * cr +
            (usage.cache_creation_input_tokens or 0) * cw) / 1e6


def call_api(fixed, varying, project, model=None, cap=MONTHLY_CAP_USD, effort="high"):
    """One request on the Anthropic API: the stable part as a cached system prompt, the rest as the message.
    Its most possible cost is reserved first (refused if that would pass `cap`) and settled with the real cost.
    A call that fails leaves its reservation counted: what it cost is not known."""
    model = model or DEFAULT_MODEL
    rid = reserve(project, call_reserve_usd(fixed + varying), cap)
    import anthropic
    client = anthropic.Anthropic()
    with client.beta.messages.stream(
            model=model, max_tokens=MAX_TOKENS, output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=[{"type": "text", "text": fixed, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": varying}]) as stream:
        msg = stream.get_final_message()
    u = msg.usage
    settle(rid, project, cost_usd(msg.model, u), model=msg.model, stop_reason=msg.stop_reason,
           input_tokens=u.input_tokens, output_tokens=u.output_tokens, cache_read=u.cache_read_input_tokens,
           cache_write=u.cache_creation_input_tokens, request_id=msg._request_id)
    if msg.stop_reason == "refusal":
        return ""
    return "".join(b.text for b in msg.content if b.type == "text")


def other_model(model):
    """The model that is not this one, for an independent version or a critic."""
    return "claude-sonnet-5-5" if "opus" in (model or DEFAULT_MODEL) else "claude-opus-5-5"


if __name__ == "__main__":
    import sys as _sys
    if len(_sys.argv) == 3 and _sys.argv[1] == "raise-stop":
        try:
            until = raise_stop(float(_sys.argv[2]))
        except (ValueError, Refused) as err:
            _sys.exit(f"raise-stop: {err}")
        print(f"weekly stop {float(_sys.argv[2]):.0%} until {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(until))}, "
              f"then {WEEKLY_STOP:.0%}")
    else:
        r = weekly_reading()
        print(f"week {r[0]:.0%} used, resets {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(r[1]))}" if r
              else "no reading this week", f"; stop in force {weekly_stop():.0%}")
