"""claude-link's addressing: a reply reaches the very session that wrote (its PID, since names are not unique),
a --from name must reach exactly one session, and a session can be found by its project folder."""
import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'link' / 'claude-link'
_loader = importlib.machinery.SourceFileLoader('claude_link', str(SCRIPT))
link = importlib.util.module_from_spec(importlib.util.spec_from_loader('claude_link', _loader))
_loader.exec_module(link)

FOUND = [
    {'pid': 2189673, 'name': 'telescopeyoke-1e', 'cwd': '/home/user/telescopeyoke'},
    {'pid': 1968137, 'name': 'telescopeyoke-f1', 'cwd': '/home/user/telescopeyoke'},
    {'pid': 2144332, 'name': 'Tradingbots research sessions', 'cwd': '/home/user/common'},
    {'pid': 44284, 'name': 'signalsearchyoke-31', 'cwd': 'C:\\Projects\\SignalSearchYoke'},
]


def test_a_name_its_start_a_pid_or_a_place():
    assert link.choose(FOUND, 'telescopeyoke-f1')['pid'] == 1968137
    assert link.choose(FOUND, 'signal')['pid'] == 44284
    assert link.choose(FOUND, '2189673')['name'] == 'telescopeyoke-1e'
    assert link.choose(FOUND, '3')['pid'] == 2144332


def test_a_project_folder_reaches_a_session_whatever_its_name():
    assert link.choose(FOUND, 'common')['pid'] == 2144332             # 11 Dec 2026: "common" reached none
    assert link.choose(FOUND, 'SignalSearchYoke')['pid'] == 44284     # a Windows folder


def test_an_ambiguous_name_is_refused_with_the_pids():
    with pytest.raises(SystemExit, match='2189673.*1968137'):
        link.choose(FOUND, 'telescopeyoke')


def test_the_reply_line_gives_the_pid(monkeypatch):
    line = link.headed('hello', ('laptop', 'telescopeyoke-1e', 2189673)).splitlines()[0]
    assert '(pid 2189673)' in line and line.endswith('send laptop 2189673 "..."')


def test_a_from_name_must_reach_exactly_one_session(monkeypatch):
    monkeypatch.setattr(link, 'sessions', lambda where: FOUND)
    assert link.sender('laptop:telescopeyoke-1e') == ('laptop', 'telescopeyoke-1e', 2189673)
    assert link.sender('windows:44284') == ('windows', 'signalsearchyoke-31', 44284)
    for bad in ('laptop:telescopeyoke', 'laptop:nobody'):
        with pytest.raises(SystemExit, match='exactly one'):
            link.sender(bad)


def _load_with(config_path, monkeypatch):
    monkeypatch.setenv('CLAUDE_LINK_CONFIG', str(config_path))
    loader = importlib.machinery.SourceFileLoader('claude_link_cfg', str(SCRIPT))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader('claude_link_cfg', loader))
    loader.exec_module(mod)
    return mod


def test_another_installation_names_its_own_places_and_reply_path(tmp_path, monkeypatch):
    """The topology is settings, not code: a machine called lab2, a PC reached as `office`, and the script at
    another path all reach the reply line, and `--from` accepts the new place."""
    cfg = tmp_path / 'claude-link.json'
    cfg.write_text('{"script": "~/bin/claude-link", "here": "lab2", "pc": "office", "places": ["lab2", "lab3"]}')
    mod = _load_with(cfg, monkeypatch)
    assert mod.HERE == 'lab2' and mod.DESKTOP == 'office'
    assert set(mod.PLACES) == {'wsl', 'windows', 'lab2', 'lab3'}
    assert mod.headed('hi', ('lab2', 'alpha-1', 42)).startswith(
        '[claude-link] From alpha-1 (pid 42) on lab2. Reply with: ~/bin/claude-link send lab2 42 "..."')
    if not mod.HERE_ON_DESKTOP:
        assert mod.ssh_host('wsl') == 'office' and mod.ssh_host('lab3') == 'lab3' and mod.ssh_host('lab2') is None


def test_with_no_settings_file_the_original_places_hold(tmp_path, monkeypatch):
    mod = _load_with(tmp_path / 'missing.json', monkeypatch)
    assert mod.SCRIPT == '~/.claude/projects/common/claude-link' and mod.DESKTOP == 'desktop'
    assert mod.HERE in ('wsl', 'laptop') and set(mod.PLACES) == {'wsl', 'windows', 'laptop'}


def test_codex_answers_come_from_its_json_events():
    """`codex exec --json` gives the thread at its start and the answer as the last agent message (31 Dec 2026)."""
    lines = ['{"type":"thread.started","thread_id":"01a2"}', '{"type":"turn.started"}', 'not json',
             '{"type":"item.completed","item":{"type":"reasoning","text":"thinking"}}',
             '{"type":"item.completed","item":{"type":"agent_message","text":"first"}}',
             '{"type":"item.completed","item":{"type":"agent_message","text":"ready"}}']
    assert link.codex_parse(lines) == ("01a2", "ready", None)
    assert link.codex_parse(['{"type":"turn.failed","error":{"message":"usage limit"}}'])[2] == "usage limit"


def test_a_codex_conversation_is_read_only_unless_asked_and_resumed_by_its_thread():
    new = link.codex_command("x", None, "/home/u/p", False)
    assert new[new.index("-s") + 1] == "read-only" and new[new.index("-C") + 1] == "/home/u/p"
    assert link.codex_command("x", None, "/home/u/p", True)[new.index("-s") + 1] == "workspace-write"
    resumed = link.codex_command("x", {"thread": "01a2", "dir": "/home/u/p"}, "/elsewhere", True)
    assert resumed[:3] == [link.CODEX, "exec", "resume"] and "01a2" in resumed and "-s" not in resumed
    assert not any("danger" in a for a in new + resumed)


def test_codex_can_send_and_its_messages_reply_to_its_conversation():
    assert link.sender("codex:review-1") == ("codex", "review-1", None)
    first = link.headed("hi", ("codex", "review-1", None)).splitlines()[0]
    assert first.endswith('send codex review-1 "..."') and "pid" not in first
    with pytest.raises(SystemExit):
        link.sender("codex:bad name")


def test_a_codex_answer_comes_back_to_the_sender(tmp_path, monkeypatch):
    """The background half posts Codex's answer, cut to what a message carries, into the sending session."""
    monkeypatch.setattr(link, "CODEX_STATE", tmp_path)
    monkeypatch.setattr(link, "codex_turn", lambda name, text, d, w: "the answer " + text)
    monkeypatch.setattr(link, "sessions", lambda where: [{"pid": 2114, "name": "hub", "socket": "s"}])
    posted = []
    monkeypatch.setattr(link, "post", lambda where, target, text: posted.append((where, target["pid"], text)))
    (tmp_path / "in").write_text("q")
    link.codex_run(type("A", (), {"outbox": str(tmp_path / "in"), "name": "t", "directory": "/d", "write": False,
                                  "reply_to": "wsl:2114"})())
    assert posted[0][:2] == ("wsl", 2114) and posted[0][2].endswith("the answer q") and not (tmp_path / "in").exists()
