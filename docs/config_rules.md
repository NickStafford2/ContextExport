# Configuration Rules

`context-export.toml` controls how Context Export selects files.

It defines:

```toml
[context_export]
exclude_from_dir_list = []
important_files = []
```

Both fields use `.gitignore`-style pattern syntax.

# Purpose of Each Field
## `exclude_from_dir_list`
Defines files that should be removed from the directory list.
If a file matches one of these patterns, it will not appear in:

This setting affects only the directory list.
It does not control which file contents are printed.

## `important_files`
Defines files that must always be included in the directory list.
Defines files whose content must always be printed to the console after.

This rule is absolute.
No other rule can prevent an important file from being included.

# Precedence
When both settings apply to the same file:
1. `exclude_from_dir_list` removes files from the directory list.
2. `important_files` overrides all exclusions.
If a file matches `important_files`, it is included regardless of any exclusion pattern.

# What Gets Printed
* The directory list contains all discovered files,
  minus those excluded,
  plus any important files.
* The contents section contains only files that match `important_files`.

No other files have their contents printed.

# Valid Important Files
An important file will be printed if it:
* Exists
* Is a regular file
* Is inside the project root

If it cannot be read, an error placeholder is printed instead.

# Design Guarantee
`important_files` is authoritative.

It guarantees deterministic inclusion of critical files, even if they would otherwise be excluded.

This ensures important project context is never accidentally omitted.
