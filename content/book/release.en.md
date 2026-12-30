# Dissemination

## What to give to whom {#why}

{picture: rider.webp; An engraving: a rider gallops across the steppe; Józef Brandt, detail of a painting; “Strategic reports go to the osavul, tactical ones to the khorunzhyi”}

Those who use intelligence have neither the time nor the wish to read raw data. The analyst’s job is to filter out what isn’t needed and to give exactly what the reader can use at work.

- **To security systems:** IOCs. Into monitoring and firewalls, with context.
- **To response teams:** TTPs. How the attack will develop; detection rules.
- **To management:** reports. Whether we are protected against the attacks of today.

More: [CTI Blueprints](https://ctid.mitre.org/projects/cti-blueprints), templates for reports; [APT1](https://services.google.com/fh/files/misc/mandiant-apt1-report.pdf), one of the first CTI reports.

{steps}

## Which reports security leaders find useful {#useful}

{bars}
| Report | Share |
| --- | --- |
| Threat landscape reports | 89% |
| Incident after-action reports | 78% |
| Regular analysis of security news | 70% |
| Quarterly strategic reports | 49% |
| Business-focused reports | 41% |

Share of 67 CISOs and CSOs surveyed. Source: [SANS CTI Survey 2026](https://www.sans.org/white-papers/2026-sans-cyber-threat-intelligence-survey-insights).

## How to read the marks {#marks: How to read the marks}

| Mark | What it means |
| --- | --- |
| [B2] | The letter is the reliability of the source (A completely reliable, B usually reliable, C fairly reliable, F can't be judged), the number is the statement (1 confirmed independently, 2 probably true, 3 possibly true). [The whole scale](analysis.html#scales) |
| **Update first** | First what is already attacked (it is in KEV, or the vendor or researchers reported it) and can be reached from the internet |
| **Update next** | The rest of what is attacked, then flaws with a public exploit and backdoors, then planned updates. [How to follow the rest](planning.html#follow) |
| **KEV** | Already used in attacks, according to [CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) |
| **Attacked** | The vendor or researchers report attacks, but the flaw isn't in KEV yet |
| **PoC** | Public code exists; whether it works hasn't been checked |
| NIST SP 800-53 | Controls of [revision 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) that could have stopped or shown such an attack, or removed its effects. The author of the issue picks them, starting from [CTID’s mapping to ATT&CK](https://center-for-threat-informed-defense.github.io/mappings-explorer/); it is a hint, not a compliance assessment |
| OTX | The free indicator database of LevelBlue (formerly AlienVault). It is a convenient copy for downloading, not the source: look for the full list in the report |

By a heading the number covers the event; how sure the attribution is stands in the "Assessment". In the GIR-3 table it covers the flaw and, if any were reported, the attacks. [The scale](analysis.html#scales) says what each number means.

{tlp: camp.webp; An engraving: Cossacks in a camp; Józef Brandt, detail of a painting; “Not a word to anyone”}

{skills}
