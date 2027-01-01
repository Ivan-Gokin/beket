# Тижневий огляд, 24.12.2026 - 31.12.2026

## GIR-1: Атаки на Україну

Які групи й кампанії атакують Україну, як саме і що змінюється? Допомагає вирішити: Що виявляти й шукати насамперед і про що попередити працівників.

**EEI-1.1. Які кластери атакували і наскільки певна атрибуція?**

- GitPower campaign, КНДР: Kimsuky, за даними Genians; Konni, за даними SOCRadar [відкрити](https://mallory.ai/stories/01a2a977-7c9d-71fe-b423-7a25eec44020)
- UAC-0184, діє в інтересах РФ, служба невідома [відкрити](https://blog.synapticsystems.de/uac-0184-goodbye-remcos-hello-zr-agent/)

**EEI-1.2. Як вони проникли?**

- Нові звіти CERT-UA не називають шляху проникнення. За 12 місяців: Spearphishing Link (T1566.002): 5, Spearphishing Attachment (T1566.001): 4, Drive-by Compromise (T1189): 3, Spearphishing via Service (T1566.003): 2, Malicious Copy and Paste (T1204.004): 2, усього звітів: 10

**EEI-1.3. Що нового в інструментах активних кластерів?**

- UAC-0184: нові інструменти PAYLOAD, WindowsPowerShell [відкрити](https://blog.synapticsystems.de/uac-0184-goodbye-remcos-hello-zr-agent/)

**EEI-1.4. Які кампанії спрямовані на людей: месенджери, особисті телефони, соціальна інженерія?**

- У звітах цього тижня нічого немає.

**Інші звіти**

- UAC-0184: Goodbye Remcos, Hello ZR Agent (synaptic) · UAC-0184 · 98 IOC [відкрити](https://blog.synapticsystems.de/uac-0184-goodbye-remcos-hello-zr-agent/)

## GIR-2: Загрози з інших країн, що можуть спрацювати й тут

Які кампанії, інструменти й техніки з-за меж України можуть спрацювати тут? Допомагає вирішити: Що навчитися виявляти або посилити, перш ніж це дійде сюди.

**EEI-2.1. Які атаки на ланцюг постачання важливі?**

- У звітах цього тижня нічого немає.

**EEI-2.3. Які масові кампанії можуть дістатися працівників та акаунтів?**

- iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos (iverify) · 90 IOC [відкрити](https://www.iverify.com/blog/iphone-stealer-hides-server-list-nike-facebook-telegram-logos)

**EEI-2.4. Які атаки йдуть через спільні сервіси: Microsoft 365 та Entra ID, GitHub, Google Workspace?**

- How we traced an AWS intrusion to three CyberStrikeAI hosts (elastic\_labs) · 23 IOC [відкрити](https://www.elastic.co/security-labs/threat-command/cyberstrikeai-aws-intrusion-infrastructure)

**Інші звіти**

- Scan or Attack? 51 ToolShell Requests Hit My Honeypot \[Guest Diary\], (Tue, Dec 29th) (sans\_isc) · експлуатують: CVE-2017-9791, CVE-2025-53770 · EPSS 100% [відкрити](https://isc.sans.edu/diary/rss/33658)
- Abuse With RMMs: The Needle in a Haystack (unit42) · 56 IOC [відкрити](https://unit42.paloaltonetworks.com/rmm-abuse-threat-hunting/)

## GIR-3: Вразливості, які експлуатують

Які вразливості в поширених продуктах експлуатують або невдовзі почнуть і в якій черговості їх усувати? Допомагає вирішити: Що оновити насамперед і де до того додати захист.

**EEI-3.1. Що додано до CISA KEV?**

- Системи кібербезпеки: CVE-2026-107105 Trellix HX Console Authentication Bypass Using an Alternate Path or Channel · строк 3 дн. (2027-01-02) [відкрити](https://www.trellix.com/trust/information-security/security-advisory/)
- Системи кібербезпеки: CVE-2026-13403 Trellix HX Console Server-Side Request Forgery · строк 3 дн. (2027-01-02) · CISA радить спершу шукати ознаки зламу [відкрити](https://www.trellix.com/trust/security-update-for-trellix-hx-appliances/)
- Системи кібербезпеки: CVE-2026-107101 Trellix HX Console Authentication Bypass by Spoofing · строк 3 дн. (2027-01-02) [відкрити](https://www.trellix.com/trust/security-update-for-trellix-hx-appliances/)
- Мережеві пристрої: CVE-2026-152654 SonicWall SMA1000 Appliances Authentication Bypass Using an Alternate Path or Channel · строк 3 дн. (2026-12-31) · CISA радить спершу шукати ознаки зламу [відкрити](https://psirt.global.sonicwall.com/vuln-detail/SNWLID-2026-0024)
- Сайти та їхні компоненти: CVE-2026-139968 Six Apart Movable Type Code Injection · строк 3 дн. (2026-12-31) · CISA радить спершу шукати ознаки зламу [відкрити](https://www.sixapart.jp/movabletype/news/2026/12/22-1100.html)
- Віртуалізація, резервні копії, файлові сервери та друк: CVE-2026-149566 Broadcom VMware vCenter OS Command Injection · строк 3 дн. (2027-01-02) · CISA радить спершу шукати ознаки зламу [відкрити](https://support.broadcom.com/web/ecx/support-content-notification/-/external/content/SecurityAdvisories/0/39937)
- Віртуалізація, резервні копії, файлові сервери та друк: CVE-2026-94182 PaperCut NG/MF Weak Authentication · строк 3 дн. (2027-01-02) · CISA радить спершу шукати ознаки зламу [відкрити](https://www.papercut.com/kb/Main/papercut-ng-mf-security-bulletin-29-dec-2026/)
- Віртуалізація, резервні копії, файлові сервери та друк: CVE-2026-160619 PaperCut MF Deserialization of Untrusted Data · строк 3 дн. (2027-01-02) · CISA радить спершу шукати ознаки зламу [відкрити](https://www.papercut.com/kb/Main/papercut-ng-mf-security-bulletin-29-dec-2026/)
- Віртуалізація, резервні копії, файлові сервери та друк: CVE-2026-160616 PaperCut NG/MF Insufficient Granularity of Access Control · строк 14 дн. (2027-01-13) [відкрити](https://www.papercut.com/kb/Main/security-bulletin-dec-2026/)
- Віртуалізація, резервні копії, файлові сервери та друк: CVE-2026-160618 PaperCut NG/MF: PaperCut MF External Control of File Name or Path · строк 14 дн. (2027-01-13) [відкрити](https://www.papercut.com/kb/Main/papercut-ng-mf-security-bulletin-29-dec-2026/)
- Також експлуатують, але поза продуктами, за якими ми стежимо: Validator Nu.Validator Improper Control of Generation of Code; pluginsGLPI GenericObject Improper Control of Generation of Code; Teclib GLPI Files or Directories Accessible to External Parties; CAREL boss Supervisors Use of Weak Credentials; Rocket Software Rocket Terminal Emulator Missing Authentication for Critical Function

**EEI-3.2. Для яких є публічний експлойт або висока ймовірність експлуатації (EPSS)?**

- У звітах цього тижня нічого немає.

**EEI-3.3. Які експлуатують проти України?**

- У звітах цього тижня нічого немає.

**EEI-3.4. Чи є виправлення і до якої дати?**

- Кожна вразливість в огляді веде до бюлетеня вендора. Дати CISA обов'язкові лише для федеральних установ США; вам вони показують терміновість. Бюлетень називає черговість, а не дати.

**Інші звіти**

- Vulnerability in Wing FTP Server software (cert\_pl) · CVE-2026-149663 [відкрити](https://cert.pl/en/posts/2026/12/CVE-2026-149663/)

- Інші звіти про вразливості в продуктах, за якими ми не стежимо: 6

## Поза вимогами

- 28th December– Threat Intelligence Report (checkpoint) · експлуатують: CVE-2026-145459 [відкрити](https://research.checkpoint.com/2026/28th-december-threat-intelligence-report-2/)
- How to Export VulnCheck Canary Data to VictoriaLogs (vulncheck) · експлуатують: CVE-2026-142748 · EPSS 100% [відкрити](https://www.vulncheck.com/blog/vlogs_tutorial)
- Інші звіти, що не відповідають жодній вимозі: 11

## На що цей огляд не може відповісти

- EEI-1.5. Чи бачили щось із цього у вашій мережі? Огляд користується лише відкритими джерелами.
- EEI-1.6. Чи збігаються кібератаки з фізичними або інформаційними операціями? Для цього потрібен аналітик.
- EEI-2.2. Які нові техніки обходять захист? Це залежить від вашого захисту.

# For you to check

## From people you follow, not collected yet

- Merry Christmas, celebrate with a backdoor in everything. This isn’t realistically exploitable. (www.openwall.com, shared by m\_gossithedog, m\_wdormann) [open](https://www.openwall.com/lists/oss-security/2026/12/24/12)
- Vodafone had a cyber incident just before Xmas. Looks like a good response, they went public with it (www.thetimes.com, shared by m\_gossithedog) [open](https://www.thetimes.com/business/companies-markets/article/vodafone-cyberattack-hack-uk-customer-data-accessed-sdkd3cpqx)
- Debian anacron versions 2.3-46 through 2.3-53 have been backdoored since December 2025 (Commit to in (salsa.debian.org, shared by m\_wdormann) [open](https://salsa.debian.org/debian/anacron/-/commit/2ae4c0027845700e4ac8a9031c1804a0b318c8eb?pow_referer=)

## Only in the news: look for the original

- Google finds year-old Anacron backdoor affecting Debian, Ubuntu, Kali Linux [open](https://www.bleepingcomputer.com/news/security/google-finds-year-old-anacron-backdoor-affecting-debian-ubuntu-kali-linux/)
- Attacker Abuses University’s Firewall in WordPress Campaign That Scanned Over 351,000 Sites [open](https://thehackernews.com/2026/12/attacker-abuses-universitys-firewall-in.html)
- Adminer Fixes Critical Pre-Auth RCE Flaw, But Official Docker Image Still Ships Vulnerable Version [open](https://thehackernews.com/2026/12/adminer-fixes-critical-pre-auth-rce.html)
- Google Uncovers Linux Backdoor Hidden in Anacron Package Shipped with Ubuntu and Debian [open](https://thehackernews.com/2026/12/google-uncovers-linux-backdoor-hidden.html)
- PaperCut Warns of Active Exploitation of Multiple Unpatched Flaws in Internet-Facing NG/MF Servers [open](https://thehackernews.com/2026/12/papercut-warns-of-ai-generated-attacks.html)
- Hackers Plant Card-Skimming Loaders on 300+ Payment Pages, Including Tax and Social Security Portals [open](https://thehackernews.com/2026/12/hackers-plant-card-skimming-loaders-on.html)
- ThreatsDay: Signal Tip Line Hijack, Malicious AI Model Repo, 83-Country Botnet and 17 More Stories [open](https://thehackernews.com/2026/12/threatsday-signal-tip-line-hijack.html)
- French law firm whose clients include Telegram’s Durov confirms cyberattack [open](https://therecord.media/france-cyberattack-ransomware-anubis)
- ⚡ Recap: iPhone 0-Day, Halo2Shell, Uncensored AI Models, W3C Breach, Coinbase Hack and More [open](https://thehackernews.com/2026/12/recap-iphone-0-day-halo2shell.html)
- Hackers Backdoor 9 AdalFlow Releases on PyPI With Stealer That Can Survive Uninstallation [open](https://thehackernews.com/2026/12/nine-backdoored-adalflow-releases-on.html)
- CryRaster Hides 64 MB Windows Installer for CryBound RAT in npm Package's SVG Logo [open](https://thehackernews.com/2026/12/cryraster-hides-64-mb-windows-installer.html)
- Russia arrests cybersecurity executive suspected of spying for Ukraine [open](https://therecord.media/russia-ukraine-cyber-arrest-fsb)
- CISA confirms SonicWall auth bypass now exploited in attacks [open](https://www.bleepingcomputer.com/news/security/cisa-confirms-sonicwall-auth-bypass-now-exploited-in-attacks/)
- New "BunkerBuster" Linux Kernel Flaw Lets Attackers Reach Services Blocked by IPv6 Firewall Rules [open](https://thehackernews.com/2026/12/new-bunkerbuster-linux-kernel-flaw-lets.html)
- CISA Warns of Active Attacks Exploiting SonicWall, Movable Type and Rocket Software Flaws [open](https://thehackernews.com/2026/12/cisa-warns-of-active-exploitation-of.html)
- and 9 more in the items table

## IOCs to check by hand

- 3-shared-ai\[.\]theworkpc\[.\]com: "Top 1,000,000 most-used sites from Tranco". From Abuse With RMMs: The Needle in a Haystack
- files\[.\]catbox\[.\]moe: on 2 lists, including "OSINT.DigitalSide.IT Warning List". From Abuse With RMMs: The Needle in a Haystack
- pub-6a90252f6d70443d960d6ac029dbd446\[.\]r2\[.\]dev: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From Abuse With RMMs: The Needle in a Haystack
- pub-a8a710bcd7404550a1c98e9e9ee6c0c1\[.\]r2\[.\]dev: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From Abuse With RMMs: The Needle in a Haystack
- 192\[.\]142\[.\]52\[.\]64: "Specialized list of vpn-ipv4 addresses belonging to common VPN providers and datacenters". From Abuse With RMMs: The Needle in a Haystack
- 62\[.\]171\[.\]140\[.\]208: "Specialized list of vpn-ipv4 addresses belonging to common VPN providers and datacenters". From Abuse With RMMs: The Needle in a Haystack
- wa\[.\]me: on 5 lists, including "Top 1,000,000 most-used sites from Tranco". From How we traced an AWS intrusion to three CyberStrikeAI hosts
- hxxps://wa\[.\]me/85260000000: on 5 lists, including "Top 1,000,000 most-used sites from Tranco". From How we traced an AWS intrusion to three CyberStrikeAI hosts
- 7ozehoqxp81ktjc-1431517582\[.\]cos\[.\]ap-guangzhou\[.\]myqcloud\[.\]com: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- 9kqoh1fxnakt5qu-1420397253\[.\]cos\[.\]ap-singapore\[.\]myqcloud\[.\]com: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- bjboibqsdf\[.\]s3\[.\]eu-south-1\[.\]amazonaws\[.\]com: on 5 lists, including "LOTS (Living Off Trusted Sites) Project Domains". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- bmmjiw1tatr9cgggfpamzjih00k\[.\]oss-ap-northeast-2\[.\]aliyuncs\[.\]com: on 3 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- btg6rgvsux857tm-1431517582\[.\]cos\[.\]ap-chengdu\[.\]myqcloud\[.\]com: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- e0lfdbmnguqbk3o-1420397253\[.\]cos\[.\]ap-hongkong\[.\]myqcloud\[.\]com: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- editq2l2ej9i11w-1431517582\[.\]cos\[.\]ap-singapore\[.\]myqcloud\[.\]com: on 2 lists, including "Top 1,000,000 most-used sites from Tranco". From iPhone Stealer Hides Its Server List Inside Nike, Facebook and Telegram Logos
- and 18 more in the iocs table

## Is a requirement missing?

- 7 important reports in 30 days fit none of your requirements. If they have something in common, change content/my\_girs.yaml
- TSUBAME Report Overflow (Jul-Sep 2026) [open](https://blogs.jpcert.or.jp/en/2026/12/tsubame-report-overflow-jul-sep-2026.html)
- 28th December– Threat Intelligence Report [open](https://research.checkpoint.com/2026/28th-december-threat-intelligence-report-2/)
- How to Export VulnCheck Canary Data to VictoriaLogs [open](https://www.vulncheck.com/blog/vlogs_tutorial)

## Feeds needing attention

- cert\_ua: nothing new for 92 days (limit 90)
