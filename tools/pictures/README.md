# Conversation pictures

Pictures of real exchanges from Claude Code sessions, for documentation: a question or a message from another
session, and the reply, redrawn from the saved session word for word. Taken from the telescope project's
tool of the same name (December 2026), with the sessions it reads and its label made settings.

## The files

| File | What it does |
|---|---|
| `find.py` | searches the saved sessions, shows an exchange, checks its figures against the session's command output, adds it to `replies.json` |
| `replies.json` | the replies word for word, and the messages tidied; names replaced in square brackets before saving |
| `notes.py` | what each picture shows, rests on, was checked against and how it turned out (`S`); labels; the messages as shown (`TURNS`); editorial lines between turns (`BETWEEN`); names replaced in brackets (`REDACT`) |
| `build.py` | writes `pictures.md` from `replies.json` and `notes.py` |
| `draw.py` | draws `pictures/ID.png` with Rich and Freeze; `WIDTH` for a wide table, `CUT` for a marked cut |
| `freeze.json` | Freeze's settings: colours, border, font size |
| `publish.py` | smaller copies for the docs, under readable names (`NAMES`) |

## Adding one

1. **Point it at the sessions**: `export PICTURE_SESSIONS=~/.claude/projects/PROJECT` (several joined by `:`;
   every project's by default).
2. **Find it:** `python3 find.py search 'WORDS'`, then `python3 find.py show REF`. Read the messages either
   side too. Messages from other sessions (claude-link) count as questions.
3. **Check it is true** before drawing it: `python3 find.py check REF` lists figures not in that session's
   command output; look at each. A wrong one goes in `OUT` with the reason.
4. **Keep it:** `python3 find.py add KEY REF [REF ...]` (`REF#1` keeps the second reply, and so on).
5. **Describe it in `notes.py`:** a row in `S`, its `LABEL`, its tidied message in `TURNS`, and any gap in `BETWEEN`. Then
   `python3 build.py`.
6. **Draw it:** `python3 draw.py KEY`, and look at the picture.
7. **Publish:** a name in `NAMES`, then `python3 publish.py ../../docs/img/conversations`.

Needs Rich, Pillow and numpy, and Freeze 0.2.2 on the PATH (github.com/charmbracelet/freeze, releases; check
the checksum). Freeze waits for ever on its input unless given none, draws only its own JetBrains Mono, and has
no bold (so bold is a colour). Never publish sign-in details, network addresses, file paths or people's names: cut or replace them, marked. Each turn is drawn with its real time; lines in `BETWEEN` are editorial, drawn in brackets and italics.
