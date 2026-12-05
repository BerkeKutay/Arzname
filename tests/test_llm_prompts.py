from pathlib import Path

import pytest

from arzname.llm.prompts import load_prompt, render


def write_prompt(folder: Path, file_name: str, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / file_name).write_text(text, encoding="utf-8")


# --- load_prompt ---------------------------------------------------------------------


def test_loads_the_versioned_file(tmp_path: Path) -> None:
    write_prompt(tmp_path, "gerceklesme.v1.md", "Read the table.")
    prompt = load_prompt("gerceklesme", 1, tmp_path)
    assert prompt.file_name == "gerceklesme.v1.md"
    assert prompt.text == "Read the table."


def test_different_versions_are_different_files(tmp_path: Path) -> None:
    write_prompt(tmp_path, "x.v1.md", "old")
    write_prompt(tmp_path, "x.v2.md", "new")
    assert load_prompt("x", 2, tmp_path).text == "new"


def test_missing_prompt_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt("nope", 1, tmp_path)


@pytest.mark.parametrize("bad_name", ["../secret", "a/b", "", "a b", "x.v1"])
def test_unsafe_prompt_name_is_rejected(tmp_path: Path, bad_name: str) -> None:
    with pytest.raises(ValueError):
        load_prompt(bad_name, 1, tmp_path)


def test_version_must_be_at_least_one(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_prompt("x", 0, tmp_path)


# --- render --------------------------------------------------------------------------


def test_replaces_markers() -> None:
    assert render("Page: {{page_text}}", {"page_text": "hello"}) == "Page: hello"


def test_same_marker_can_appear_twice() -> None:
    assert render("{{a}} and {{a}}", {"a": "x"}) == "x and x"


def test_missing_value_raises() -> None:
    with pytest.raises(ValueError):
        render("Page: {{page_text}}", {})


def test_unused_value_raises() -> None:
    # A typo in a marker name must not silently send a broken prompt.
    with pytest.raises(ValueError):
        render("Page: {{page_text}}", {"page_text": "x", "extra": "y"})


def test_a_value_that_looks_like_a_marker_is_not_expanded() -> None:
    # The PDF text is data. It must never be treated as part of the template.
    assert render("{{a}} {{b}}", {"a": "{{b}}", "b": "B"}) == "{{b}} B"


def test_normal_braces_in_the_template_are_kept() -> None:
    assert (
        render('Return JSON like {"a": 1}. {{x}}', {"x": "ok"}) == 'Return JSON like {"a": 1}. ok'
    )
