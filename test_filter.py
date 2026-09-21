"""Self-check for _filter_skill_for_mode.

Run directly: python3 test_filter.py
No framework, no fixtures — ponytail applies to its own tests.
"""

import sys
import types
from pathlib import Path

# Import the plugin module without pulling in Hermes' plugin runtime.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
pkg = types.ModuleType("ponytail_pkg")
pkg.__path__ = [str(Path(__file__).resolve().parent)]
sys.modules["ponytail_pkg"] = pkg
import importlib

config = importlib.import_module("ponytail_pkg.config")
mod = importlib.import_module("ponytail_pkg.__init__")

_filter = mod._filter_skill_for_mode

SAMPLE = """---
name: ponytail
---

# Ponytail

Always applies.

## The ladder {full, ultra}

Ladder content.

### Sub-rung

Nested content inside a skipped section.

## Intensity

| Level | What |
|---|---|
| **lite** | lite row |
| **full** | full row |

- lite: lite example
- full: full example

## When NOT to be lazy

Never simplify away security.
"""


def test_section_dropped_for_unlisted_mode():
    out = _filter(SAMPLE, "lite")
    assert "Ladder content." not in out, "annotated section leaked into lite"
    assert "### Sub-rung" not in out, "nested heading survived a skipped section"
    assert "Nested content" not in out, "nested body survived a skipped section"


def test_section_kept_for_listed_mode():
    for mode in ("full", "ultra"):
        out = _filter(SAMPLE, mode)
        assert "Ladder content." in out, f"{mode} lost its section"
        assert "Nested content" in out, f"{mode} lost a nested subsection"


def test_annotation_stripped_from_heading():
    out = _filter(SAMPLE, "full")
    assert "## The ladder" in out, "heading missing"
    assert "{full, ultra}" not in out, "annotation leaked into the prompt"


def test_unannotated_sections_always_survive():
    for mode in ("lite", "full", "ultra"):
        out = _filter(SAMPLE, mode)
        assert "Always applies." in out
        assert "Never simplify away security." in out, f"{mode} lost a safety section"


def test_row_and_example_filtering_still_works():
    lite = _filter(SAMPLE, "lite")
    assert "lite row" in lite and "full row" not in lite
    assert "lite example" in lite and "full example" not in lite


def test_backwards_compatible_without_annotations():
    plain = SAMPLE.replace(" {full, ultra}", "")
    out = _filter(plain, "lite")
    assert "Ladder content." in out, "unannotated section must not be dropped"


def test_unparseable_annotation_keeps_section():
    weird = SAMPLE.replace("{full, ultra}", "{nonsense}")
    out = _filter(weird, "lite")
    assert "Ladder content." in out, "unknown annotation must fail open, not drop content"


def test_lite_is_actually_smaller_than_full():
    real = (Path(__file__).resolve().parent / "skills" / "ponytail" / "SKILL.md").read_text()
    lite, full = _filter(real, "lite"), _filter(real, "full")
    assert len(lite) < len(full) * 0.75, (
        f"lite ({len(lite)}) should be materially smaller than full ({len(full)}) — "
        "this is the bug the section filter fixes"
    )


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"  ok  {t.__name__}")

    real = (Path(__file__).resolve().parent / "skills" / "ponytail" / "SKILL.md").read_text()
    print()
    for m in ("lite", "full", "ultra"):
        n = len(_filter(real, m))
        print(f"  {m:6s} {n:5d} chars (~{n // 4} tokens/turn)")
    print(f"\n  {len(tests)} checks passed")
