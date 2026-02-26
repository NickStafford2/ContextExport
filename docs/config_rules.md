Here is a tightened, fully consistent rewrite of `docs/config_rules.md`, simplified without losing precision:

---

# Configuration Rules

`context-export.toml` controls how files are selected.

It defines:

```toml
[context_export]
exclude_from_dir_list = []
important_files = []
```

Both fields use `.gitignore`-style pattern syntax.

---

## Fields

### `exclude_from_dir_list`

Removes matching files from the directory list.

This setting affects only the directory list.
It does not affect `important_files`.

---

### `important_files`

Files that:

* Always appear in the directory list.
* Always have their contents printed.
* Override exclusions.

If a file matches both `exclude_from_dir_list` and `important_files`, it is included.

---

## What Gets Printed

**Directory list**

All discovered files
minus excluded files
plus important files.

**Contents section**

Only files listed in `important_files`.

No other file contents are printed.

---

## Valid Important Files

An important file is printed only if it:

* Exists
* Is a regular file
* Is inside the project root

If a file cannot be read, an error placeholder is printed instead.
