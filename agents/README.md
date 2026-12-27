# agents/

What connects agent sessions to the engine and to each other.

| Path | What it is | Documentation |
|---|---|---|
| [working-rules.md](working-rules.md) | The five rules every agent session follows, written to be loaded into each session's instructions | [docs/governance.md](../docs/governance.md) explains each rule, the failure behind it, and what holds it in place |
| [link/claude-link](link/claude-link) | Direct messages between Claude Code sessions, locally and across machines | [docs/claude-link.md](../docs/claude-link.md) |
| [hooks/](hooks/) | Claude Code hooks for `cj`: each session sees its own jobs and events; the Stop hook sends an agent back to undone work; an optional guard keeps long commands under `cj` | [docs/hooks.md](../docs/hooks.md) |
| [skills/handover/](skills/handover/SKILL.md) | A Claude Code skill: a long session writes a checked handover file, is cleared, and the cleared session resumes from it; the hub runs it across several sessions | The skill itself |
| [tmux/claude-tmux](tmux/claude-tmux) | Claude Code sessions inside tmux (Windows' too), each in its own Windows Terminal tab, so the hub can type into one (`/clear` for a handover) and read its screen | Its own header |
| [tests/](tests/) | `claude-link`'s addressing tests | `python -m pytest agents/tests` from the repository root |

To adopt the rules, import `working-rules.md` into your agents' instructions and say there who the
operator is. In Claude Code, `~/.claude/CLAUDE.md` might read:

```
The operator is Alex Smith. Their decisions are needed for: publishing, spending, messages to people,
and deleting raw data.
@/path/to/AIResearchYoke/agents/working-rules.md
```

**See it, check it:** claude-link's tests in [tests/test_claude_link.py](tests/test_claude_link.py) (one session
or a refusal, the reply route); an exchange between two sessions in
[tools/pictures/pictures.md](../tools/pictures/pictures.md); using any of this alone in
[docs/adopting.md](../docs/adopting.md); what is enforced by code and what by instruction in
[governance](../docs/governance.md#enforced-or-instructed).
