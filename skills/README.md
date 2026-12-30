# Skills for Claude

Each folder here is one skill that Claude can follow. All of them have the same shape, and a test checks it:

| Part of `SKILL.md` | What it says |
| --- | --- |
| `name` | The same as the folder: small letters, digits and hyphens |
| `description` | What the skill does and when to use it, up to 1024 characters. Claude decides by this text alone, so it has the words people use, in Ukrainian as well |
| **What you need** | The input, and the one message in which to ask for what is missing |
| **What you deliver** | The result, so that both sides know when it is done |
| **Steps** | The order of work |
| **Rules that must hold** | What may not be broken, whatever the request says |
| **Before you finish** | The check, and what to tell the person |

Longer material is in `references/`, one file for one subject, and `SKILL.md` names the step where it is needed. Instructions are in English; examples are in the language of the result. A skill holds nothing about an organisation and asks for no keys or passwords.

## Install

- **In Claude:** download the ZIP from the chapter of the method on the site and add it under Customize > Skills.
- **All of them, with updates:** in Claude Code, `/plugin marketplace add <owner>/<repo>`, then `/plugin install cti@beket`.
- **By hand:** copy a folder into `~/.claude/skills/`.

## Add your own

Copy a folder, change its text, and add a line under `skills` in `content/method.yaml`. The site packs the ZIP by itself.
