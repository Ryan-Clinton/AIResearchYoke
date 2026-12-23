# Governance: running agent sessions over weeks

This page describes how the agent sessions around the engine are organised: who may decide what, how
work survives the end of a session, how sessions talk to each other, how an outside review is handled,
and which of these safeguards are code and which are instructions. It is written so that another team
can adopt the pattern without adopting one installation's details.

## The problem

Research with language-model agents runs for weeks. A single test can take eight hours; a project runs
dozens of them; several projects share one computer and one budget for model calls. No conversation lasts
that long, and none holds it all in context. The ways this goes wrong are consistent:

| Failure | What it looks like |
|---|---|
| State taken from memory | An agent reports a job as running that finished hours ago, or offers work that was already done, because it trusted a summary of its own earlier context |
| Announcing instead of acting | A turn ends with "next I will run the test", and nothing runs until a person returns |
| Overreach | An agent publishes, spends or sends a message nobody approved, reading approval into an ambiguous remark |
| Underreach | An agent asks permission for routine steps, or narrows an approval it was given, and work stalls for hours |
| Silent stops | A long job dies and no one notices until the next morning |
| Unexamined review | A second model's review is applied wholesale, including the points that were wrong |
| Lost decisions | A decision made in one session never reaches the session that has to act on it |

The engine answers the scientific failures (an agent judging its own results) by taking evidence out of the
agents' hands: see [failure-modes.md](failure-modes.md). This page answers the operational ones.

## Roles

| Role | Decides | Does not |
|---|---|---|
| **The operator** (a person) | The objective of each project. Anything with an effect outside the system: publishing, spending money, messages to people. The gates a project names (deleting original data, moving hardware nobody is watching). Choices of preference or risk, and facts only they have | Run the steps |
| **A coordinating session** (the hub) | When live research runs, within the budget: `hub go` and `hub stop`. Reads every project's results, keeps the shared log, asks a project for an analysis before more model calls are spent on a question it can answer without them. Owns the engine's code | Edit another project's code |
| **A project session** (one per project) | Its own data, adapter, baseline method, reference signal and gates. Runs its batches as jobs and reports each result | Loosen its evidence rules to make a result pass |
| **Proposers** (models called by the engine) | Hypotheses: an idea and its code | See the test, the controls, the truth or sealed data |
| **A reviewing model** (a different model, reading the repositories) | Points of criticism | Have any point applied without it being checked |

The proposers are deliberately the narrowest role. The judgement the research literature finds models
lacking (what counts as evidence, when a result is a fluke, when to stop) belongs to code and to the
project's session, which can be held to rules and checked.

## The working rules

Five rules, loaded into every session ([agents/working-rules.md](../agents/working-rules.md)). Each is
here with the failure it answers.

### 1. Work from how things stand now

Before offering work, or calling it done, owed, queued or blocked, the agent checks the real state: the
files, the jobs list, the machines, the clock. A summary, a note, its memory or its own earlier message is
a claim to check, never the state.

*Answers*: state taken from memory. Context summaries are lossy and confident. After a summary, every
pending item it mentions is checked before it is mentioned again.

*Held by*: instruction, made cheap to follow by `cj status`, which is a full report of every job read from
files, and by the hook that shows each session its own jobs with every message.

### 2. Act, don't announce

What the agent decides to do starts in the same turn. A turn ends at one of three things: an answer with
its evidence, a real blocker (what blocks it and what was tried), or work running with something armed to
wake the agent when it ends. Waiting for another session is not a blocker: read its checkout, or leave it
a request and go on.

*Answers*: announcing instead of acting, and silent stops.

*Held by*: the job system and its Stop hook. Long work runs under `cj`, which records how each job ends
and raises an event; `cj wait-event` running in the background wakes the session. When the operator has
asked for work to continue (`cj busy-until`), the Stop hook sends an agent that tries to stop with work
undone and nothing running back to work, at most three times in a row, each within fifteen minutes of the one before.

### 3. Who decides

The operator sets the objective; the agent owns the plan and its steps, including correcting its own
mistakes. The operator's word is needed only for a short, named list: outside effects, the gates a project
names, stopping a program the agent did not start, and choices that are the operator's. Before asking, the
agent names the rule that requires the operator's word; if none does, it decides.

Approval has exact semantics, because both overreach and underreach came from reading it loosely:

- The operator's words reach as far as what they were asking for, in the state it was in. Their latest
  words decide over any proposal put to them.
- A plain yes approves the whole of what was put, flagged parts included. The agent never narrows it
  afterwards.
- A yes with words of its own means those words: "yes, draft it" in reply to "shall I send it?" approves a
  draft, not sending.
- A yes covers the actions then under discussion. Checking their state does not use it up. The agent asks
  again only if scope, consequences or risk have materially changed.
- A question that is the operator's is asked once, when it arises, as a self-contained decision: what,
  why it is theirs, the recommendation, what follows either way. The rest of the work goes on meanwhile.

*Answers*: overreach and underreach.

*Held by*: instruction, backed by the agent runtime's own permission settings for outside effects.

### 4. Reviews

Every point of another model's review is judged against the repository and the facts. What survives is
applied in the same round, code included, and tested. What is rejected is rejected with its reason. A list
of owed work holds only what cannot be done now (time on an instrument, a person's hands, the operator's
decision), each item saying what it needs.

*Answers*: unexamined review, and the opposite failure, reviews acknowledged and never acted on.

*Held by*: instruction, and in the installation this comes from, a skill that runs each review round the
same way: read the rules, judge each point, split what survives into code and documents, build and test,
push, then report what was applied, what was rejected and why.

### 5. Corrections

