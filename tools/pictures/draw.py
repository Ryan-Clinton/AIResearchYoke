"""Draws the conversations in replies.json as pictures/ID.png.
Rich sets the text and Freeze renders it (github.com/charmbracelet/freeze, v0.2.2 on the PATH).
    python3 draw.py          all of them
    python3 draw.py 1466     the ones named

Two things about Freeze 0.2.2: its PNGs draw only its own font, JetBrains Mono (any other leaves
the text out without an error), and it has no bold, so bold is given a colour here."""
import io
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from build import CUT, LABEL, TURNS, WIDTH, title, turns
from notes import BETWEEN, REDACT
from datetime import datetime
from PIL import Image
from rich import box
from rich.console import Console
from rich.markdown import Heading, Markdown, TableElement
from rich.padding import Padding
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

HERE = Path(__file__).parent
R = json.loads((HERE / "replies.json").read_text())
THEME = Theme({"markdown.strong": "bold #fde68a", "table.header": "bold #7dd3fc", "markdown.item.bullet": "#7dd3fc"})






class Left(Heading):
    """Headings at the left, in the colour of the table headings (Rich centres them)."""

    def __rich_console__(self, console, options):
        self.text.justify = "left"
        self.text.stylize("bold not underline #7dd3fc")
        yield self.text


class Ruled(TableElement):
    """Rich's own Markdown table is one rule under the headings; this has every line, as in Claude Code."""

    def __rich_console__(self, console, options):
        for part in super().__rich_console__(console, options):
            if isinstance(part, Table):
                part.box, part.show_lines, part.border_style = box.SQUARE, True, "#8f7488"
                part.show_edge, part.pad_edge = True, True
            yield part


class Reply(Markdown):
    elements = {**Markdown.elements, "table_open": Ruled, "heading_open": Left}


def words(text):
    return re.findall(r"[\w″°.,:%+-]*\w[\w″°%]*", text)





def shown(i, reply):
    for old, new in REDACT:
        reply = reply.replace(old, new)
    if i not in CUT or CUT[i][0] not in reply:
        return reply
    first, last = CUT[i]
    start = reply.index(first)
    return reply[:start] + "[…]" + reply[reply.index(last, start) + len(last):]


def ansi(i):
    replies = [shown(i, t["reply"]) for t in turns(i)]
    assert i not in CUT or sum("[…]" in r for r in replies) == 1, f"{i}: the cut is not where it was"
    c = Console(file=io.StringIO(), force_terminal=True, color_system="truecolor", width=WIDTH.get(i, 100), theme=THEME)
    c.print(Text(LABEL.get(i, "Claude Code"), style="bold #7dd3fc"), end="\n\n")
    for k, (turn, asked, reply) in enumerate(zip(turns(i), TURNS.get(i, [title[i]]), replies, strict=True)):
        if k:
            c.print()
        if (i, k) in BETWEEN:   # editorial, in brackets and italics: never part of what was said
            c.print(Text(f"[{BETWEEN[(i, k)]}]", style="italic #b8a9b3"), end="\n\n")
        when = datetime.fromisoformat(turn["time"].replace("Z", "+00:00")).strftime("%-d %b %Y, %H:%M UTC")
        c.print(Text(when, style="#8f7488"))
        if "before" in turn:
            c.print(Text(turn["before"], style="#b8a9b3"), end="\n\n")
        if asked:
            c.print(Text("> " + asked, style="bold #ffffff on #333333"), end="\n\n")
        c.print(Padding(Reply(reply), (0, 0, 0, 2)))
    out = c.file.getvalue()
    # Every word of the reply is in the picture's text (table cells may wrap, so spaces are ignored).
    plain = "".join(Text.from_ansi(out).plain.split())
    lost = [w for w in words(" ".join(replies)) if w not in plain]
    if lost:
        print(f"{i}: check these by eye, not found whole: {lost}")
    return out


def draw(i):
    src = HERE / "pictures" / f"{i}.ansi"
    png = src.with_suffix(".png")
    src.write_text(ansi(i))
    # No input: Freeze otherwise waits on it for ever.
    subprocess.run(["freeze", str(src), "-c", str(HERE / "freeze.json"), "-l", "ansi", "-o", str(png)],
                   check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=50)
    src.unlink()
    png.chmod(0o644)
    if (np.asarray(Image.open(png).convert("L")) > 120).mean() < 0.01:
        sys.exit(f"{png.name} has no text in it")


if __name__ == "__main__":
    (HERE / "pictures").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(draw, sys.argv[1:] or title))
