# Limitations

What the engine and its tools do not do, or do not yet show. Each item says what would change it.

## Evidence

- **Nothing has passed a final test.** Across three production domains, 136 register entries have
  produced gaps, near-misses and exploratory leads, but no candidate has yet been frozen and confirmed on
  sealed data. The engine has shown that it refuses weak results; it has not yet shown a confirmed
  discovery. That needs a candidate strong enough to freeze, and the sealed data to test it on.
- **Whether memory helps is not yet measured.** The cells are designed to measure it, but too few
  comparable "full" against "none" requests exist to say. It needs more cells, and a pre-registered
  analysis of them (outcome measure, cost, model, task and cell, decided before looking). The comparison is
  imperfect as built: some request kinds give the "none" side the parent's record they need, and earlier
  proposals in a cell can shape later ones. Tradingbots runs every request with the register
  (`MEMORY = "register"`), so only the other two deployments contribute. A finding that memory does not help
  would be as useful as one that it does.
- **The deployments do not exchange findings yet.** Publishing words-only findings to other projects
  (`findings.jsonl`) is built and tested, but all three deployments run with `PUBLISH = False`.
- **Exploring is not inference.** Each hypothesis is judged by fixed rules, but the data are reused across
  many adaptive proposals, and a gap found that way is a lead. Counting what was tried lets a project raise
  its bar (Tradingbots does); the generic gap rule does not adjust for it. Confirmation is the final test
  on sealed data, which nothing has reached.
- **Most false-rate verdicts are "insufficient".** Showing a false rate of 0.1 takes about 30 held-out runs
  with none over. Ten test blocks with two held-out arrangements each cannot give that, and the records
  say so rather than passing them. A project that wants verdicts needs more blocks per class.
- **Screening is not evidence.** With the default `arrangement` split, held-out runs come from the same
  blocks the threshold was set on, so the verdict says nothing about other blocks. The `block` and
  `crossed` splits fix that, at the cost of needing more blocks.
- **Planting happens in the true arrangement only**, and cross-tests use the main class only.
- **The reference signal is only as good as the project's model of the real thing.** A wrong reference
  stops good detectors or passes bad ones.

## The sandbox

- **It is a set of tested walls, not a proof.** It hides every top-level folder but the system's own, so a checkout or data kept
  anywhere outside `/usr`, `/etc`, `/lib`, `/sys`, `/dev` and `/proc` is out of reach; those system folders
  stay readable whole. Python modules
  loaded before the hiding (`ctypes` among them) can be imported by code that gets past the guard. The
  tests show what such code can and cannot do; they cannot show what nobody thought to try.
- **Known openings no test covers yet** ([reference/sandbox.md](reference/sandbox.md) has the detail):
  a few system folders stay writable to a detector (no bytes can be written, but names can be created, so
  one call could leave a mark for a later one); and the calls inside one worker share its IPC namespace. The engine
  refuses to run as root, where model code would own system files.
- **An adapter can leak the arrangement.** The worker hides which arrangement is real, but an adapter that
  hands back a different kind of array for the real one (the original, read-only, against copies for the
  controls) lets a detector tell them apart. The example made this mistake until 23 Dec 2026 (no seed
  used it); [reference/adapter.md](reference/adapter.md) has the rule and a check script.
- **Linux only.** It needs unprivileged user namespaces. WSL has them; macOS does not; some containers and
  hardened kernels forbid them.
- **Hypothesis code is single-threaded.** Libraries that start threads (pandas, `scipy.fft`) fail inside
  it, and adapters must keep to numpy and the standard library.
- **Held-out data are protected only as well as a domain's `held_out` names them.** The engine refuses a
  block the domain names; it cannot know about one the domain forgets.
- **Scrubbing published findings removes block names and paths**, not every number a proposer might
  quote.

## Models and budget

- **The weekly stop is a reading of the past.** The one call that crosses it goes through, and the
  operator's own use between calls is not seen until the next reading. The queue covers engines using the
  engine's model module, not other tools on the same account.
- **The model interface is Anthropic's** (`claude -p` and the Anthropic API). Another provider means a new
  generator in `research/models.py`.

## Tools around the engine

- **`cj` keeps state in files and needs no daemon**, so it cannot react faster than its readers look. A
  job's events are noticed when `cj watch`, `cj wait-event` or a hook next reads them.
- **`claude-link` relies on Claude Code's session inbox** (a local socket, or a named pipe on Windows), so
  it reaches Claude Code sessions only, and only where the sender can reach that machine (locally or over
  ssh).
- **The hub's stop is enforced at the next model call, not at once.** A cell already running ends at its next
  call; jobs that ask no model are not touched. Its go and stop messages reach one session a project, so a
  project with several sessions open needs its research session named in `hub.json`.
- **`cj` was proven on real work before it had a test suite**; the suite is newer than the code it tests.
- **The governance rules are instructions where they are not code.** [governance.md](governance.md) says
  which is which. Their effect has been observed in use, not measured.

## Portability

- Developed and run on a small set of machines: WSL on Windows, a second Linux machine, and native Windows
  for `cj`. The quick start is checked from a clean clone on Python 3.14 and 3.12
  ([tools/check_first_use.sh](../tools/check_first_use.sh)); other setups have not been tried.
- **Python outside `/usr`.** The sandbox hides every folder but the system's own, so a Python installed
  elsewhere (pyenv, conda, `/opt`) can load nothing more of its standard library once a worker has hidden
  them. The worker imports what its own code loads lazily first (on Python 3.14, `ctypes._layout` and
  `array`: their absence made GitHub's 3.14 runner seem to stall until v0.1.1), and a hypothesis's imports
  are loaded before the hiding (`IMPORTS`); a module loaded lazily by a library deeper down could still be
  missing there. Run two engine suites one after the other, not at once: they share one temporary folder.
- Some defaults reflect that history: the shared state folder is placed in the Windows user's folder when
  WSL can reach one, so that WSL and Windows share it; elsewhere it falls back to `~/.local/state`.
