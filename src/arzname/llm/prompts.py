"""Load versioned prompt files from prompts/ and fill in their markers.

CLAUDE.md section 7: prompts live in files, never in code, and the version number is part
of the file name (gerceklesme.v1.md). The version goes into the cost log, so we can always
tell which prompt produced which result.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# Letters, digits and underscore only: the name can never become a path like "../x".
_SAFE_NAME = re.compile(r"[0-9A-Za-z_]+", re.ASCII)
_MARKER = re.compile(r"\{\{(\w+)\}\}", re.ASCII)


@dataclass(frozen=True)
class Prompt:
    file_name: str  # e.g. gerceklesme.v1.md, goes into the cost log
    text: str


def load_prompt(name: str, version: int, prompts_dir: Path = Path("prompts")) -> Prompt:
    if not _SAFE_NAME.fullmatch(name):
        raise ValueError(f"Unsafe prompt name: {name!r}")
    if version < 1:
        raise ValueError(f"Prompt version must be at least 1, got {version}")

    file_name = f"{name}.v{version}.md"
    path = prompts_dir / file_name
    return Prompt(file_name=file_name, text=path.read_text(encoding="utf-8"))


def render(template: str, values: Mapping[str, str]) -> str:
    """Replace every {{marker}} with its value. Missing or unused values raise ValueError."""
    markers = set(_MARKER.findall(template))

    missing = markers - values.keys()
    if missing:
        raise ValueError(f"No value for marker(s): {sorted(missing)}")
    unused = values.keys() - markers
    if unused:
        raise ValueError(f"Value(s) with no marker in the template: {sorted(unused)}")

    # One pass over the template: text that we insert is never searched for markers again.
    return _MARKER.sub(lambda match: values[match.group(1)], template)
