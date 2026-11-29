#!/usr/bin/env bash
# link-configs.sh — Symlink config directories to $XDG_CONFIG_HOME/
# Purpose: Creates symlinks from this repo's config/ subdirectories to $XDG_CONFIG_HOME/.
# Flags:
#   --force      — replace existing configs (backs up by default)
#   --no-backup  — skip backup when using --force (destructive!)
# Behavior:
#   - Skips directories that are already correctly symlinked
#   - Backs up existing configs to ~/.config_backup_<timestamp>/
#   - Runtime scripts ship executable in Git
# Environment:
#   HYPR_DOTS — override the repo path (default: directory containing this script)
# CAUTION: Bugs in this script can delete user configs. Test changes carefully.
set -euo pipefail

HYPR_DOTS="$(cd -- "${HYPR_DOTS:-$(dirname -- "${BASH_SOURCE[0]}")}" && pwd -P)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
CONFIG_SRC="$HYPR_DOTS/config"
FORCE=0
BACKUP=1
BACKUP_DIR=""

info() {
	printf '[INFO] %s\n' "$1"
}

warn() {
	printf '[WARN] %s\n' "$1" >&2
}

error() {
	printf '[ERROR] %s\n' "$1" >&2
}

# -------------------------------
# Parse args
# -------------------------------
for arg in "$@"; do
	case "$arg" in
		-h|--help) echo "Usage: $0 [--force [--no-backup]]"; exit 0 ;;
		--force) FORCE=1 ;;
		--no-backup) BACKUP=0 ;;
		*) error "Unknown option: $arg" >&2; exit 2 ;;
	esac
done

# -------------------------------
# Checks
# -------------------------------
if [ ! -d "$CONFIG_SRC" ]; then
	error "config/ directory not found in $HYPR_DOTS"
	exit 1
fi

mkdir -p -- "$CONFIG_HOME"
CONFIG_HOME="$(cd -- "$CONFIG_HOME" && pwd -P)"
# Serialize replacements and backups when two installers target the same home.
exec {lock_fd}<"$CONFIG_HOME"
flock "$lock_fd"

# -------------------------------
# Link configs
# -------------------------------
python3 -B "$HYPR_DOTS/scripts/migrate_config.py" prepare
"$HYPR_DOTS/scripts/theme.py" init
for dir in "$CONFIG_SRC"/*; do
	[ -d "$dir" ] || continue

	name="$(basename "$dir")"
	target="$CONFIG_HOME/$name"
	view="$CONFIG_HOME/hypr-dots-preferences/theme/apps/$name"

	# Never move or remove the checkout containing our sources.
	if [[ "$dir" == "$target" ]]; then
		continue
	elif [[ "$HYPR_DOTS/" == "$target/"* ]]; then
		error "Destination contains the checkout: $target" >&2
		exit 1
	fi

	# If correct symlink already exists → skip
	if [[ -L "$target" && "$(readlink "$target")" == "$view" ]]; then
		info "$name already linked — skipping"
		continue
	fi

	# Upgrade direct checkout links and links to a relocated project view.
	if [[ -L "$target" && ( "$target" -ef "$dir" || "$target" -ef "$view" ||
		"$(readlink "$target")" == "$CONFIG_HOME/hypr-dots-theme/apps/$name" ) ]]; then
		ln -sfnT -- "$view" "$target"
		continue
	fi

	saved=""
	# If something exists at target
	if [[ -e "$target" || -L "$target" ]]; then
		if [ "$FORCE" -eq 1 ]; then
			if [ "$BACKUP" -eq 1 ]; then
				if [[ -z "$BACKUP_DIR" ]]; then
					BACKUP_DIR="$(mktemp -d "$HOME/.config_backup_$(date +%s)_XXXXXX")"
				fi
				warn "Backing up $target → $BACKUP_DIR/"
				saved="$BACKUP_DIR/$name"
				mv -T -- "$target" "$saved"
			else
				warn "Removing $target"
				rm -rf -- "$target"
			fi
		else
			warn "$target exists — skipping (use --force to replace)"
			continue
		fi
	fi

	if ! ln -sT -- "$view" "$target"; then
		# Roll back this replacement if link creation failed after backup.
		if [[ -n "$saved" && ! -e "$target" && ! -L "$target" ]]; then
			mv -T -- "$saved" "$target"
		fi
		exit 1
	fi
	info "linked $target → $view"
done

# Wofi discovers desktop entries in the XDG applications directory.
applications="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
launcher="$applications/io.github.hyprdots.Settings.desktop"
mkdir -p -- "$applications"
launcher_src="$CONFIG_HOME/hypr-dots-preferences/theme/apps/hypr/scripts/io.github.hyprdots.Settings.desktop"
if [[ -L "$launcher" && "$(readlink "$launcher")" != "$launcher_src" && ( "$launcher" -ef "$launcher_src" ||
	"$(readlink "$launcher")" == "$CONFIG_HOME/hypr-dots-theme/apps/hypr/scripts/io.github.hyprdots.Settings.desktop" ) ]]; then
	ln -sfnT -- "$launcher_src" "$launcher"
elif [[ ! -e "$launcher" && ! -L "$launcher" ]]; then
	ln -sT -- "$launcher_src" "$launcher"
elif [[ ! "$launcher" -ef "$HYPR_DOTS/scripts/io.github.hyprdots.Settings.desktop" ]]; then
	warn "$launcher exists — keeping existing launcher"
fi

python3 -B "$HYPR_DOTS/scripts/migrate_config.py" finish
info "Done."