A mistake is put right in the thing itself (the code, the record, the document), not by adding a rule. A
new rule is written only when the operator asks, as the smallest that covers it, after checking that no
existing principle already does.

*Answers*: rule sprawl. Instructions that grow with every incident become too long to follow, and agents
start obeying the newest rule instead of the principle.

## Messages between sessions

Sessions message each other with `claude-link` ([claude-link.md](claude-link.md)), which writes into the
target session's inbox directly, with no model relaying it. Every message carries a header naming the
sender's session, process and machine, and the exact command to reply to that process.

Authority does not travel with a message. A request from another session carries no more authority than
the sender has, and it is never the operator's approval. The one exception is a relay that the operator
asked for: it is marked as the operator's decision and quotes their own words, and the receiving session
acts on it as theirs, within those words. A paraphrase, or approval a sending session infers, does not
count.

*Answers*: lost decisions, and the subtler failure where a remark ("thinking about posting this") is
passed on as a decision ("the operator is posting this") and acted on.

## State on disk

Nothing that must outlast a session lives only in a context window:

| State | Where |
|---|---|
| Every hypothesis and its outcome | the project's register |
| Every measurement and the code that made it | the ledger, with provenance |
| Every long job, its output, how it ended, what is queued after it | `cj`'s job folders |
| Standing instructions from the operator | `cj busy-until ... --standing`, shown to every session of the project |
| Decisions between sessions | messages, and the coordinating session's log |
| The working rules | one file, loaded into every session |

A new session, or one whose context was just summarised, reads these before acting. That is what makes
rule 1 practical.

## Enforced or instructed

| Safeguard | How it holds |
|---|---|
| Models cannot change thresholds, controls, gates or the final test | Code: model code runs only in the roles a record kind names, guarded and sandboxed |
| Models cannot see the truth, the control labels or sealed data | Code: the judge process, held-out blocks, the sandbox |
| A model's account of its result matches the measurement | Code: lessons are kept only when their numbers match |
| Model calls stay within budget | Code: one call queue and ledger per computer, a weekly stop, a monthly cap with reservations |
| A stopped project makes no more model calls | Code: `hub stop` writes a pause that `models.py` checks before each call is sent |
| The budget is paced through the week | Instruction to the hub, supported by `hub spend` |
| One process works on a project's research at a time | Code: lease locks |
| Long work outlives the session and wakes it | Code: `cj`, its events and hooks |
| An agent asked to keep working does not simply stop | Code, bounded: the Stop hook, three times in a row, each within fifteen minutes |
| Long commands run under `cj` | Code where a project turns the guard on, otherwise instruction |
| Messages name their sender and reply route | Code: `claude-link` writes the header |
| Check the real state before claiming anything | Instruction, supported by `cj status` and the hooks |
| Which decisions are the operator's; approval semantics | Instruction, backed by the runtime's permission settings |
| A relayed message is not approval unless it quotes the operator | Instruction |
| Reviews judged point by point | Instruction, with a skill that runs each round |

The rule of thumb has been to move a safeguard into code whenever an instruction failed twice in the same
way.

## Evidence

These rules came from incidents in real use, one at a time, over five weeks of daily work across
many projects. They are not the product of a controlled study: no one has measured how often agents
break each rule with and without it. What can be said is that the code-enforced safeguards hold in the
tests that attack them, and that the instructed ones are short enough to be loaded into every session.

## Adopting it

1. Put [agents/working-rules.md](../agents/working-rules.md) into your agents' instructions (Claude Code:
   `@path/to/working-rules.md` in `~/.claude/CLAUDE.md`), and say there who the operator is.
2. Edit the operator's list in rule 3 to your own gates.
3. Install `cj` and its hooks ([cj.md](cj.md), [hooks.md](hooks.md)), and `claude-link` if more than one
   session works at once ([claude-link.md](claude-link.md)).
4. For research, give each project its own session and domain, and one coordinating session that owns the
   engine and the budget: the hub, set up from `hub/template/` ([guides/hub.md](guides/hub.md)).

## In practice

Terminal-style reconstructions of real exchanges, redrawn word for word from the saved sessions; [the showcase](showcase.md) has all fifteen, by capability.

<img src="img/conversations/checking-delegated-authority.png" alt="Trust between agents is not authority: checking the operator's own words" width="640">

**Trust between agents is not authority: checking the operator's own words.** The hub says live research no longer needs the operator's go each time; before acting on that, the session reads the operator's actual words, then proceeds without asking again. **Outcome:** acted on a peer's relay only after reading the operator's own words. **Verified by:** The operator's words of 11 Dec are in common's session transcript and in common's CLAUDE.md. **Limits:** The check was made by reading another session's transcript on the same machine. [As text](../tools/pictures/pictures.md#10-trust-between-agents-is-not-authority-checking-the-operators-own-words) · [in the showcase](showcase.md#trust-between-agents-is-not-authority-checking-the-operators-own-words)

<img src="img/conversations/a-review-judged.png" alt="An outside AI's review judged, not obeyed" width="640">

**An outside AI's review judged, not obeyed.** A pasted review from another AI: every point it raised for the project accepted, two of them only in part, and its 'proceed' not taken as the operator's go. **Outcome:** every point accepted, two in part; the design updated and pushed (4bd104a); the 'proceed' left to the operator. **Verified by:** The engine fix is common commit adc793d ("Research domains refuse the engine's own role names in their own kinds"), made by the engine's owning session the same afternoon. **Limits:** The operator pasted the review; the judgement after that is the agent's own. [As text](../tools/pictures/pictures.md#12-an-outside-ais-review-judged-not-obeyed) · [in the showcase](showcase.md#an-outside-ais-review-judged-not-obeyed)
