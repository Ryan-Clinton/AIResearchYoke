#!/usr/bin/env python3
"""The research hub: one place, run from the coordinating session's workspace, to see every research project,
keep the model budget, and start or stop their live research together.

    hub status [PROJECT ...]        each project's session, jobs, pause and latest results
    hub spend                       the week's usage against the stop and the pace, the month's API spend
    hub go PROJECT ... | all        lift the pause and tell each project's session it may run live research
    hub stop PROJECT ... | all      pause their model calls and tell each session to stop at a clean point
    hub send PROJECT ... TEXT       a plain message to each project's session
    hub sessions                    the live sessions at every place the projects use
    hub report [--out F] [--pdf F]  a self-contained HTML report (and a PDF, through a headless Chrome)
    hub serve [--port 8765]         the report as a local website, rebuilt in the background
    hub alert [--send]              a short digest of what changed since the last alert; --send passes it to
                                    hub.json's "notify" command (Telegram, mail, anything that reads stdin)

`go` and `stop` take --says "WORDS" to relay the operator's own words, marked as theirs; `--note` adds the
hub's own. Projects are listed in hub.json (see hub/template/hub.json): found by --hub, $HUB_FILE, ./hub.json
or ./research/hub.json, in that order.

The pause is mechanical: research/models.py refuses every model call of a paused project before it is sent
(a call already sent finishes). The messages tell each session what to do with its jobs. A stopped project's
own work, outside research, goes on.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
import models  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))

DEFAULT_LINK = ROOT / "agents" / "link" / "claude-link"
DAY = 86400.0


def find_hub(given):
    for p in [given, os.environ.get("HUB_FILE"), "hub.json", "research/hub.json"]:
        if p and Path(p).expanduser().is_file():
            return Path(p).expanduser().resolve()
    raise SystemExit("hub: no hub.json (give --hub PATH, set HUB_FILE, or run from the hub's workspace); "
                     f"start from {ROOT / 'hub' / 'template' / 'hub.json'}")


def load(path):
    hub = json.loads(path.read_text(encoding="utf-8"))
    names = [p["name"] for p in hub.get("projects", [])]
    if len(set(n.lower() for n in names)) != len(names):
        raise SystemExit("hub: two projects in hub.json share a name")
    hub["_path"] = path
    return hub


def pick(hub, wanted):
    projects = hub.get("projects", [])
    if not wanted or wanted == ["all"]:
        return projects
    by = {p["name"].lower(): p for p in projects}
    missing = [w for w in wanted if w.lower() not in by]
    if missing:
        raise SystemExit(f"hub: not in hub.json: {', '.join(missing)} (known: {', '.join(by)})")
    return [by[w.lower()] for w in wanted]


def link_cmd(hub):
    return [str(Path(hub.get("link") or DEFAULT_LINK).expanduser())]


def sessions_at(hub, where):
    try:
        got = subprocess.run(link_cmd(hub) + ["list", where, "--json"], capture_output=True, text=True, timeout=60)
        return json.loads(got.stdout) if got.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def sessions_of(project, found):
    """The project's live sessions: those whose folder is the project's checkout (by its last part, as claude-link
    matches), narrowed to those whose name starts with the project's `session` when hub.json gives one."""
    if found is None:
        return None
    folder = Path(project["checkout"].replace("\\", "/")).name.lower()
    mine = [s for s in found if Path(str(s.get("cwd", "")).replace("\\", "/")).name.lower() == folder]
    want = (project.get("session") or "").lower()
    if want:      # only among the sessions in the project's own folder: a name alone never chooses who hears go
        return [s for s in mine if str(s.get("name", "")).lower().startswith(want)]
    return mine


def session_of(project, found):
    """The one session messages go to, or None with the reason printed: several sessions in the project's folder
    and no `session` in hub.json to choose between them is a refusal, never a guess."""
    got = sessions_of(project, found)
    if got and len(got) == 1:
        return got[0]
    if got:
        print(f"{project['name']}: {len(got)} sessions in its folder ("
              + "; ".join(f"{s.get('name')} pid {s.get('pid')}" for s in got)
              + "); set its \"session\" in hub.json to the start of the research session's name")
    return None


def checkout(project):
    """The checkout as this machine reaches it (a Windows path through /mnt/X when run in WSL)."""
    c = project["checkout"]
    if len(c) > 2 and c[1] == ":" and Path("/mnt").is_dir():
        c = f"/mnt/{c[0].lower()}/{c[3:].replace(chr(92), '/')}"
    return Path(c).expanduser()


