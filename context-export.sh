#!/bin/bash
# context-export.sh
#
# A universal project context dumper for feeding LLMs.
# Creates a project snapshot with file contents and a filtered directory tree.
#
# Verbosity Levels:
#   (no flag): list paths only; dump contents of [important] files
#   -v:       dump all non-ignored files (respects .gitignore + [notImportant])
#   -vv:      dump all files except [notImportant]
#   -vvv:     dump everything except .git
#
# Special rules:
#   - Files listed in [important] are ALWAYS included.
#   - .git folder is ALWAYS excluded (no matter the verbosity).
#
# Optional config file: .project.env
# Sections:
#       [important]
#           src/main.cpp
#       [notImportant]
#           build
#           *.png
#           *.log
#
# Output:
#       ~/context-export/<projectName>/context_<timestamp>.txt

set -Eeuo pipefail

#############################################
# Parse flags
#############################################
VERBOSITY=0
case "${1:-}" in
-v) VERBOSITY=1 ;;
-vv) VERBOSITY=2 ;;
-vvv) VERBOSITY=3 ;;
esac

#############################################
# Setup paths
#############################################
TARGET_DIR="$(pwd)"
PROJECT_NAME="$(basename "$TARGET_DIR")"
TIMESTAMP="$(date +%Y%m%d_%H%M)"
OUTPUT_DIR="$HOME/context-export/$PROJECT_NAME"
OUTPUT_FILE="$OUTPUT_DIR/context_${TIMESTAMP}.txt"
CONFIG_FILE="$TARGET_DIR/.project.env"
DEFAULT_IGNORE_DIRS=(
  ".git"
  ".github"
  "test"
  "tests"
  "example"
  "examples"
  "node_modules"
  "build"
  "dist"
  "__pycache__"
)
mkdir -p "$OUTPUT_DIR"

IMPORTANT_PATTERNS=()
NOT_IMPORTANT_PATTERNS=()

#############################################
# Parse .project.env (important + notImportant)
#############################################
if [[ -f "$CONFIG_FILE" ]]; then
  current=""
  while IFS= read -r raw; do
    # Strip comments and trim whitespace
    line="${raw%%#*}"
    line="$(echo "$line" | xargs || true)"
    line="${line%/}"
    [[ -z "$line" ]] && continue

    case "$line" in
    \[*\])
      current="${line:1:-1}"
      ;;
    *)
      if [[ "$current" == "important" ]]; then
        IMPORTANT_PATTERNS+=("$line")
      elif [[ "$current" == "notImportant" ]]; then
        NOT_IMPORTANT_PATTERNS+=("$line")
      fi
      ;;
    esac
  done <"$CONFIG_FILE"
fi

#############################################
# Git ignore integration (default verbosity)
#############################################
GIT_ROOT=""
REPO_PREFIX=""
USE_GIT_IGNORE=false

if [[ $VERBOSITY -le 1 ]]; then
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    GIT_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"
    if [[ -n "$GIT_ROOT" ]] && [[ "$TARGET_DIR" == "$GIT_ROOT"* ]]; then
      USE_GIT_IGNORE=true
      # Prefix from git root to target dir (may be empty)
      REPO_PREFIX="${TARGET_DIR#$GIT_ROOT/}"
    fi
  fi
fi

is_git_ignored() {
  local rel="$1"

  if ! $USE_GIT_IGNORE; then
    return 1 # "not ignored"
  fi

  local candidate
  if [[ -n "$REPO_PREFIX" ]]; then
    candidate="$REPO_PREFIX/$rel"
  else
    candidate="$rel"
  fi

  # Run from git root
  if (cd "$GIT_ROOT" && git check-ignore -q -- "$candidate"); then
    return 0 # is ignored
  else
    return 1 # not ignored
  fi
}

