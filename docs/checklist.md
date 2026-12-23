# Readiness checklist

The standard: an experienced researcher, or an agent they point at this repository, can tell within
minutes what is built, why it matters and what has been shown, can run it from a clean checkout without
anything of the author's machines, and can check every claim against code, tests or records. Each item
names its evidence. Open items say what they need.

Status: done, open (with what it needs), or not applicable.

## 1. The system itself

| # | Item | Status | Evidence |
|---|---|---|---|
| 1.1 | One authoritative copy of the engine, `cj`, `claude-link`, the job hooks and the working rules; the old home links here | done | `~/common/research/*`, `~/common/jobs`, `~/common/claude/link` are links into this checkout; `~/common/claude/install.sh` points every machine here |
| 1.2 | Engine code unchanged by the move, so stored results stay valid (results are keyed by code SHA-256) | done | `engine.py`, `worker.py`, `stats.py`, `guard.py`, `models.py`, `final.py` byte-identical to common at the move |
| 1.3 | Live research not interrupted | done | engine files replaced by atomic rename on 23 Dec 2026 while SungrazerYoke's x0064 ran; its workers started afterwards run through the linked path, and its queued jobs call the same paths |
| 1.4 | History kept | done | `git log` back to 24 Nov 2026; private coordination records filtered out |
| 1.5 | Every test passes from a clean checkout | open | 105 pass and 2 skip (scipy optional) from a clean clone on Python 3.14 and in the 3.12 venv; one engine test failed once in four clean runs on a heavily loaded machine, and is being identified |
| 1.6 | `cj`, the hooks and the imported rules work from the new checkout on WSL, Windows and the laptop | done | `install.sh --check` clean on WSL (with Windows) and the laptop; a job hook run on WSL and on Windows; a fresh `claude -p` on WSL and on Windows quoted an imported rule word for word |

## 2. First use by someone new

| # | Item | Status | Evidence |
|---|---|---|---|
| 2.1 | README says what is built, what is different, what has been shown, how to try it, in the first screen | done | [README.md](../README.md) |
| 2.2 | An agent-facing guide: what to read first, how to run, what it may and may not do | done | [AGENTS.md](../AGENTS.md) |
| 2.3 | Install from a clean clone with declared dependencies | done | `requirements.txt` (numpy and pytest only); `tools/check_first_use.sh` clones from GitHub into a new venv on Python 3.14 and runs tests, example, agents tests and `cj` |
| 2.4 | A representative experiment runs with no private data, no credentials and no model calls | done | `research/example`: `seed`, then `register` |
| 2.5 | The output of that run is explained: what each number means and why the controls come out as they do | done | [docs/tutorial.md](tutorial.md) |
| 2.6 | How to write a new domain and adapter, step by step | done | [docs/tutorial.md](tutorial.md); full reference in [research/README.md](../research/README.md) |
| 2.7 | No dependency on the author's machines, paths or private repositories in code or quick start | done | no home path in any tracked file; the shared state folder falls back to `~/.local/state/common-jobs` where there is no Windows side; `CJ_KEPT_ROOTS` replaces the fixed `~/common` |
| 2.8 | Platform limits stated (Linux user namespaces) | done | README, architecture |

## 3. Evidence

| # | Item | Status | Evidence |
|---|---|---|---|
| 3.1 | Results from all three domains, counted from the registers, failures included | done | [docs/results.md](results.md) |
| 3.2 | Worked case studies, successful and unsuccessful, traceable to register ids | done | [docs/results.md](results.md) case studies |
| 3.3 | Discoveries, validated improvements, exploratory leads and infrastructure tests kept apart | done | results.md: none claimed as discovery; leads labelled exploratory |
| 3.4 | What is unproven said plainly (memory's worth, the sandbox as walls not proof, no final test passed) | done | results.md, research/README.md "Not yet" |
| 3.5 | The production registers themselves readable by an outside reviewer | open | they live in the three project repositories (SungrazerYoke, SignalSearchYoke, Tradingbots), which are private; sharing them is the author's decision |

## 4. Method and governance

| # | Item | Status | Evidence |
|---|---|---|---|
| 4.1 | Each failure mode in Trehan and Chopra (2026) mapped to a mechanism, with the incident behind it | done | [docs/failure-modes.md](failure-modes.md) |
| 4.2 | Which safeguards are enforced in code and which rely on instructions, said separately | done | [agents/README.md](../agents/README.md), "Enforced or instructed" |
| 4.3 | Governance reusable without the author's personal preferences | done | agents/README.md separates the pattern from this installation |
| 4.4 | `cj` and `claude-link` documented as contributions in their own right, with the problem each solves | done | [jobs/README.md](../jobs/README.md), [jobs/SPEC.md](../jobs/SPEC.md), [agents/link/claude-link.md](../agents/link/claude-link.md), architecture |

## 5. Publication readiness

| # | Item | Status | Evidence |
|---|---|---|---|
| 5.1 | No secrets in files or history | done | history scanned for key, token and password patterns: none |
| 5.2 | Personal infrastructure details reviewed | open | the working rules name the author and his machines by design; to be reviewed line by line before any public release |
| 5.3 | Licence | open | the author's choice (recommendation: Apache-2.0, for its patent grant) |
| 5.4 | Citation file | done | [CITATION.cff](../CITATION.cff) |
| 5.5 | Contribution guidance | done | [CONTRIBUTING.md](../CONTRIBUTING.md) |
| 5.6 | Repository visibility | open | private; the author's decision, after 5.2 and 5.3 |
