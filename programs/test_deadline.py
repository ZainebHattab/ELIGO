from datetime import date

from django.test import SimpleTestCase

from .models import Program
from .services import cycle_message, next_deadline

TODAY = date(2026, 12, 18)


class NextDeadlineTests(SimpleTestCase):
    def test_open_returns_deadline(self) -> None:
        program = Program(deadline=date(2027, 1, 15))
        self.assertEqual(next_deadline(program, TODAY), date(2027, 1, 15))

    def test_earliest_of_deadline_and_host_deadline(self) -> None:
        program = Program(deadline=date(2027, 2, 1), host_deadline=date(2027, 1, 10))
        self.assertEqual(next_deadline(program, TODAY), date(2027, 1, 10))

    def test_closed_returns_none(self) -> None:
        program = Program(deadline=date(2026, 12, 1))
        self.assertIsNone(next_deadline(program, TODAY))

    def test_unknown_returns_none(self) -> None:
        self.assertIsNone(next_deadline(Program(), TODAY))

    def test_upcoming_returns_none(self) -> None:
        program = Program(opening_date=date(2027, 1, 5), deadline=date(2027, 3, 1))
        self.assertIsNone(next_deadline(program, TODAY))

    def test_rounds_pick_next_round_not_past_one(self) -> None:
        program = Program(deadline_rounds=["2026-11-15", "2027-05-15"])
        self.assertEqual(next_deadline(program, TODAY), date(2027, 5, 15))

    def test_rounds_all_past_returns_none(self) -> None:
        program = Program(deadline_rounds=["2026-11-15"])
        self.assertIsNone(next_deadline(program, TODAY))

    def test_cycle_message_unchanged_after_refactor(self) -> None:
        program = Program(deadline=date(2027, 1, 15), deadline_basis="confirmed")
        self.assertEqual(cycle_message(program, TODAY), "Apply before 15 January 2027.")