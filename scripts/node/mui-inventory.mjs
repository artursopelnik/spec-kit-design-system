#!/usr/bin/env node
// Write the inventory file the `mui` adapter reads, from the MUI packages a
// project has installed. Run it in the project root:
//
//   node .specify/extensions/design/scripts/node/mui-inventory.mjs [options]
//
//   --theme <file>   module exporting your theme (default export or `theme`)
//   --out <file>     where to write (default .design-system/inventory.json)
//   --offline        skip the one-line descriptions from mui.com
//
// Nothing about MUI is written down here. Names, props and states come from the
// installed packages, tokens from the theme, descriptions from the index MUI
// publishes at mui.com. Entries without a `from` field are your own: they are
// kept on every run, and win over a generated entry of the same name.
//
// Emits one JSON object on stdout, and exits 1 when nothing was written.

import { existsSync, mkdirSync, readdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, extname, join, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const SITE = "https://mui.com";
const INDEXES = [`${SITE}/material-ui/llms.txt`, `${SITE}/x/llms.txt`];
// On every component, and never a reason to pick one.
const COMMON_PROPS = new Set(["classes", "className", "style", "sx"]);
const STATE_PROPS = new Set([
  "active", "checked", "disabled", "error", "expanded", "indeterminate",
  "loading", "open", "readOnly", "required", "selected",
]);
const SOURCE_FILES = new Set([".js", ".jsx", ".mjs", ".ts", ".tsx"]);
const SKIP_DIRS = new Set(["node_modules", "dist", "build", "out", "coverage"]);

const read = (path) => (existsSync(path) ? readFileSync(path, "utf8") : "");
const compact = (text) => text.replace(/[^a-z0-9]/gi, "").toLowerCase();

/** The `propTypes` block of a component file, one record per prop. */
export function readProps(source, component) {
  // A file may document its helpers too, so the component's own block wins.
  const blocks = [...source.matchAll(/^.*\b(\w+)\.propTypes\b[^=\n]*= \{$/gm)];
  const start = blocks.find(([, name]) => name === component) ?? blocks[0];
  if (!start) return null;
  const body = source.slice(start.index + start[0].length);
  const block = body.slice(0, body.search(/^\}/m));
  const props = [];
  // One entry: an optional doc comment, then `name: type` at the first indent.
  const entry = /(?: {2}\/\*\*\n((?: {3}\*.*\n)*?) {3}\*\/\n)? {2}(['"]?)([\w-]+)\2: ([^]*?)(?=,?\n {2}(?:\/|['"]?[\w-]+['"]?: )|,?\n?$)/g;
  for (const [, comment = "", , name, type] of block.matchAll(entry)) {
    if (COMMON_PROPS.has(name) || /@(ignore|deprecated)\b/.test(comment)) continue;
    const choices = type.match(/\.oneOf\(\[([^\]]*)\]/)?.[1];
    const values = choices ? choices.split(",").map((v) => v.trim().replace(/^['"]|['"]$/g, "")).filter(Boolean) : [];
    props.push({
      name,
      values,
      boolean: /^\w+(?:\.default)?\.bool\b/.test(type),
      default: comment.match(/@default (.+)/)?.[1].trim().replace(/^['"]|['"]$/g, ""),
      required: /\.isRequired$/.test(type.trim()),
    });
  }
  return props;
}

const propLine = (prop) =>
  prop.name +
  (prop.required ? " (required)" : "") +
  (prop.values.length ? `: ${prop.values.join(" | ")}` : prop.boolean ? ": boolean" : "") +
  (prop.default && prop.default.length <= 40 ? ` = ${prop.default}` : "");

/** The documentation pages and the parent a component names in its types. */
export function readDocs(types, name) {
  const comment = [...types.matchAll(/\/\*\*[^]*?\*\//g)].map((m) => m[0]).find((c) => c.includes(`[${name} API]`)) ?? "";
  const [demos, api = ""] = comment.split(/\bAPI:\s*\n/);
  return {
    demos: [...demos.matchAll(/- \[([^\]]+)\]\(([^)]+)\)/g)].map(([, label, url]) => ({ label, url })),
    api: api.match(/- \[[^\]]+ API\]\(([^)]+)\)/)?.[1],
    inherits: api.match(/inherits \[(\w+) API\]/)?.[1],
  };
}

/** `- [Title](/page.md): One line.` from an llms.txt, keyed by page path. */
export function readIndex(text) {
  const pages = {};
  for (const [, url, line] of text.matchAll(/^\s*- \[[^\]]+\]\(([^)]+?)\.md\): (.+)$/gm)) {
    pages[new URL(url, SITE).pathname] = line.trim();
  }
  return pages;
}

const pagePath = (url) => new URL(url, SITE).pathname.replace(/\/$/, "");

async function fetchIndex(urls, notes) {
  const pages = {};
  for (const url of urls) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(15000) });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      Object.assign(pages, readIndex(await response.text()));
    } catch (error) {
      notes.push(`no descriptions from ${url}: ${error.message}`);
    }
  }
  return pages;
}

