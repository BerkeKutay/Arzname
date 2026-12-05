"""Run an extraction, check it, and try again if the checks find problems.

CLAUDE.md section 5: an extraction that does not pass the validator is retried at most 2 times,
then the document becomes `elle_bakilacak` (needs manual review). Each retry is a paid LLM
call, so the limit is small and fixed. The best attempt (fewest problems) is kept.
If a retry gives exactly the same problems, we stop early: at temperature 0 the same answer
again means the problem is in the document itself (a real inconsistency), and more paid
calls would not change it.
"""

from collections.abc import Callable
from dataclasses import dataclass

from arzname.status import Durum
from arzname.validate.checks import Problem

MAX_RETRIES = 2


@dataclass(frozen=True)
class Outcome[T]:
    result: T | None  # None only when every attempt returned a broken answer
    problems: list[Problem]  # the problems of the kept result
    attempts: int
    status: Durum  # DOGRULANDI or ELLE_BAKILACAK


def run_with_retries[T](
    run: Callable[[], T],
    problems_of: Callable[[T], list[Problem]],
    max_retries: int = MAX_RETRIES,
) -> Outcome[T]:
    best: T | None = None
    best_problems: list[Problem] | None = None
    attempts = 0
    previous: list[Problem] | None = None
    for _ in range(max_retries + 1):
        attempts += 1
        try:
            result = run()
        except ValueError as error:  # includes pydantic ValidationError: a broken answer
            failed = [Problem("extraction_failed", str(error)[:200])]
            if best_problems is None:
                best_problems = failed
            continue
        problems = problems_of(result)
        if problems and problems == previous:
            break  # same answer, same problems: the document itself is the cause
        previous = problems
        if best_problems is None or best is None or len(problems) < len(best_problems):
            best, best_problems = result, problems
        if not problems:
            return Outcome(result, [], attempts, Durum.DOGRULANDI)
    return Outcome(best, best_problems or [], attempts, Durum.ELLE_BAKILACAK)
