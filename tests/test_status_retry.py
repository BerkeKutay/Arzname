from collections.abc import Iterator

import pytest

from arzname.extract.retry import run_with_retries
from arzname.status import Durum, can_move
from arzname.validate.checks import Problem

BAD = Problem("x", "bad")


def test_documents_move_forward_one_step_at_a_time() -> None:
    assert can_move(Durum.YENI, Durum.INDIRILDI)
    assert can_move(Durum.CIKARILDI, Durum.DOGRULANDI)
    assert not can_move(Durum.YENI, Durum.CIKARILDI)  # no skipping
    assert not can_move(Durum.DOGRULANDI, Durum.YENI)  # no going back


def test_any_unfinished_step_can_fail_to_manual_review() -> None:
    assert can_move(Durum.AYRISTIRILDI, Durum.ELLE_BAKILACAK)
    assert not can_move(Durum.DOGRULANDI, Durum.ELLE_BAKILACAK)


def test_status_names_are_the_ones_in_claude_md() -> None:
    assert Durum.ELLE_BAKILACAK.value == "elle_bakilacak"
    assert Durum.DOGRULANDI.value == "dogrulandi"


def test_clean_first_attempt_is_verified_and_not_repeated() -> None:
    calls: list[int] = []

    def run() -> str:
        calls.append(1)
        return "ok"

    outcome = run_with_retries(run, lambda _: [])
    assert (outcome.status, outcome.attempts, outcome.result) == (Durum.DOGRULANDI, 1, "ok")
    assert len(calls) == 1


def test_a_problem_triggers_a_retry_that_can_fix_it() -> None:
    answers = iter(["bad", "good"])
    outcome = run_with_retries(lambda: next(answers), lambda r: [BAD] if r == "bad" else [])
    assert (outcome.status, outcome.attempts, outcome.result) == (Durum.DOGRULANDI, 2, "good")


def test_after_two_retries_the_document_goes_to_manual_review() -> None:
    calls: list[int] = []

    def run() -> int:
        calls.append(1)
        return len(calls)

    # A different problem each time, so the early stop does not apply.
    outcome = run_with_retries(run, lambda n: [Problem(f"p{n}", "bad")])
    assert len(calls) == 3  # first try + 2 retries (CLAUDE.md section 5)
    assert outcome.status is Durum.ELLE_BAKILACAK
    assert outcome.problems == [Problem("p1", "bad")]


def test_the_attempt_with_the_fewest_problems_is_kept() -> None:
    answers = iter([["a", "b"], ["a"], ["a", "b", "c"]])
    outcome = run_with_retries(lambda: next(answers), lambda r: [Problem(p, p) for p in r])
    assert outcome.result == ["a"]
    assert outcome.status is Durum.ELLE_BAKILACAK


def test_a_broken_answer_counts_as_a_failed_attempt_and_is_retried() -> None:
    answers: Iterator[str | Exception] = iter([ValueError("bad json"), "fine"])

    def run() -> str:
        item = next(answers)
        if isinstance(item, Exception):
            raise item
        return item

    outcome = run_with_retries(run, lambda _: [])
    assert (outcome.status, outcome.attempts, outcome.result) == (Durum.DOGRULANDI, 2, "fine")


def test_all_attempts_broken_gives_manual_review_with_no_result() -> None:
    def run() -> str:
        raise ValueError("bad json")

    outcome = run_with_retries(run, lambda _: [])
    assert outcome.result is None
    assert outcome.status is Durum.ELLE_BAKILACAK
    assert [p.code for p in outcome.problems] == ["extraction_failed"]


def test_other_errors_are_not_swallowed() -> None:
    def run() -> str:
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError):
        run_with_retries(run, lambda _: [])


def test_identical_problems_twice_stop_the_retries_early() -> None:
    # At temperature 0 the same answer means the problem is in the document, not in the read.
    calls: list[int] = []

    def run() -> str:
        calls.append(1)
        return "same"

    outcome = run_with_retries(run, lambda _: [BAD])
    assert len(calls) == 2
    assert outcome.attempts == 2
    assert outcome.status is Durum.ELLE_BAKILACAK
