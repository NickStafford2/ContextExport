#!/bin/bash
# context-export.sh
#
# A universal project context dumper for feeding LLMs.
# Creates a project snapshot with file contents and a filtered directory tree.
#
# Verbosity Levels:
#   (no flag): include only files NOT ignored by .gitignore AND not in [notImportant].
#   -v:       include all files except [notImportant].
#   -vv:      same as -v (reserved for future use).
#   -vvv:     include all files except .git only.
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

if [[ $VERBOSITY -eq 0 ]]; then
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

#############################################
# Begin writing output
#############################################
{
  echo "=== PROJECT ROOT ==="
  echo "$TARGET_DIR"
  echo ""
  echo "=== DIRECTORY TREE (FILTERED) ==="
} >"$OUTPUT_FILE"

#############################################
# Directory tree (no 'tree' command)
#############################################
print_tree() {
  local dir="$1"
  local prefix="$2"

  # Gather entries (files + dirs) sorted by name
  local entries=()
  while IFS= read -r entry; do
    entries+=("$entry")
  done < <(find "$dir" -mindepth 1 -maxdepth 1 -printf "%f\n" 2>/dev/null | sort)

  # Filter entries through include_path()
  local visible=()
  local entry
  for entry in "${entries[@]}"; do
    local path="$dir/$entry"
    local rel="$(realpath --relative-to="$TARGET_DIR" "$path")"
    local kind="file"
    [[ -d "$path" ]] && kind="dir"

    if include_path "$rel" "$kind"; then
      visible+=("$entry")
    fi
  done

  local count=${#visible[@]}
  local i=0

  for entry in "${visible[@]}"; do
    ((i++))
    local path="$dir/$entry"
    local rel="$(realpath --relative-to="$TARGET_DIR" "$path")"

    local connector new_prefix
    if ((i == count)); then
      connector="└── "
      new_prefix="$prefix    "
    else
      connector="├── "
      new_prefix="$prefix│   "
    fi

    echo "${prefix}${connector}${entry}" >>"$OUTPUT_FILE"

    if [[ -d "$path" ]]; then
      print_tree "$path" "$new_prefix"
    fi
  done
}

# Print the root folder name and recurse
echo "${PROJECT_NAME}/" >>"$OUTPUT_FILE"
print_tree "$TARGET_DIR" ""
echo "" >>"$OUTPUT_FILE"

#############################################
# Dump file contents
#############################################
echo "=== FILE CONTENTS (FILTERED) ===" >>"$OUTPUT_FILE"

while IFS= read -r -d '' file; do
  local_rel="${file#$TARGET_DIR/}"
  [[ -z "$local_rel" ]] && continue

  if ! include_path "$local_rel" "file"; then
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
