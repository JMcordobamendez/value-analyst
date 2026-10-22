import subprocess
import sys
from pathlib import Path

MUTATE = Path(__file__).parent.parent / "tools" / "mutate.py"


def project(tmp_path: Path, mutations: str) -> Path:
    (tmp_path / "m.py").write_text("def f(x):\n    return x + 1\n\n\ndef g(x):\n    return x * 2\n")
    (tmp_path / "test_m.py").write_text(
        "from m import f, g\n\n\ndef test_f():\n    assert f(1) == 2\n\n\n"
        "def test_g_is_not_really_tested():\n    assert g(0) == 0\n")
    (tmp_path / "mutations.toml").write_text(mutations)
    return tmp_path


def run(root: Path, *extra: str):
    return subprocess.run([sys.executable, str(MUTATE), "--root", str(root), "--file",
                           str(root / "mutations.toml"), *extra], capture_output=True, text=True)


ENTRY = """
[[mutation]]
task = {task}
file = "m.py"
old = '{old}'
new = '{new}'
tests = ["test_m.py"]
note = "{note}"
"""


def test_a_mutation_the_tests_see_is_killed_and_the_file_is_restored(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    before = (root / "m.py").read_text()
    done = run(root)
    assert done.returncode == 0 and "KILLED" in done.stdout and "plus" in done.stdout
    assert (root / "m.py").read_text() == before


def test_a_mutation_that_survives_fails_the_run_and_is_named(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    done = run(root)
    assert done.returncode == 1 and "SURVIVED" in done.stdout and "times" in done.stdout


def test_a_mutation_whose_old_text_is_not_found_once_is_broken_not_killed(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x - 1", new="x", note="absent"))
    done = run(root)
    assert done.returncode == 1 and "BROKEN" in done.stdout and "KILLED" not in done.stdout


def test_a_mutation_that_breaks_the_import_is_broken_not_killed(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="return x + 1", new="return x +", note="syntax"))
    done = run(root)
    assert done.returncode == 1 and "BROKEN" in done.stdout


def test_tests_that_fail_without_any_mutation_stop_the_run_before_a_single_kill(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus").replace(
        "test_m.py", "test_red.py"))
    (root / "test_red.py").write_text("def test_red():\n    assert False\n")
    before = (root / "m.py").read_text()
    done = run(root)
    assert done.returncode == 1 and "BASELINE_FAILED" in done.stdout and "test_red.py" in done.stdout
    assert "KILLED" not in done.stdout and (root / "m.py").read_text() == before


def test_a_task_filter_runs_only_that_tasks_mutations(tmp_path):
    both = (ENTRY.format(task=1, old="x + 1", new="x + 2", note="one")
            + ENTRY.format(task=2, old="x * 2", new="x * 3", note="two"))
    root = project(tmp_path, both)
    done = run(root, "--task", "1")
    assert done.returncode == 0 and "one" in done.stdout and "two" not in done.stdout
