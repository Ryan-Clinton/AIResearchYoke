---
name: handover
description: Hand a long session over to a fresh one in the same window. Use when the operator or the hub asks a session to "prepare a handover" before its context is cleared, when a cleared session is told to read its handover and continue, or when the hub runs the handover of several sessions in turn.
when_to_use: Asked to prepare or write a handover, to read a handover and continue, or to hand the sessions over because contexts have grown long; also on a hub message asking for either.
---

# Handover

A session whose context has grown long is cleared (`/clear`) and carries on in the
same window. The process keeps its PID, so `claude-link` still reaches it by the
same address, but everything in its context is gone. That includes its session
id, so `cj` treats it as a new owner. The handover file is what carries the work
across. A compaction summary is not a handover: it is written without checking
anything and drops what is still running (the working rules: a summary is a
claim to check, never the state).

There are three parts: **prepare** (the long session), **resume** (the cleared
session) and **run it** (the hub, or whoever coordinates several sessions).

## Prepare

Asked to prepare a handover, stop starting new work. Let running jobs run. Then:

1. **Check the real state first.** Read `cj status --all` (or the project's own
   jobs list) and `git status`. Read `cj close` and work through what it lists:
   - Commit and push finished work.
   - Ack events that have been dealt with.
   - Clear dead entries.

   Write from what these show now, not from memory or a summary.
2. **Write `handover/SESSION.md`** in the project's checkout. SESSION is the
   session's name as `claude-link list` shows it, made safe for a file name.
   Use the sections below, in this order, and keep it to what the next session
   needs to act. History it can find in git or the docs gets a pointer, not a
   copy.
   - **Who I am**: the session's role, its name and PID, the machine, the project,
     and its session id (`$CLAUDE_CODE_SESSION_ID`). The next session adopts
     by that id.
   - **Standing asks**: the operator's own words, quoted, with the date. That
     includes every `cj busy-until ... --standing` this session holds. Never
     paraphrase: the new session acts within those words only.
   - **Running now**: each job by its full id, what it is, what follows it
     (`--after`), and what the next session does when it ends.
   - **Waiting on**: replies owed to this session by people or other sessions.
     For each: who, about what, since when, and the reply address (`claude-link
     send WHERE PID`).
   - **Owed by me**: what this session still has to do, in order, each with what
     it needs. "Later" or "daytime" is not an entry.
   - **Decisions in force**: the operator's decisions this session acts on that
     are not yet in the project's docs, quoted, with the date. A decision that
     belongs in the docs goes in them now, and the handover points there.
   - **Learned this session**: traps, wrong turns and facts about tools or data
     that are not in the docs yet. Put each in the docs if it is lasting, and
     list here only what is not.
   - **First steps**: the first three to five things the next session does, as
     commands where possible.
3. **Hand over what is running:** `cj handover all`. Your jobs then show as
   handed over until the next session adopts them. The command prints the
   `cj adopt all --from SESSION` line the next session needs: put it in "First
   steps".
4. **Commit and push** the handover file, adding it by name. Check `cj close`
   again: what it lists must be empty, or named in the handover's "Running now",
   "Waiting on" or "Owed by me".
5. **Reply** to whoever asked: the file's path and commit, how many jobs were
   handed over, and "ready to clear". Then do nothing more: the next thing to
   happen in this window is `/clear`.

## Resume

Told to read the handover and continue (by the operator or by the hub), in a
freshly cleared session:

1. Read `handover/SESSION.md` whole, then the project's CLAUDE.md or AGENTS.md
   if it is not already in context.
2. **Check each claim against the live state before acting on it:**
   - the jobs it names (`cj status --all`)
   - the commits it names (`git log`)
   - the sessions it waits on (`claude-link list WHERE`).

   Anything that has changed since it was written: the live state wins, and say so.
3. **Take the work back:**
   - `cj adopt all --from SESSION`, with the old session id from "Who I am".
     It takes only what that session handed over. Plain `cj adopt all` also
     takes every other session's handed-over and ended jobs. Two sessions of
     one project resuming together then take each other's (27 December 2026).
   - `cj busy-until ... --standing` again, for each standing ask quoted. Use the
     operator's words exactly as the handover gives them.
   - Re-arm what must wake you: `cj wait-event` in the background, or the
     project's own watcher.
4. **Reply** to whoever told you to resume:
   - "resumed from handover/SESSION.md (commit)"
   - the jobs adopted
   - anything that differed from the file.

   Then go on with "First steps".
5. Leave the handover file in place. The next handover replaces it, and git
   keeps the old ones.

## Run it (the hub)

To hand several sessions over, for instance when the operator says contexts have
grown long:

1. **Ask each session to prepare**, by claude-link to its PID: "prepare a handover
   (the handover skill)", quoting the operator's words. Record the request in
   the coordination record.
2. **As each replies "ready to clear":** check that its handover commit is
   pushed and that its `cj close` is clean or covered.
3. **Clear it.**
   - **In tmux** (sessions are started with `agents/tmux/claude-tmux`): the hub
     types it itself, with `claude-tmux type NAME "/clear"`, then checks the
     screen with `claude-tmux show NAME`, then sends the resume message below.
   - **Not in tmux:** the hub stops the old session, once the operator has
     agreed that it may. It starts the new one with `claude-tmux start NAME DIR
     "PROMPT"`, or `start-windows` for Windows' Claude Code, with the resume
     instruction as PROMPT. Jobs started with `cj` are not children of the
     session, so they carry on.
   - **Otherwise** only the operator can type `/clear`. Tell them which window
     is ready.
4. **Resume.** Send the cleared session "Hub: read handover/SESSION.md and
   continue (the handover skill, Resume)". A new session gets it as its
   PROMPT instead. Wait for its "resumed" reply, which comes from its PID (a
   new session has a new one), and check the jobs it adopted. Never send the
   resume message before the clear: it would be wiped with the rest.
5. **The hub's own handover is last,** once every other session has resumed.
   - The hub prepares its own `handover/SESSION.md` in its workspace, the same
     way, including where each session stands.
   - It tells the operator it is ready.
   - The operator clears it and tells the new hub to read it.