export function readComponents(directory, packageName, pages) {
  const found = [];
  const demoPages = new Map();
  for (const item of readdirSync(directory, { withFileTypes: true })) {
    const name = item.name;
    if (!item.isDirectory() || !/^[A-Z]/.test(name)) continue;
    const props = readProps(read(join(directory, name, `${name}.js`)), name);
    if (!props) continue;
    const docs = readDocs(read(join(directory, name, `${name}.d.ts`)), name);
    // Exported, but documented nowhere: plumbing, not something to reuse.
    if (!docs.api && !docs.demos.length) continue;
    const own = docs.demos.find(({ label }) => compact(label) === compact(name));
    for (const demo of docs.demos) {
      const page = demoPages.get(demo.label) ?? { ...demo, composes: [] };
      page.composes.push(name);
      demoPages.set(demo.label, page);
    }
    const line = own && pages[pagePath(own.url)];
    const classes = read(join(directory, name, `${name[0].toLowerCase()}${name.slice(1)}Classes.d.ts`));
    const states = [...classes.matchAll(/\/\*\* State class[^]*?\*\/\s*(\w+):/g)].map((m) => m[1]);
    for (const prop of props) if (STATE_PROPS.has(prop.name)) states.push(prop.name);
    found.push({
      name,
      // A part does not repeat the line of its page, or a search for a table
      // would list TableBody and TableCell ahead of Table. `usage` names the page.
      description: line ?? "",
      variants: props.find((prop) => prop.name === "variant")?.values ?? [],
      states: [...new Set(states)],
      props: props.map(propLine),
      ...(docs.inherits && { inherits: docs.inherits }),
      ...(docs.demos.length && { usage: `Shown in: ${docs.demos.map(({ label }) => label).join(", ")}.` }),
      ...(docs.api && { docs: docs.api }),
      from: packageName,
    });
  }
  // A page that is no component of its own but shows several is an arrangement
  // the system documents: a transfer list, a menubar.
  const names = new Set(found.map(({ name }) => compact(name)));
  const patterns = [...demoPages.values()]
    .filter(({ label, url, composes }) => /\/react-[^/]+$/.test(pagePath(url)) && composes.length > 1 && !names.has(compact(label)))
    .map(({ label, url, composes }) => ({
      name: label,
      description: pages[pagePath(url)] ?? "",
      composes,
      docs: url,
      from: packageName,
    }));
  return { components: found, patterns };
}

const px = (value) => (typeof value === "number" ? `${value}px` : value);
const isPlain = (value) => value && typeof value === "object" && !Array.isArray(value);

/** Only the strings and numbers of a theme section; the rest are functions. */
function values(section, format = String) {
  const out = {};
  for (const [key, value] of Object.entries(section ?? {})) {
    if (isPlain(value)) {
      const inner = values(value, format);
      if (Object.keys(inner).length) out[key] = inner;
    } else if (typeof value === "string" || typeof value === "number") out[key] = format(value);
  }
  return out;
}

export function readTheme(theme) {
  const typography = {};
  for (const [name, style] of Object.entries(theme.typography ?? {})) {
    if (isPlain(style) && style.fontSize) {
      typography[name] = values({
        fontSize: px(style.fontSize),
        fontWeight: style.fontWeight,
        lineHeight: style.lineHeight,
      });
    }
  }
  const spacing = {};
  for (const step of [0.5, 1, 1.5, 2, 3, 4, 5, 6, 8]) spacing[step] = theme.spacing(step);
  return {
    tokens: {
      palette: values(theme.palette),
      spacing,
      shape: values(theme.shape, px),
      typography,
      duration: values(theme.transitions?.duration, (ms) => `${ms}ms`),
      zIndex: values(theme.zIndex),
    },
    breakpoints: values(theme.breakpoints?.values, (width) => `${width}px`),
  };
}

