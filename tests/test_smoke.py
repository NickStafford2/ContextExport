from context_export.core import run


def test_run_smoke():
    s = run(project_root="/tmp/project")
    assert "context-export" in s