def jobs_of(project):
    cj = ROOT / "jobs" / "jobs.py"
    try:
        got = subprocess.run([sys.executable, str(cj), "status", "--all", "--json"], cwd=checkout(project),
                             capture_output=True, text=True, timeout=240)    # a Windows checkout read from WSL takes a minute
        return json.loads(got.stdout)["data"]["jobs"]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None


def register_tail(project, n=3):
    reg = project.get("register")
    if not reg:
        return None
    path = checkout(project) / reg
    try:
        last = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if "id" in row:
                last[row["id"]] = row
        rows = sorted(last.values(), key=lambda r: r.get("utc", ""))
        return len(rows), rows[-n:]
    except (OSError, ValueError):
        return None


def age(utc_epoch):
    h = (time.time() - utc_epoch) / 3600
    return f"{h * 60:.0f} min" if h < 1 else f"{h:.1f} h"


def week_lines():
    """The weekly reading with its age and the pace against the stop, and the month's API spend."""
    rows = models._rows()
    stop = models.weekly_stop()
    reading = models.weekly_reading(rows)
    last = next((r for r in reversed(rows) if r.get("generator") == "claude" and r.get("seven_day")), None)
    out = []
    if not reading:
        out.append(f"week: no reading yet (stop {stop:.0%}); the first research call brings one")
    else:
        used, resets = reading
        start = resets - 7 * DAY
        through = min(1.0, max(0.0, (time.time() - start) / (7 * DAY)))
        pace = stop * through
        when = last.get("utc", "?") if last else "?"
        state = ("ahead of pace" if used > pace + 0.03 else "behind pace" if used < pace - 0.03 else "on pace")
        out.append(f"week: {used:.0%} used of a {stop:.0%} stop, read at {when} (only as fresh as the last research "
                   f"call); {through:.0%} of the week gone, so the pace is {pace:.0%}: {state}; resets "
                   f"{time.strftime('%a %d %b %H:%M UTC', time.gmtime(resets))}")
        out.append(f"      about {stop / 7:.0%} of the week a day keeps the stop from being reached early")
        week_calls = {}
        for r in rows:
            if r.get("generator") == "claude" and r.get("utc", "") >= time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.gmtime(start)):
                week_calls[r.get("project", "?")] = week_calls.get(r.get("project", "?"), 0) + 1
        if week_calls:
            out.append("      research calls this week: " + ", ".join(f"{k} {v}" for k, v in sorted(week_calls.items())))
    out.append(f"month: ${models.spent_this_month(rows):.2f} of ${models.MONTHLY_CAP_USD:.2f} on the API, "
               "reservations included")
    pause = models.PAUSE_FILE
    if pause.exists():
        p = json.loads(pause.read_text(encoding="utf-8"))
        out.append(f"paused: {', '.join(p.get('projects', []))} ({p.get('why') or 'no reason given'}, {p.get('utc')})")
    else:
        out.append("paused: nothing")
    return out


def status(hub, args):
    print("\n".join(week_lines()))
    places = {}
    for p in pick(hub, args.projects):
        where = p.get("where", "wsl")
        if where not in places:
            places[where] = sessions_at(hub, where)
        print(f"\n{p['name']}  ({where}: {p['checkout']})")
        if p.get("when"):
            print(f"  may run: {p['when']}")
        found = sessions_of(p, places[where])
        if found is None:
            print(f"  session: could not list {where}")
        elif not found:
            print("  session: none found")
        for s in found or []:
            mark = "" if len(found) == 1 else "  (one of several: hub.json's \"session\" chooses)"
            print(f"  session: {s.get('name')} (pid {s.get('pid')}, {s.get('status')}){mark}")
        why = models.paused(p["name"])
        print(f"  pause:   {why}" if why else "  pause:   none")
        jobs = jobs_of(p)
        if jobs is None:
            print("  jobs:    could not read")
        elif not jobs:
            print("  jobs:    none running, waiting or queued")
        else:
            for j in jobs[:6]:
                state = j.get("phase") or "?"
                print(f"  job:     {j.get('name')} ({state}){': ' + str(j.get('last_line'))[:90] if j.get('last_line') else ''}")
        reg = register_tail(p)
        if reg:
            n, rows = reg
            print(f"  register: {n} entries; latest:")
            for r in rows:
                print(f"    {r.get('utc', '')[:16]} {r['id']}: {str(r.get('outcome'))[:90]}")


