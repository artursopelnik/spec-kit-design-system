![Animation in three steps. 1, say what should change: a man writes a short request, filter the booking list. 2, it asks your system: a row of filters and a confirmation are reused, a date range is combined from Calendar and Popover. 3, it builds and checks: your components, your colors and spacing, your design rules, decisions saved for next time.](.github/images/ask-your-design-system.gif)

<h1 align="center">Design System Extension for Spec Kit</h1>

<p align="center">
  <b>You say what should change. Your design system picks the components.</b><br>
  An extension for <a href="https://github.com/github/spec-kit">Spec Kit</a>. Your coding agent asks your design system instead of guessing.<br>
  Free and open source.
</p>

<p align="center">
  <a href="#what-you-get">What you get</a> &bull;
  <a href="#get-started">Get started</a> &bull;
  <a href="#how-it-works">How it works</a> &bull;
  <a href="#your-design-system">Your design system</a> &bull;
  <a href="#faq">FAQ</a>
</p>

<p align="center">
  <a href="https://github.com/artursopelnik/spec-kit-design-system/actions/workflows/ci.yml"><img src="https://github.com/artursopelnik/spec-kit-design-system/actions/workflows/ci.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/artursopelnik/spec-kit-design-system/releases"><img src="https://img.shields.io/badge/version-1.1.0-green" alt="Version 1.1.0"></a>
  <a href="https://github.com/github/spec-kit"><img src="https://img.shields.io/badge/spec--kit-extension-blue?logo=github" alt="Spec Kit extension"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License: MIT"></a>
</p>

## What you get

- **Your components first.** Before anything new is built, the agent has to search what you already have and say why it does not fit.
- **No plan without an answer.** Planning waits until every part of the interface is decided. If your design system cannot be reached, the run stops.
- **Your rules in the spec.** They become numbered requirements with acceptance criteria.
- **A check at the end.** A script looks for raw values and unknown tokens, then a separate review compares the result with the spec. Findings are fixed and checked again.
- **A memory.** Decisions are saved in your repository. The next feature that needs a date range finds the answer there.
- **Any design system.** It works with a command line tool, files or an MCP server. This extension knows no components of its own.

## Get started

