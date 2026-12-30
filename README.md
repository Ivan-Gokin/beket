# Beket

*Бекет* was a Cossack watch post on the steppe that lit a fire when raiders came. This one watches public reports on cyberattacks against Ukraine.

Reads the public sources in [`content/sources.yaml`](content/sources.yaml), CISA KEV and EPSS twice a day, and extracts CVEs, ATT&CK IDs and IOCs with fixed rules. Once a week it gathers the material for a short bulletin built around your intelligence requirements; an AI assistant or a person writes it, and a person approves it. It can also write a longer brief by rules alone. You can add single reports by hand and follow Mastodon accounts. It also keeps a list of who attacks Ukraine and with what, how those groups are linked, with a source and an Admiralty rating for each link, and a table of CERT-UA's reports. Data you no longer need is deleted by itself. No server and no database, and the pipeline itself works without AI.

**To make your own copy, go to [docs/copy.md](docs/copy.md).** It takes about an hour.

It has a second purpose: to show how such a pipeline should work. Every list it works by can be read, changed and copied, and the site has pages that explain each step, from requirements to feedback.

Everything lives in one GitHub repo, in three separate parts, see below. There is no other account to set up. Put nothing from an employer in it: no asset names, internal IOCs or TLP:AMBER material.

## Engine, content and data

| Part | Where | What it holds |
| --- | --- | --- |
| **Engine** | `cti/`, `site/` | Only the program. No names of groups, countries or teams, no word lists, no texts of the site |
| **Content** | `content/` | What people wrote and approved: sources, groups, links, requirements, products, word lists, and every text of the site in English and Ukrainian |
| **Data** | The `data` branch | What the runs collected, and the briefs |

A test stops any fact that slips into the engine, and another builds a brief and a site for an invented country without changing the program. So each part can be replaced alone. To keep the content somewhere else, such as in a repo of its own, point the variable `CTI_CONTENT` at its folder.

These files describe the place and the words:

- `content/place.yaml`: the country, and the national team whose reports get their own table
- `content/rules.yaml`: the words the program looks for in reports
- `content/ways.yaml`: how attackers get in and what to watch for; `content/measures.yaml`: the plan, five basics for everyone and steps for some fields and products; `content/tools.yaml`: tools that many groups share
- `content/book/`: the method as a book, so that others can use it as a pattern: contents, a foreword, a chapter for each phase of the intelligence cycle, and appendices. One file for a page and a language, in the same simple Markdown as a bulletin. A line in braces puts in a part that the program makes from its own lists, so the book can't drift apart from the program: `cti/book.py` begins with the list of them. The pictures are in `content/book/img/`
- `content/method.yaml`: what stands between those texts: the phases, the steps of the pipeline, ways to collect, the scales (Admiralty and TLP) and the skills. Requirements come from `girs.yaml`, software from `products.yaml`, sources with their ratings from `sources.yaml`; the last three can be downloaded as CSV. Each part stays hidden until you approve it in `my_site.yaml`, and `pipeline` there opens the book itself
- `content/site.yaml`: every text of the site, in both languages. If one is missing, the site isn't built
- `content/bulletin.yaml`: the words in a bulletin that the page is built from, such as "Update first"

## Get your own copy

Your copy can be public or private. The program finds out by itself:

| | Public copy | Private copy |
| --- | --- | --- |
| How to get it | Fork this repo, then allow workflows on its Actions tab | Import the address at github.com/new/import and choose *Private* |
| Who sees your briefs, check list, IOCs and run logs | Everybody | Only you |
| Report texts | Never stored, because they belong to their authors: only facts, titles, short teasers and links | Stored; a past run can be rebuilt from them for 30 days |
| The site | GitHub Pages of the same repo | Needs a second, public repo |

The briefs and lists are the same in both. **Before you make a private copy public,** run Actions > collect > *remove stored texts*, which deletes them from the data and its history, and switch right after that.

**Then run Actions > start my copy** (or `python -m cti start owner/name`). It takes out what the first owner approved, set and published. [docs/copy.md](docs/copy.md) goes through everything else you may want to change.

To update your copy, run `git pull <original address> main`, then push.

A new copy collects nothing until you switch it on. Updates won't touch your own settings if you keep them in the files made for that. All of them can stay empty:

- `content/my_sources.yaml`: your sources, and your changes to shared ones
- `content/my_ignore_hosts.txt`: hosts you never want as IOCs
- `content/my_topics.yaml`: what comes first in the brief
- `content/my_groups.yaml`: group names you want to add or correct
- `content/my_landscape.yaml`: your corrections to who attacks Ukraine
- `content/my_readings.yaml`: your corrections to what the reports say
- `content/my_relations.yaml`: your own links between groups
- `content/my_clusters.yaml`: your corrections to CERT-UA's clusters
- `content/my_girs.yaml`: your wording of the requirements, and your products
- `content/my_uk.yaml`: your own Ukrainian wording
- `content/my_site.yaml`: the name of your public site, a sentence about it, and which of its pages you approved
- `content/my_settings.yaml`: how long data is kept, and the language of the brief you receive