def send_to(hub, project, text, where_found=None):
    where = project.get("where", "wsl")
    found = where_found if where_found is not None else sessions_at(hub, where)
    s = session_of(project, found)
    if not s:
        if not sessions_of(project, found):
            print(f"{project['name']}: no session found at {where}; nothing sent (open one in {project['checkout']})")
        else:
            print(f"{project['name']}: nothing sent")
        return False
    got = subprocess.run(link_cmd(hub) + ["send", where, str(s["pid"]), text], capture_output=True, text=True,
                         timeout=120)
    print(f"{project['name']}: " + ("sent to " + f"{s.get('name')} (pid {s['pid']})" if got.returncode == 0 else
                                    f"not sent: {(got.stderr or got.stdout).strip()[:200]}"))
    return got.returncode == 0


def relay(hub, says):
    who = hub.get("operator", "The operator")
    return f'{who} says: "{says}"\n' if says else ""


def go(hub, args):
    targets = pick(hub, args.projects)
    still = models.lift_pause(["*"] if args.projects == ["all"] else [p["name"] for p in targets])
    week = week_lines()[0]
    for p in targets:
        if models.paused(p["name"]):
            print(f"{p['name']}: still paused by a pause on all projects ({', '.join(still)}); use `hub go all`")
            continue
        text = (relay(hub, args.says)
                + f"Hub: go for live research on {p['name']}. {week}. Your project's own rules on when it may run "
                  f"still apply{' (' + p['when'] + ')' if p.get('when') else ''}. Run your next cell as a cj job, "
                  f"and report each result to this session when it lands."
                + (f" {args.note}" if args.note else ""))
        send_to(hub, p, text)


def stop(hub, args):
    targets = pick(hub, args.projects)
    names = ["*"] if args.projects == ["all"] else [p["name"] for p in targets]
    models.set_pause(names, why=args.why or "", by=f"hub ({hub.get('operator', 'the operator')}'s hub)")
    for p in targets:
        text = (relay(hub, args.says)
                + f"Hub: stop live research on {p['name']}" + (f" ({args.why})" if args.why else "") + ". The hub has "
                  "paused your model calls: one already sent finishes, the next is refused. Let running research "
                  "jobs end or stop them at a clean point, queue nothing live, and report where you stopped. Work "
                  "that asks no model may go on."
                + (f" {args.note}" if args.note else ""))
        send_to(hub, p, text)


def send(hub, args):
    *names, text = args.args
    if not names:
        raise SystemExit("hub send: name at least one project, then the text")
    for p in pick(hub, names):
        send_to(hub, p, text)


def sessions(hub, args):
    for where in sorted({p.get("where", "wsl") for p in hub.get("projects", [])}):
        found = sessions_at(hub, where)
        print(f"{where}:")
        if found is None:
            print("  could not list")
            continue
        for s in found:
            print(f"  {s.get('pid'):>8}  {s.get('status', ''):<6} {s.get('name')}  ({s.get('cwd')})")


