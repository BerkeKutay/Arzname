from pathlib import Path

import pytest

from arzname.llm.prompts import load_prompt, render

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


@pytest.mark.parametrize("version", [1, 2])
def test_gerceklesme_prompt_renders_with_the_page_text(version: int) -> None:
    prompt = load_prompt("gerceklesme", version, PROMPTS_DIR)
    text = render(prompt.text, {"page_text": "PAGE-MARKER {{not_a_marker}}"})
    assert "PAGE-MARKER" in text
    assert "{{page_text}}" not in text
