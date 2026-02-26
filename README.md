# Context Export

Context Export is a lightweight CLI tool for exporting structured project context into a single text file optimized for Large Language Models (LLMs).

It gathers important files, configuration, and relevant source code into a clean, deterministic output format that can be safely shared with AI tools for code review, refactoring assistance, or architectural analysis.

This project does not yet ignore files from .gitignore. this is in development. 

## Why

Modern LLM workflows often require pasting large portions of a project into a prompt. Manually selecting files is error-prone and inconsistent.

Context Export provides:

* Deterministic, repeatable project snapshots
* Configurable “important files” selection
* Clean, structured output designed for LLM consumption
* Atomic file writes for safety
* Zero external dependencies

## Installation

Using Poetry:

```bash
poetry install
poetry run context-export
```

Or install as a CLI tool:

```bash
pip install .
```

## Usage

Export the current project to stdout:

```bash
context-export
```

Write to a file:

```bash
context-export --out context.md
```

Specify a project root:

```bash
context-export --project-root /path/to/project
```

## Configuration

Create a `context-export.toml` file in the project root:

```toml
[context_export]
exclude_from_dir_list = [".git", ".venv", "__pycache__"]
important_files = [
  "README.md",
  "pyproject.toml",
  "src/context_export/core.py",
]
```
