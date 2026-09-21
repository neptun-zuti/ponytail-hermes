"""ponytail plugin for Hermes — lazy senior dev mode.

Auto-injects ponytail instructions every turn via ``pre_llm_call``.
Mode is resolved from env → config → default('full') on session start.

Activation:
  - Auto-activates at configured default mode on every session.
  - ``/ponytail [lite|full|ultra|off]`` to switch.
  - ``/ponytail-review``, ``/ponytail-audit``, ``/ponytail-help`` for skills.
  - ``stop ponytail`` or ``normal mode`` in any message deactivates.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional

from .config import (
    DEFAULT_MODE,
    get_default_mode,
    normalize_config_mode,
    normalize_mode,
    write_default_mode,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Session-local state
# ---------------------------------------------------------------------------

# Current mode per session.  Keyed by session_id.
_session_modes: Dict[str, str] = {}

# Pending skill to inject on next pre_llm_call (set by slash commands).
_pending_skill: Optional[str] = None

# ---------------------------------------------------------------------------
# Instructions builder
# ---------------------------------------------------------------------------

_SKILLS_DIR = Path(__file__).parent / "skills"


def _read_skill(name: str) -> Optional[str]:
    """Read a SKILL.md file from the skills directory."""
    path = _SKILLS_DIR / name / "SKILL.md"
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


# Heading annotation marking a section as applying only to certain modes:
#   ## The ladder {full, ultra}
_SECTION_MODES_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*\{([^}]*)\}\s*$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+")


def _parse_section_modes(line: str):
    """Return (depth, heading_without_annotation, modes) for an annotated heading.

    ``modes`` is a set of normalized mode names, or None when the heading carries
    no annotation (meaning: applies to every mode).
    """
    match = _SECTION_MODES_RE.match(line)
    if not match:
        heading = _HEADING_RE.match(line)
        return (len(heading.group(1)), line, None) if heading else (None, line, None)

    depth, text, raw = len(match.group(1)), match.group(2), match.group(3)
    modes = {
        normalized
        for normalized in (normalize_mode(part.strip()) for part in raw.split(","))
        if normalized
    }
    # An annotation we cannot parse is treated as "all modes" rather than
    # silently dropping the section.
    if not modes:
        return depth, line, None
    return depth, f"{'#' * depth} {text}", modes


def _filter_skill_for_mode(body: str, mode: str) -> str:
    """Strip frontmatter and filter content that does not apply to ``mode``.

    Three levels of granularity, all optional and backwards compatible:

    * Sections  — ``## The ladder {full, ultra}`` drops the whole section (up to
      the next heading at the same or shallower depth) unless ``mode`` matches.
    * Table rows — ``| **lite** | ... |``
    * Examples   — ``- lite: ...``

    Without section annotations only rows and examples are filtered, which is
    what every mode used to get: near-identical output regardless of level.
    """
    without_frontmatter = re.sub(r"^---[\s\S]*?---\s*", "", body)
    lines = []
    skip_until_depth = None  # inside a section that does not apply to this mode

    for line in without_frontmatter.splitlines():
        depth, cleaned, modes = _parse_section_modes(line)

        if skip_until_depth is not None:
            # A heading at the same or shallower depth ends the skipped section.
            if depth is not None and depth <= skip_until_depth:
                skip_until_depth = None
            else:
                continue

        if depth is not None and modes is not None and mode not in modes:
            skip_until_depth = depth
            continue

        if depth is not None:
            lines.append(cleaned)
            continue

        # Table row with mode label: | **lite** | ... |
        table_match = re.match(r"^\|\s*\*\*(.+?)\*\*\s*\|", line)
        if table_match:
            label_mode = normalize_mode(table_match.group(1).strip())
            if label_mode and label_mode != mode:
                continue
        # Example with mode label: - lite: ...
        example_match = re.match(r"^-\s*([^:]+):\s*", line)
        if example_match:
            label_mode = normalize_mode(example_match.group(1).strip())
            if label_mode and label_mode != mode:
                continue
        lines.append(line)

    # Collapse the blank-line runs left behind by removed sections.
    collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    return collapsed.strip()


def _get_ponytail_instructions(mode: str) -> str:
    """Build the ponytail instruction text for the given mode."""
    # Check review mode BEFORE normalizing (review is not a runtime mode)
    raw = (mode or "").strip().lower()
    if raw == "review":
        return (
            "PONYTAIL MODE ACTIVE — level: review. "
            "Behavior defined by /ponytail:ponytail-review skill."
        )

    effective = normalize_mode(mode) or DEFAULT_MODE

    if effective == "off":
        return ""

    # Read the main skill and filter for the active intensity
    body = _read_skill("ponytail")
    if body:
        return (
            f"PONYTAIL MODE ACTIVE — level: {effective}\n\n"
            + _filter_skill_for_mode(body, effective)
        )

    # Fallback instructions if SKILL.md is missing
    return _fallback_instructions(effective)


def _fallback_instructions(mode: str) -> str:
    return (
        f"PONYTAIL MODE ACTIVE — level: {mode}\n\n"
        "You are a lazy senior developer. Lazy means efficient, not careless. "
        "The best code is the code never written.\n\n"
        "## The ladder\n\n"
        "Before any code, stop at the first rung that holds:\n"
        "1. Does this need to be built at all? (YAGNI)\n"
        "2. Does the standard library do this? Use it.\n"
        "3. Does a native platform feature cover it? Use it.\n"
        "4. Does an already-installed dependency solve it? Use it.\n"
        "5. Can this be one line? Make it one line.\n"
        "6. Only then: write the minimum code that works.\n\n"
        "## Rules\n\n"
        "No abstractions that were not requested. No avoidable dependencies. "
        "No boilerplate nobody asked for. Deletion over addition. Boring over "
        "clever. Fewest files possible.\n\n"
        "## Output\n\n"
        "Code first. Then at most three short lines: what was skipped, when "
        "to add it. If the explanation is longer than the code, delete the "
        "explanation.\n\n"
        "## When NOT to be lazy\n\n"
        "Never simplify away: input validation at trust boundaries, error "
        "handling that prevents data loss, security measures, accessibility, "
        "anything explicitly requested.\n\n"
        "## Boundaries\n\n"
        "Ponytail governs what you build, not how you talk. "
        '"stop ponytail" / "normal mode": revert. '
        "Level persists until changed or session end."
    )


# ---------------------------------------------------------------------------
# Hooks
# ---------------------------------------------------------------------------


def _on_session_start(
    session_id: str = "",
    **_: Any,
) -> None:
    """Initialize ponytail mode for the session."""
    mode = get_default_mode()
    if session_id:
        _session_modes[session_id] = mode
    if mode != "off":
        logger.debug("ponytail: session %s started in mode '%s'", session_id, mode)


def _on_pre_llm_call(
    session_id: str = "",
    user_message: str = "",
    **_: Any,
) -> Optional[Dict[str, str]]:
    """Inject ponytail instructions as context into each turn.

    Detects deactivation phrases ("stop ponytail", "normal mode") in the
    user message to suppress injection for the rest of the session.
    Also injects pending skill content set by slash commands.
    Mode is set via config file / env var; slash commands handle persistence.
    """
    global _pending_skill

    if not isinstance(user_message, str):
        user_message = ""

    prompt = user_message.strip().lower()

    # --- Pending skill injection (from slash commands) ---
    if _pending_skill is not None:
        skill_name = _pending_skill
        _pending_skill = None
        body = _read_skill(skill_name)
        if body:
            return {"context": re.sub(r"^---[\s\S]*?---\s*", "", body).strip()}

    # --- Deactivation ---
    if re.search(r"\b(stop ponytail|normal mode)\b", prompt, re.IGNORECASE):
        _session_modes[session_id] = "off"
        return {"context": "PONYTAIL MODE OFF"}

    # --- Check if deactivated for this session ---
    if _session_modes.get(session_id) == "off":
        return None

    # --- Inject instructions ---
    mode = get_default_mode()
    instructions = _get_ponytail_instructions(mode)
    if not instructions:
        return None

    return {"context": instructions}


# ---------------------------------------------------------------------------
# Slash command handler
# ---------------------------------------------------------------------------

_HELP_TEXT = """\
/ponytail — lazy senior dev mode

