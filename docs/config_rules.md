# File Selection Rules
Context Export produces two related outputs:

1. **Directory List**
   A deterministic list of file paths printed under:

   ```
   === FILE LIST (RELATIVE TO PROJECT ROOT) ===
   ```

2. **Printed File Contents**
   A deterministic set of files whose full contents are printed under:

   ```
   === IMPORTANT FILE CONTENTS ===
   ```

Both outputs are governed by `context-export.toml`.

# Configuration
`context-export.toml` supports:

```
[context_export]
exclude_from_dir_list = []
important_files = []
```

Both arrays use **.gitignore-style pattern syntax**.

Note:
* Context Export does **not** currently read `.gitignore` files from the repository.
* Only the patterns defined in `context-export.toml` are applied.
* Future versions may add `.gitignore` support.

# Core Principle
`important_files` is absolute.

Any file that matches `important_files`:
* Will appear in the directory list.
* Will have its contents printed.
* Overrides:
  * internal ignore defaults
  * exclude_from_dir_list
  * future .gitignore support
  * any other exclusion mechanism

# Directory List Rules
The directory list is built in the following stages.

## Rule 0 — Internal Ignore Defaults (Discovery Optimization)
Context Export maintains an internal set of ignore patterns for performance and sanity.
Examples include:

* `.git/`
* `node_modules/`
* `.venv/`
* `__pycache__/`
* build/cache directories

**These defaults are not authoritative filters.**
They may be overridden by `important_files`.

If a file matches `important_files`, it must appear in the final directory list even if it resides inside one of these default-ignored directories.

## Rule 1 — Default Discovery Set
Context Export discovers all regular files inside the project root (subject to internal traversal optimization).

This forms the initial candidate set.

## Rule 2 — Apply `exclude_from_dir_list`
Any file whose relative path matches a pattern in `exclude_from_dir_list` is removed from the directory list.

These patterns behave like `.gitignore` patterns.

## Rule 3 — Apply `important_files` Override

Any file whose relative path matches a pattern in `important_files`:

* Is added back to the directory list if previously excluded.
* Is included even if it was skipped due to internal ignore defaults.
* Is included even if it matches an exclusion pattern.

This override is absolute.

---

## Rule 4 — Final Directory List

The final directory list is:

* De-duplicated
* Deterministically sorted by relative path from project root
* Printed to console

---

# Printed File Contents Rules

The printed file contents section is governed solely by `important_files`.

## Rule 1 — Only Important Files Are Printed

A file’s contents are printed **only if it matches `important_files`.**

No other files are printed.

---

## Rule 2 — Absolute Override

If a file matches `important_files`, its contents are printed regardless of:

* Internal ignore defaults
* `exclude_from_dir_list`
* Future `.gitignore` support
* Any other filtering mechanism

---

## Rule 3 — Validity Constraints

An important file will be printed if:

* It exists
* It is a regular file
* It is inside the project root

If the file cannot be read, an error placeholder is printed in place of contents.

# Summary of Precedence
From lowest to highest authority:

1. Internal ignore defaults (optimization only)
2. `exclude_from_dir_list`
3. `important_files` (absolute override)



# Design Intent
* The directory list represents a filtered snapshot of the project.
* The printed file contents represent a curated, authoritative subset.
* `important_files` exists to guarantee deterministic inclusion regardless of other rules.
* Internal ignore defaults exist only for performance and safety, not for authority.



Important Files Should Be Printed and included in the dire list, even if in the Excluded From Directory List List. 
