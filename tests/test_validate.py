"""The design system's own `validate`, run by `ds.sh scan` right after it reads.

Four rules, each a way a validation round could pass when it should not:

- it runs on every scan where the adapter maps it, on the files the scan read,
  never a glob a validator's own matcher would read its own way;
- its error-severity findings are violations, counted with the scan's;
- a finding at the same file and line as a scan finding is one finding;
- a mapped validator that does not answer blocks, rather than reading as clean.
"""

from __future__ import annotations

import json
import textwrap

import pytest


TOKENS = {"color": {"fg": "#000000"}, "space": {"3": "12px"}}

LINTER = """\
#!/usr/bin/env python3
import json, pathlib, sys
here = pathlib.Path(__file__).parent
(here / "lint-argv.json").write_text(json.dumps(sys.argv[1:]))
out = here / "lint-output.txt"
sys.stdout.write(out.read_text() if out.exists() else "")
code = here / "lint-exit"
sys.exit(int(code.read_text()) if code.exists() else 0)
"""


@pytest.fixture
def linted(project, write_config):
    """A static inventory whose project maps `validate` to a linter of its own."""
    inventory = project / ".design-system" / "inventory.json"
    inventory.parent.mkdir(parents=True, exist_ok=True)
    inventory.write_text(json.dumps({"components": [], "tokens": TOKENS}), encoding="utf-8")
    linter = project / "lint.py"
    linter.write_text(LINTER, encoding="utf-8")
    linter.chmod(0o755)
    write_config({
        "adapter": "static-json",
        "validation": {"source_globs": ["src/**/*"]},
        "capabilities": {
            "validate": {
                "bin": "./lint.py",
                "args": ["--format", "json", "{target}"],
                "answer_exit_codes": [1],
            }
        },
    })
    return project


def source(project, name: str, text: str):
    path = project / "src" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def lint_says(project, output, exit_code: int = 0) -> None:
    text = output if isinstance(output, str) else json.dumps(output)
    (project / "lint-output.txt").write_text(text, encoding="utf-8")
    (project / "lint-exit").write_text(str(exit_code), encoding="utf-8")


def lint_argv(project) -> list[str]:
    return json.loads((project / "lint-argv.json").read_text(encoding="utf-8"))


def scan(design, paths=None):
    return design.scan_implementation(design.DesignSystem.resolve(), paths)


def run_cli(design, capsys, monkeypatch, argv):
    monkeypatch.setattr("sys.argv", ["design", *argv])
    code = 0
    try:
        design.main()
    except SystemExit as exc:
        code = exc.code
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 1
    return code, json.loads(lines[0])


# --- it runs, on paths --------------------------------------------------------


def test_the_scan_runs_the_validator_on_the_files_it_read(design, linted, feature):
    source(linted, "a/One.tsx", "export const One = () => null;\n")
    source(linted, "b/Two.css", ".x { color: var(--color-fg); }\n")
    lint_says(linted, [])
    result = scan(design)
    assert result["validate"]["ran"] is True and result["validate"]["available"] is True
    assert result["validate"]["target_kind"] == "files"
    argv = lint_argv(linted)
    assert argv[:2] == ["--format", "json"]
    assert sorted(argv[2:]) == ["src/a/One.tsx", "src/b/Two.css"]


def test_the_validator_is_never_handed_a_glob(design, linted, feature):
    """The config says `src/**/*`; the validator sees what that matched."""
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, [])
    scan(design)
    assert not any("*" in arg or "?" in arg for arg in lint_argv(linted))


def test_many_files_are_handed_over_as_their_directories(design, linted, feature, monkeypatch):
    monkeypatch.setattr(design, "VALIDATE_FILE_TARGETS", 2)
    for name in ("a/One.tsx", "a/deep/Two.tsx", "b/Three.tsx"):
        source(linted, name, "export const X = () => null;\n")
    lint_says(linted, [])
    result = scan(design)
    assert result["validate"]["target_kind"] == "directories"
    # `src/a/deep` sits inside `src/a`, so it is not handed over twice.
    assert sorted(lint_argv(linted)[2:]) == ["src/a", "src/b"]


