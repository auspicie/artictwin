"""Save small summary results as JSON. Only summaries go here, never trajectory data."""

import json

from artictwin.data.paths import RESULTS


def save(name: str, content: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False)
    (RESULTS / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")


def load(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))