## Try it on your computer first

Needs Python 3.12 and no accounts. Data goes to a local `data/` folder.

```
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install --require-hashes -r requirements.txt
python -m pytest -q
python -m cti check-feeds
python -m cti run --brief
```

The first run can take several minutes, because every recent article is new. `requirements.txt` is locked for Linux; on Windows or a Mac, install with `pip install -r requirements.in` instead.

## Run it on a schedule

1. **Copy:** make your copy as described above.
2. **Test:** open Actions > collect > Run workflow and choose *check feeds*. Some sites block GitHub's servers, so remove or replace any feed that fails there. Then run *brief on the last 7 days*.
3. **Switch on:** open Settings > Secrets and variables > Actions > Variables and add `COLLECT` with the value `on`.

That is all it needs. Two extras are optional; their values go to Secrets on the same page:

| Extra | Secrets | How |
| --- | --- | --- |
| The brief in Telegram | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Create a bot with @BotFather and send it a message. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` to find your chat ID |
| A warning if the schedule stops | `HEARTBEAT_URL` | Create a check at a service such as healthchecks.io that expects a ping every 12 hours, with 3 hours of grace. GitHub emails you when a run fails, but not when it never starts |

The program collects at 05:17 and 15:17 UTC, and once more shortly before the weekly brief. GitHub can start scheduled runs late.

## Add a report you found

The unit here is the report, not the post or feed that mentions it. Every IOC in the tables keeps the address of the page it was read from.

| You have | What to do |
| --- | --- |
| A vendor report, as a page or a PDF | Give its address |
| A Mastodon post | Give the post's address. If it links to one report, that report is added and the post is kept as the place you found it |
| A LinkedIn post about a report | Give the report's address, and the post in `--found-at` |
| A report the program can't read, or a post that is the whole report | Copy the text yourself and give it with `--text -` |

```
python -m cti add-report https://vendor.com/blog/report --found-at https://www.linkedin.com/posts/...
```

On GitHub, use Actions > add report > Run workflow. On your computer, the command puts the report in the local `data/` folder.

The report waits with the data until the next collection, then appears in the brief. It's tested first:

| Refused | Added only if you accept the warning |
| --- | --- |
| Unsafe address, or already collected | Text pasted by hand, which nothing confirms |
| Fewer than 600 readable characters: sign-in page, script-only page or scanned PDF | A post with no report behind it |
| A link that now leads to a home page | No publication date, or more than a year old |
| | No CVE, ATT&CK ID or IOC in it, or no security topic |
| | Cites another publisher on your list and has no IOCs of its own, so it may only retell |

The report takes the grade of its publisher if that is on your list, otherwise F. Pasted text is always F.

The program never opens LinkedIn, because LinkedIn's terms forbid reading it with software. Its terms also limit copying other people's posts, so prefer the report's own address to pasted text.

## Follow a Mastodon account

Add the account like any other source: `python -m cti add-source https://infosec.exchange/@name --why "..."`. Its posts aren't listed one by one. Each is matched to the report it links to:

- **Report already collected:** its line says who shared it.
- **Report not collected:** if the post is about security, it appears under "From people you follow, not collected yet", most shared first. Add the good ones with `add-report`.
- **No link, but CVEs, UAC IDs or IOCs in the post:** listed as "no report linked".
- **Anything else:** stored, not listed.

## Add a source

On GitHub, open Actions > add source > Run workflow, give the address and one line on why you want it, and open the pull request it prepares. Or on your computer:

```
python -m cti add-source https://example.com/blog --why "Reports on phishing against Ukraine"
```

The address can be the feed itself or a normal page that links to its feed, even in the footer. The source is tested on the live site first:

| Refused | Added only if you accept the warning |
| --- | --- |
| Not https, an IP address or internal host, or a key in the address | Nothing new for more than 90 days |
| No readable feed, or fewer than 3 items | More than about 15 items a day |
| A feed where fewer than 80% of items have a date | Links lead to many different sites |
| Nothing new for more than a year | Under 30% of recent items mention security topics |
| Already on the list, or at least half of its items come from a source on the same site | Only titles and summaries can be read |

On GitHub, warnings don't stop the branch. Read them on the run's page before you merge.

