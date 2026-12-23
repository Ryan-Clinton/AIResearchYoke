"""The hub's report: one self-contained HTML page (no server, no network, no dependencies) of what every research
project has been doing: hypotheses tested over time, what stopped them, the latest results, model calls by day,
the week's spend against its pace and stop, and each project's sessions and jobs. hub.py's `report`, `serve` and
`alert` use it.

Colours: the dataviz reference palette's first three categorical slots for projects (they hold apart for every
pair, light and dark), the first six in order for outcome groups (adjacent in a stack), with a table under every
chart so no reading depends on colour alone."""
import datetime as dt
import html
import json
import time
from pathlib import Path

DAY = 86400.0

# Categorical slots, light and dark (dataviz reference palette, validated): projects take 1-3, outcomes 1-6.
SLOTS_LIGHT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SLOTS_DARK = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]

GROUPS = [   # (key, label) in stacking order: what stopped a hypothesis, most advanced first
    ("leads", "Gap, leads (exploratory)"),
    ("later", "Gap, stopped at a later gate"),
    ("open", "Gap, still being tested"),
    ("nogap", "No gap"),
    ("screened", "Screened out"),
    ("failed", "Failed (its code or planting)"),
]


def group(outcome):
    o = str(outcome or "").lower()
    if o.startswith("failed"):
        return "failed"
    if o.startswith("screened out"):
        return "screened"
    if o.startswith("gap, leads"):
        return "leads"
    if o.startswith("gap, awaiting") or o.startswith("gap, still"):
        return "open"
    if o.startswith("gap"):
        return "later"
    return "nogap"


def esc(x):
    return html.escape(str(x), quote=True)


