#!/bin/bash
# Stops Logi Options+, adds Smart Actions "Easy-Switch to channel 1" to 3 (then any button can get one from the
# Options+ UI), optionally binds a channel straight to a button, and starts Options+ again (macOS).
# Usage: ./bind-easy-switch-mac.sh [slot channel [gesture]]     e.g. mx-master-4-2b042_c416 1
# With a gesture (up, down, left, right or click) it binds only that custom gesture of the button.
# Run it as yourself, not with sudo: it asks for your password only to edit Options+'s feature-flag cache,
# which lives outside your home folder. Nothing changes until every check below has passed.
set -euo pipefail

SLOT="${1:-}"
CHANNEL="${2:-}"
GESTURE="${3:-}"
[ -z "$SLOT" ] || [ -n "$CHANNEL" ] || { echo "Give the channel too: $0 $SLOT <1-3>" >&2; exit 1; }
BINDING=()
[ -z "$SLOT" ] || BINDING+=(--slot "$SLOT" --channel "$CHANNEL")
[ -z "$GESTURE" ] || BINDING+=(--gesture "$GESTURE")
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOL="$HERE/easy_switch_button.py"
AGENT=logioptionsplus_agent

fail() { echo "Stopped, nothing changed: $*" >&2; exit 1; }

command -v python3 >/dev/null && python3 -c 'import sqlite3' 2>/dev/null \
    || fail "python3 is missing (xcode-select --install provides one)."

# Check: the button slot (if given) exists in Options+'s settings.
[ -z "$SLOT" ] || python3 -I "$TOOL" --list | grep -q "^$SLOT " \
    || fail "no button slot $SLOT. These are the slots: $(python3 -I "$TOOL" --list)"

# Check: the agent's feature-flag cache (on Options+ 3.0 it is /Library/Application Support/Logi/LogiOptionsPlus/).
# find exits 1 on the folders macOS privacy protection hides from it (even from root), so its status is ignored.
CACHE="$( { find "/Library/Application Support" /Users/Shared "$HOME/Library/Application Support" \
    -name features_cache.json -path '*ptions*' 2>/dev/null || true; } | head -1)"
[ -n "$CACHE" ] || fail "Options+'s features_cache.json was not found."
echo "Feature-flag cache: $CACHE"

# Check: the launch agent that runs Options+'s agent, so it can be stopped and started again.
PLISTS=()
for plist in /Library/LaunchAgents/*.plist "$HOME"/Library/LaunchAgents/*.plist; do
    [ -f "$plist" ] && grep -q "$AGENT" "$plist" && PLISTS+=("$plist")
done
[ ${#PLISTS[@]} -gt 0 ] || fail "no launch agent runs $AGENT. Look for it with: grep -l $AGENT /Library/Launch*/*.plist"
echo "Launch agent(s): ${PLISTS[*]}"

start_options() {
    for plist in "${PLISTS[@]}"; do launchctl bootstrap "gui/$(id -u)" "$plist" 2>/dev/null || true; done
    echo "Options+ is starting again."
}

for plist in "${PLISTS[@]}"; do launchctl bootout "gui/$(id -u)" "$plist" 2>/dev/null || true; done
trap start_options EXIT
for _ in $(seq 1 30); do pgrep -x "$AGENT" >/dev/null || break; sleep 0.3; done
pkill -x "$AGENT" 2>/dev/null && sleep 1 || true
pgrep -x "$AGENT" >/dev/null && fail "$AGENT keeps running; something else restarts it."

# The cache belongs to another user, so the tool edits a copy that is then put back in place
# (cp onto the existing file keeps its owner and permissions).
WORK="$(mktemp -d)"
cp "$CACHE" "$WORK/features_cache.json"
sudo cp "$CACHE" "$CACHE.backup-$(date +%Y-%m-%d_%H-%M-%S)"
python3 -I "$TOOL" ${BINDING[@]+"${BINDING[@]}"} --features-cache "$WORK/features_cache.json"
sudo cp "$WORK/features_cache.json" "$CACHE"
echo "Feature-flag cache updated; its backup is next to it."