The test also works out how to read the articles and how long a silence is normal. Every source you add starts at grade F, and raising it is your decision, made after you have seen its reports. In the shared list, national CERTs have an A, and vendors and research teams with several years of their own findings have a B. The tests can't judge whether a source is honest or whether its terms allow this use, so check both yourself.

You can edit `content/my_sources.yaml` by hand too. `python -m cti check-config` explains any mistake, and it also runs on every push. An entry there with no `checked` date is refused, so a source can't skip the test by accident.

If a feed mixes research with marketing, add `--only /research/` to keep just the links with that in their path.

### Watch a page that has no feed

Give the page that lists the articles, and the part of the path its articles share:

```
python -m cti add-source https://example.com/blog/research --only /blog/research/ --why "..."
```

Without `--only`, the test tells you when a page has no feed and suggests a path. Prefer a feed when there is one, because a page can change its layout at any time.

- **First run:** articles without a date are only noted as known. Later additions are collected.
- **Redesign:** if the article links disappear, the source shows up under "Feeds needing attention". If every address changes at once, undated articles are noted again, so your brief isn't flooded.
- **Limits:** the program doesn't run JavaScript, so it can't see articles a page loads that way. It refuses a page whose robots.txt disallows it when you add it, and waits 10 seconds between requests to a watched site.

To switch off or change a shared source, name it without an address: `- {id: trendmicro, enabled: false}`.

## Your topics

Reports on your topics come first in each part of the weekly brief. The topics are Ukraine and Russian or Belarusian groups; to choose others, fill in `content/my_topics.yaml`. A report counts if a topic's word or group stands in its title or opening, or comes up at least three times, so a passing mention doesn't move it up. Other reports follow, and a report on your topics is shown even if it serves no requirement.

**Group names look after themselves.** One group has many names: Fancy Bear, Forest Blizzard and UAC-0001 are all APT28. Each run checks MISP's public list of over a thousand groups (CC0) and downloads it if it changed. If that fails, the last good copy stays in use, and "Feeds needing attention" tells you.

- **New UAC numbers** need no update: any `UAC-0...` number counts as Ukraine.
- **Suggestions:** when a report explains a number the list doesn't know, such as "UAC-0888 (Sandworm)", the weekly brief's check list suggests a line for `content/my_groups.yaml`. Nothing is added without you.
- **Ordinary words:** single plain words, such as Snake or Turla, match only if `content/groups.yaml` or your own file lists them. A new group with such a name is therefore missed until someone adds it; the report itself is still collected.
- **Shared names:** a name that belongs to several groups, such as Cadet Blizzard, is shown as it is, not assigned to one of them.
- **Countries** are MISP's opinion. "Russian groups" includes criminals and hacktivists.

To look up a group by victim country, ETDA's [Threat Group Cards](https://apt.etda.or.th/cgi-bin/listgroups.cgi?c=&v=Ukraine&s=&m=&x=) are useful. The program doesn't download them: the site's robots.txt disallows that, and their licence is non-commercial.

## Who attacks Ukraine

With each weekly brief the program rebuilds these files. `python -m cti landscape my-folder` saves them to a folder.

| File | Contents |
| --- | --- |
| `landscape/landscape.md` | Groups that attack Ukraine, split into those that pick their victims and mass campaigns, with their tools and last report, and how they are linked |
| `landscape/groups.csv` | The same, one row per group, for a spreadsheet |
| `landscape/relations.csv` | One row per link between two groups, with its rating, source and comment |
| `cert_ua/reports.csv` | One row per CERT-UA report |

New groups and new tools appear in the weekly brief under GIR-1.

- **Evidence:** every line rests on a report. A vendor's report counts if it describes an attack on Ukraine in its title or opening, or at least three times. "Ukraine arrests...", "countries that support Ukraine" and groups that attack others don't count.
- **Starting point:** `content/landscape.yaml` holds reports from November 2024 to October 2026. It was drafted with AI and nobody has reviewed it yet.
- **Picks its victims, or attacks anyone:** this is a person's judgement, kept in the same file. A new group is listed as "Not judged yet", and the check list asks you to decide.
- **Who is behind a group** is what a named source says, with a link. If companies disagree, both views stand there. We don't weigh them.
- **Whom it goes after** is what reports say too. A field counts only if a report has a sentence that names it as a target; the sentence and the address stay with it. Sentences about masks ("posing as a ministry"), advice and other countries don't count. The `hits` in `landscape.yaml` are only a draft and aren't shown. Vendor reports of the starting list are opened once for this.
  - To add a field, give the report in `my_landscape.yaml` a list: `hits: [health]`. To drop a wrong one, give the group `not_hits: [health]`.
