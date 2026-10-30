"""``valor.redact``: the e-mail pass is linear and hides exactly what the pattern ``_EMAIL`` hides."""

import random
import time

import pytest

from valor.redact import _EMAIL, REDACTED, _redact_emails, redact


def test_the_linear_pass_hides_what_the_pattern_hides():
    rng = random.Random(20261030)
    alphabet = "a.@-+% b_é"
    for _ in range(20000):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 30)))
        assert _redact_emails(text) == _EMAIL.sub(REDACTED, text), text


@pytest.mark.parametrize("text, expected", [
    ("write to ana.p+x@mail.example.org now", f"write to {REDACTED} now"),
    ("a@b.c@d.e", f"{REDACTED}@d.e"),
    ("@ab.cd@ef.gh", f"@{REDACTED}"),
    ("x@localhost and y@a.b", f"x@localhost and {REDACTED}"),
    ("a@b.c.a@b.c", f"{REDACTED}@b.c"),  # the domain is greedy: it takes the next local part
    ("no address here", "no address here"),
])
def test_known_cases(text, expected):
    assert _redact_emails(text) == expected == _EMAIL.sub(REDACTED, text)


@pytest.mark.parametrize("hostile", ["a" * 20000, "a@" * 10000, "a." * 10000, "a@b" * 7000,
                                     "@a.b" * 5000, "a" * 20000 + "@b.c"])
def test_a_long_text_without_an_address_costs_its_length(hostile):
    start = time.perf_counter()
    redact(hostile, [])
    assert time.perf_counter() - start < 0.1  # the pattern took a second on 20 000 letters
