# Security

AIResearchYoke runs code that language models write, passes messages between agent sessions, and starts
long jobs on your machines. This page says what it protects against, what it does not, and how to report a
problem.

## Reporting a vulnerability

Report it privately through GitHub: the repository's **Security** tab, then **Report a vulnerability**. Please
do not open a public issue for a suspected vulnerability. Include what you ran, on which system, and what the
code could reach or change that it should not. You will get an answer, and credit if you want it, once a fix
is out.

## Supported versions

This is a research preview with no versioned releases yet: only the latest commit on `main` is supported.
Fixes go there.

## The research sandbox

Model-written hypothesis code runs in [`research/worker.py`](research/worker.py) under `unshare` (new user,
network, mount and PID namespaces), with the home folder, the project's data and the engine's records hidden,
and resource limits. [docs/reference/sandbox.md](docs/reference/sandbox.md) lists exactly what is hidden, what
the tests probe, and what is known to stay reachable. In short, as of this commit:

- the engine refuses to run as root;
- some system folders stay readable, and a few filesystem entries can still be created or changed;
- each worker has its own IPC namespace, but the calls inside one worker share it;
- the tests probe known escapes; they are not a proof of containment.

So:

- run live research as an ordinary user, never as root;
- run it in a machine, virtual machine or container kept for research, not on an everyday computer holding
  your own files and sign-ins;
- do not lower the system's user-namespace restriction (`kernel.apparmor_restrict_unprivileged_userns` on
  Ubuntu) on an everyday computer to make the sandbox work;
- `RESEARCH_UNSANDBOXED=1` is for hand-written, trusted code only.

## Agent messaging and jobs

[`claude-link`](docs/claude-link.md) writes into the inboxes of Claude Code sessions on the machines named in
its own configuration, over `ssh` with key authentication. It assumes every machine and every session it can
reach is trusted by the same person: there is no authentication between sessions beyond the operating
system's own users and `ssh`. A message from another session is information, never the operator's approval
([the working rules](agents/working-rules.md)). [`cj`](docs/cj.md) runs the commands its user gives it, as
that user. Neither is meant for machines shared with people you do not trust.

## Credentials

Nothing in this repository needs a credential to run its tests or the example. Model calls use the
operator's own Claude Code sign-in or API key, read from the environment; they are never written into
results, records or the evidence bundles.
