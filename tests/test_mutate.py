import importlib.util
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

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


def test_a_task_can_be_a_label_not_only_a_number(tmp_path):
    both = (ENTRY.format(task=1, old="x + 1", new="x + 2", note="one")
            + ENTRY.format(task='"final"', old="x * 2", new="x * 3", note="two"))
    root = project(tmp_path, both)
    done = run(root, "--task", "final")
    assert "two" in done.stdout and "one" not in done.stdout
    done = run(root, "--task", "1")  # a number still selects the task that carries it
    assert "one" in done.stdout and "two" not in done.stdout


def test_a_baseline_failure_in_any_selection_stops_the_run_not_only_the_first(tmp_path):
    both = (ENTRY.format(task=1, old="x + 1", new="x + 2", note="one")
            + ENTRY.format(task=2, old="x * 2", new="x * 3", note="two").replace("test_m.py", "test_red.py"))
    root = project(tmp_path, both)
    (root / "test_red.py").write_text("def test_red():\n    assert False\n")
    done = run(root)
    assert done.returncode == 1 and "BASELINE_FAILED" in done.stdout and "test_red.py" in done.stdout
    assert "KILLED" not in done.stdout


def test_the_baseline_only_runs_the_selections_of_the_chosen_task(tmp_path):
    both = (ENTRY.format(task=1, old="x + 1", new="x + 2", note="one")
            + ENTRY.format(task=2, old="x * 2", new="x * 3", note="two").replace("test_m.py", "test_red.py"))
    root = project(tmp_path, both)
    (root / "test_red.py").write_text("def test_red():\n    assert False\n")
    done = run(root, "--task", "1")
    assert done.returncode == 0 and "BASELINE_FAILED" not in done.stdout and "one" in done.stdout


