"""The script that writes the inventory the `mui` adapter reads.

Run against a small stand-in for an installed MUI, in the shape the real
packages have. CI runs it against the real ones too.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "node" / "mui-inventory.mjs"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")

BUTTON_JS = """
process.env.NODE_ENV !== "production" ? ButtonLabel.propTypes /* remove-proptypes */ = {
  /**
   * Not a prop of Button.
   */
  helper: _propTypes.default.node
} : void 0;
process.env.NODE_ENV !== "production" ? Button.propTypes /* remove-proptypes */ = {
  // Warning
  /**
   * @ignore
   */
  secret: _propTypes.default.string,
  /**
   * @deprecated Use `variant`.
   */
  look: _propTypes.default.string,
  /**
   * If `true`, the component is disabled.
   * @default false
   */
  disabled: _propTypes.default.bool,
  'aria-label': (0, _chain.default)(_propTypes.default.string, props => {
    return null;
  }),
  onClick: _propTypes.default.func.isRequired,
  sx: _propTypes.default.object,
  /**
   * The variant to use.
   * @default 'text'
   */
  variant: _propTypes.default.oneOfType([_propTypes.default.oneOf(['contained', 'text']), _propTypes.default.string])
} : void 0;
"""

DOCS = """
/**
 *
 * Demos:
 *
%s
 *
 * API:
 *
 * - [%s API](https://mui.com/material-ui/api/%s/)
%s */
"""


def component(package: Path, name: str, source: str, demos: list[str], inherits: str = "") -> None:
    folder = package / name
    folder.mkdir(parents=True)
    (folder / f"{name}.js").write_text(source.replace("Button.", f"{name}."))
    if demos:
        links = "\n".join(
            f" * - [{demo}](https://mui.com/material-ui/react-{demo.lower().replace(' ', '-')}/)"
            for demo in demos
        )
        parent = f" * - inherits [{inherits} API](https://mui.com/material-ui/api/x/)\n" if inherits else ""
        (folder / f"{name}.d.ts").write_text(DOCS % (links, name, name.lower(), parent))


@pytest.fixture
def mui(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"@mui/material": "^9.0.0"}}))
    package = tmp_path / "node_modules" / "@mui" / "material"
    component(package, "Button", BUTTON_JS, ["Button", "Transfer List"], "ButtonBase")
    component(package, "Checkbox", BUTTON_JS, ["Checkbox", "Transfer List"])
    component(package, "Plumbing", BUTTON_JS, [])
    (package / "Button" / "buttonClasses.d.ts").write_text(
        "/** Styles applied to the root element. */\nroot: string;\n"
        "/** State class applied to the root element if focused. */\nfocusVisible: string;\n"
    )
    (package / "package.json").write_text(json.dumps({"name": "@mui/material", "version": "9.1.0"}))
    (package / "styles").mkdir()
    (package / "styles" / "index.js").write_text(
        "exports.createTheme = () => ({ palette: { mode: 'light', primary: { main: '#1976d2' }, tint() {} },"
        " spacing: (n) => `${n * 8}px`, shape: { borderRadius: 4 },"
        " typography: { h1: { fontSize: 96 } }, breakpoints: { values: { xs: 0, md: 900 } } });"
    )
    return tmp_path


def generate(project: Path, *args: str) -> tuple[dict, dict, int]:
    done = subprocess.run(
        ["node", str(SCRIPT), "--offline", *args], cwd=project, capture_output=True, text=True
    )
    out = project / ".design-system" / "inventory.json"
    return json.loads(done.stdout), json.loads(out.read_text()) if out.exists() else {}, done.returncode


def named(entries: list[dict], name: str) -> dict:
    return next(entry for entry in entries if entry["name"] == name)


def test_a_component_is_read_from_the_installed_package(mui):
    report, inventory, code = generate(mui)
    assert code == 0 and report["packages"] == {"@mui/material": "9.1.0"}
    button = named(inventory["components"], "Button")
    assert button["props"] == [
        "disabled: boolean = false",
        "aria-label",
        "onClick (required)",
        "variant: contained | text = text",
    ]
    assert button["variants"] == ["contained", "text"]
    assert button["states"] == ["focusVisible", "disabled"]
    assert button["inherits"] == "ButtonBase"


def test_a_part_does_not_outrank_the_component_it_belongs_to(
    mui, design, project, write_config
):
    package = mui / "node_modules" / "@mui" / "material"
    component(package, "ButtonLabel", BUTTON_JS, ["Button"])
    generate(mui)
    write_config({"adapter": "mui", "source": str(mui / ".design-system" / "inventory.json")})
    hits = design.DesignSystem.resolve().ask("search", query="button")["data"]
    assert [hit["name"] for hit in hits][:2] == ["Button", "ButtonLabel"]
    assert "props" not in hits[0]


def test_undocumented_exports_are_left_out(mui):
    _, inventory, _ = generate(mui)
    assert [entry["name"] for entry in inventory["components"]] == ["Button", "Checkbox"]


def test_a_page_without_a_component_of_its_own_is_a_pattern(mui):
    _, inventory, _ = generate(mui)
    assert [(p["name"], p["composes"]) for p in inventory["patterns"]] == [
        ("Transfer List", ["Button", "Checkbox"])
    ]


def test_the_default_theme_gives_tokens_and_breakpoints(mui):
    _, inventory, _ = generate(mui)
    assert inventory["tokens"]["palette"] == {"mode": "light", "primary": {"main": "#1976d2"}}
    assert inventory["tokens"]["spacing"]["2"] == "16px"
    assert inventory["tokens"]["typography"] == {"h1": {"fontSize": "96px"}}
    assert inventory["breakpoints"] == {"xs": "0px", "md": "900px"}


def test_default_tokens_never_stand_in_for_the_projects_own_theme(mui):
    """Writing MUI's blue into the file of a project that themed it red would
    make the scan and the spec hold the work to the wrong values."""
    (mui / "src").mkdir()
    (mui / "src" / "theme.js").write_text("export default createTheme({})")
    report, inventory, _ = generate(mui)
    assert "tokens" not in inventory and report["tokens"] is False
    assert "src/theme.js" in report["notes"][0]


def test_the_projects_theme_is_read_when_named(mui):
    (mui / "theme.mjs").write_text(
        "export const theme = { palette: { primary: { main: 'red' } }, spacing: (n) => `${n * 4}px` };"
    )
    _, inventory, _ = generate(mui, "--theme", "theme.mjs")
    assert inventory["tokens"]["palette"]["primary"]["main"] == "red"
    assert inventory["tokens"]["spacing"]["2"] == "8px"


def test_a_theme_that_cannot_be_read_writes_nothing(mui):
    (mui / "theme.mjs").write_text("export default {};")
    for name in ("theme.mjs", "missing.mjs"):
        report, inventory, code = generate(mui, "--theme", name)
        assert code == 1 and report["written"] is False and name in report["error"]
        assert inventory == {}


def test_entries_a_person_wrote_survive_the_next_run(mui):
    generate(mui)
    path = mui / ".design-system" / "inventory.json"
    inventory = json.loads(path.read_text())
    inventory["principles"] = "One primary action per view."
    inventory["components"] += [{"name": "MoneyField"}]
    inventory["components"] = [c for c in inventory["components"] if c["name"] != "Button"]
    inventory["components"].append({"name": "Button", "description": "Our wrapper"})
    path.write_text(json.dumps(inventory))

    _, again, _ = generate(mui)
    assert again["principles"] == "One primary action per view."
    assert [c["name"] for c in again["components"]] == ["MoneyField", "Button", "Checkbox"]
    assert named(again["components"], "Button") == {"name": "Button", "description": "Our wrapper"}


def test_a_project_without_mui_is_refused(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    report, inventory, code = generate(tmp_path)
    assert code == 1 and "@mui/material" in report["error"] and inventory == {}


def test_the_published_index_is_read_by_page():
    text = "- [React Button component](https://mui.com/material-ui/react-button.md): Takes actions.\\n" \
           "  - [Date Picker](/x/react-date-pickers/date-picker.md): Selects a date.\\n"
    code = f"import('{SCRIPT.as_uri()}').then((m) => console.log(JSON.stringify(m.readIndex('{text}'))))"
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == {
        "/material-ui/react-button": "Takes actions.",
        "/x/react-date-pickers/date-picker": "Selects a date.",
    }


def test_the_gate_names_the_script_while_the_file_is_missing(design, project, write_config):
    write_config({"adapter": "mui"})
    reason = design.DesignSystem.resolve().probe["reason"]
    assert "not found" in reason and "scripts/node/mui-inventory.mjs" in reason