- **Status:** active means reported in the last 6 months, quiet up to 18 months, dormant after that. It shows who is written about, not who attacks most. CERT-UA's own ranking, marked ★, covers that, but it must be updated by hand twice a year; the page always shows its period.
- **Not here yet:** `elsewhere` in the same file lists threats that no report in the list ties to Ukraine, but that could work here. A threat leaves it by itself once a report names it in Ukraine.

### Which vulnerabilities count

`content/products.yaml` lists the products we watch, by category. GIR-3 counts a flaw only if its title names one of them.

- **Nothing is hidden.** The brief names exploited flaws in other products in one line, and counts the other reports. The items table keeps them all.
- **Attacks through shared services have their own question,** EEI-2.4: stolen tokens, taken over accounts and abused apps rarely come with a patch, so GIR-3 would miss them.
- **A flaw used against Ukraine always counts,** whatever the product, under GIR-1.
- **All of them go into the bulletin.** Switch a category off in `content/my_girs.yaml` with `categories: {phones: false}`, or add names there with `products`.

### Who could attack you

**AI drafted the shipped list of groups, paths, targets and links from public reports, and no person has reviewed it yet.** Lines you have approved carry a `reviewed` date.

Each group has one line in `content/landscape.yaml`:

- `path` says how it gets in and what it does next.
- `hits` is a draft of the types of organisation, such as `finance` or `health`; the site shows only those that a report names. `any` means everyone. The types are in the same file, under `sectors`, and you can add your own.

A filter for banks shows the groups with `finance` first, then those with `any`. The rest have no report that ties them to banks. That lowers the odds, but doesn't rule them out.

**Active this week** means the attack itself was seen in the last 7 days. If a report covers an earlier period, give it an `until` date, and an old attack won't look fresh because someone wrote about it today.

**New TTP** appears for a week when a group does something it wasn't known for. The pipeline sets it by itself when a report names a tool that the group never used before. You can write it yourself with `new:` on a report.

`landscape/landscape.json` holds all of this in one small file (about 30 KB), rebuilt on every run. The site and anyone who reuses the data read that file.

### Clusters

`content/clusters.yaml` holds 76 UAC numbers in 67 clusters, from the owner's handbook and the state's half-year reports. It does three things:

- **Sorts the groups by who is behind them:** the GRU, the FSB, crime and so on, with how sure the sources are. The older clusters that no report in the list covers appear there too.
- **Teaches the pipeline the names of their tools,** so it finds them in vendor reports.
- **Points at possible links.** If a report on one group, or on nobody in particular, names a tool known from a single other cluster, the pair goes on your check list. Tools that anyone can get never count. A match is a hint, not proof, so nothing is linked until you add it to `content/my_relations.yaml`. To stop a pair from coming back, reject it there with `link: none`.

### Read in full, not found by words

Word rules miss what a report says in unusual words, and take advice or a tool's name for a deed. So `content/readings.yaml` holds what reports say when they are read from start to end: whom the attack went after, what the attackers did, and what their malware could do although the report doesn't say that they did it.

- **It replaces the rules for that report.** A report that isn't in the file still goes through `content/ttps.yaml`.
- **Read so far:** CERT-UA's reports on attacks from January 2022 to September 2026. AI read them, and nobody has checked them yet. The words next to a technique are a short retelling, not a quotation.
- **Read through a machine extract, not line by line:** 11 vendor reports, ESET's half-year review and five of the state's older reviews. They are marked "read through an extract". If a report covers several groups, what it says stands under each group's name.
- **To correct an entry,** copy it to `content/my_readings.yaml`.

**When a group was last active** stands in `content/activity.yaml`, by the month tables in the state's half-year reports. The date of the last report isn't enough: a group can go on attacking for years after anyone last wrote about it. These months were read by eye from coloured tables, so one may be off by a month. They go into `facts.json`; the lists here still show the last report.

### Approve before you release

The starting list was drafted with AI. Give a group, a link, a cluster or a threat from elsewhere a `reviewed` date in its `my_` file once you have checked it. Only approved lines get on the public site and into `python -m cti landscape my-folder --released`.

### How the groups are linked

`content/relations.yaml` holds the known links, each with its source, a comment and a rating: one group passing access to another, a subcluster, a shared tool, a resemblance, or one group under several numbers.

**Ratings** follow the Admiralty scale, which rates the source and the claim apart. B2 means a usually reliable source and a claim that is probably true.

| Part | Set by itself from | Change it with |
| --- | --- | --- |
| Letter, the source | Its grade in `content/sources.yaml`, found by its name or by the site the report is on; F if neither is listed | `grade: C` on one link, or the source's grade in `my_sources.yaml` |
| Number, the claim | 1 if `confirmed` holds the address of a second, independent report. Otherwise what the source says about its own claim: 2 for high confidence or no stated doubt, 3 for medium, 4 for low | `rating: C3`, which overrules both parts |

