---
name: patch-actions
description: Turns a list of CVEs into a checked table of actions for system administrators, from vendors' notices, and into a Word file. Use it when someone gives CVE numbers, a KEV extract or a list of vulnerable software and asks what to update, what to do before the update, or for a table to send to administrators. Українською - перелік дій для усунення актуальних вразливостей, таблиця для адміністраторів, документ за ДСТУ 4163:2020.
---

# Actions for current vulnerabilities

One table that an administrator can follow line by line. It is a list of actions, not a bulletin of updates.

## What you need

- **The CVEs.** Numbers are enough. Names and types in the person's list are a hint, not a fact.
- **Useful:** the operating systems, distributions and versions that really run there. Tell the person not to send names of hosts or addresses: they aren't needed.
- **The language and form of the document.** Without an answer take the language of the request. For Ukrainian documents follow `references/ukraine-dstu-4163.md`.

## What you deliver

1. A draft with the table that the person can edit.
2. After their corrections, a Word file with the title and the table only.
3. A short cover letter to the heads of the administrators, if they want one.

## Steps

1. **Collect facts** for each CVE:
   - the CVE record: cve.org or `raw.githubusercontent.com/CVEProject/cvelistV5`;
   - the vendor's notice: MSRC (`api.msrc.microsoft.com/sug/v2.0/en-US/vulnerability/<CVE>` or the KB page), a GitHub Security Advisory, the project's own notice, the trackers of Ubuntu, Debian and Red Hat;
   - whether it is in CISA KEV: `raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json`;
   - fixed versions, both from the project and in the distributions. Backported fixes have lower numbers, so always say which one you mean.
2. **Fill in the table** by `references/table.md`.
3. **Go through** `references/pitfalls.md` and correct what applies.
4. **Check every line.** Open each link: it must lead to the right notice. Mark each statement confirmed (with the address), wrong (with what the source says) or not verifiable (and why). With more than about ten lines, give parts of the table to separate checkers who haven't seen how it was written.
5. **Show the draft** and take in the person's corrections.
6. **Make the Word file** from the text as it now stands. Render it and look at the pages before sending.

## Rules that must hold

- **Original sources only.** Aggregators are a hint where to look, never the only source.
- **The type of a flaw is the vendor's.** If the person's list says otherwise, the vendor wins.
- **Every action can be done literally as written.** Leave out a partial list that would mislead.
- **No deadlines or priorities** unless the person asked for them.
- **Say when a piece of advice isn't from the vendor.**

## Before you finish

Tell the person what changed in the check, what is left for them to decide, and which advice isn't from a vendor. Suggest that one administrator from each team compares the KB and package numbers with their own systems once.
