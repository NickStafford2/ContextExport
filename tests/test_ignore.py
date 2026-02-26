# tests/test_ignore.py

from context_export.ignore import IgnoreMatcher


def test_ignore_dir():
    m = IgnoreMatcher.from_patterns([".venv/"])
    assert m.is_ignored(".venv/pyvenv.cfg")
    assert not m.is_ignored("src/app.py")


def test_ignore_glob():
    m = IgnoreMatcher.from_patterns(["*.log"])
    assert m.is_ignored("debug.log")
    assert m.is_ignored("logs/debug.log")
    assert not m.is_ignored("debug.txt")


def test_anchored_root_only():
    m = IgnoreMatcher.from_patterns(["/dist/"])
    assert m.is_ignored("dist/app.whl")
    assert not m.is_ignored("src/dist/app.whl")


def test_negation_reinclude():
    m = IgnoreMatcher.from_patterns(["*.pyc", "!keep.pyc"])
    assert m.is_ignored("a.pyc")
    assert not m.is_ignored("keep.pyc")


def test_comments_and_blank_lines_ignored():
    m = IgnoreMatcher.from_patterns(["# comment", "", "build/"])
    assert m.is_ignored("build/out.txt")


def test_relative_posix_path_behavior():
    m = IgnoreMatcher.from_patterns([".git/"])
    assert m.is_ignored(".git/config")
    assert not m.is_ignored("src/.git/config")