A number from 1 to 4 set this way is a starting point, not a judgement. No link has a 1 yet.

The program never adds a link by itself. When a report names two groups in one sentence with a word such as "overlaps" or "handed over", the check list shows it as a possible link, with the sentence. Record it in `content/my_relations.yaml`, or reject it there with `link: none`.

### Intelligence requirements

`content/girs.yaml` holds three general requirements. Each item gets one at most, so counts never overlap:

- **GIR-1:** Ukraine is among the targets. This goes before the other two.
- **GIR-2:** it is a threat seen elsewhere that could work here too.
- **GIR-3:** it is mainly about a vulnerability in a type of product we watch, see below. Flaws stand last in the bulletin, because readers look them up rather than read them.

Until 29 December 2026 GIR-2 and GIR-3 were the other way round. The next collection changes the rows stored before that by itself, once.

The weekly brief has one section per requirement. Each sub-question is answered by a fixed rule, and those no rule can answer are listed at the end. Under each requirement stands the decision it helps with. A public exploit counts only if a report mentions one, because no feed here tracks exploits. If three or more important reports in 30 days fit no requirement, your check list asks whether one is missing. It doesn't say what was seen in your own network: internal sightings must stay out of this pipeline. In a public repo, `my_girs.yaml` is public as well, so keep a product list only in a private copy.

### The CERT-UA table

| Column | Where it comes from |
| --- | --- |
| `report_id` | The number in the title, such as CERT-UA#21075. Many newer reports have none; `article` is the number in the address |
| `clusters`, `group`, `country` | The report's UAC numbers, the group's usual name, and the country MISP gives |
| `attribution_text` | The sentence in which CERT-UA links the activity to a cluster |
| `tools` | Names CERT-UA writes in capitals, plus known tools |
| `ttps_stated` | ATT&CK numbers written in the report |
| `ttps_mapped`, `ttp_evidence` | Techniques found by the rules in `content/ttps.yaml`, and the words each one rests on |
| `report_text` | The report without its indicators, which are in the IOCs table for new reports |

The first runs read CERT-UA's archive, 15 reports at a time, so about 230 reports take a week or so. Then only new ones are fetched.

This table always shows the word rules, also for reports that were read in full. The mapping looks for words, so treat it as a draft: it can miss a technique described in unusual words, and it can't tell what an attacker did from what a tool is able to do. Sentences with advice are skipped. Retired ATT&CK numbers are replaced by the current ones. Every export maps all reports again, so a better rule also improves old rows.

## Write the weekly bulletin

The bulletin on the site is short and written from the originals: what happened, what to do about it, and which exploited flaws to fix. Rules gather the material, an AI assistant or a person writes, and nothing goes out before you approve it.

1. `python -m cti material` collects the week into `material.json`: original reports by requirement, flaws with their fixed versions, NIST SP 800-53 controls for the techniques.
2. The writer follows [the form of the bulletin](skills/cti-bulletin/references/format.md) and shows you a draft that you can edit.
3. After your approval the text goes to `content/bulletins/`, one file for each language. `python -m cti check-bulletin` looks for indicators in the text, news sites cited as sources and other slips.

**Skills for Claude** are in [skills/](skills/README.md): writing the bulletin, a table of actions for administrators, and setting up a copy. The site offers each as a ZIP file in the chapter it belongs to, next to links to skills by others. The list is `skills` in `content/method.yaml`.

**By a schedule:** [docs/weekly-task.md](docs/weekly-task.md) has the text of a task that makes a draft every week.

**A file in `content/bulletins/` is public** as soon as it is pushed. Keep drafts elsewhere.

