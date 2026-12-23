"""Finds real questions and replies in the saved sessions, checks them, and keeps them in replies.json.
    python3 find.py search 'polar|focus'          questions or replies matching, one line each, with their REF
    python3 find.py show REF [REF ...]            the question and every message in reply, in full
    python3 find.py check REF [REF ...]           which figures in the reply are not in that session's command output
    python3 find.py add KEY REF [REF ...]         keep it as KEY; several REFs make one conversation
A REF is SESSION/TIME, such as dcb1f069/2026-12-05T18:42:02, as search prints it. The reply kept is the last
message; REF#0 takes the first, REF#1 the second. Reads the session folders in $PICTURE_SESSIONS (paths joined
by ":", globs allowed), by default every project's sessions on this machine."""
import os
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
SESSIONS = [Path(p) for g in os.environ.get("PICTURE_SESSIONS", str(Path.home() / ".claude/projects/*")).split(":")
            for p in sorted(Path("/").glob(str(Path(g).expanduser()).lstrip("/")))]



def clean(text):
    """What replies.json may hold, since it is committed: notes.REDACT's names, then e-mail addresses, home
    folders and key-like strings, each replaced by a bracketed word. Not a guarantee: read before committing."""
    from notes import REDACT
    if not REDACT:
        sys.exit("redact.json is missing or empty beside notes.py: names would not be replaced, so nothing is saved")
    for old, new in REDACT:
        text = text.replace(old, new)
    text = re.sub(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|\Z)", "[key]", text, flags=re.S)
    text = re.sub(r"(\w+://)[^\s/@]+@", r"\1[sign-in]@", text)   # user:password@
    text = re.sub(r"(\w+://)[^\s]+@", r"\1[sign-in]@", text)      # a password holding / or @: to the last @
    text = re.sub(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b|\b(sk-ant-|sk-|ghp_|gho_|ghs_|github_pat_|xox[abpr]-|apify_api_|apify_ui_)[\w-]{10,}", "[key]", text)
    text = re.sub(r"[A-Za-z0-9+/]{40,}={0,2}", "[key]", text)   # long base64 runs
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b", "[e-mail]", text)
    text = re.sub(r"(/home/|/Users/|/mnt/c/Users/|[A-Z]:\\Users\\)[^/\\\s]+", r"\1[user]", text)
    return re.sub(r"\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}\b", "[key]", text)

def files(session="*"):
    return sorted(f for d in SESSIONS for f in d.glob(f"{session}*.jsonl"))
PEER = "Another Claude session sent a message:"
NOT_HIS = ("<", "[Request", "This session is being continued", "Stop hook", "Caveat")


def lines(files):
    for f in files:
        for line in f.open(errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            a = d.get("attachment") or {}
            if d.get("type") == "attachment" and a.get("type") == "queued_command":
                # typed, or sent by another session, while Claude was at work: kept as a message all the same
                d = {**d, "type": "user", "message": {"content": a.get("prompt")}}
            meta = d.get("isMeta") and not str((d.get("message") or {}).get("content", "")).startswith(PEER)
            if d.get("timestamp") and not d.get("isSidechain") and not meta:  # a peer's message is kept, though
                yield f.stem[:8], d                                             # some versions mark it meta


def exchanges(session="*"):
    """Each thing typed or sent to the session, with the messages that answered it."""
    out, seen, now, was = [], set(), None, None
    for s, d in lines(files(session)):
        if s != was:
            now, was = None, s
        content = (d.get("message") or {}).get("content")
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content or []
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        if d.get("type") == "user":
            if any(b.get("type") == "tool_result" for b in blocks):
                continue
            text = re.sub(r"<system-reminder>.*?</system-reminder>", "", text, flags=re.S).strip()
            if not text or text.startswith(NOT_HIS) or d.get("isCompactSummary"):
                now = None if text.startswith("<") else now
                continue
            now = None
            if (d["timestamp"], text) not in seen:  # a resumed session repeats the old one's messages
                seen.add((d["timestamp"], text))
                now = {"session": s, "time": d["timestamp"], "question": text, "replies": []}
                out.append(now)
        elif d.get("type") == "assistant" and now and text.strip():
            now["replies"].append(text)
    return out


def get(ref):
    ref, _, nth = ref.partition("#")
    session, time = ref.split("/")
    found = [x for x in exchanges(session) if x["time"].startswith(time) and x["replies"]]
    if len(found) != 1:
        sys.exit(f"{ref}: {len(found)} questions there, not one")
    return found[0], int(nth) if nth else -1


def check(ref):
    x, nth = get(ref)
    at = datetime.fromisoformat(x["time"].replace("Z", "+00:00"))
    said = ""
    for _, d in lines(files(x["session"])):
        t = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
        content = (d.get("message") or {}).get("content")
        if at - timedelta(hours=6) <= t <= at + timedelta(minutes=15) and isinstance(content, list):
            said += "\n".join(str(b.get("content")) for b in content if b.get("type") == "tool_result")
    figures = dict.fromkeys(re.findall(r"\d+(?:[.,:]\d+)*", x["replies"][nth]))
    print(ref, "not in the output:", [n for n in figures if n not in said and n.replace(",", "") not in said])


def main(do, *args):
    if do == "search":
        for x in exchanges():
            if x["replies"] and re.search(args[0], x["question"] + x["replies"][-1], re.I):
                print(f"{x['session']}/{x['time'][:19]}", " ".join(x["question"].split())[:90], "=>", " ".join(x["replies"][-1].split())[:110])
    elif do == "show":
        for ref in args:
            x, _ = get(ref)
            print(f"\n## {ref}\n> {x['question']}\n")
            for k, r in enumerate(x["replies"]):
                print(f"[#{k}]\n{r}\n")
    elif do == "check":
        for ref in args:
            check(ref)
    elif do == "add":
        kept = json.loads((HERE / "replies.json").read_text())
        if args[0] in kept:
            sys.exit(f"{args[0]} is there already")
        turns = [{"time": x["time"], "question": clean(x["question"]), "reply": clean(x["replies"][nth])} for x, nth in map(get, args[1:])]
        session = args[1].split("/")[0]
        kept[args[0]] = {"session": session, **turns[0]} if len(turns) == 1 else {"session": session, "time": turns[0]["time"], "turns": turns}
        (HERE / "replies.json").write_text(json.dumps(kept, indent=1, ensure_ascii=False))
        print(f"kept {args[0]}: names, e-mail addresses, home paths and key-like strings replaced; read it in replies.json before committing")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:] or ["help"])
