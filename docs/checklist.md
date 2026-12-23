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
| 1.2 | Stored results stay valid: the files in a result's key unchanged by the move | done | `engine.py`, `worker.py`, `stats.py` and `guard.py` are byte-identical to common's before the move (`cmp`); `models.py` (the hub's pause, a timeout handled as a failed call) and `final.py` (a begun test taken only by its own process) have changed since, and are in no key |
| 1.3 | Live research not interrupted | done | engine files replaced by atomic rename on 23 Dec 2026 while SungrazerYoke's x0064 ran; its workers started afterwards run through the linked path, and its queued jobs call the same paths |
| 1.4 | History kept | done | `git log` back to 24 Nov 2026; private coordination records filtered out |
| 1.5 | Every test passes from a clean checkout | done | 23 Dec 2026, release candidate 1533af4: a fresh clone from GitHub on Python 3.14 passed the engine (109, 2 skipped: scipy optional), agents (7), hub (9) and `cj` (40) suites and the example (`tools/check_first_use.sh`); in the 3.12 venv with scipy, the engine's 111 passed. The earlier one-off failure under heavy load has not recurred |
| 1.6 | `cj`, the hooks and the imported rules work from the new checkout on WSL, Windows and the laptop | done | `install.sh --check` clean on WSL (with Windows) and the laptop; a job hook run on WSL and on Windows; a fresh `claude -p` on WSL and on Windows quoted an imported rule word for word |

## 2. First use by someone new

| # | Item | Status | Evidence |
|---|---|---|---|
| 2.1 | README says what is built, what is different, what has been shown, how to try it, in the first screen | done | [README.md](../README.md) |
| 2.2 | An agent-facing guide: what to read first, how to run, what it may and may not do | done | [AGENTS.md](../AGENTS.md) |
| 2.3 | Install from a clean clone with declared dependencies | done | `requirements.txt` (numpy and pytest only); `tools/check_first_use.sh` clones from GitHub into a new venv on Python 3.14 and runs tests, example, agents tests and `cj` |
| 2.4 | A representative experiment runs with no private data, no credentials and no model calls | done | `research/example`: `seed`, then `register` |
| 2.5 | The output of that run is explained: what each number means and why the controls come out as they do | done | [docs/getting-started.md](getting-started.md) |
| 2.6 | How to write a new domain and adapter, step by step | done | [docs/guides/new-domain.md](guides/new-domain.md) (a worked seismometer array, its code run in a harness); every setting in [reference/domain.md](reference/domain.md) and [reference/adapter.md](reference/adapter.md) |
| 2.9 | A full reference: every command, record, setting, statistic and sandbox layer, checked against the code | done | [docs/README.md](README.md); each page was written from the code, and where the code and older text disagreed the page follows the code |
| 2.7 | No dependency on the author's machines, paths or private repositories in code or quick start | done | no home path in any tracked file; the shared state folder falls back to `~/.local/state/common-jobs` where there is no Windows side; `CJ_KEPT_ROOTS` replaces the fixed `~/common` |
| 2.8 | Platform limits stated (Linux user namespaces) | done | README, architecture |
| 2.10 | Every suite passes from a fresh clone on the supported Pythons, after the latest code change | open | last full runs, 23 Dec 2026 (after the sandbox and `cj` changes): on GitHub, Python 3.12 passed every suite and the example; locally, Python 3.14 passed the engine suite (108 passed, 2 skipped). On GitHub's Python 3.14 runner the engine suite stalled before printing anything and was cancelled; not yet diagnosed. The next full run is due when the current documentation work ends |

## 3. Evidence

| # | Item | Status | Evidence |
|---|---|---|---|
| 3.1 | Results from all three domains, counted from the registers, failures included | done | [docs/results.md](results.md) |
| 3.2 | Worked case studies, successful and unsuccessful, traceable to register ids | done | [docs/results.md](results.md) case studies |
| 3.3 | Discoveries, validated improvements, exploratory leads and infrastructure tests kept apart | done | results.md: none claimed as discovery; leads labelled exploratory |
| 3.4 | What is unproven said plainly (memory's worth, the sandbox as walls not proof, no final test passed) | done | [results.md](results.md), [limitations.md](limitations.md), [reference/sandbox.md](reference/sandbox.md) "What is not protected" |
| 3.5 | The production registers themselves readable by an outside reviewer | open | partly done: [evidence/](evidence/) holds five cases with their records (request, answer, code, measurements, verdict). The full registers live in the three project repositories: SignalSearchYoke's is public but most of its live results are not in tracked files; SungrazerYoke and Tradingbots are private. Sharing more is the author's decision |

## 4. Method and governance

| # | Item | Status | Evidence |
|---|---|---|---|
| 4.1 | Each way research by models went wrong in use recorded with the mechanism that now stops it and the incident behind it | done | [docs/failure-modes.md](failure-modes.md) |
| 4.2 | Which safeguards are enforced in code and which rely on instructions, said separately | done | [governance.md](governance.md), "Enforced or instructed" |
| 4.3 | Governance reusable without the author's personal preferences | done | [agents/working-rules.md](../agents/working-rules.md) is written for any operator; the installation that names its operator, machines and dated incidents keeps them in its own private instructions |
| 4.5 | The way it is run, several project sessions coordinated by one hub, shipped as a tool and a template | done | [hub/](../hub/) (`status`, `spend`, `go`, `stop`, `report`, `serve`, `alert`), `hub/template/`, [guides/hub.md](guides/hub.md); the stop is enforced in `models.py`; offline tests in `hub/tests` |
| 4.6 | A readable account of what has been happening, for a person | done | `hub report` (self-contained HTML, PDF through headless Chrome), `hub serve` (local site), `hub alert --send` (a digest through any notify command) |
| 4.4 | `cj` and `claude-link` documented as contributions in their own right, with the problem each solves | done | [cj.md](cj.md), [claude-link.md](claude-link.md), [hooks.md](hooks.md), [jobs/SPEC.md](../jobs/SPEC.md) (the original design) |
| 4.7 | `cj` has automated tests | done | `jobs/tests`: 40 tests in a throwaway project and register (runs, failures, `--after` chains, stop, session ownership, reservations, events and acks, a job lost with its supervisor and requeued, the kept-code checks); they found the exclude-file bug fixed on 23 Dec 2026 |

## 5. Publication readiness

| # | Item | Status | Evidence |
|---|---|---|---|
| 5.1 | No secrets in files or history | done | history scanned for key, token and password patterns: none |
| 5.2 | Personal infrastructure details reviewed | done | Every file of all 118 commits, removed files included, and every commit message, searched on 23 Dec 2026: no secrets, email addresses (authors are GitHub no-reply addresses), server names, domains, IP addresses or Windows user names (`/mnt/c/Users/NAME` throughout). What older versions do hold: the author's name in comments and dated decisions, the home folder `/home/facepipe` in old test commands, the machine names "laptop" and "desktop", and the names of the three projects. The current tree has none of these except the author line and the deployments named in results. The history is kept as is: rewriting it would change every commit id, and the live projects' ledgers record the engine's commit id with each result |
| 5.3 | Licence | done | [LICENSE](../LICENSE): Apache-2.0, for its patent grant |
| 5.4 | Citation file | done | [CITATION.cff](../CITATION.cff) |
| 5.5 | Contribution guidance | done | [CONTRIBUTING.md](../CONTRIBUTING.md) |
| 5.6 | Repository visibility | done | public since 23 Dec 2026, on the author's go ("make the repo public when done"); private vulnerability reporting turned on the same day |
| 5.7 | Every object, ref, Actions log and artifact scanned before going public | done | 23 Dec 2026: all 534 blobs reachable from every ref (131 commits; GitHub holds only `main`), the 4 Actions run logs, 0 artifacts: no keys, tokens, e-mail addresses or IP addresses. Found and replaced in the current files: a PC's host name and a server's name in two conversation pictures (redrawn). Kept in history, as not sensitive and to keep the commit ids that research records cite: the Linux user name in an old test's paths. Commit messages end with a Claude Code session link, which opens only for the author's account. Commits 60c519f and 2fd040e hold one exchange naming six third-party websites as outreach contacts (removed since); kept on the author's decision, 23 Dec 2026 ("not bothered leave them"), since research records cite those commits |
| 5.8 | Conversation material: only reviewed, cleaned text committed | done | `tools/pictures/find.py add` replaces names, e-mail addresses, home folders and key-like strings before saving, and says to read the result before committing; raw extraction stays outside this repository |
| 5.9 | Safety on other people's computers | done | [SECURITY.md](../SECURITY.md) and the README's run section say: ordinary user, a machine kept for research, never lower the user-namespace restriction on an everyday computer. The engine refuses to run as root (`research/engine.py`, tested in `test_domain_checks`), landed between research cells; `/dev/mqueue` and the cgroup tree hidden too |
| 5.10 | Security policy | done | [SECURITY.md](../SECURITY.md); GitHub's private vulnerability reporting is turned on (since 23 Dec 2026) |
| 5.11 | The published commit qualified | done | v0.1.0 (76bbf56): every suite and the example from a fresh clone on Python 3.14 locally at 1533af4 (later commits change docs and the picture tool only); Python 3.12 on GitHub passed every suite; GitHub's 3.14 runner is still being qualified |
| 5.12 | First use covers every component | done | `tools/check_first_use.sh` runs the engine, example, agents, hub and `cj` suites |
| 5.13 | Standalone install steps work without the author's set-up | done | [adopting.md](adopting.md)'s `claude-link` steps run as written in an empty home folder; `cj`'s link names the `PATH` requirement |
| 5.14 | Right to publish what is included | done | the engine, tools and docs are the author's; the evidence bundles hold result records and model-written hypothesis code, no third-party data; the conversations are the author's own sessions, names replaced; the operational examples involve only the author's own projects and products, no customer data |
| 5.15 | GitHub description, topics and a first release | done | description and topics set 23 Dec 2026; [v0.1.0](https://github.com/Ryan-Clinton/AIResearchYoke/releases/tag/v0.1.0) tagged at 76bbf56 with release notes |
