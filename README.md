# ponytail-hermes

Lazy senior dev mode for [Hermes Agent](https://github.com/NousResearch/hermes-agent). The best code is the code you never wrote.

Forces the laziest solution that actually works — YAGNI, stdlib first, no unrequested abstractions. Auto-injects instructions every turn.

Ported from [ponytail](https://github.com/DietrichGebert/ponytail) (Claude Code / Codex / OpenCode plugin).

## Install

```bash
hermes plugins install https://github.com/neptun-zuti/ponytail-hermes.git --enable
```

Requires Hermes Agent v1.0+.

## How it works

The plugin registers a `pre_llm_call` hook that injects ponytail instructions into every turn. On session start it reads the configured default mode. That's it — no external processes, no node scripts.

### Modes

| Level | What changes |
|-------|-------------|
| **lite** | Build what's asked, name the lazier alternative in one line. |
| **full** | The ladder enforced: YAGNI → stdlib → native → one line → minimum. Default. |
| **ultra** | YAGNI extremist. Deletion before addition. Challenges requirements before building. |

### Configure default mode

**Environment variable** (highest priority):

```bash
export PONYTAIL_DEFAULT_MODE=ultra
```

**Config file** (`~/.config/ponytail/config.json`):

```json
{ "defaultMode": "lite" }
```

Set `"off"` to disable auto-activation.

Resolution: env var → config file → `full`.

## Slash commands

| Command | Description |
|---------|-------------|
| `/ponytail` | Show current default mode |
| `/ponytail default X` | Set persistent default (`lite`, `full`, `ultra`, `off`) |
| `/ponytail-review` | One-shot over-engineering review skill |
| `/ponytail-audit` | One-shot whole-repo audit skill |
| `/ponytail-help` | Quick reference card |

## Deactivate

Say **"stop ponytail"** or **"normal mode"** in any message. Deactivates for the current session. Resume with `/ponytail default full` or restart.

## Skills

The plugin also registers skills for explicit loading:

```
/skill ponytail:ponytail
/skill ponytail:ponytail-review
/skill ponytail:ponytail-audit
```

## Structure

```
ponytail-hermes/
├── plugin.yaml          # Hermes plugin manifest
├── __init__.py          # register(ctx) — hooks, commands, skills
├── config.py            # Mode resolution (env → config → default)
└── skills/
    ├── ponytail/SKILL.md
    ├── ponytail-review/SKILL.md
    ├── ponytail-audit/SKILL.md
    └── ponytail-help/SKILL.md
```

## Credits

Original ponytail by [DietrichGebert](https://github.com/DietrichGebert/ponytail). MIT license.
