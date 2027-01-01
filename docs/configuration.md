# Configuration

Rules, checks and settings. Most projects need one line, and `adapter: auto` needs none.

## Principles

Principles are the rules the work is held to. They resolve from exactly one
source, never merged:

```text
1. your design system's CLI      ──┐
2. static data it ships          ──┼── first one that answers wins
3. a small default set           ──┘
```

The default set is fourteen broadly applicable principles: semantic markup,
keyboard operation, focus, touch targets, reflow, reduced motion, state
coverage, token use. It carries no colors, breakpoints or sizes, because those
belong to your system.

If your system publishes principles without a CLI, name the file:

```yaml
principles:
  source: "node_modules/@acme/design-system/principles.yml"
```

See [principles/example.yml](../principles/example.yml) for the shape.

## Definition of Done

Principles are your design system's rules. A Definition of Done is your team's,
so the DoD is never asked of the design system, and **nothing ships as a
default**. If you keep one, write it in
`.specify/extensions/design/definition-of-done.md` as a plain list:

```markdown
# Definition of Done

Agreed in the design system guild, revisit each quarter.

- Unit tests for every new component
- A Storybook story per variant
- Changelog entry
- Design review signed off by someone who did not build it
```

No schema, no ids, no `verify` field. Headings and prose around the list are
ignored; the bullets are the DoD. Validation checks each item against what was
actually built and raises unmet ones as ordinary `DS-F-nnn` findings, so they go
through the same fix loop as everything else, and the feature is not done until
they are resolved or argued in writing.

That list is an example to copy and edit, not a starting set. A DoD that arrived
with an extension would raise findings against rules nobody at your place agreed
to, which is why the file is empty until you write it. No file means no DoD:
nothing is checked, nothing nags. To keep it elsewhere, a shared file in a
monorepo or one your design system package ships, point `dod.source` at it.

## Configuration

For most projects the whole file
(`.specify/extensions/design/design-config.yml`) is one line:

```yaml
adapter: shadcn # or auto (default), mui, antd, chakra, radix, ark-ui, static-json, markdown-specs, your own
```

Everything else is optional and documented in
[config-template.yml](../config-template.yml): a `bin` override, a `cwd` for
monorepos, a principles `source`, a `dod.source`, per-capability overrides,
`workflow.max_validation_rounds`, `cache` settings, and `gate.enforce: false`
while adopting.
`SPECKIT_DESIGN_*` environment variables and a gitignored
`design-config.local.yml` override the committed config.

## Keeping it current

A design system ships; what the project wrote against the old one does not
update itself. Two commands keep that visible, and both run in CI:

```bash
ds=.specify/extensions/design/scripts/bash/ds.sh
$ds sync record            # once: snapshot what the design system offers, and commit it
$ds sync --strict          # later: what was removed, deprecated or changed since,
                           # and which specs, ledger decisions and code still name it
$ds scan --strict --path "src/**/*.tsx"   # hardcoded values where a token exists
```

`sync` compares the design system's components and tokens with the committed
snapshot (`.specify/memory/design-system-snapshot.json`) and lists every line in
`specs/`, the implementation and the decision ledger that names something that
moved. After the references are dealt with, `sync record` takes the new
snapshot. `scan` reports literal colours, lengths, font stacks, durations,
z-indices, opacities and font weights, and names the token that already carries
the value where there is one. Without `--strict` both only report; with it they
exit 1, so a pipeline can fail on them. A design system that cannot be asked
fails the check rather than passing it.

The version prior decisions are checked against is read from the installed
design system package (or `design_system_package`, or `design_system_version` in
config), so staleness no longer depends on someone remembering to bump a number.