function themeFiles(root, directory = root, found = []) {
  for (const item of readdirSync(directory, { withFileTypes: true })) {
    if (item.name.startsWith(".") || SKIP_DIRS.has(item.name)) continue;
    const path = join(directory, item.name);
    if (item.isDirectory()) themeFiles(root, path, found);
    else if (SOURCE_FILES.has(extname(item.name)) && /\b(createTheme|extendTheme)\(/.test(read(path))) {
      found.push(relative(root, path));
    }
  }
  return found;
}

async function loadTheme(root, requireFrom, file, notes) {
  if (file) {
    let loaded;
    try {
      loaded = await import(pathToFileURL(resolve(root, file)).href);
    } catch (error) {
      throw new Error(`could not load the theme from ${file}: ${error.message}`);
    }
    // A CommonJS module arrives with its exports one level down.
    const theme = [loaded.theme, loaded.default, loaded.default?.theme, loaded.default?.default].find((t) => t?.palette);
    if (!theme || typeof theme.spacing !== "function") {
      throw new Error(`${file} exports no MUI theme, as default or as \`theme\``);
    }
    return readTheme(theme);
  }
  const own = themeFiles(root);
  if (own.length) {
    notes.push(`this project has its own theme, so MUI's default tokens were left out. Pass it with --theme: ${own.join(", ")}`);
    return null;
  }
  return readTheme(requireFrom("@mui/material/styles").createTheme());
}

/** Generated entries, with the ones a person wrote kept and put first. */
export function keepOwn(before = [], generated) {
  const own = before.filter((entry) => !entry.from);
  const taken = new Set(own.map(({ name }) => name));
  return [...own, ...generated.filter(({ name }) => !taken.has(name))];
}

async function main() {
  const { values: options } = parseArgs({
    options: {
      theme: { type: "string" },
      out: { type: "string", default: ".design-system/inventory.json" },
      offline: { type: "boolean", default: false },
    },
  });
  const root = process.cwd();
  const notes = [];
  const manifest = JSON.parse(read(join(root, "package.json")) || "{}");
  const packages = Object.keys({ ...manifest.dependencies, ...manifest.devDependencies })
    .filter((name) => /^@mui\/(material|lab|x-.+)$/.test(name))
    .sort();
  if (!packages.includes("@mui/material")) throw new Error("@mui/material is not in this project's package.json");

  const requireFrom = createRequire(join(root, "package.json"));
  const out = resolve(root, options.out);
  const before = JSON.parse(read(out) || "{}");
  const theme = await loadTheme(root, requireFrom, options.theme, notes);
  const pages = options.offline ? {} : await fetchIndex(packages.some((name) => name.includes("/x-")) ? INDEXES : INDEXES.slice(0, 1), notes);

  const components = [];
  const patterns = [];
  const versions = {};
  for (const name of packages) {
    let directory;
    try {
      directory = dirname(requireFrom.resolve(`${name}/package.json`));
    } catch {
      throw new Error(`${name} is not installed. Install the project's packages first`);
    }
    versions[name] = JSON.parse(read(join(directory, "package.json"))).version;
    const result = readComponents(directory, name, pages);
    if (!result.components.length) notes.push(`${name} has no components this script can read`);
    components.push(...result.components);
    patterns.push(...result.patterns);
  }
  if (!components.length) throw new Error("no components found in the installed MUI packages");

  const inventory = {
    ...before,
    ...theme,
    components: keepOwn(before.components, components),
    patterns: keepOwn(before.patterns, patterns),
  };
  if (!theme && before.tokens) notes.push("the tokens already in the file were kept");
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, `${JSON.stringify(inventory, null, 2)}\n`);
  return {
    written: relative(root, out),
    packages: versions,
    components: inventory.components.length,
    patterns: inventory.patterns.length,
    tokens: Boolean(inventory.tokens),
    notes,
  };
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    console.log(JSON.stringify(await main()));
  } catch (error) {
    console.log(JSON.stringify({ written: false, error: error.message }));
    process.exitCode = 1;
  }
}