def test_an_old_text_found_in_several_places_is_broken_not_applied(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x", new="y", note="many"))
    before = (root / "m.py").read_text()
    done = run(root)
    assert done.returncode == 1 and "BROKEN" in done.stdout and "found 4 times" in done.stdout
    assert "KILLED" not in done.stdout and (root / "m.py").read_text() == before


@pytest.mark.parametrize("args", [["--task", "99"]])
def test_a_run_that_selects_no_mutation_fails_instead_of_passing_silently(tmp_path, args):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    done = run(root, *args)
    assert done.returncode == 1 and "NO_MUTATIONS" in done.stdout


@pytest.mark.parametrize("table", ["", "# nothing here\n", "[[mutations]]\ntask = 1\n"])
def test_an_empty_or_misnamed_mutation_table_fails(tmp_path, table):
    root = project(tmp_path, table)
    done = run(root)
    assert done.returncode == 1 and "NO_MUTATIONS" in done.stdout


def test_the_file_is_restored_byte_for_byte_even_with_crlf_line_endings(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus")
                   + ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    crlf = b"def f(x):\r\n    return x + 1\r\n\r\n\r\ndef g(x):\r\n    return x * 2\r\n"
    (root / "m.py").write_bytes(crlf)
    run(root)
    assert (root / "m.py").read_bytes() == crlf


LOOP = """
[[mutation]]
task = 1
file = "m.py"
old = 'return x + 1'
new = '''while True:
        pass'''
tests = ["test_m.py"]
note = "loops"
"""


def test_a_mutant_that_never_ends_is_a_timeout_which_counts_as_detected(tmp_path):
    root = project(tmp_path, LOOP)
    before = (root / "m.py").read_text()
    done = run(root, "--timeout", "5")
    assert done.returncode == 0 and "TIMEOUT" in done.stdout and "SURVIVED" not in done.stdout
    assert (root / "m.py").read_text() == before


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGHUP, signal.SIGINT])
def test_a_signal_in_the_middle_of_a_mutant_restores_the_source_and_exits_non_zero(tmp_path, sig):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    (root / "test_m.py").write_text(
        "import time\nfrom m import f\n\n\ndef test_f():\n    time.sleep(4)\n"
        "    assert f(1) == 2\n")
    before = (root / "m.py").read_text()
    proc = subprocess.Popen([sys.executable, str(MUTATE), "--root", str(root), "--file",
                             str(root / "mutations.toml"), "--timeout", "60"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        # the baseline sleeps once, then the mutant is written: wait until it is on disk
        deadline = time.time() + 90
        while "x + 2" not in (root / "m.py").read_text():
            assert time.time() < deadline and proc.poll() is None
            time.sleep(0.05)
        proc.send_signal(sig)
        code = proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate()
    assert code != 0 and (root / "m.py").read_text() == before


SLOW_WHEN_MUTATED = (
    "import time\nfrom m import f\n\n\ndef test_f():\n    if f(1) != 2:\n        time.sleep(30)\n"
    "    assert f(1) == 2\n")


def start(root: Path) -> subprocess.Popen:
    (root / "test_m.py").write_text(SLOW_WHEN_MUTATED)
    return subprocess.Popen([sys.executable, str(MUTATE), "--root", str(root), "--file",
                             str(root / "mutations.toml"), "--timeout", "60"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def wait_until_mutated(root: Path, proc: subprocess.Popen) -> None:
    deadline = time.time() + 60
    while "x + 2" not in (root / "m.py").read_text():
        assert time.time() < deadline and proc.poll() is None
        time.sleep(0.002)


@pytest.mark.parametrize("attempt", range(8))
def test_a_burst_of_different_signals_still_restores_the_source_byte_for_byte(tmp_path, attempt):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    before = (root / "m.py").read_bytes()
    proc = start(root)
    try:
        wait_until_mutated(root, proc)
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):  # back to back, no pause
            os.kill(proc.pid, sig)
        code = proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate()
    assert code != 0 and (root / "m.py").read_bytes() == before


def test_a_signal_ends_the_running_tests_and_the_run_does_not_go_on_to_the_next_mutant(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus")
                   + ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    proc = start(root)
    try:
        wait_until_mutated(root, proc)
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert "times" not in out and "KILLED" not in out


def load_mutate():
    spec = importlib.util.spec_from_file_location("mutate_under_test", MUTATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_main_puts_the_previous_signal_handlers_back_when_it_returns(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    mutate = load_mutate()
    before = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    assert mutate.main(["--root", str(root), "--file", str(root / "mutations.toml")]) == 0
    assert {sig: signal.getsignal(sig) for sig in before} == before


def test_main_called_outside_the_main_thread_runs_without_touching_the_handlers(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    mutate = load_mutate()
    result = []

    def target():
        try:
            result.append(mutate.main(["--root", str(root), "--file", str(root / "mutations.toml")]))
        except BaseException as exc:  # ValueError from signal.signal off the main thread
            result.append(exc)

    thread = threading.Thread(target=target)
    thread.start()
    thread.join(60)
    assert result == [0]


def test_a_baseline_that_does_not_end_in_time_is_a_failed_baseline(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    (root / "test_m.py").write_text("import time\n\n\ndef test_slow():\n    time.sleep(30)\n")
    done = run(root, "--timeout", "2")
    assert done.returncode == 1 and "BASELINE_FAILED" in done.stdout and "KILLED" not in done.stdout


def junit(*cases: str) -> str:
    """A pytest --junitxml report whose failing cases carry these tags."""
    body = "".join(f'<testcase classname="t" name="c{n}">{case}</testcase>'
                   for n, case in enumerate(cases))
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{body}</testsuite></testsuites>'


def failure(message: str, tag: str = "failure") -> str:
    from xml.sax.saxutils import quoteattr
    return f"<{tag} message={quoteattr(message)}>detail</{tag}>"


@pytest.mark.parametrize("cases, kind", [
    ([failure("assert 1 == 2")], "assertion"),
    ([failure("AssertionError: custom message\nassert 1 == 2")], "assertion"),
    ([failure("Failed: DID NOT RAISE ValueError")], "assertion"),
    ([failure("Failed: explicit")], "assertion"),
    ([failure("KeyError: 'x'")], "error: KeyError"),
    ([failure("tests.helpers.NotMeaningful: denominator<=0:ev")], "error: NotMeaningful"),
    ([failure("TypeError: y", "error")], "error: TypeError"),
    ([failure("failed on setup with \"KeyError: 'fx'\"", "error")], "error: KeyError"),
    ([failure("KeyError: 'x'"), failure("TypeError: y", "error"), failure("KeyError: z")],
     "error: KeyError, TypeError"),
    ([failure("KeyError: 'x'"), failure("assert 1 == 2")], "assertion"),
    ([failure("RuntimeError")], "error: RuntimeError"),
    ([failure("StopIteration", "error")], "error: StopIteration"),
    ([failure("failed on setup with \"ValueError: a\nb\"", "error")], "error: ValueError"),
    ([failure("failed on teardown with \"KeyError: 'x'\"", "error")], "error: KeyError"),
    ([failure("AssertionError: assert 'a' in 'b'\n +  where 'b' = f()")], "assertion"),
    ([failure("AssertionError")], "error: AssertionError"),
    ([failure("AssertionError: raised by hand")], "error: AssertionError"),
    ([failure("[XPASS(strict)] "), failure("assert 1 == 2")], "assertion"),
    ([failure("assert 1 == 2"), failure("[XPASS(strict)] ")], "assertion"),
    ([failure("collection failure", "error")], "unknown"),
    ([failure("KeyError: 'x'"), failure("", "failure")], "unknown"),
    (["<skipped/>"], "unknown"),
    ([], "unknown"),
])
def test_the_failure_kind_is_read_from_the_junit_report(cases, kind):
    assert load_mutate().failure_kind(junit(*cases)) == kind


@pytest.mark.parametrize("text", ["", "not xml at all", "<testsuites>"])
def test_a_missing_or_unreadable_report_is_unknown(text):
    assert load_mutate().failure_kind(text) == "unknown"


def test_a_kill_by_an_assertion_is_labelled_and_counted(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    done = run(root)
    assert done.returncode == 0
    assert "KILLED  (assertion) task 1: plus" in done.stdout
    assert "KILLS by assertion 1, by error 0, unknown 0" in done.stdout


def test_a_kill_by_an_exception_is_still_a_kill_but_says_which_error(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new='{}["k"]', note="raises"))
    done = run(root)
    assert done.returncode == 0  # detected: the run does not fail, the line tells the reviewer
    assert "KILLED  (error: KeyError) task 1: raises" in done.stdout
    assert "KILLS by assertion 0, by error 1, unknown 0" in done.stdout


def test_the_kind_survives_a_long_test_name_and_a_parametrized_id_with_spaces(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    (root / "test_m.py").write_text(
        "import pytest\nfrom m import f\n\n\n@pytest.mark.parametrize('case', ['one - two three'])\n"
        "def test_" + "a_very_long_name_" * 8 + "(case):\n    assert f(1) == 2\n")
    done = run(root)
    assert "KILLED  (assertion) task 1: plus" in done.stdout


def test_a_run_with_no_kill_prints_no_kill_summary(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    done = run(root)
    assert done.returncode == 1 and "KILLS" not in done.stdout


def test_an_assert_in_the_code_under_test_is_an_error_not_an_assertion(tmp_path):
    # Pytest rewrites the asserts of the test files only: one raised from m.py is an exception the
    # mutant provoked, while a mutant the test's own assert catches is an assertion.
    raised = "(_ for _ in ()).throw(AssertionError())"
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new=raised, note="guard")
                   + ENTRY.format(task=2, old="x + 1", new="x + 2", note="plus"))
    done = run(root)
    assert "KILLED  (error: AssertionError) task 1: guard" in done.stdout
    assert "KILLED  (assertion) task 2: plus" in done.stdout


def test_a_kill_with_no_readable_report_is_unknown_and_counted(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new='__import__("os")._exit(1)',
                                          note="dies"))
    done = run(root)
    assert done.returncode == 0
    assert "KILLED  (unknown) task 1: dies" in done.stdout
    assert "KILLS by assertion 0, by error 0, unknown 1" in done.stdout