You need a [Spec Kit](https://github.com/github/spec-kit) project (`>=1.0.0,<2.0.0`), `bash` and Python `>=3.9` with PyYAML (`pip install pyyaml`). Your design system has to be readable for an agent: a command line tool, a registry or files. A Figma library alone is not enough.

**1. Install the extension and its preset** in your project:

```bash
specify extension add design --from https://github.com/artursopelnik/spec-kit-design-system/archive/refs/tags/v1.1.0.zip
specify preset add --dev .specify/extensions/design/preset
```

**2. Write down what should change.** A few lines are enough, [here is an example](#what-you-write).

**3. Run it** in your coding agent:

```text
/speckit.design.run docs/rfcs/newsletter-footer.md
```

That is the only command you need. The extension detects [which design system](#your-design-system) you use.

<details>
<summary><b>Install from npm or from a clone</b></summary>

From npm:

```bash
npm install --save-dev spec-kit-design-system
specify extension add --dev node_modules/spec-kit-design-system
specify preset add --dev node_modules/spec-kit-design-system/preset
```

From a clone:

```bash
git clone https://github.com/artursopelnik/spec-kit-design-system
specify extension add --dev /path/to/spec-kit-design-system
specify preset add --dev /path/to/spec-kit-design-system/preset
```

The extension is also listed in the Spec Kit community catalog: `specify extension search design`.

</details>

<details>
<summary><b>Try it with a sample design system</b></summary>

From a clone of this repository:

```bash
./examples/setup-demo.sh /tmp/design-demo
cd /tmp/design-demo
```

This creates a project with a small design system: ten components, two patterns, tokens, breakpoints and principles. An existing folder at that path is replaced. [examples/README.md](examples/README.md) shows what to try.

</details>

Found it useful? A star helps others find it.

## What you write

A short document that says what should change and why, also called an RFC. Leave out component names, because finding them is the job of the workflow. If the look is already decided, add it under a design heading.

<details>
<summary><b>See an example</b></summary>

```markdown
# RFC: Newsletter signup in the footer

## Problem
Visitors who like the blog have no way to hear about new posts.

## Proposal
A place in the footer to enter an email address and subscribe. After
subscribing, the visitor sees a confirmation.

## Out of scope
Managing or cancelling subscriptions.

## Acceptance criteria
- [ ] A valid email can be submitted
- [ ] An invalid email shows an error
- [ ] The visitor sees a confirmation afterwards

## Design guidelines
Dark footer band: background `color.surface.inverse`, text `color.text.inverse`.
Field and button sit on one row from `md` up, `space.4` apart.

## Open questions
- Double opt-in by email?
```

</details>

Start from [the template](templates/rfc-template.md). The text can also come from a GitHub issue or a Jira ticket. New features, changes and bug fixes all work the same way.

## How it works

```text
Your text → Clarify → Specify → Plan → Tasks → Implement → Validate → Fix → Verify
```

Your design system is asked before the plan is written. For every part of the interface, the agent climbs the same ladder and stops at the first step that works:

| Step | Question |
|---|---|
| 0. Recall | Has another feature already decided this? |
| 1. Reuse | Does an existing component cover it? For a page, form or section: does a pattern, asked first? |
| 2. Compose (pattern) | Does an existing pattern cover the arrangement? |
| 3. Compose (components) | Can existing components be combined? |
| 4. Extend | Can a component be extended through a sanctioned mechanism? |
| 5. Create | Only when 1 through 4 are documented as insufficient. |

If something new is needed, the agent builds a *lab component*. It lives in your project, uses your tokens and is marked as not part of the design system. A gap record explains why it was needed, so the owners of the design system can decide what to do with it.

<details>
<summary><b>See a gap record</b></summary>

```markdown
# Gap: selection of a start and end date

**Feature**: 003-booking-filters · **Design system**: acme-ds · **Version**: 1.4.2

## What is needed
A control for choosing a start and an end date together, where the two are
validated against each other.

## What was searched
| Candidate | Rung | Why it is insufficient |
|---|---|---|
| DatePicker | reuse | Single date only; no range semantics |
| Calendar | reuse | Display-only; no input affordance |
| Select | reuse | Wrong interaction model; enumerable options only |
| Calendar + Popover + two DatePickers | compose | Range validation has to live above both fields, which the composition cannot express without reaching into DatePicker internals |

## What we are building instead
A lab DateRangeField in `src/components/`, built from the system's tokens and
its Popover primitive, and marked as not part of the design system.

## What the design system could do
Give DatePicker a range mode, or ship the paired control as a pattern.
```

The title names the need, not a component. Otherwise the answer would be decided before the search.

</details>

<details>
<summary><b>The commands behind it</b></summary>

`/speckit.design.run` starts the other two for you. They also run as Spec Kit hooks, so they work if you go phase by phase.

| Command | Hook | Purpose |
|---|---|---|
| `/speckit.design.run <rfc>` | | The whole workflow |
| `/speckit.design.check` | `before_plan` | Asks your design system, walks the ladder, writes the requirements into the spec. Blocks the plan until that is done |
| `/speckit.design.validate` | `after_implement` | The review at the end |

</details>

More: [the workflow in detail](docs/autonomous-workflow.md) and [the architecture](docs/architecture.md).

## Your design system

An adapter tells the extension how to ask your system. It is a short YAML file without rules or component knowledge.

| Adapter | For |
|---|---|
| `shadcn` | [shadcn/ui](https://ui.shadcn.com), via its CLI and registries. It publishes no machine-readable principles, so the default set applies unless you set `principles.source` |
| `mui` | [MUI](https://mui.com) (Material UI and MUI X), via an inventory file the extension writes for you |
| `antd` | [Ant Design](https://ant.design), via an inventory file |
| `chakra` | [Chakra UI](https://chakra-ui.com), via an inventory file |
| `radix` | [Radix UI](https://www.radix-ui.com), via an inventory file |
| `ark-ui` | [Ark UI](https://ark-ui.com), via an inventory file |
| `static-json` | Any system with no CLI: point it at a generated inventory file |
| `markdown-specs` | A design system written down as a folder of Markdown spec files (`foundations/`, `tokens/`, `atoms/`, `molecules/`, `organisms/`), read as it is |
| `example` | Template to copy for your own CLI |

**MUI:** run this once in your project, and again after a MUI update. It reads your installed packages and your theme ([details](docs/adapters.md#mui)):

```bash
node .specify/extensions/design/scripts/node/mui-inventory.mjs --theme src/theme.ts
```

**Ant Design, Chakra UI, Radix UI and Ark UI:** your project generates the inventory file (default `.design-system/inventory.json`, shape in [adapters/static-json.yml](adapters/static-json.yml)). Without it, the run stops.

Do you have one Markdown file per component? `markdown-specs` reads the folder as it is (default `.design-system/specs`, layout in [adapters/markdown-specs.yml](adapters/markdown-specs.yml)).

- [Write your own adapter](docs/adapters.md)
- [Configuration](docs/configuration.md): design rules, your Definition of Done, settings
- [Keep it current](docs/configuration.md#keeping-it-current): find outdated components and raw values in CI

## FAQ

<details>
<summary><b>Why does the run stop before planning?</b></summary>

The design system could not be reached, or a part of the interface has no decision yet. This command names the reason:

```bash
.specify/extensions/design/scripts/bash/ds.sh gate --json
```

While you are trying it out, `gate.enforce: false` turns the stop into a warning. More in [troubleshooting](docs/troubleshooting.md).

</details>

<details>
<summary><b>The design system changed, but I still get old answers. Why?</b></summary>

Answers are remembered for each feature, so your system is not asked the same question twice. `ds.sh cache clear` makes the extension ask again.

</details>

<details>
<summary><b>Why is the preset installed separately?</b></summary>

An extension can only replace the templates of Spec Kit. A preset can add to them, so your own `spec-template` stays as it is.

</details>

<details>
<summary><b>Why Spec Kit?</b></summary>

`/speckit.design.run` takes an RFC to done in one command, and stops only when
continuing would mean guessing: the design system is unreachable, no
principles are in force, or a product question only a person can answer. That
needs three things from the host, and Spec Kit provides all three:

- **A blocking hook before planning.** `before_plan` runs the gate with
  `optional: false`, so a plan cannot start without the design system having
  been asked, and an unreachable design system stops the run instead of being
  skipped.
- **A hook after implementation.** `after_implement` runs validation, so the
  scan and the review rounds happen without anyone remembering to ask.
- **Templates that can be appended to.** The preset adds design sections to
  the spec, plan and constitution without forking Spec Kit's own templates.

OpenSpec, at the time of writing, has none of these: each step is a command a
person invokes, `/opsx:ff` stops before implementation, and `/opsx:verify`
reports without blocking. The gate would become advice. The mechanism itself
(adapters, `scan`, `sync`, the ledger) does not depend on Spec Kit; workflow
detection does, since it reads Spec Kit's artifacts.

</details>

## Contributing

[Pull requests](https://github.com/artursopelnik/spec-kit-design-system/pulls) are welcome. An adapter for another design system helps most, and [docs/adapters.md](docs/adapters.md) shows how to write one. Please run the tests first:

```bash
pip install pytest pyyaml
python -m pytest
```

Found a bug? Open an [issue](https://github.com/artursopelnik/spec-kit-design-system/issues) with the output of `ds.sh gate --json` and `specify --version`. Changes are listed in the [changelog](CHANGELOG.md), releases follow [docs/publishing.md](docs/publishing.md).

Built by [Artur Sopelnik](https://artursopelnik.de) ([LinkedIn](https://www.linkedin.com/in/artur-sopelnik-b93656110/), [me@artursopelnik.de](mailto:me@artursopelnik.de)).

[MIT License](LICENSE)
