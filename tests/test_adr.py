"""Tests for ADR template / render / validation."""

import unittest
from pathlib import Path

from teardown.adr import ADR, adr_template, render_adr, validate_adr
from teardown.errors import AdrValidationError


def valid_adr(**overrides):
    data = dict(
        id="ADR-001",
        title="Checkpoint after every state change",
        status="accepted",
        context="A crash must never lose completed work.",
        decision="Checkpoint after every state change, atomically.",
        consequences="Resume skips completed steps; writes cost a fsync each.",
        alternatives=["Checkpoint only at step end - loses in-flight work."],
        links=[],
    )
    data.update(overrides)
    return ADR(**data)


class TestAdrValid(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(validate_adr(valid_adr()), [])

    def test_all_statuses_accepted(self):
        for status in ("proposed", "accepted", "deprecated", "superseded", "rejected"):
            self.assertEqual(validate_adr(valid_adr(status=status)), [], status)

    def test_render_contains_fields(self):
        text = render_adr(valid_adr())
        for fragment in (
            "# ADR-001: Checkpoint after every state change",
            "**Status:** accepted",
            "## Context",
            "## Decision",
            "## Consequences",
            "## Alternatives considered",
            "Checkpoint only at step end",
        ):
            self.assertIn(fragment, text)

    def test_template_is_blank_but_shaped(self):
        text = adr_template()
        for fragment in ("## Context", "## Decision", "## Consequences",
                         "## Alternatives considered", "proposed"):
            self.assertIn(fragment, text)

    def test_links_resolve(self):
        here = Path(__file__).resolve().parent.parent
        adr = valid_adr(links=["pyproject.toml"])
        self.assertEqual(validate_adr(adr, base_dir=here), [])

    def test_from_dict_round_trip(self):
        adr = valid_adr()
        self.assertEqual(ADR.from_dict(adr.to_dict()), adr)


class TestAdrInvalid(unittest.TestCase):
    def test_bad_id(self):
        problems = validate_adr(valid_adr(id="1"))
        self.assertTrue(any("id" in p for p in problems))

    def test_missing_title(self):
        self.assertTrue(any("title" in p for p in validate_adr(valid_adr(title="  "))))

    def test_bad_status(self):
        problems = validate_adr(valid_adr(status="done"))
        self.assertTrue(any("status" in p for p in problems))

    def test_each_missing_field_caught(self):
        for fname in ("context", "decision", "consequences"):
            problems = validate_adr(valid_adr(**{fname: ""}))
            self.assertTrue(any(fname in p for p in problems), fname)

    def test_empty_alternative_caught(self):
        problems = validate_adr(valid_adr(alternatives=[""]))
        self.assertTrue(any("alternatives" in p for p in problems))

    def test_dangling_link_caught(self):
        here = Path(__file__).resolve().parent.parent
        adr = valid_adr(links=["no-such-project/README.md"])
        problems = validate_adr(adr, base_dir=here)
        self.assertTrue(any("does not resolve" in p for p in problems))

    def test_all_problems_reported_at_once(self):
        adr = valid_adr(id="x", title="", status="nope", context="")
        problems = validate_adr(adr)
        self.assertGreaterEqual(len(problems), 4)

    def test_render_of_broken_adr_raises(self):
        with self.assertRaises(AdrValidationError):
            render_adr(valid_adr(status="done"))


if __name__ == "__main__":
    unittest.main()
