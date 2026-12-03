import types

import pytest

from loaders.registry import Source
from loaders.run import main, redact, run, summary
from tests.loaders.fakes import FakeWarehouse


def _source(sid, manual=False):
    return Source(id=sid, name=sid.upper(), publisher="P", url="u", cadence="monthly", licence="L",
                  attribution=("a",), tables=(sid,), module=f"stub.{sid}", stage=1, manual=manual)


def _module(edition="e1", rows=10, fail=None, edition_fail=None, calls=None):
    def get_edition():
        if edition_fail:
            raise edition_fail
        return edition

    def load(client, workdir):
        if calls is not None:
            calls.append(workdir)
        if fail:
            raise fail
        return {"t": rows}

    return types.SimpleNamespace(edition=get_edition, load=load)


def _run(modules, wh=None, manual=(), **kwargs):
    wh = wh or FakeWarehouse()
    sources = [_source(sid, manual=sid in manual) for sid in modules]
    results = run(sources, wh, importer=lambda name: modules[name.split(".")[-1]], **kwargs)
    return wh, results


def test_successful_load_is_logged_with_edition_and_rows():
    wh, results = _run({"a": _module(edition="2026-10", rows=7)})
    assert [(r.source_id, r.status, r.edition) for r in results] == [("a", "success", "2026-10")]
    (row,) = wh.read_log()
    assert (row["status"], row["edition"], row["row_count"], row["table_name"]) == ("success", "2026-10", 7, "t")


def test_unchanged_edition_is_skipped():
    calls = []
    wh, _ = _run({"a": _module()})
    _, results = _run({"a": _module(calls=calls)}, wh=wh)
    assert results[0].status == "skipped"
    assert calls == []


def test_force_reloads_unchanged_edition():
    wh, _ = _run({"a": _module()})
    _, results = _run({"a": _module()}, wh=wh, force=True)
    assert results[0].status == "success"


def test_new_edition_is_loaded():
    wh, _ = _run({"a": _module(edition="e1")})
    _, results = _run({"a": _module(edition="e2")}, wh=wh)
    assert (results[0].status, results[0].edition) == ("success", "e2")


def test_one_failure_does_not_stop_the_others():
    wh, results = _run({"a": _module(), "b": _module(fail=RuntimeError("header moved")), "c": _module()})
    assert [r.status for r in results] == ["success", "failed", "success"]
    failed = [row for row in wh.read_log() if row["status"] == "failed"]
    assert [(row["source_id"], row["message"]) for row in failed] == [("b", "RuntimeError: header moved")]


def test_edition_lookup_error_marks_that_source_failed_only():
    _, results = _run({"a": _module(edition_fail=LookupError("no file published")), "b": _module()})
    assert [(r.source_id, r.status) for r in results] == [("a", "failed"), ("b", "success")]
    assert "no file published" in results[0].message


def test_only_runs_the_named_source():
    _, results = _run({"a": _module(), "b": _module()}, only="b")
    assert [r.source_id for r in results] == ["b"]


def test_unknown_source_name_raises():
    with pytest.raises(ValueError, match="unknown source: zzz"):
        _run({"a": _module()}, only="zzz")


def test_summary_names_the_failing_source():
    _, results = _run({"a": _module(), "b": _module(fail=RuntimeError("boom"))})
    text = summary(results)
    assert "| b | failed |" in text and "boom" in text
    assert "| a | success |" in text


def test_exit_code_is_one_when_any_source_failed(tmp_path, monkeypatch):
    modules = {"a": _module(), "b": _module(fail=RuntimeError("boom"))}
    out = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(out))
    code = main([], sources=[_source(s) for s in modules], client=FakeWarehouse(),
                importer=lambda name: modules[name.split(".")[-1]])
    assert code == 1
    assert "| b | failed |" in out.read_text()


def test_exit_code_is_zero_when_all_succeed_or_skip():
    modules = {"a": _module()}
    wh = FakeWarehouse()
    args = dict(sources=[_source("a")], client=wh, importer=lambda name: modules["a"])
    assert main([], **args) == 0
    assert main([], **args) == 0


def test_manual_source_is_skipped_in_a_full_run():
    calls = []
    wh, results = _run({"a": _module(), "m": _module(calls=calls)}, manual=("m",))
    assert [r.source_id for r in results] == ["a"]
    assert calls == []
    assert [row["source_id"] for row in wh.read_log()] == ["a"]


def test_manual_source_loads_when_named():
    wh, results = _run({"a": _module(), "m": _module()}, manual=("m",), only="m")
    assert [(r.source_id, r.status) for r in results] == [("m", "success")]
    assert [row["source_id"] for row in wh.read_log()] == ["m"]


def test_redact_drops_query_strings():
    message = "HTTPError: 403 for url: https://api.example.gov/data?get=NAME&key=abc123secret"
    assert redact(message) == "HTTPError: 403 for url: https://api.example.gov/data?<query removed>"


def test_redact_blanks_known_secrets(monkeypatch):
    monkeypatch.setenv("EXAMPLE_API_KEY", "s3cret-value-123")
    assert redact("auth failed with s3cret-value-123 in header") == "auth failed with <redacted> in header"


def test_redact_blanks_the_energy_certificate_token(monkeypatch):
    monkeypatch.setenv("EPC_API_TOKEN", "epc-token-value-456")
    assert redact("RuntimeError: Bearer epc-token-value-456 refused") == "RuntimeError: Bearer <redacted> refused"


def test_redact_leaves_plain_messages():
    assert redact("ValueError: no rows in https://example.org/file.csv") == (
        "ValueError: no rows in https://example.org/file.csv")