- **Which flaws it takes:** the types with `bulletin: true` in `content/products.yaml`.
- **NIST controls:** `content/nist.yaml` comes from the mapping by the Center for Threat-Informed Defense ([Apache License 2.0](content/nist.LICENSE.txt)).
- **New versions of ATT&CK:** `check-config` stops when a text names a technique that `content/attack.yaml` doesn't have. Then refresh two files by hand or with Claude: `attack.yaml` from [MITRE's data](https://github.com/mitre-attack/attack-stix-data), and `nist.yaml` from the [mappings by CTID](https://github.com/center-for-threat-informed-defense/mappings-explorer), which usually follow an older version of ATT&CK. Keep the shape of the files, the versions in their first lines and the Ukrainian names of tactics, then run `check-config` and the tests.

**Readers can answer.** Under each bulletin stands a link to a short form: what they did, what was missing, what to look into next. The forms are in `.github/ISSUE_TEMPLATE/`; answers come as public issues with the label `feedback`. To use another form, change `feedback` in `content/method.yaml`.

**Anyone can report an error.** The foot of each page has a link to `report.yml`, with the address of the page filled in. These issues get the label `report`. The workflow *start my copy* creates both labels; check them under Issues > Labels. After a correction, add a line at the top of the issue of the bulletin that says what changed and when.

The program also writes a longer brief by rules alone, without AI. It is described next. If you use only the bulletin, set `draft: none` in `content/my_settings.yaml`: the brief is still saved, but no issue opens for it.

## Read the brief

There is one brief a week, on **Thursday at about 14:00 Kyiv time**. The run starts at 13:41, because GitHub is often some minutes late. If it fails or GitHub skips it, the next run makes up for it. The very first run also writes a brief. The program still collects twice a day, because busy feeds drop items within a day.

- **To change the day or time,** edit `brief` in `content/my_settings.yaml`, and the two Thursday lines in `.github/workflows/collect.yml`. The time zone is in `content/place.yaml`.
- **To get a brief at any moment,** run Actions > collect > Run workflow > *brief on the last 7 days*. It collects first. It opens its own draft issue, and the weekly brief comes as usual and still covers its whole week. If you approve two briefs of the same day, the later one takes the place of the first.

**Each new brief opens an issue** with the draft in your language, a link to the check list, and the other language. GitHub tells you by email or in its app, if you watch the repo. In a public copy anyone can read the issue, but it is locked for comments.

| To do | How |
| --- | --- |
| Publish the brief | Add the label `approved` to the issue. Only people with access to your repo can. The brief goes to the site and into a release, and the issue closes |
| Leave it out | Close the issue |
| Take a published brief back | Actions > site > *take the newest approved brief down*. It removes the release too, but emails already sent stay sent |

The latest brief is also the front page of the `data` branch. With Telegram set up, the draft and the check list arrive there as well.

A weekly brief covers the time since the last weekly one, or the last 7 days if that one is younger than 5 days.

**Readers can subscribe without giving you their address:**

- **By email:** *Watch > Custom > Releases* on your repo. It takes a GitHub account. Each release holds the approved brief in both languages. Private copies make no releases.
- **By RSS:** `feed.xml` on the site, or `en/feed.xml` for English.

| File | For | Contents |
| --- | --- | --- |
| `brief/<run>.en.md`, `brief/<run>.uk.md` | Readers | The answers to each requirement, with a link to every report. Public reporting only |
| `brief/<run>.check.md` | You | What needs your decision: IOCs on a warning list, new group names, possible links, groups to judge, requirements with no reports for 30 days, feeds in trouble. Also where you came across a report |

You receive the brief in the language set in `content/my_settings.yaml`, followed by the check list.

- **Order:** reports on your topics first, then those naming an exploited flaw, then most IOCs, then newest.
- **CISA's deadlines** bind only US federal agencies.
- **Translation** uses the phrases in `content/uk.yaml`, without AI. Titles of reports stay in their own language.
- **Not selected yet:** the brief lists what came in, up to 15 other reports per requirement. Scoring, and advice on what to do, come later.
- Items older than 14 days are stored but not analysed or listed.

Each IOC in the table has a status:

- `ioc`: a hash, or a network value the author defanged on purpose
- `review`: the same, but the host is on a warning list (cloud, VPS, popular site) or your ignore list
- `mention`: written plainly, so usually a reference or a file name such as `main.py`

Authors who don't defang their IOCs end up under `mention`. Check that table if a report looks emptier than it should.

## Publish a site

The program can write a public site in Ukrainian and English: who attacks Ukraine, how the groups are linked, CERT-UA's reports in one table, your weekly briefs and an archive. It's plain pages with no cookies, and nothing is loaded from other sites.

**The newest bulletin is the front page**, whole, with the three before it and their headlines below, and "About the project" at the end. The same list goes out as RSS. The method is a book that follows the intelligence cycle, a chapter for each phase; its texts are in `content/book/`. The addresses of the pages that were there before it lead to the right chapter.

**Parts of the site appear only after you approve them,** see the table below. A new copy shows the bulletin, and the book if you approve it. Once you approve groups, the site also starts from the reader, below the bulletin, in four steps:

1. **Who you are:** the field, and what the organisation runs.
2. **Who attacks you:** groups that reports tie to that field, then those that attack anyone.
3. **What to watch for:** a heat map of the techniques of those groups, the same in plain words, their common tools, and exploited flaws in what the reader runs.
4. **Reports for you:** reports of the last 12 months, by requirement (GIR). In each, first come those that name the field, then those on groups that go after it. The weekly brief is sorted the same way.

The answers stay in the reader's browser. "Copy a link with my choice" puts them into the address, so a colleague can open the same view.

**Campaigns** need no upkeep. The program puts them together from the reports of the last 12 months on approved groups: attacks of one group within 45 days of each other, or within 180 days if the reports name the same tool. A report on three or more groups adds to a campaign but never starts one. The three numbers are at the top of `cti/landscape.py`.

**Techniques** are kept as a history in `landscape/techniques.csv` in the data: one row for a group, a technique and a report, with the date of the attacks, the words it rests on, the address of the report, and the day it was recorded. Rows are never dropped. While a report is still known, a better rule corrects its rows.

- Techniques come from the numbers a report states itself, and from the word rules in `content/ttps.yaml`. A report on several groups counts for none of them, because it doesn't say who did what.
- To add some by hand, give a report in `content/my_landscape.yaml` a list: `ttps: [T1566.001, T1204.002]`.
- The heat map downloads as a layer for ATT&CK Navigator.
- Names and tactics are in `content/attack.yaml`, from ATT&CK 20.2.

**What the lists can't tell** stands on every page that shows them: these are known knowns, only what someone noticed, described and published. The list is not exhaustive. It can start a threat model, but a missing technique proves nothing.

**The knowledge base** has six parts: techniques, names of all groups, common tools, detection rules, links between groups, and CERT-UA's reports.

| Part | Where it comes from |
| --- | --- |
| Names | MISP's public list, about 1,100 groups, refreshed by the collection. `content/groups.yaml` and `content/my_groups.yaml` correct it |
| Tools | `content/tools.yaml`. Who used a tool, and in which report, the program finds by itself |
| Detection | Links to public Sigma rules (through MISP's copy of the list) that name one of our tools, or cover a technique from `ways.yaml` at a high or critical level. The rules stay with their authors, under the Detection Rule License 1.1. Hunting advice links to ATT&CK's detection strategies |
| A report's field | The words under `sectors` in `content/rules.yaml`, looked for in the title and opening |

**Only what you approved gets there.** The site never shows your check list, IOCs or report texts. To look at everything first, run Actions > site > *build a preview of everything* and download the preview from that run's page.

**In a public copy,** open Settings > Pages and choose *GitHub Actions* as the source. Then run Actions > site > *update the site*.

**In a private copy,** the pages go into a second, public repository. Set it up once:

1. **Create the repository** at github.com/new: public and empty.
2. **Make a key** that opens only that repository. On your computer, run `ssh-keygen -t ed25519 -N "" -C site -f site_key`. It writes two files.
3. **Public half:** in the new repository, open Settings > Deploy keys > Add deploy key. Paste the content of `site_key.pub` and tick *Allow write access*.
4. **Private half:** in your copy, open Settings > Secrets and variables > Actions. Add a secret `SITE_KEY` with the whole content of `site_key`. On the Variables tab, add `SITE_REPO` with the new repository's name, such as `me/my-site`. Then delete both files from your computer.
5. **Publish:** run Actions > site > *update the site*. Then, in the new repository, open Settings > Pages and choose *Deploy from a branch*, `main`, `/ (root)`.

After that the site updates itself after each collection and each change of your settings.

| To approve | Do this |
| --- | --- |
| Groups and threats from elsewhere | A `reviewed` date in `content/my_landscape.yaml` |
| Links | A `reviewed` date in `content/my_relations.yaml` |
| CERT-UA's table, all older clusters, names, tools, or what to watch for | A day in `content/my_site.yaml`: `reports`, `older`, `names`, `tools`, `watch` |
| A bulletin | Its two files in `content/bulletins/`. On the same day it takes the place of a brief |
| A weekly brief | The label `approved` on its issue, or Actions > site > *approve the newest brief* |

**The two languages** hold the same pages: Ukrainian at the main address, English under `/en/`, with a switch at the top of each page. Titles of reports stay in their own language.

**Light and dark:** the look in `content/look/` is light only, whatever the reader's system says. To add a dark one, write rules for `[data-theme="dark"]` in `look.css`: the site then follows the system, and a switch appears in the header. The choice stays in the reader's browser.

**The look** is in `content/look/`, and `look.css` there is loaded after the plain style in `site/`. Replace the folder with your own, or delete it to get the plain style.

| File | What it does |
| --- | --- |
| `look.css`, `img/`, `fonts/` | Scrolls for the bulletin, a book for the method, and the way both print |
| `icon.svg` | The icon in the browser's tab |
| `logo.uk.svg`, `logo.en.svg`, or one `logo.svg` | Stand in place of the site's name at the top |
| `map.webp`, `map-phone.webp` | The map on the front page. Without them there is no map. The places of the flags are in `look.css`, under `.pin` |

The pictures were drawn for this site by code, with AI. The engravings in `content/book/img/` are made from fragments of paintings by Józef Brandt (1841-1915), which are in the public domain. The fonts, Alegreya and Literata, are under the SIL Open Font License, see the files beside them.

With your own domain, enter it under Settings > Pages and add the variable `SITE_ADDRESS`.

## Build something else from the same facts

`facts.json` in the `data` branch holds the facts in one file, made for other projects: `https://raw.githubusercontent.com/<you>/<repo>/data/facts.json`. It is rebuilt after every collection.

| Part | One entry | Key |
| --- | --- | --- |
| `groups` | Names, cluster numbers, who is behind it and who says so, the fields it goes after, ways in, last seen, and the day a person approved it | A number in `clusters`, such as UAC-0050. Names differ between companies, numbers don't |
| `reports` | Address, dates, source, groups, the fields it speaks of, tools, ATT&CK techniques, CVEs | `url` |
| `activity` | The last month a cluster was active, by the state's half-year reports, also for clusters that no report covers | A cluster number |

- **Facts only.** It has no advice, no risk ratings, no controls and no report texts. What to conclude is up to the project that reads it.
- **An empty `reviewed` means that no person has checked the group yet.** A technique is marked with where it comes from: "found by words" by the word rules, "stated" if the report gives its number, "read in full" if the whole report was read, and "read in full, the tool can do it" if the report only says what the malware is able to do. "Read through an extract" means the same, but the text was read through a machine extract.
- **Keep a copy** in your project and update it by a reviewed change, so a mistake here never breaks your site.
- `schema` goes up if a field changes its meaning or disappears. New fields can appear without that.

## Change it

- **Your own settings:** the `my_` files above.
- **The shared list:** `content/sources.yaml` and `content/ignore_hosts.txt`. Change these only to improve them for everyone.
- **After fixing a parser:** `python -m cti replay 20261224T051702Z` rebuilds that run from its raw data without fetching anything, in a private copy and as long as the raw data is kept. Get the data first with `git clone --depth 1 --branch data <your repo> data`, and push that folder when you are done.

## Where the data is

Each run loads the `data` branch and saves it at the end. If you add a report while a run is saving, both are kept.

| Path in the `data` branch | Contents |
| --- | --- |
| `raw/YYYY/MM/DD/<run>/<source>.feed.jsonl` | Each response, byte for byte. Private copies only |
| `raw/YYYY/MM/DD/<run>/<source>.articles.jsonl` | Pages opened for new items. Private copies only |
| `raw/YYYY/MM/DD/<run>/manual.reports.jsonl` | Reports you added, as they were read. Private copies only |
| `inbox/<id>.json` | Reports waiting for the next run |
| `items/year=Y/month=M/<run>.parquet` | One row per item, with the reports it links to and where you found it |
| `iocs/year=Y/month=M/<run>.parquet` | One row per IOC and item, with status, flags and expiry |
| `README.md` | The latest brief and check list |
| `brief/links.csv` | Every report a brief ever linked to: date, requirement, source, title and address |
| `brief/<run>.*.md` | Every brief in both languages, and its check list |
| `landscape/`, `cert_ua/` | Who attacks Ukraine, and CERT-UA's reports, see above |
| `facts.json` | Groups and reports in one file for other projects, see above |
| `landscape/techniques.csv` | The history of techniques: group, technique, date, words, report. Kept forever |
| `reference/groups.json`, `reference/rules.json` | The last good copies of the group names, and of the links to detection rules |
| `state/state.json` | What has been seen, and feed health |

### What is deleted, and when

After each weekly brief, files past their time are deleted. The branch's history restarts about once a week, so they disappear from there too; GitHub clears its own leftovers later.

| Data | Kept for | Name in `my_settings.yaml` |
| --- | --- | --- |
| Pages and feeds as downloaded, in a private copy | 30 days | `raw` |
| Reports you added, as they were read | 365 days | `added` |
| Items and IOCs tables | 400 days | `tables` |
| Weekly briefs | 400 days | `briefs` |
| Links to the vendor reports behind "who attacks Ukraine" | Always | `landscape` |
| Links to everything a brief covered | Always | |
| CERT-UA table | Always | |

Change a number in `content/my_settings.yaml`, or write `forever`. The least is 30 days, so a typing mistake can't empty your data. Only files the program itself created under these names are deleted; anything else you put in the branch stays. Tables are never deleted before their items have been in a brief. An item that has left its feed is forgotten after 200 days.

`python -m cti clean` shows what is past its time without deleting anything.

## License

MIT, see `LICENSE`. The feeds belong to their publishers and have their own terms. A public copy doesn't store report texts; if you have a private one, don't publish them.

© The MITRE Corporation. ATT&CK technique names and numbers are reproduced with the permission of The MITRE Corporation.
