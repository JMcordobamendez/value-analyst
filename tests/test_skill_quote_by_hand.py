"""The skill never types a price it read itself: the spec lets only Josemi pass one by hand."""

from pathlib import Path

SKILL = Path(__file__).parents[1] / "plugin" / "skills" / "value-analyst" / "SKILL.md"


def _step_five() -> str:
    text = " ".join(SKILL.read_text(encoding="utf-8").split())
    return text[text.index("**The figures.**"):text.index("Then `valor fx")]


def test_the_session_does_not_read_a_price_and_type_it():
    step = _step_five()
    assert "Read `hint` and the close of that date on Google Finance" not in step
    assert "give the close of its home exchange" not in step
    assert "never types a price it read itself" in step


def test_without_a_price_from_josemi_the_quote_stays_null_and_the_price_is_no_lo_se():
    step = _step_five()
    assert "asks Josemi for the close and its date" in step
    assert "no one to ask" in step and "the quote stays null" in step
    assert "«no lo sé» for the price and for every figure that needs it" in step


def test_a_price_josemi_gives_is_stored_with_the_source_he_read_it_on():
    step = _step_five()
    assert "only the close Josemi gives" in step and '--source "<where he read it>"' in step


def test_a_kept_price_the_source_contradicts_is_taken_back_to_josemi():
    step = _step_five()
    assert "When `kept.disagrees_with_source` is true, the session asks him to check it" in step


def test_a_price_kept_over_a_fetch_is_dated_in_the_note_and_a_newer_one_is_asked_for():
    step = _step_five()
    step = step[step.index("- `manual`:"):step.index("- `single_source`:")]
    assert "A fetch that brings no price never hides one Josemi gave" in step
    assert ("When `kept.later_sessions` is true, the note says that the valuations are at the price of "
            "`kept.price_date`, and the session asks Josemi for a newer close and its date") in step