def collect(hub):
    """Everything the report shows, read from the registers, the call log and cj: nothing is asked of a model."""
    import report
    rows = models._rows()
    stop_ = models.weekly_stop()
    reading = models.weekly_reading(rows)
    week = None
    if reading:
        used, resets = reading
        start = resets - 7 * DAY
        through = min(1.0, max(0.0, (time.time() - start) / (7 * DAY)))
        last = next((r for r in reversed(rows) if r.get("generator") == "claude" and r.get("seven_day")), {})
        week = {"used": used, "stop": stop_, "pace": stop_ * through, "read": last.get("utc", "?"),
                "resets": time.strftime("%a %d %b %H:%M UTC", time.gmtime(resets)), "start": start}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as pool:      # each read is a process of its own; a Windows one takes a minute
        job_lists = dict(zip([p["name"] for p in hub.get("projects", [])],
                             pool.map(jobs_of, hub.get("projects", []))))
    projects, places = [], {}
    for p in hub.get("projects", []):
        where = p.get("where", "wsl")
        if where not in places:
            places[where] = sessions_at(hub, where)
        found = sessions_of(p, places[where]) or []
        got = job_lists[p["name"]]
        jobs = None if got is None else [{"name": j.get("name"), "state": j.get("phase") or "?",
                                          "line": str(j.get("last_line") or "")[:100]} for j in got]
        reg = checkout(p) / p["register"] if p.get("register") else None
        projects.append({"name": p["name"], "rows": report.register_rows(reg) if reg else None, "jobs": jobs,
                         "sessions": [f"{s.get('name')} ({s.get('status')})" for s in found],
                         "paused": models.paused(p["name"])})
    names = {p["name"].lower(): p["name"] for p in projects}
    days, today = [], time.time() // DAY * DAY
    for i in range(13, -1, -1):
        d0 = today - i * DAY
        lo, hi = (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) for t in (d0, d0 + DAY))
        by = {}
        for r in rows:
            if r.get("generator") in ("claude", "api") and "chars_in" in r and lo <= r.get("utc", "") < hi:
                n = names.get(str(r.get("project", "")).lower(), str(r.get("project", "?")))
                by[n] = by.get(n, 0) + float(r.get("cost_usd") or r.get("reserve_usd") or 0)
        days.append({"label": time.strftime("%d %b", time.gmtime(d0)), "by": by})
    pause = None
    if models.PAUSE_FILE.exists():
        pz = json.loads(models.PAUSE_FILE.read_text(encoding="utf-8"))
        pause = f"{', '.join(pz.get('projects', []))}: {pz.get('why') or 'no reason given'} ({pz.get('utc')})"
    week_calls = sum(1 for r in rows if week and r.get("generator") in ("claude", "api") and "chars_in" in r
                     and r.get("utc", "") >= time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(week["start"])))
    return {"title": hub.get("title", "Research hub"), "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
            "projects": projects, "week": week, "month": models.spent_this_month(rows), "cap": models.MONTHLY_CAP_USD,
            "days": days, "paused": pause, "week_calls_total": week_calls}


def chrome():
    import shutil
    for c in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(c):
            return shutil.which(c)
    return None


def write_report(hub, out, pdf=None):
    import report
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report.page(collect(hub)), encoding="utf-8")
    print(f"report: {out}")
    if pdf:
        exe = chrome()
        if not exe:
            raise SystemExit("hub: no Chrome or Chromium found to print the PDF; open the HTML and print it instead")
        got = subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                              f"--print-to-pdf={Path(pdf).resolve()}", out.resolve().as_uri()],
                             capture_output=True, text=True, timeout=120)
        if got.returncode or not Path(pdf).exists():
            raise SystemExit(f"hub: the PDF was not made: {got.stderr.strip()[-300:]}")
        print(f"pdf:    {pdf}")


def report_cmd(hub, args):
    write_report(hub, args.out or hub["_path"].parent / "hub-report.html", args.pdf)


