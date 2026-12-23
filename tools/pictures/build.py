"""Writes pictures.md from replies.json (questions and replies copied from the saved sessions, never edited)
and the notes below: what each picture shows, what it was based on, how it was checked, how it turned out."""
import json
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).parent
R = json.loads((HERE / "replies.json").read_text()) if (HERE / "replies.json").exists() else {}
# The name at the top of a picture: the session's project, by picture id ("Claude Code" when not given).
LABEL = {"too-early": "The hub session", "steer": "A project session (sungrazing comets)"}
# Conversations: each question as it is in the picture (None where the agent spoke first).
TURNS = {"steer": ["From the hub: Three short-visit ideas with nothing, and your own arithmetic says 2 or 3 pictures of a 2.5 sigma point can't clear the thresholds. The assumption to break, 'a comet stays in view for enough pictures in a row to fill a window', is steering models to exactly those. Swap it for one that can pay at the reference strengths (longer tracks, how faint points are stacked along them), your call which. No need to reply."]}
# (section, [(id, tidied question, what it shows, what it was based on, what was checked, how it turned out)])
S = [("The front page", [
("too-early", "Too early to say if anything promising is coming out of this?",
 "The hub asked for a verdict a week in: no breakthrough claimed, its own earlier statement corrected, and the radio leads put in proportion.",
 "The three projects' registers on 12 December 2026", "The 90% against 7% and 100% against 47% are the register's figures for x0015 at one planted strength.",
 "Both comet hypotheses it named (x0011, x0015) ended \"no gap in ccor1-winter\". The radio leads it discounted were all traced to known interference."),
("steer", "From the hub: the assumption to break is steering models to ideas that can't pay.",
 "The hub reading a project's results and telling it that one of its own assumptions was wasting proposals; the project checking the arithmetic and changing it.",
 "SungrazerYoke's register and its brief's assumptions", "The 7.1 against 7.5 and the 10 over 16 pictures follow from 2.5 sigma times the square root of 8 and of 16.",
 "x0049 was the first proposal made under the new assumption."),
])]
# Left out because something in them was wrong or unsupported: (question, date, why).
OUT = []


def turns(i):
    return R[i].get("turns") or [R[i]]


def text(i):
    out = []
    for y, asked in zip(turns(i), TURNS.get(i, [None])):
        out += [y["before"], ""] if "before" in y else []
        out += [f"**{asked}**", ""] if asked else []
        out += [("> " + l).rstrip() for l in y["reply"].strip().split("\n")] + [""]
    return out[:-1]


n = {}
for _, items in S:
    for it in items: n[it[0]] = len(n) + 1
title = {it[0]: it[1] for _, items in S for it in items}
o = ["# Conversation pictures", "",
     f"{len(n)} exchanges from real sessions, with the replies as given, each checked against the session's own "
     f"command output. {len(OUT)} others were left out because something in them was wrong; they are at the end.", "",
     "- **The reply is never improved.** It is copied from the session. Any cut is marked in the picture.",
     "- **The question** has its spelling tidied; the original is kept here under \"Asked\".",
     "- **Left out of pictures:** sign-in details, network addresses and file paths.", ""]
for sec, items in S:
    o += [f"## {sec}", ""]
    for i, t, sh, based, checked, after in items:
        x = R[i]
        d = datetime.fromisoformat(x["time"].replace("Z", "+00:00"))
        o += [f"### {n[i]}. {t}", "", f"{d.day} {d:%B %Y, %H:%M} UTC · `{x['session']}`", "",
              "- **Asked:** " + " / ".join(" ".join(y["question"].split()) for y in turns(i) if y["question"]),
              f"- **Shows:** {sh}", f"- **Based on:** {based}", f"- **Checked:** {checked}"]
        if after:
            o.append(f"- **Afterwards:** {after}")
        o += ["", f"![{t}](pictures/{i}.png)", "", "**Reply, as text:**", ""] + text(i) + [""]
if OUT:
    o += ["## Left out, and why", "", "| Question | Date | Why |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in OUT]
if __name__ == "__main__":
    (HERE / "pictures.md").write_text("\n".join(o) + "\n")
    print(len(n), "kept,", len(OUT), "left out")