def _ts(utc):
    try:
        return dt.datetime.strptime(utc[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def register_rows(path):
    """Each entry's first and last rows: when it was first recorded, and its outcome now."""
    first, last = {}, {}
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if "id" not in row:
                continue
            first.setdefault(row["id"], row)
            last[row["id"]] = row
    except OSError:
        return None
    return [{"id": k, "first": first[k].get("utc", ""), "utc": last[k].get("utc", ""),
             "outcome": last[k].get("outcome"), "idea": (last[k].get("idea") or {}).get("name")
             or (last[k].get("idea") or {}).get("idea", "")} for k in last]


# ---- SVG pieces -------------------------------------------------------------------------------------------------

def line_chart(series, width=720, height=260):
    """Cumulative count over time, one 2px line a series, end-labelled, with an SVG <title> per point to hover."""
    pts = [t for s in series for t, _ in s["points"]]
    if not pts:
        return "<p class=muted>No entries yet.</p>"
    t0, t1 = min(pts), max(max(pts), min(pts) + DAY)
    ymax = max(1, max(n for s in series for _, n in s["points"]))
    left, right, top, bottom = 44, 130, 12, 28
    w, h = width - left - right, height - top - bottom
    x = lambda t: left + (t - t0) / (t1 - t0) * w          # noqa: E731
    y = lambda n: top + h - n / ymax * h                    # noqa: E731
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Entries tested over time, by project">']
    step = max(1, round(ymax / 4 / 5) * 5) if ymax > 10 else max(1, ymax // 4)
    for v in range(0, ymax + 1, step):
        out.append(f'<line class=grid x1={left} x2={left + w} y1={y(v):.1f} y2={y(v):.1f} />'
                   f'<text class=axis x={left - 6} y={y(v) + 4:.1f} text-anchor=end>{v}</text>')
    days = int((t1 - t0) // DAY) + 1
    every = max(1, days // 6)
    for d in range(0, days + 1, every):
        t = t0 + d * DAY
        if t > t1:
            break
        out.append(f'<text class=axis x={x(t):.1f} y={height - 8} text-anchor=middle>'
                   f'{time.strftime("%d %b", time.gmtime(t))}</text>')
    for s in series:
        if not s["points"]:
            continue
        path = " ".join(f"{'M' if i == 0 else 'L'}{x(t):.1f},{y(n):.1f}" for i, (t, n) in enumerate(s["points"]))
        out.append(f'<path d="{path}" fill=none stroke="var(--s{s["slot"]})" stroke-width=2 '
                   f'stroke-linejoin=round />')
        for t, n in s["points"]:
            out.append(f'<circle cx={x(t):.1f} cy={y(n):.1f} r=7 fill=transparent class=hit>'
                       f'<title>{esc(s["name"])}: {n} by {time.strftime("%d %b %H:%M", time.gmtime(t))}</title></circle>')
        t, n = s["points"][-1]
        out.append(f'<circle cx={x(t):.1f} cy={y(n):.1f} r=4 fill="var(--s{s["slot"]})" stroke="var(--surface)" '
                   f'stroke-width=2 /><text class=label x={x(t) + 8:.1f} y={y(n) + 4:.1f}>{esc(s["name"])} {n}</text>')
    out.append("</svg>")
    return "".join(out)


def stack_bars(rows, width=720):
    """One horizontal stacked bar a project: its entries by outcome group, 2px surface gaps, hover titles."""
    left, right, bar, gap = 150, 40, 22, 16
    total_max = max([sum(r["counts"].values()) for r in rows] + [1])
    w = width - left - right
    height = len(rows) * (bar + gap) + 8
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Entries by outcome, by project">']
    for i, r in enumerate(rows):
        yy = 4 + i * (bar + gap)
        out.append(f'<text class=label x={left - 10} y={yy + bar / 2 + 4} text-anchor=end>{esc(r["name"])}</text>')
        xx = left
        for slot, (key, label) in enumerate(GROUPS, 1):
            n = r["counts"].get(key, 0)
            if not n:
                continue
            ww = n / total_max * w
            out.append(f'<rect x={xx:.1f} y={yy} width={max(ww - 2, 1):.1f} height={bar} rx=3 fill="var(--s{slot})">'
                       f'<title>{esc(r["name"])}: {esc(label)}, {n}</title></rect>')
            xx += ww
        out.append(f'<text class=axis x={xx + 6:.1f} y={yy + bar / 2 + 4}>{sum(r["counts"].values())}</text>')
    out.append("</svg>")
    legend = "".join(f'<span class=key><i style="background:var(--s{slot})"></i>{esc(label)}</span>'
                     for slot, (_, label) in enumerate(GROUPS, 1))
    return f'<div class=legend>{legend}</div>' + "".join(out)


def day_columns(days, projects, width=720, height=200):
    """Model use a day at API prices ($), stacked by project, the last 14 days."""
    left, right, top, bottom = 44, 20, 10, 28
    w, h = width - left - right, height - top - bottom
    ymax = max([sum(d["by"].values()) for d in days] + [0.01])
    col = w / max(1, len(days))
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Model use a day at API prices, by project">']
    for v in (0, ymax / 2, ymax):
        yv = top + h - v / ymax * h
        out.append(f'<line class=grid x1={left} x2={left + w} y1={yv:.1f} y2={yv:.1f} />'
                   f'<text class=axis x={left - 6} y={yv + 4:.1f} text-anchor=end>${v:.2f}</text>')
    for i, d in enumerate(days):
        x0 = left + i * col + 3
        base = top + h
        for slot, name in enumerate(projects, 1):
            n = d["by"].get(name, 0)
            if not n:
                continue
            hh = n / ymax * h
            out.append(f'<rect x={x0:.1f} y={base - hh + 1:.1f} width={col - 6:.1f} height={max(hh - 2, 1):.1f} '
                       f'rx=2 fill="var(--s{slot})"><title>{esc(d["label"])}: {esc(name)} ${n:.2f}</title></rect>')
            base -= hh
        if i % 2 == 0 or len(days) <= 8:
            out.append(f'<text class=axis x={x0 + (col - 6) / 2:.1f} y={height - 8} text-anchor=middle>'
                       f'{esc(d["label"])}</text>')
    out.append("</svg>")
    return "".join(out)


def meter(used, pace, stop):
    """The week used, as a bar on 0-100%, with the pace and the stop marked."""
    def pct(v):
        return f"{max(0.0, min(1.0, v)) * 100:.1f}%"
    state = "ahead of pace" if used > pace + 0.03 else "behind pace" if used < pace - 0.03 else "on pace"
    return (f'<div class=meter><div class=fill style="width:{pct(used)}"></div>'
            f'<div class=mark style="left:{pct(pace)}" title="pace {pace:.0%}"><span>pace {pace:.0%}</span></div>'
            f'<div class="mark stop" style="left:{pct(stop)}" title="stop {stop:.0%}"><span>stop {stop:.0%}</span></div>'
            f'</div><p class=muted>{used:.0%} of the week used: {state}.</p>')


def table(head, rows, cls=""):
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


# ---- the page -----------------------------------------------------------------------------------------------------

CSS = """
.viz-root{color-scheme:light;--surface:#ffffff;--surface-2:#f6f6f4;--text:#191919;--text-2:#666666;--grid:#e4e4e4;
%LIGHT%}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface:#191919;
--surface-2:#222222;--text:#efefef;--text-2:#9c9c9c;--grid:#333333;%DARK%}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface:#191919;--surface-2:#222222;--text:#efefef;--text-2:#9c9c9c;
--grid:#333333;%DARK%}
*{box-sizing:border-box}body{margin:0}
.viz-root{background:var(--surface);color:var(--text);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;
min-height:100vh;padding:32px clamp(16px,4vw,56px)}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 10px}h3{font-size:15px;margin:18px 0 6px}
.muted{color:var(--text-2)}.wrap{max-width:1000px;margin:0 auto}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:22px 0}
.tile{background:var(--surface-2);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:28px;line-height:1.2}
.tile span{color:var(--text-2);font-size:13px}
svg{width:100%;height:auto;display:block}svg text{font-size:12px;fill:var(--text)}svg .axis{fill:var(--text-2)}
svg .grid{stroke:var(--grid);stroke-width:1}svg .hit{cursor:default}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:4px 0 10px;font-size:13px;color:var(--text-2)}
.key i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px;vertical-align:-1px}
table{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}th,td{text-align:left;padding:6px 8px;
border-bottom:1px solid var(--grid);vertical-align:top}th{color:var(--text-2);font-weight:600}
details{margin:6px 0 4px}summary{cursor:pointer;color:var(--text-2);font-size:13px}
.meter{position:relative;height:18px;background:var(--surface-2);border-radius:9px;margin:28px 0 6px}
.meter .fill{position:absolute;left:0;top:0;bottom:0;background:var(--s1);border-radius:9px}
.meter .mark{position:absolute;top:-6px;bottom:-6px;width:2px;background:var(--text-2)}
.meter .mark span{position:absolute;bottom:100%;transform:translateX(-50%);font-size:12px;color:var(--text-2);white-space:nowrap}
.meter .stop{background:var(--text)}.meter .stop span{color:var(--text)}
.banner{border:1px solid var(--text-2);border-radius:10px;padding:10px 14px;margin:16px 0}
.card{border-top:1px solid var(--grid);padding-top:8px}
code{font-size:12px}footer{margin-top:48px;font-size:12px;color:var(--text-2)}
@media print{.viz-root{padding:0}details{display:none}h2{break-after:avoid}svg,table{break-inside:avoid}}
"""


def page(data):
    light = "".join(f"--s{i}:{c};" for i, c in enumerate(SLOTS_LIGHT, 1))
    dark = "".join(f"--s{i}:{c};" for i, c in enumerate(SLOTS_DARK, 1))
    css = CSS.replace("%LIGHT%", light).replace("%DARK%", dark)
    projects = data["projects"]
    names = [p["name"] for p in projects]
    entries = sum(len(p["rows"] or []) for p in projects)
    week = data["week"]
    parts = [f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
             f"initial-scale=1'><title>Research hub: {esc(data['title'])}</title>"
             + (f"<meta http-equiv=refresh content={data['refresh']}>" if data.get("refresh") else "")
             + f"<style>{css}</style></head><body><main class=viz-root><div class=wrap>",
             f"<h1>{esc(data['title'])}</h1><p class=muted>Generated {esc(data['generated'])} from the projects' "
             f"registers, the model call log and their job records.</p>"]
    if data["paused"]:
        parts.append(f"<div class=banner><b>Paused:</b> {esc(data['paused'])}</div>")
    leads = sum(1 for p in projects for r in (p["rows"] or []) if group(r["outcome"]) == "leads")
    tiles = [(entries, "entries tested, all kept"), (len(projects), "projects"),
             (data["week_calls_total"], "research model calls this week"), (leads, "with exploratory leads")]
    if week:
        tiles.append((f"{week['used']:.0%}", f"of the week used (stop {week['stop']:.0%})"))
    parts.append("<div class=tiles>" + "".join(f"<div class=tile><b>{esc(v)}</b><span>{esc(k)}</span></div>"
                                                for v, k in tiles) + "</div>")

    # entries over time
    series = []
    for slot, p in enumerate(projects, 1):
        pts = sorted(t for t in (_ts(r["first"]) for r in (p["rows"] or [])) if t)
        series.append({"name": p["name"], "slot": slot, "points": [(t, i + 1) for i, t in enumerate(pts)]})
    parts.append("<h2>Entries tested over time</h2>")
    parts.append(line_chart(series))
    parts.append("<details><summary>Table</summary>" + table(
        ["Project", "Entries", "First", "Latest"],
        [[esc(s["name"]), len(s["points"]),
          time.strftime("%d %b %Y", time.gmtime(s["points"][0][0])) if s["points"] else "",
          time.strftime("%d %b %Y", time.gmtime(s["points"][-1][0])) if s["points"] else ""] for s in series])
        + "</details>")

    # outcomes
    bars = []
    for p in projects:
        counts = {}
        for r in p["rows"] or []:
            counts[group(r["outcome"])] = counts.get(group(r["outcome"]), 0) + 1
        bars.append({"name": p["name"], "counts": counts})
    parts.append("<h2>What happened to each</h2><p class=muted>Every entry is kept, whatever its outcome. A gap means the "
                 "model's method found what the project's own method missed, at the same false rate; the gates after "
                 "it (false rate on held-out controls, an independent version, the project's reference signal) stop "
                 "most of them, as they should.</p>")
    parts.append(stack_bars(bars))
    parts.append("<details><summary>Table</summary>" + table(
        ["Project"] + [g[1] for g in GROUPS],
        [[esc(b["name"])] + [b["counts"].get(k, 0) for k, _ in GROUPS] for b in bars]) + "</details>")

    # spend
    parts.append("<h2>Model budget</h2>")
    if week:
        parts.append(meter(week["used"], week["pace"], week["stop"]))
        parts.append(f"<p class=muted>Reading taken {esc(week['read'])}: it is only as fresh as the last research call. "
                     f"The week resets {esc(week['resets'])}. About {week['stop'] / 7:.0%} of the week a day keeps the "
                     f"stop from being reached early.</p>")
    else:
        parts.append("<p class=muted>No reading of the week's usage yet.</p>")
    parts.append(f"<p class=muted>API this month: ${data['month']:.2f} of ${data['cap']:.2f}, reservations included.</p>")
    parts.append("<h3>Model use a day, at API prices</h3><p class=muted>What each day's research calls would cost "
                 "on the API: a subscription's calls cost nothing extra, but this is what they use of its week.</p>")
    legend = "".join(f'<span class=key><i style="background:var(--s{slot})"></i>{esc(n)}</span>'
                     for slot, n in enumerate(names, 1))
    parts.append(f"<div class=legend>{legend}</div>" + day_columns(data["days"], names))
    parts.append("<details><summary>Table</summary>" + table(
        ["Day"] + [f"{n} ($)" for n in names],
        [[esc(d["label"])] + [f'{d["by"].get(n, 0):.2f}' for n in names] for d in data["days"]]) + "</details>")

    # per project
    parts.append("<h2>Projects</h2>")
    for p in projects:
        parts.append(f"<div class=card><h3>{esc(p['name'])}</h3>")
        sess = p.get("sessions")
        parts.append("<p class=muted>Session: " + (", ".join(esc(s) for s in sess) if sess else "none found")
                     + (f" &middot; paused: {esc(p['paused'])}" if p.get("paused") else "") + "</p>")
        if p.get("jobs") is None:
            parts.append("<p class=muted>Jobs: could not be read.</p>")
        elif p["jobs"]:
            parts.append(table(["Job", "State", "Last line"], [[esc(j["name"]), esc(j["state"]), esc(j["line"])]
                                                               for j in p["jobs"]]))
        latest = sorted(p["rows"] or [], key=lambda r: r["utc"])[-6:][::-1]
        if latest:
            parts.append(table(["When", "Entry", "Idea", "Outcome"],
                               [[esc(r["utc"][:16].replace("T", " ")), f"<code>{esc(r['id'])}</code>",
                                 esc(str(r["idea"])[:90]), esc(str(r["outcome"])[:120])] for r in latest]))
        parts.append("</div>")
    parts.append("<footer>AIResearchYoke hub report. Outcomes are written by the engine from its measurements; no "
                 "entry is called a discovery until it passes a final test on sealed data.</footer></div></main>"
                 "</body></html>")
    return "".join(parts)