def serve(hub, args):
    """The report on http://127.0.0.1:PORT (only this computer can reach it). The page is built in the
    background every `--every` seconds and served from the last build, so a load never waits for the projects
    to be read (a Windows checkout read from WSL takes a minute)."""
    import http.server
    import threading
    import report
    page = {"body": b"<!DOCTYPE html><meta http-equiv=refresh content=10><p>Building the first report...</p>"}

    def build():
        while True:
            try:
                data = collect(hub)
                data["refresh"] = args.refresh
                page["body"] = report.page(data).encode()
            except Exception as err:        # a failed build keeps the last page; the reason goes to the log
                print(f"hub: the report could not be built: {err}", flush=True)
            time.sleep(args.every)

    threading.Thread(target=build, daemon=True).start()

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{args.port}", f"localhost:{args.port}"):
                self.send_error(403)       # another site's page pointed at this port by a rebound name
                return
            if self.path not in ("/", "/index.html"):
                self.send_error(404)
                return
            body = page["body"]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Page)
    print(f"hub: serving the report on http://127.0.0.1:{args.port}/ (Ctrl-C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def digest(hub, data, since):
    """The alert text: new register entries since `since` (a utc string), the budget, the pause, any project
    with no session."""
    lines = [f"{data['title']}: {data['generated']}"]
    new = [(p["name"], r) for p in data["projects"] for r in (p["rows"] or []) if r["utc"] > since]
    if new:
        lines.append(f"{len(new)} result{'s' if len(new) != 1 else ''} since the last alert:")
        lines += [f"  {n} {r['id']}: {str(r['outcome'])[:80]}" for n, r in sorted(new, key=lambda x: x[1]["utc"])[-12:]]
    else:
        lines.append("no new results since the last alert")
    w = data["week"]
    if w:
        state = "ahead of pace" if w["used"] > w["pace"] + 0.03 else "behind pace" if w["used"] < w["pace"] - 0.03 \
            else "on pace"
        lines.append(f"week {w['used']:.0%} used, stop {w['stop']:.0%}, {state} (read {w['read']})")
    lines.append(f"API this month ${data['month']:.2f} of ${data['cap']:.2f}")
    if data["paused"]:
        lines.append(f"paused: {data['paused']}")
    for p in data["projects"]:
        if p["jobs"] is None:
            lines.append(f"{p['name']}: its jobs could not be read" + ("" if p["sessions"] else ", no session open"))
            continue
        by = {}
        for j in p["jobs"]:
            by[j["state"]] = by.get(j["state"], 0) + 1
        order = ["stalled", "failed", "blocked", "running", "queued"]      # what needs someone first
        counts = ", ".join(f"{by[k]} {k}" for k in sorted(by, key=lambda k: (order.index(k) if k in order else 9, k)))
        counts = counts.replace(" stalled", " stalled (no output lately: may still be working)", 1)
        lines.append(f"{p['name']}: {counts or 'no jobs'}" + ("" if p["sessions"] else ", no session open"))
    return "\n".join(lines)


def alert(hub, args):
    mark = hub["_path"].parent / ".hub-alerted"
    since = (mark.read_text().strip() if mark.exists() else      # the first alert covers the last day
             time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - DAY)))
    taken = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())     # to the second, as the registers record times
    data = collect(hub)
    text = digest(hub, data, since)
    print(text)
    if not args.send:
        print("\n(not sent: --send passes it to hub.json's \"notify\" command)")
        return
    cmd = hub.get("notify")
    if not cmd:
        raise SystemExit('hub: no "notify" command in hub.json (a list, given the text on stdin)')
    got = subprocess.run([str(Path(c).expanduser()) if c.startswith("~") else c for c in cmd], input=text,
                         text=True, capture_output=True, timeout=120, cwd=hub.get("notify_cwd") and
                         Path(hub["notify_cwd"]).expanduser())
    if got.returncode:
        raise SystemExit(f"hub: the notify command failed: {(got.stderr or got.stdout).strip()[:300]}")
    mark.write_text(taken)
    print("sent")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hub", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hub", help="the hub.json to use")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status", help="each project's session, jobs, pause and latest results")
    p.add_argument("projects", nargs="*")
    sub.add_parser("spend", help="the week's usage, pace and stop; the month's API spend; any pause")
    for name, helptext in (("go", "lift the pause and tell each session it may run"),
                           ("stop", "pause model calls and tell each session to stop")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("projects", nargs="+", help="project names from hub.json, or all")
        p.add_argument("--says", help="the operator's own words, relayed marked as theirs")
        p.add_argument("--note", help="the hub's own note, added to the message")
        if name == "stop":
            p.add_argument("--why", help="recorded with the pause and shown to every refused call")
    p = sub.add_parser("send", help="a plain message to each project's session")
    p.add_argument("args", nargs="+", metavar="PROJECT ... TEXT")
    sub.add_parser("sessions", help="live sessions at every place the projects use")
    p = sub.add_parser("report", help="a self-contained HTML report, and a PDF if asked")
    p.add_argument("--out", help="the HTML file (default hub-report.html beside hub.json)")
    p.add_argument("--pdf", help="also print it to this PDF through a headless Chrome or Chromium")
    p = sub.add_parser("serve", help="the report as a local website, rebuilt in the background")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--refresh", type=int, default=300, help="seconds between the page's own reloads")
    p.add_argument("--every", type=int, default=300, help="seconds between rebuilds of the report")
    p = sub.add_parser("alert", help="a digest of what changed since the last alert")
    p.add_argument("--send", action="store_true", help="pass it to hub.json's notify command")
    args = ap.parse_args(argv)
    if args.cmd == "spend":
        print("\n".join(week_lines()))
        return
    hub = load(find_hub(args.hub))
    {"status": status, "go": go, "stop": stop, "send": send, "sessions": sessions, "report": report_cmd,
     "serve": serve, "alert": alert}[args.cmd](hub, args)


if __name__ == "__main__":
    main()
