#!/usr/bin/env bash
# Build a throwaway spec-kit project wired to the Acme fixture design system.
#
#   ./examples/setup-demo.sh /tmp/demo
#
# The fixture is built so the ladder has to work rather than short-circuit;
# walk it with examples/README.md.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT="$(dirname "$HERE")"

TARGET="/tmp/design-demo"

positional=0
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *)
      if [ "$positional" -eq 0 ]; then TARGET="$1"; positional=1; shift
      else echo "unexpected argument: $1" >&2; exit 2; fi ;;
  esac
done

rm -rf "$TARGET"
specify init "$TARGET" --integration claude --non-interactive --ignore-agent-tools >/dev/null
cd "$TARGET"

specify extension add --dev "$EXT" >/dev/null
specify preset add --dev "$EXT/preset" >/dev/null

# The fixture stands in for a design system package installed from npm.
mkdir -p node_modules/@acme/design-system
cp "$HERE/acme-design-system/inventory.json" node_modules/@acme/design-system/
cp "$HERE/acme-design-system/principles.yml" node_modules/@acme/design-system/principles.yml

cat > .specify/extensions/design/design-config.yml <<'YAML'
adapter: static-json
source: "node_modules/@acme/design-system/inventory.json"
design_system_version: "2.1.0"
principles:
  # Acme publishes its own, so the extension's default set is never read.
  source: "node_modules/@acme/design-system/principles.yml"
YAML

echo "demo ready at $TARGET"