#############################################
# Pattern matching helpers
#############################################
matches_patterns() {
  local rel="$1"
  shift
  local pat

  for pat in "$@"; do
    [[ -z "$pat" ]] && continue

    # Prefix / directory match (e.g. "build" or "build/")
    if [[ "$rel" == "$pat" ]] || [[ "$rel" == "$pat/"* ]]; then
      return 0
    fi

    # Glob match if pattern contains wildcards
    if [[ "$pat" == *[\*\?\[]* ]]; then
      if [[ "$rel" == $pat ]]; then
        return 0
      fi
    fi
  done

  return 1
}

#############################################
# Decide whether to include a path
#############################################
include_path() {
  local rel="$1"  # path relative to TARGET_DIR, no leading "./"
  local kind="$2" # "file" or "dir" (currently not distinguished in logic)

  # No opinion about empty (root) – always include
  [[ -z "$rel" ]] && return 0

  # Always exclude .git and its contents
  if [[ "$rel" == ".git" || "$rel" == .git/* ]]; then
    return 1
  fi

  # Important paths are always included
  if matches_patterns "$rel" "${IMPORTANT_PATTERNS[@]}"; then
    return 0
  fi

  # Highest verbosity: include everything except .git
  if [[ $VERBOSITY -eq 3 ]]; then
    return 0
  fi

  # For lower verbosity levels, respect [notImportant]
  if matches_patterns "$rel" "${NOT_IMPORTANT_PATTERNS[@]}"; then
    return 1
  fi

  # Default verbosity also respects .gitignore
  if [[ $VERBOSITY -eq 0 ]]; then
    if is_git_ignored "$rel"; then
      return 1
    fi
  fi

  # Otherwise include
  return 0
}

should_dump_contents() {
  local rel="$1"

  # Important files always get contents
  if matches_patterns "$rel" "${IMPORTANT_PATTERNS[@]}"; then
    return 0
  fi

  case "$VERBOSITY" in
  0)
    return 1
    ;; # paths only
  1)
    return 0
    ;; # already filtered by include_path
  2)
    return 0
    ;;
  3)
    return 0
    ;;
  esac
}

#############################################
# FILTERED FILE LIST (SAFE + SIMPLE + DEFAULT IGNORES)
#############################################

{
  echo "=== PROJECT ROOT ==="
  echo "$TARGET_DIR"
  echo ""
  echo "=== FILE LIST (FILTERED) ==="
} >"$OUTPUT_FILE"

mapfile -t ALL_PATHS < <(find "$TARGET_DIR" \( -type f -o -type d \) | sort)

for path in "${ALL_PATHS[@]}"; do
  rel="${path#$TARGET_DIR/}"
  [[ -z "$rel" ]] && continue

  kind="file"
  [[ -d "$path" ]] && kind="dir"

  #### DEFAULT IGNORES ######################################
  # Always ignore these unless explicitly overridden in `[important]`.
  # Default ignores: skip unless marked [important]
  for ignore in "${DEFAULT_IGNORE_DIRS[@]}"; do
    if [[ "$rel" == "$ignore" || "$rel" == "$ignore/"* ]]; then
      # allow through only if explicitly important
      if ! matches_patterns "$rel" "${IMPORTANT_PATTERNS[@]}"; then
        continue 2 # skip this file/dir
      fi
    fi
  done
  ############################################################

  # Then apply the normal user-defined filtering logic
  if ! include_path "$rel" "$kind"; then
    continue
  fi

  echo "$rel" >>"$OUTPUT_FILE"
done

echo "" >>"$OUTPUT_FILE"

#############################################
# Dump file contents
#############################################
echo "=== FILE CONTENTS (FILTERED) ===" >>"$OUTPUT_FILE"

while IFS= read -r -d '' file; do
  local_rel="${file#$TARGET_DIR/}"
  [[ -z "$local_rel" ]] && continue

  # First: is this path included at all?
  if ! include_path "$local_rel" "file"; then
    continue
  fi

  # Second: should we dump contents?
  if ! should_dump_contents "$local_rel"; then
    continue
  fi

  {
    echo "=== FILE: $local_rel ==="
    cat "$file"
    echo
    echo
  } >>"$OUTPUT_FILE"

done < <(find "$TARGET_DIR" -type f -print0)

#############################################
echo "Complete."
echo "Output written to:"
echo "$OUTPUT_FILE"
