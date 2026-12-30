# Make it yours

What to do after copying the repository, in the order of the intelligence cycle. With the settings as they are, the first five steps are enough for a working copy about Ukraine. The rest fits it to your readers.

If you use Claude, the skill in `skills/cti-pipeline-setup/` goes through the same list with you.

## Start

1. **Copy:** fork the repository for a public copy, or import it at github.com/new/import for a private one. On the Actions tab of a fork, allow workflows.
2. **Start:** run Actions > start my copy > Run workflow. It removes the approvals, settings and bulletins of the first owner and points the addresses to your repository. On a computer the same is `python -m cti start owner/name`.
3. **Test the feeds:** Actions > collect > Run workflow > *check feeds*. Some sites refuse GitHub's servers.
4. **Switch on:** Settings > Secrets and variables > Actions > Variables, add `COLLECT` with the value `on`. Then run Actions > collect once.
5. **Site** of a public copy: Settings > Pages > Source: *GitHub Actions*. It stays empty until you approve something, see "Publish a site" in the README.

## Planning

| What | Where | Advice |
| --- | --- | --- |
| Requirements | `content/my_girs.yaml`, its Ukrainian wording in `my_uk.yaml` | One question each, with the decision it helps to make. Three are enough. Keep the ids GIR-1 to GIR-3, because rules answer them |
| Software | `content/my_girs.yaml` too: switch types on or off and add names (they count, but the site's page shows only the shared list). The shared list is `content/products.yaml` | Types with `bulletin: true` get into the bulletin. Take the widespread and the critical ones |

## Collection

| What | Where | Advice |
| --- | --- | --- |
| Sources | `content/sources.yaml`, yours in `my_sources.yaml` | `enabled: false` turns one off. Add with `python -m cti add-source <address>`: it tests the feed first |
| Ratings | `grade` of each source | A to F by the Admiralty scale. When you raise a source above F, say why in a comment next to it. A source nobody has rated is F |

## Another country

The engine doesn't know any country. A test builds a whole site for an invented one. To move from Ukraine, change the files below. They are shared, so at each update you merge your changes with the original by hand:

| File | What to do |
| --- | --- |
| `place.yaml` | The country, its time zone, the national team, and how the team numbers reports and clusters |
| `rules.yaml` | The words that name the country, `Ukrain` and others |
| `topics.yaml` | What comes first |
| `landscape.yaml` | Leave `sectors`. Make `ranking`, `groups`, `hide`, `elsewhere` and `reports` empty lists, `[]`. The pipeline adds reports by itself |
| `clusters.yaml`, `relations.yaml` | `clusters: []` in the first, `[]` in the second |
| `girs.yaml`, `site.yaml`, `method.yaml`, `book/` | The country in the texts |

`uk.yaml` holds the Ukrainian wording. The site needs both languages, English and Ukrainian: a third one, or another in place of Ukrainian, needs work on the program.

**Don't fill lists about a new country from memory,** and don't let an AI do it: every line needs a public report behind it.

## Analysis and release

| What | Where |
| --- | --- |
| How the bulletin is written | `skills/cti-bulletin/references/format.md` |
| A draft every week by a schedule | [weekly-task.md](weekly-task.md) |
| What stands on the site | `content/my_site.yaml`: a day beside each part that you have read and approve |
| The look | `content/look/`, or delete the folder for the plain one |

## Feedback

A fork has issues switched off: turn them on under Settings > General > Features. The forms are in `.github/ISSUE_TEMPLATE/`. Another form works too, see `feedback` and `report` in `content/method.yaml`.

## Check

`python -m cti check-config` finds mistakes in the content and says where they are. `python -m pytest -q` checks the program. In a copy about another country it skips the tests that look for Ukrainian groups and reports. `python -m cti site preview --preview` builds every page, approved or not, so you can look before you approve.

## What it costs

| Part | Cost |
| --- | --- |
| Collection, site, archive | Nothing in a public repository. A private one uses the free minutes of GitHub Actions |
| Drafts by Claude | Your own plan. The pipeline itself works without AI |
| Your time | About an hour to start, then half an hour a week to read and approve |

Put nothing from an employer in it: no asset names, internal indicators or TLP:AMBER material.
