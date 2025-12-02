#!/bin/bash
# context-export.sh
#
# A universal project context dumper for feeding LLMs.
# Creates a project snapshot with file contents and a filtered directory tree.
#
# Verbosity Levels:
#   DEFAULT: include only files NOT ignored by .gitignore AND not in [notImportant].
#   -v:      include all files except [notImportant].
#   -vv:     include all files except .git and [notImportant].
#   -vvv:    include all files except .git only.
#
# Special rules:
#   - Files listed in [important] are ALWAYS included.
#   - .git folder is ALWAYS excluded (binary garbage, massive).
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

IMPORTANT=()
NOT_IMPORTANT=()

#############################################
# Parse .project.env (important + notImportant)
#############################################
if [[ -f "$CONFIG_FILE" ]]; then
  current=""
  while IFS= read -r raw; do
    line="${raw%%#*}"              # strip comments
    line="$(echo "$line" | xargs)" # trim
    [[ -z "$line" ]] && continue

    case "$line" in
    "["*"]")
      current="${line:1:-1}"
      ;;
    *)
      if [[ "$current" == "important" ]]; then
        IMPORTANT+=("$line")
      elif [[ "$current" == "notImportant" ]]; then
        NOT_IMPORTANT+=("$line")
      fi
      ;;
    esac
  done <"$CONFIG_FILE"
fi

#############################################
# Helper: match file against pattern list
#############################################
matches_pattern() {
  local f="$1"
  shift
  local patterns=("$@")

  for pat in "${patterns[@]}"; do
    # direct match (dir or file)
    if [[ "$f" == "$pat" ]] || [[ "$f" == */"$pat" ]]; then
      return 0
    fi
    # glob match
    if [[ "$f" == $pat ]]; then
      return 0
    fi
  done
  return 1
}

#############################################
# Determine ignored files depending on verbosity
#############################################
IGNORED=()

if [[ $VERBOSITY -eq 0 ]]; then
  # DEFAULT: use .gitignore + notImportant
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    while IFS= read -r f; do IGNORED+=("$f"); done < <(
      git ls-files --others -i --exclude-standard
    )
  fi
  # add .project.env exclusions
  for pat in "${NOT_IMPORTANT[@]}"; do
    IGNORED+=("$pat")
  done

elif [[ $VERBOSITY -eq 1 ]]; then
  # -v : ignore .gitignore entirely, but honor notImportant
  for pat in "${NOT_IMPORTANT[@]}"; do
    IGNORED+=("$pat")
  done

elif [[ $VERBOSITY -eq 2 ]]; then
  # -vv : include everything except .git + notImportant
  IGNORED+=(".git")
  for pat in "${NOT_IMPORTANT[@]}"; do
    IGNORED+=("$pat")
  done

elif [[ $VERBOSITY -eq 3 ]]; then
  # -vvv : include everything except .git only
  IGNORED+=(".git")
fi

#############################################
# Always force-include [important]
#############################################
force_include() {
  local f="$1"
  for imp in "${IMPORTANT[@]}"; do
    if [[ "$f" == "$imp" ]] || [[ "$f" == */"$imp" ]]; then
      return 0
    fi
  done
  return 1
}

#############################################
# Function to check ignore status
#############################################
should_ignore() {
  local f="$1"

  # important section ALWAYS overrides
  if force_include "$f"; then
    return 1
  fi

  # .git ALWAYS ignored
  if [[ "$f" == .git* ]]; then
    return 0
  fi

  # check ignore patterns
  if matches_pattern "$f" "${IGNORED[@]}"; then
    return 0
  fi

  return 1
}

#############################################
# Begin writing output
#############################################
echo "=== PROJECT ROOT ===" >"$OUTPUT_FILE"
echo "$TARGET_DIR" >>"$OUTPUT_FILE"
echo "" >>"$OUTPUT_FILE"

#############################################
# Directory tree (filtered, no 'tree' command)
#############################################
echo "=== DIRECTORY TREE (FILTERED) ===" >>"$OUTPUT_FILE"

print_tree() {
  local dir="$1"
  local prefix="$2"

  # List items including dotfiles (except . and ..)
  local entries=()
  while IFS= read -r entry; do
    entries+=("$entry")
  done < <(find "$dir" -mindepth 1 -maxdepth 1 -printf "%f\n" 2>/dev/null | sort)

  local count=${#entries[@]}
  local i=0

  for entry in "${entries[@]}"; do
    ((i++))
    local path="$dir/$entry"

    # Skip ignored patterns
    if should_ignore "${path#$TARGET_DIR/}"; then
      continue
    fi

    # Determine connector symbol
    if [[ "$i" == "$count" ]]; then
      connector="└── "
      new_prefix="$prefix    "
    else
      connector="├── "
      new_prefix="$prefix│   "
    fi

    # Print the entry
    echo "${prefix}${connector}${entry}" >>"$OUTPUT_FILE"

    # Recurse into directories
    if [[ -d "$path" ]]; then
      print_tree "$path" "$new_prefix"
    fi
  done
}

# Print the root folder name
echo "$PROJECT_NAME/" >>"$OUTPUT_FILE"
print_tree "$TARGET_DIR" "" # start recursion
echo "" >>"$OUTPUT_FILE"
#############################################
# Dump file contents
#############################################
echo "=== FILE CONTENTS (FILTERED) ===" >>"$OUTPUT_FILE"

while IFS= read -r -d '' file; do
  rel="${file#$TARGET_DIR/}"

  # Apply ignore logic
  if should_ignore "$rel"; then
    continue
  fi

  # Print file
  if [[ -f "$file" ]]; then
    echo "=== FILE: $rel ===" >>"$OUTPUT_FILE"
    cat "$file" >>"$OUTPUT_FILE"
    echo -e "\n\n" >>"$OUTPUT_FILE"
  fi

done < <(find "$TARGET_DIR" -type f -print0)

#############################################
echo "Complete."
echo "Output written to:"
echo "$OUTPUT_FILE"
