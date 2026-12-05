from pathlib import Path

import pytest

from arzname.llm.prompts import load_prompt, render

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


@pytest.mark.parametrize(
    ("name", "version"),
    [("gerceklesme", 1), ("gerceklesme", 2), ("fon_plan", 1), ("fon_kullanim", 1)],
)
def test_prompt_renders_with_the_page_text(name: str, version: int) -> None:
    prompt = load_prompt(name, version, PROMPTS_DIR)
    text = render(prompt.text, {"page_text": "PAGE-MARKER {{not_a_marker}}"})
    assert "PAGE-MARKER" in text
    assert "{{page_text}}" not in text
