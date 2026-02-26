# Context Export

Add something like this to the path.
```
export PATH="$HOME/context-export:$PATH"

```

# ideas i have not thought out yet
~/context-export/<projectName>/context_<timestamp>.txt

A universal project context dumper for feeding LLMs.
Creates a project snapshot with file contents and a filtered directory tree.

Verbosity Levels:
  (no flag): list paths only; dump contents of [important] files
  -v:       dump all non-ignored files (respects .gitignore + [notImportant])
  -vv:      dump all files except [notImportant]
  -vvv:     dump everything except .git

Special rules:
  - Files listed in [important] are ALWAYS included.
  - .git folder is ALWAYS excluded (no matter the verbosity).