def test_without_a_mapping_nothing_runs_and_nothing_blocks(design, project, write_config, feature):
    inventory = project / ".design-system" / "inventory.json"
    inventory.parent.mkdir(parents=True, exist_ok=True)
    inventory.write_text(json.dumps({"components": [], "tokens": TOKENS}), encoding="utf-8")
    write_config({"adapter": "static-json", "validation": {"source_globs": ["src/**/*"]}})
    source(project, "One.tsx", "export const One = () => null;\n")
    result = scan(design)
    assert result["validate"] == {"mapped": False, "ran": False}
    assert result["validate_blocked"] is False


def test_nothing_scanned_hands_the_validator_nothing(design, linted, feature):
    result = scan(design, ["nope/**"])
    assert result["validate"]["ran"] is False
    assert not (linted / "lint-argv.json").exists()


# --- what it says counts ------------------------------------------------------


def test_an_error_from_the_validator_is_a_violation(design, linted, feature):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, [
        {"file": "src/One.tsx", "line": 1, "severity": "error", "rule": "ds/no-bespoke",
         "message": "Use Button"},
        {"file": "src/One.tsx", "line": 1, "severity": "warning", "message": "Prefer Stack"},
    ], exit_code=1)
    result = scan(design)
    assert result["validate"]["error_count"] == 1
    assert result["validate"]["warning_count"] == 1
    assert result["violation_count"] == 1, "a warning is not a violation; the error is"


def test_eslint_shaped_output_is_read_per_message(design, linted, feature):
    """A list of files, each with its messages and numeric severities."""
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, [{
        "filePath": str(linted / "src" / "One.tsx"),
        "messages": [
            {"ruleId": "ds/token", "severity": 2, "message": "raw colour", "line": 3},
            {"ruleId": "ds/spacing", "severity": 1, "message": "odd gap", "line": 4},
        ],
    }], exit_code=1)
    findings = scan(design)["validate_findings"]
    assert [(f["file"], f["line"], f["severity"], f["rule"]) for f in findings] == [
        ("src/One.tsx", 3, "error", "ds/token"),
        ("src/One.tsx", 4, "warning", "ds/spacing"),
    ]


def test_a_finding_nobody_graded_is_an_error(design):
    findings = design.validate_findings(design.Path("."), [{"file": "a.tsx", "message": "bad"}])
    assert findings[0]["severity"] == "error"


def test_prose_from_the_validator_cannot_pass_for_clean(design, linted, feature):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, "src/One.tsx: something is wrong\n", exit_code=1)
    result = scan(design)
    assert result["validate"]["error_count"] == 1
    assert result["validate_findings"][0].get("unparsed") is True


def test_an_empty_answer_is_a_clean_answer(design, linted, feature):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, "")
    result = scan(design)
    assert result["validate"]["available"] is True
    assert result["validate"]["error_count"] == 0 and result["violation_count"] == 0


# --- one place, one finding ---------------------------------------------------


def test_the_scan_and_the_validator_at_one_place_are_one_finding(design, linted, feature):
    source(linted, "Row.css", ".row {\n  padding: 13px;\n}\n")
    lint_says(linted, [
        {"file": "src/Row.css", "line": 2, "severity": "error", "rule": "ds/no-raw-spacing",
         "message": "use a space token"},
        {"file": "src/Row.css", "line": 1, "severity": "warning", "message": "selector depth"},
    ], exit_code=1)
    result = scan(design)
    by_place = {(f["file"], f["line"]): f for f in result["findings"]}
    assert len(result["findings"]) == 2

    merged = by_place[("src/Row.css", 2)]
    assert merged["sources"] == ["scan", "validate"]
    assert merged["severity"] == "violation"
    assert merged["scan"][0]["value"] == "13px"
    assert merged["validate"][0]["rule"] == "ds/no-raw-spacing"

    alone = by_place[("src/Row.css", 1)]
    assert alone["sources"] == ["validate"] and alone["severity"] == "warning"
    # One place, one violation: counted the way it will be fixed.
    assert result["violation_count"] == 1


