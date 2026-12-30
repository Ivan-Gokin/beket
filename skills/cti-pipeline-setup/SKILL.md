---
name: cti-pipeline-setup
description: Sets up a person's own copy of the Beket threat intelligence pipeline and fits it to their country, field, requirements, sources and software. Use it when someone wants to copy, fork, start or adapt Beket, or to build a small free CTI programme with a weekly bulletin. Українською - зробити власну копію конвеєра розвідки кіберзагроз, налаштувати вимоги, джерела й перелік софту.
---

# Your own threat intelligence pipeline

Takes a person from a copy of the repository to the first draft of their bulletin.

## What you need

- **A GitHub account** of the person, and their copy of the repository. They make both themselves.
- **Answers to five questions,** asked in one message:
  1. Which country and field do your readers work in?
  2. Which decisions should the bulletin help with? Three are enough.
  3. Which types of software matter to them?
  4. In which language do you want the drafts? The site is in Ukrainian and English.
  5. Should the copy be public or private?

If a question stays without an answer, keep what the repository has and say so.

## What you deliver

A copy in which the settings are the person's own, the checks pass, the first collection has run and the first draft exists, and a list of what only they can do.

## Steps

1. Read `docs/copy.md` in the repository in full. It lists what to change, in the order of the intelligence cycle.
2. **Start the copy:** `python -m cti start <owner>/<repo>`. It removes the approvals, settings and bulletins of the original, because the person hasn't approved any of them.
3. **Planning:** write the requirements and the software into `content/my_girs.yaml`, so that updates of the shared files don't clash with them. Each requirement is one question with a decision behind it.
4. **Collection:** go through `content/sources.yaml`. Switch off what doesn't serve the requirements, and add sources with `python -m cti add-source`.
5. **Another country:** change the files that `docs/copy.md` names. Empty the lists about the old country and don't fill them from memory: the pipeline adds to them from reports.
6. **Check:** `python -m cti check-config`, `python -m cti check-feeds`, then the tests that `docs/copy.md` names.
7. **First run:** `python -m cti run --brief`, then `python -m cti material`, and write a draft with the skill `cti-bulletin`.
8. **Schedule:** show the person the settings on GitHub from `docs/copy.md`. If they want a draft each week, offer the text in `docs/weekly-task.md`.

## Rules that must hold

- **Public information only.** No names of systems, incidents, indicators or colleagues of an employer, not even in a private copy.
- **The person enters keys and passwords themselves,** on GitHub's own pages. Never ask for them.
- **Nothing is approved for them.** A date in `my_site.yaml`, or a file in `content/bulletins/`, appears only after they have said so.
- **Ask before you push** to a public copy for the first time, and show what will be public.
- **Ratings of sources** need a reason. A source nobody has rated is F.

## Before you finish

Tell the person what works, which feeds failed, what they still have to do by hand, and when the next collection runs.