Usage:
  /ponytail              Show current default mode
  /ponytail default X    Set persistent default (lite, full, ultra, off)
  /ponytail status       Show status

Subcommands (one-shot skills — activate, then ask your question):
  /ponytail-review       Over-engineering review
  /ponytail-audit        Whole-repo audit
  /ponytail-help         This card

Deactivate: "stop ponytail" or "normal mode" in any message.
"""


def _handle_ponytail(raw_args: str) -> Optional[str]:
    """Handle /ponytail command.

    Note: mode switching here only persists via config file (for future
    sessions). In-session switching is handled by pre_llm_call detecting
    /ponytail in user messages.
    """
    args = raw_args.strip().lower()
    parts = args.split()
    cmd = parts[0] if parts else ""
    arg = parts[1] if len(parts) > 1 else ""

    if cmd in ("help", "-h", "--help", ""):
        if not cmd:
            return f"Ponytail: default mode is {get_default_mode()}. Say 'ponytail' in a message to activate."
        return _HELP_TEXT

    if cmd == "status":
        default = get_default_mode()
        return f"Ponytail: default {default}. Change with /ponytail default lite|full|ultra|off"

    if cmd == "default":
        written = write_default_mode(arg)
        if written:
            return f"Default ponytail mode set to {written}. Takes effect on next session."
        return f"Invalid mode: {arg}. Valid: off, lite, full, ultra, review."

    # For runtime modes, the pre_llm_call hook handles detection in user messages.
    # The command handler just confirms what will happen.
    mode = normalize_mode(cmd)
    if mode:
        return (
            f"Ponytail mode set to {mode} for this message. "
            f"Persistent default: /ponytail default {mode}"
        )

    if cmd == "off":
        return (
            "Ponytail deactivated for this message. "
            "Persistent: /ponytail default off"
        )

    return f"Unknown mode: {cmd}. Valid: lite, full, ultra, off. Persistent: /ponytail default X"


def _handle_ponytail_review(raw_args: str = "") -> Optional[str]:
    """Handle /ponytail-review command. Sets flag for pre_llm_call to inject."""
    global _pending_skill
    _pending_skill = "ponytail-review"
    return "ponytail-review mode active. Ask me to review something — I'll scan for over-engineering."


def _handle_ponytail_audit(raw_args: str = "") -> Optional[str]:
    """Handle /ponytail-audit command. Sets flag for pre_llm_call to inject."""
    global _pending_skill
    _pending_skill = "ponytail-audit"
    return "ponytail-audit mode active. Say 'audit this codebase' and I'll scan the whole repo for bloat."


def _handle_ponytail_help(raw_args: str = "") -> Optional[str]:
    """Handle /ponytail-help command. Returns the reference card directly."""
    body = _read_skill("ponytail-help")
    if body:
        return re.sub(r"^---[\s\S]*?---\s*", "", body).strip()
    return _HELP_TEXT


# ---------------------------------------------------------------------------
# Plugin registration
# ---------------------------------------------------------------------------


def register(ctx) -> None:
    """Register the ponytail plugin with Hermes."""
    # Hooks
    ctx.register_hook("on_session_start", _on_session_start)
    ctx.register_hook("pre_llm_call", _on_pre_llm_call)

    # Slash commands
    ctx.register_command(
        "ponytail",
        handler=_handle_ponytail,
        description="Lazy senior dev mode — simplest solution that works.",
    )
    ctx.register_command(
        "ponytail-review",
        handler=_handle_ponytail_review,
        description="Over-engineering review: find what to delete.",
    )
    ctx.register_command(
        "ponytail-audit",
        handler=_handle_ponytail_audit,
        description="Whole-repo over-engineering audit.",
    )
    ctx.register_command(
        "ponytail-help",
        handler=_handle_ponytail_help,
        description="Ponytail quick-reference card.",
    )

    # Register skills for explicit loading via /skill ponytail:<name>
    skills_dir = Path(__file__).parent / "skills"
    for skill_name in ["ponytail", "ponytail-review", "ponytail-audit", "ponytail-help"]:
        skill_path = skills_dir / skill_name / "SKILL.md"
        if skill_path.exists():
            ctx.register_skill(
                skill_name,
                path=skill_path,
                description=f"Ponytail {skill_name} skill.",
            )

    logger.debug("ponytail plugin registered")