def test_a_validator_error_makes_a_place_a_violation_without_tokens(design):
    """Without a token layer a raw value is a note, but the validator's error
    at the same place still makes it a violation."""
    merged = design.merge_findings(
        [{"file": "a.css", "line": 2, "kind": "length", "value": "13px"}],
        False,
        [{"file": "a.css", "line": 2, "severity": "error", "rule": "r", "message": "m"}],
    )
    assert len(merged) == 1 and merged[0]["severity"] == "violation"
    only_scan = design.merge_findings(
        [{"file": "a.css", "line": 2, "kind": "length", "value": "13px"}], False, []
    )
    assert only_scan[0]["severity"] == "note"


# --- it fails closed ----------------------------------------------------------


def test_a_validator_that_crashes_blocks(design, linted, feature, capsys, monkeypatch):
    """Exit 2 is not declared as an answer: the validator was not asked."""
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, "", exit_code=2)
    code, result = run_cli(design, capsys, monkeypatch, ["scan", "--strict"])
    assert result["validate"]["available"] is False
    assert result["validate_blocked"] is True
    assert result["violation_count"] == 0, "the code itself is clean"
    assert code == 1 and result["failed"] is True
    assert any(note.startswith("validate:") for note in result["notes"])


def test_a_declared_exit_code_with_nothing_printed_is_a_crash(design, linted, feature):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, "", exit_code=1)
    result = scan(design)
    assert result["validate"]["available"] is False and result["validate_blocked"] is True


def test_strict_fails_on_a_validator_error_alone(design, linted, feature, capsys, monkeypatch):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, [{"file": "src/One.tsx", "line": 1, "severity": "error",
                        "message": "x"}], exit_code=1)
    code, result = run_cli(design, capsys, monkeypatch, ["scan", "--strict"])
    assert result["raw_value_count"] == 0
    assert code == 1 and result["violation_count"] == 1


def test_strict_passes_when_the_validator_only_warns(design, linted, feature, capsys, monkeypatch):
    source(linted, "One.tsx", "export const One = () => null;\n")
    lint_says(linted, [{"file": "src/One.tsx", "line": 1, "severity": "warning",
                        "message": "x"}], exit_code=0)
    code, result = run_cli(design, capsys, monkeypatch, ["scan", "--strict"])
    assert code == 0 and result["failed"] is False


def test_an_undeclared_nonzero_exit_is_still_unavailable_elsewhere(
    design, project, write_config, fake_cli
):
    """`answer_exit_codes` is opt-in per mapping; nothing else changed."""
    write_config({"adapter": "fake"})
    result = design.DesignSystem.resolve().ask("component", name="boom")
    assert result["available"] is False and result["exit_code"] == 3


# --- by hand, the same rule ---------------------------------------------------


def test_query_validate_refuses_a_glob(design, linted, feature, capsys, monkeypatch):
    source(linted, "One.tsx", "export const One = () => null;\n")
    _, result = run_cli(design, capsys, monkeypatch, ["query", "validate", "src/**/*.tsx"])
    assert result["available"] is False and "glob" in result["reason"]
    assert not (linted / "lint-argv.json").exists()


def test_query_validate_takes_files_and_directories(design, linted, feature, capsys, monkeypatch):
    source(linted, "One.tsx", "export const One = () => null;\n")
    source(linted, "sub/Two.tsx", "export const Two = () => null;\n")
    lint_says(linted, [])
    _, result = run_cli(
        design, capsys, monkeypatch, ["query", "validate", "src/One.tsx", "src/sub"]
    )
    assert result["available"] is True
    assert lint_argv(linted)[2:] == ["src/One.tsx", "src/sub"]


def test_a_path_with_brackets_is_a_path_when_it_exists(design, linted, feature, capsys, monkeypatch):
    """Route folders like `[id]` look like a glob and are not one."""
    source(linted, "[id]/page.tsx", "export default () => null;\n")
    lint_says(linted, [])
    _, result = run_cli(design, capsys, monkeypatch, ["query", "validate", "src/[id]/page.tsx"])
    assert result["available"] is True
    assert lint_argv(linted)[2:] == ["src/[id]/page.tsx"]


def test_query_validate_refuses_a_path_that_does_not_exist(
    design, linted, feature, capsys, monkeypatch
):
    _, result = run_cli(design, capsys, monkeypatch, ["query", "validate", "src/Gone.tsx"])
    assert result["available"] is False and "not a file or directory" in result["reason"]
