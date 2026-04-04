# Configuration Rules

`context-export.toml` controls how files are selected.

It defines:

```toml
[context_export]
completely_ignore = []
exclude_from_dir_list = []
important_files = []
respect_gitignore = true
```

Both fields use **.gitignore-style pattern syntax** (`gitwildmatch` semantics).

---

## Hard Rules

The following rules always apply:

* The `.git` directory is **always excluded**.
* `.git` content cannot be included, even via `important_files`.

This ensures repository metadata is never exported.

---

## Fields

### `exclude_from_dir_list`

Gitignore-style patterns used to remove files from the directory list.

These patterns:

* Apply to project-root-relative paths
* Support globs, directory patterns (`dir/`), anchored paths (`/dist/`), and negation (`!file.txt`)

This setting affects only the directory list.

It does not affect whether `important_files` are printed.

---

### `important_files`

Files that:

* Always appear in the directory list
* Always have their contents printed
* Override exclusions (except `.git`)

If a file matches both `exclude_from_dir_list` and `important_files`, it is included.

---

## What Gets Printed

### Directory list

All discovered files
minus ignored files
plus important files
minus `.git`

---

### Contents section

Only files listed in `important_files`.

No other file contents are printed.

---

## Valid Important Files

An important file is printed only if it:

* Exists
* Is a regular file
* Is inside the project root
* Is not inside `.git`

If a file cannot be read, an error placeholder is printed instead.

---

Why this matters

This keeps your system:

* Deterministic
* Easy to reason about
* Safe by default
* Consistent with gitignore semantics
* Explicit about non-overridable behavior
