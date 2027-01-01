# Who attacks Ukraine, 01 January 2027

61 groups from 206 public reports since 2018-03-22. Drafted by fixed rules; check a line against its report before you rely on it.

A report shows that a group was active, not how active. Groups that nobody has written about lately can still be attacking.

## Active in the last 7 days

- **UAC-0184**, new way of attacking: Chat over Signal or Viber under a dating or military pretext, then an archive; then controls the computer (seen until 2026-12-27, [report](https://blog.synapticsystems.de/uac-0184-goodbye-remcos-hello-zr-agent/))

**Most active, January to September 2026, on CERT-UA data:** UAC-0050, UAC-0010, UAC-0246, UAC-0150 ([SSSCIP, through Interfax-Ukraine](https://interfax.com.ua/news/interview/1224037.html)). They are marked ★ below.

## By who is behind them

Groups in bold have a report in this list. The others are older clusters of CERT-UA, with the last attack anyone described.

| Behind it | Groups |
| --- | --- |
| Russian military intelligence (GRU) | **APT28**; **Sandworm**; **UAC-0063**; **Ember Bear**; [UAC-0106](https://cloud.google.com/blog/topics/threat-intelligence/gru-rise-telegram-minions/) XakNet, 2023 |
| FSB | **Gamaredon Group**; **Turla**; **Callisto** |
| Russian foreign intelligence (SVR) | [UAC-0215](https://www.microsoft.com/en-us/security/blog/2024/10/29/midnight-blizzard-conducts-large-scale-spear-phishing-campaign-using-rdp-files/) Mass mailing of RDP files, 2024-10; [UAC-0029, UAC-0004](https://www.rnbo.gov.ua/en/Diialnist/6708.html) APT29, 2023-10 |
| Belarus | **Ghostwriter** |
| Security bodies in occupied Luhansk | **Vermin** |
| Russia, service unknown | **UAC-0184**; **UAC-0244**; **COBA campaign**; **Gorbag**; **Void Blizzard**; **UAC-0099**; **UAC-0245**; **UNC4221**; **Winter Vivern**; [UAC-0194](https://www.clearskysec.com/0d-vulnerability-exploited-in-the_wild/) SparkRAT, CVE-2024-43451, 2024-11; [UAC-0195](https://cloud.google.com/blog/topics/threat-intelligence/russia-targeting-signal-messenger) Takeover of messenger accounts, 2024-05 |
| China | **Scarab** |
| North Korea | **GitPower campaign** |
| Mercenaries | **UAC-0050** |
| Crime, sometimes with espionage | **UAC-0173**; **UAC-0006**; **RomCom**; **UAC-0100**; **UAC-0098**; [UAC-0142](https://cert.gov.ua/article/3349703) Attacks on DELTA users, 2022-12 |
| Groups that act in public | **UAC-0252**; **Cyber Serp**; **NoName057(16)**; **Joker DPR**; **FRwL** |
| Nobody named | **Azalea campaign**; **UAC-0246**; **UAC-0150**; **UAC-0277**; **UAC-0263**; **UAC-0226**; **GREYVIBE**; **UAC-0241**; **UAC-0239**; **UAC-0227**; **UAC-0218**; **UAC-0219**; **UAC-0200**; **UAC-0198**; **UAC-0102**; **UAC-0180**; **UAC-0188**; **UAC-0149**; **UAC-0027**; **UAC-0170**; **UAC-0154**; **InvisiMole**; **UAC-0120**; **UAC-0041**; **UAC-0018**; **UAC-0104**; **UAC-0097**; **UAC-0088**; **BuhTrap**; **GreyEnergy**; [UAC-0250](https://cip.gov.ua/services/cm/api/attachment/download?id=74645) Mail server flaws, backup codes, 2025-12; [UAC-0233](https://cip.gov.ua/services/cm/api/attachment/download?id=74645) Webmail flaws, 2025-11; [UAC-0232](https://cip.gov.ua/services/cm/api/attachment/download?id=74645) Fake site of a regional administration, 2025-10; [UAC-0243](https://cip.gov.ua/services/cm/api/attachment/download?id=74645) Ransomware through a collaboration server, 2025-10; [UAC-0238](https://cip.gov.ua/services/cm/api/attachment/download?id=74645) Ransomware through open remote access, 2025-07; [UAC-0210](https://cert.gov.ua/article/6280563) Fake Ochi app, GRISELDA, 2024-09; [UAC-0140](https://cert.gov.ua/article/3192088) DolphinCape, 2022-12; [UAC-0094](https://malpedia.caad.fkie.fraunhofer.de/actor/uac-0094) Phishing for Telegram accounts, 2022 |

### Tools that point to another cluster

Each tool is known from one cluster only. That is a hint, not proof: tools get copied, sold and stolen. Record or reject the pair in `content/my_relations.yaml`.

- A report without a group and Ember Bear: OutSteel ([CERT-UA, 2021-07-13](https://cert.gov.ua/article/13156))
- A report without a group and Ember Bear: WhisperGate ([CERT-UA, 2022-01-26](https://cert.gov.ua/article/18101))
- A report without a group and Ember Bear: GraphSteel, GrimPlant ([CERT-UA, 2022-03-11](https://cert.gov.ua/article/37704))
- A report without a group and UAC-0140: DolphinCape ([CERT-UA, 2022-12-08](https://cert.gov.ua/article/3192088))
- A report without a group and Sandworm: PinkyAgent ([CERT-UA, 2023-04-03](https://cert.gov.ua/article/4279195))
- A report without a group and RomCom: MAGICSPELL ([CERT-UA, 2023-07-05](https://cert.gov.ua/article/5077168))

## Picks its victims

| Group | How it gets in | Goes after | Wants | Last report | Reports in 12 months | Tools, newest first |
| --- | --- | --- | --- | --- | --- | --- |
| **UAC-0184**, [Russia-aligned, service unknown](https://www.ibm.com/think/x-force/hive0156-continues-remcos-campaigns-against-ukraine) | Chat over Signal or Viber under a dating or military pretext, then an archive; then controls the computer | State bodies, Defence Forces | information | [2026-12-27](https://blog.synapticsystems.de/uac-0184-goodbye-remcos-hello-zr-agent/), active | 2 | WindowsPowerShell, Remcos, PAYLOAD, Hijack Loader, XWorm, VIOTTOKEYLOGGER, TUSC, SIGTOP, SHADOWLADDER, IDAT +4 |
| **GitPower campaign**, probably, [North Korea: Kimsuky, says Genians; Konni, says SOCRadar](https://www.genians.co.kr/en/blog/threat_intelligence/operation-gitpower) | Archive with a shortcut posing as a PDF on European integration or military cooperation; loads its scripts from GitHub |  | information | [2026-12-24](https://mallory.ai/stories/01a2a977-7c9d-71fe-b423-7a25eec44020), active | 1 | VelvetCake |
| **Azalea campaign** | Email about military funding or an official order, with an archive or a Word file with a macro; then controls the computer | State bodies, Local authorities | information | [2026-12-22](https://rogueauthority.org/azalea-loader-macro-ukraine-kherson-phishing), active | 2 | NativeLoader, HIODropper, Azalea Agent |
| **COBA campaign**, [Russia, service unknown](https://mallory.ai/stories/01a260b8-a66a-704a-a3ae-e0d62a106f04) (high) | Archive with a decoy PDF and a script, which hides the malware inside a genuine Microsoft program | State bodies, Defence Forces, Defence industry | information | [2026-12-10](https://mallory.ai/stories/01a260b8-a66a-704a-a3ae-e0d62a106f04), active | 1 | COBA |
| **Gorbag**, [Russia-aligned, service unknown](https://www.eset.com/blog/en/research/gorbag-orcs-border-harvesting-intelligence-ukraine/) | Archive that exploits an old WinRAR, or an Excel file with macros about fines; then steals passwords and signature keys | Local authorities, Defence Forces, Police, courts, notaries, Transport, farming, manufacturing | information | [2026-11-03](https://www.eset.com/blog/en/research/gorbag-orcs-border-harvesting-intelligence-ukraine/), active | 1 | Prime ReverseShell, GIFTEDCROOK, BeautyStealer |
| ★ **Gamaredon Group** (UAC-0010), [FSB Center 18](https://cip.gov.ua/services/cm/api/attachment/download?id=69131) | Email with an archive or a web page file inside; then steals documents | State bodies, Local authorities, Defence Forces, Police, courts, notaries | information | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 3 | PteroPaste, PteroPSDoor, PteroOdd, PteroGraphin, PteroBox, PteroEffigy, PteroDum, PteroDee, PteroCache, GammaSteel +13 |
| **Void Blizzard** (UAC-0190), [Russia, service unknown](https://www.microsoft.com/en-us/security/blog/2025/05/27/new-russia-affiliated-actor-void-blizzard-targets-critical-sectors-for-espionage/) (high) | Signal or WhatsApp message from a fake charity, with a program posing as a document | Defence Forces, Education and research, Transport, farming, manufacturing | information | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 2 | PLUGGYAPE.V2, PLUGGYAPE |
| **UAC-0099**, [Russia-aligned, service unknown](https://www.eset.com/blog/en/research/mythicratatoskr-yggdrasil-enabled-backdoor-deployed-uac0099-sandworm-collaboration/) (medium) | Email with a link to an archive where a script poses as a document | State bodies, Defence Forces, Defence industry, Police, courts, notaries, Banks and finance, Media, NGOs, think tanks, Transport, farming, manufacturing | information | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 3 | MATCHWOK, MATCHBOIL, LONEPAGE, NIST, MATCHBOIL.V2, LUNCHPOKE, BURNYBEAR, STDIN, DRAGSTARE, DPAPI +5 |
| **Turla** (UAC-0003, UAC-0024, UAC-0144), [FSB Center 16](https://cloud.google.com/blog/topics/threat-intelligence/russia-targeting-signal-messenger) | Comes in through computers that another group already controls, checks them and installs its own backdoor | State bodies, Defence Forces | information | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 2 | Rezzuar, Kazuar, STOCKSTAY, Tavdig, XSLT, KRYPTON, CAPIBAR |
| **Ghostwriter** (UAC-0051, UAC-0057), [Belarus Ministry of Defence](https://techcrunch.com/2022/02/25/belarus-hackers-ukraine) | Email with a PDF whose link downloads an archive with a script; in May 2026 also wiped a manufacturer's computers | State bodies, Local authorities, Media, NGOs, think tanks, Transport, farming, manufacturing | information, sabotage | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 3 | UltraVNC, Cobalt Strike, CHISEL, POST, OYSTERSHUCK, OYSTERFRESH, OYSTERBLUES, PicassoLoader, njRAT, RTLO +1 |
| **APT28** (UAC-0001, UAC-0028), [GRU unit 26165](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-141a) | Email with a document that exploits Office, or webmail flaws that need no click; then steals mail and passwords | State bodies, Local authorities, Defence Forces, Energy, water, heating | information | [2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf), active | 3 | COVENANT, SFTP, POST, LAMEHUG, SLIMAGENT, GUID, ESET, BEARDSHELL, Metasploit, STEELHOOK +9 |
| **UAC-0252**, [People discussed in the PalachPro Telegram channel](https://cert.gov.ua/article/6287707) | Email posing as an app update from a state body, with an archive or a GitHub link; then steals passwords | Local authorities, Defence Forces, Energy, water, heating | information | [2026-09-30](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/), quiet | 2 | SHADOWSNIFF, SALATSTEALER, EGGSFILL, DEAFTICK, AVANGARD |
| **UAC-0226** | Password-protected archive that exploits an old WinRAR; before that, Excel files with macros | State bodies, Local authorities, Defence Forces, Defence industry, Police, courts, notaries | information | [2026-09-30](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/), quiet | 1 | GIFTEDCROOK |
| **UAC-0173**, [Criminal group](https://cert.gov.ua/article/6282536) | Email with a short link to an archive; then controls the computer to change state registers | Police, courts, notaries | money | [2026-09-30](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/), quiet | 1 | DCRat, XWorm, SENDEMAIL, RDP Wrapper, PEAKLIGHT, NMAP, FIDDLER, BORE, GZIP, BZIP +1 |
| **NoName057(16)**, [Run in part by CISM, an IT organization set up by order of Russia's president](https://www.justice.gov/opa/pr/justice-department-announces-actions-combat-two-russian-state-sponsored-cyber-criminal) | Floods websites with traffic from its volunteers' computers until they stop responding | State bodies, Defence Forces, Defence industry, Education and research, Energy, water, heating, IT and software, Media, NGOs, think tanks, Transport, farming, manufacturing | disruption | [2026-03-03](https://socradar.io/blog/denmark-greenland-ukraine-under-ddos-3-mar26/), quiet | 1 | DDoSia |
| **UAC-0241** | Email from a hacked account with an archive; a shortcut inside starts the attack | State bodies, Education and research | information | [2025-11-18](https://cert.gov.ua/article/6286219), quiet | 0 | UUID, RESOCKS, PS2EXE, OPENSSH, LaZagne, GAMYBEAR |
| **UAC-0239** | Email in the name of the Security Service with an archive or a virtual disk file; then steals files | Local authorities, Defence Forces | information | [2025-10-14](https://cert.gov.ua/article/6285731), quiet | 0 | SOCKS, RUDP, RICMP, RHTTP, QUIC, OrcaC2, FILEMESS |
| **UAC-0245**, [Possibly the same people as UAC-0184](https://cert.gov.ua/article/6285549) (low) | Archive with a malicious Excel add-in, sent over Signal | Defence Forces | information | [2025-09-30](https://cert.gov.ua/article/6285549), quiet | 0 | Remcos, RDTSC, GUID, EXCEL.EXE, CPUID, CABINETRAT |
| **UAC-0227** | Email with an SVG picture or a request to run a command; then steals passwords | Local authorities, Defence Forces, Energy, water, heating | information | [2025-06-30](https://cip.gov.ua/services/cm/api/attachment/download?id=71277), dormant | 0 |  |
| **UAC-0218** | Email with a link to an archive on a file-sharing site; a script then steals files in one pass | Defence Forces | information | [2025-06-30](https://cip.gov.ua/services/cm/api/attachment/download?id=71277), dormant | 0 | POST, HOMESTEEL |
| **UAC-0219** | Email from a hacked account with a link to a file-sharing site; a script then steals files | State bodies, Energy, water, heating | information | [2025-04-01](https://cert.gov.ua/article/6282902), dormant | 0 | WRECKSTEEL, NSIS |
| **UAC-0200** | Signal message, often from the hacked account of someone you know, with an archive about drones or jamming | State bodies, Defence Forces, Defence industry | information | [2025-03-18](https://cert.gov.ua/article/6282737), dormant | 0 | DCRat, RARSFX |
| **UNC4221** (UAC-0185), [Russia, service unknown](https://cloud.google.com/blog/topics/threat-intelligence/russia-targeting-signal-messenger) |  | Defence Forces, Defence industry | information | [2024-12-07](https://cert.gov.ua/article/6281632), dormant | 0 | UltraVNC, MeshAgent |
| **Vermin** (UAC-0020), [So-called LNR security bodies](https://cert.gov.ua/article/37815) (high) |  | State bodies, Defence Forces | information | [2024-08-19](https://cert.gov.ua/article/6280422), dormant | 0 | SPECTR, FIRMACHAGENT, RARSFX, PluginLoader |
| **UAC-0063**, [Close to APT28, GRU unit 26165](https://cert.gov.ua/article/6280129) (medium) |  | State bodies, Education and research | information | [2024-07-21](https://cert.gov.ua/article/6280129), dormant | 0 | HATVIBE, DOCX, CHERRYSPY, STILLARCH, LOGPIE |
| **UAC-0180** | Email with an archive; a link inside its PDF installs a real remote access program | Defence Forces, Defence industry | information | [2024-07-17](https://cert.gov.ua/article/6280099), dormant | 0 | ROSETHORN, ROSEBLOOM, GLUEEGG, DROPCLUE, Atera, ACROBAIT |
| **UAC-0188** | Email with a link to a file that installs a real remote access program | Banks and finance | money | [2024-06-30](https://cip.gov.ua/services/cm/api/attachment/download?id=68770), dormant | 0 | CSIRT-NBU |
| **UAC-0149** | Signal message with a table or an archive; a macro or an old WinRAR then opens a backdoor | Defence Forces | information | [2024-06-30](https://cip.gov.ua/services/cm/api/attachment/download?id=68770), dormant | 0 | COOKBOX, GZIP, EXCEL.EXE |
| **Winter Vivern** (UAC-0114), [Serves the interests of Russia and Belarus, service unknown](https://www.sentinelone.com/labs/winter-vivern-uncovering-a-wave-of-global-espionage/) (medium) |  | State bodies | information | [2023-02-01](https://cert.gov.ua/article/3761023), dormant | 0 | APERETIF |
| **InvisiMole** (UAC-0035) | Email with an archive where a shortcut starts the attack; also infected Windows images on torrent sites | State bodies | information | [2022-12-31](https://cip.gov.ua/services/cm/api/attachment/download?id=68772), dormant | 0 | TunnelMole, RC2CL, LoadEdge |
| **RomCom** (UAC-0132, UAC-0168), [Criminal group based in Russia](https://www.microsoft.com/en-us/security/blog/2023/07/11/storm-0978-attacks-reveal-financial-and-espionage-motives/) |  | State bodies, Defence Forces | money, information | [2022-12-18](https://cert.gov.ua/article/3349703), dormant | 0 | StealDeal, ISTAR, FateGrab, DELTA, VSSVC, MSI9C7D |
| **Ember Bear** (UAC-0056), [GRU unit 29155](https://www.cisa.gov/news-events/cybersecurity-advisories/aa24-249a) (high) |  | State bodies | sabotage, information | [2022-07-11](https://cert.gov.ua/article/703548), dormant | 0 | KHTML, Cobalt Strike, AMSI, WINWORD.EXE, GrimPlant, GraphSteel, EXCEL.EXE, COVID-19, SaintBot, POLICE.GOV.UA +3 |
| **UAC-0098**, [Former Conti members](https://blog.google/threat-analysis-group/initial-access-broker-repurposing-techniques-in-targeted-attacks-against-ukraine/) (medium) |  | State bodies, Energy, water, heating | money | [2022-06-20](https://cert.gov.ua/article/339662), dormant | 0 | DOCX, Cobalt Strike, Metasploit, WINWORD.EXE, EXCEL.EXE, GzipLoader |
| **Scarab** (UAC-0026), [Probably China](https://www.sentinelone.com/labs/chinese-threat-actor-scarab-targeting-ukraine/) (medium) |  |  | information | [2022-03-22](https://cert.gov.ua/article/38097), dormant | 0 | HeaderTip |

## Targeted and mass

| Group | How it gets in | Goes after | Wants | Last report | Reports in 12 months | Tools, newest first |
| --- | --- | --- | --- | --- | --- | --- |
| **UAC-0244** (UAC-0247), [Russia-aligned, service unknown](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf) | Email offering humanitarian aid, Signal files for drone operators, fake sites for phones; then steals browser and WhatsApp data | Everyone, Local authorities, Defence Forces, Healthcare | information | [2026-12-13](https://blog.synapticsystems.de/swipe-right-for-silentloop-inside-uac-0244s-ukrainian-queens-campaign), active | 4 | socks\_tunnel, SILENTLOOP, PYSHIELD, Ligolo-ng, CAMELSPY, AGINGFLY, ZAPIXDESK, XMRig, CHROMELEVATOR, CHISEL +4 |
| **Sandworm** (UAC-0002, UAC-0082, UAC-0113, UAC-0125, UAC-0133, UAC-0145, UAC-0165, UAC-0212), [GRU unit 74455](https://www.microsoft.com/en-us/security/blog/2025/02/12/the-badpilot-campaign-seashell-blizzard-subgroup-conducts-multiyear-global-access-operation/) | Hacked network equipment and suppliers, fake “I am not a robot” checks, pirated software, fake job interviews; can end in wiped data | Everyone, State bodies, Local authorities, Defence Forces, Defence industry, Education and research, Energy, water, heating, Telecom, IT and software, Media, NGOs, think tanks, Transport, farming, manufacturing | sabotage | [2026-10-22](https://www.eset.com/blog/en/research/mythicratatoskr-yggdrasil-enabled-backdoor-deployed-uac0099-sandworm-collaboration/), active | 4 | SDelete, SopraVPN, ATLAS, TAMBUR, SUMBUR, SMARTAXE, SCOUTCURL, RSYNC, OPENSSH, LOADLOOP +48 |
| **Cyber Serp** (UAC-0255), [Claimed it themselves](https://cert.gov.ua/article/6288047) | Email posing as CERT-UA with a “protection tool” in a password-protected archive; then controls the computer | Everyone, State bodies, Healthcare, Education and research, Banks and finance, IT and software | control, influence | [2026-09-30](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/), quiet | 2 | AGEWHEEZE |
| **Callisto** (UAC-0036), [FSB Center 18](https://www.ncsc.gov.uk/news/star-blizzard-continues-spear-phishing-campaigns) (almost certainly) | Email without an attachment; if you answer, a password-protected archive follows. Now sent to hundreds at once | Everyone, Media, NGOs, think tanks, Transport, farming, manufacturing | information | [2026-09-29](https://www.microsoft.com/en-us/security/blog/2026/09/29/star-blizzard-refines-phishing-and-malware-delivery-with-the-redflick-technique/), active | 1 | CosmicPulse |
| **GREYVIBE**, [Russian-speaking, tie to the state unclear](https://thehackernews.com/2026/05/new-russian-linked-greyvibe-targets.html) | Email with links to archives, fake Zoom and “I am not a robot” pages, fake charities and adult clubs; for computers and Android phones | Everyone | information | [2026-05-29](https://thehackernews.com/2026/05/new-russian-linked-greyvibe-targets.html), quiet | 1 | PhantomRelay, LegionRelay, FallSpy |

## Attacks anyone in Ukraine

| Group | How it gets in | Goes after | Wants | Last report | Reports in 12 months | Tools, newest first |
| --- | --- | --- | --- | --- | --- | --- |
| ★ **UAC-0050** (UAC-0096), [Mercenaries tied to Russian law enforcement](https://thehackernews.com/2026/02/uac-0050-targets-european-financial.html) | Mass email on accounting topics that installs a legitimate remote-access program; then steals money or data | Everyone, State bodies | money, information, influence | [2026-10-30](https://www.kmu.gov.ua/news/khakery-rozsylaiut-lysty-derzhustanovam-vid-imeni-dtek-dlia-vstanovlennia-prohram-viddalenoho-dostupu), active | 3 | LiteManager, RemoteUtilities, Remcos, NetSupport, XenoRAT, TEKTONITRMS, SECTOPRAT, Meduza Stealer, MARSSTEALER, Lumma Stealer +7 |
| ★ **UAC-0246** | Email posing as the tax office or a bank; then controls the computer | Everyone | information | [2026-10-21](https://interfax.com.ua/news/interview/1224037.html), active | 2 | XenoRAT |
| ★ **UAC-0150**, probably | Not described in public reports | Everyone |  | [2026-10-21](https://interfax.com.ua/news/interview/1224037.html), active | 1 |  |
| **UAC-0277** | Hacked websites show a fake “I am not a robot” check that asks you to run a command; then steals passwords | Everyone | information, money | [2026-09-30](https://cert.gov.ua/article/6319983), active | 1 | PDFWKRNL, NAIVEMESS, LUNEXSTEALER, LUNARAXE.STRIP, LUNARAXE.STEALER, LUNARAXE.CORE, LUNARAXE |
| **UAC-0263** | Fake air-alert and fuel-discount apps for Android that take full control of the phone | Everyone | information | [2026-09-30](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/), quiet | 1 | BTMOB RAT |
| **UAC-0006**, [Financially motivated, not named](https://cert.gov.ua/article/6276584) | Email with an invoice or payment order; then sends payments from the accountant's computer | Everyone, State bodies, Banks and finance | money | [2025-02-05](https://cloudsek.com/blog/getsmoked-uac-0006-returns-with-smokeloader-targeting-ukraines-largest-state-owned-bank), dormant | 0 | SmokeLoader, TALESHOT, SYSTEMBC, REDLINESTEALER, RDP Wrapper, PIEJET, Lumma Stealer, LOADNEST, LOADERX3, HANGTHREAD +7 |
| **UAC-0027** |  | State bodies | money | [2024-01-31](https://cert.gov.ua/article/6277422), dormant | 0 | XXXXXXXX, VLAN, TYPE, SIZE, PURPLEFOX, NAME, MOUNTPOINT, DIRTYMOE, D-NET |
| **UAC-0100**, [Online fraud](https://cert.gov.ua/article/761668) | Facebook pages promise payouts and lead to a page that asks for card details | Everyone | money | [2022-08-30](https://cert.gov.ua/article/1545776), dormant | 0 |  |
| **UAC-0041** |  | State bodies |  | [2022-07-25](https://cert.gov.ua/article/955924), dormant | 0 |  |

## Not judged yet

| Group | How it gets in | Goes after | Wants | Last report | Reports in 12 months | Tools, newest first |
| --- | --- | --- | --- | --- | --- | --- |
| **UAC-0198** |  | State bodies, Local authorities |  | [2024-08-12](https://cert.gov.ua/article/6280345), dormant | 0 | MeshAgent, ANONVNC |
| **UAC-0102** |  | State bodies, Defence Forces |  | [2024-07-24](https://cert.gov.ua/article/6280183), dormant | 0 | CSIRT-NBU |
| **Joker DPR** (UAC-0177), [Tells about its attacks in its own Telegram channel](https://cert.gov.ua/article/6276799) |  |  |  | [2023-12-19](https://cert.gov.ua/article/6276799), dormant | 0 | EXMO |
| **UAC-0170** |  | State bodies |  | [2023-08-11](https://cert.gov.ua/article/5455833), dormant | 0 | POST |
| **UAC-0154** |  | State bodies |  | [2023-08-05](https://cert.gov.ua/article/5391805), dormant | 0 | GZIP |
| **FRwL** (UAC-0118), [Claimed it themselves](https://cert.gov.ua/article/2724253) |  |  |  | [2022-11-11](https://cert.gov.ua/article/2724253), dormant | 0 | Somnia, Cobalt Strike |
| **UAC-0120** |  |  |  | [2022-08-31](https://cert.gov.ua/article/1563322), dormant | 0 |  |
| **UAC-0018** |  | State bodies |  | [2022-06-22](https://cert.gov.ua/article/375404), dormant | 0 | KHTML |
| **UAC-0104** |  |  |  | [2022-05-07](https://cert.gov.ua/article/40125), dormant | 0 | JesterStealer |
| **UAC-0097** |  | State bodies |  | [2022-04-14](https://cert.gov.ua/article/39606), dormant | 0 |  |
| **UAC-0088** |  | Transport, farming, manufacturing |  | [2022-03-22](https://cert.gov.ua/article/38088), dormant | 0 | HKLM, HKCU, DoubleZero |
| **BuhTrap** (UAC-0008), RU |  | State bodies |  | [2022-02-21](https://cert.gov.ua/article/37246), dormant | 0 | ZLIB, LiteManager |
| **GreyEnergy** |  | Energy, water, heating |  | [2018-10-22](https://cert.gov.ua/article/2804), dormant | 0 | Mimikatz |

## Not reported in Ukraine yet, but could work here

Our list has no Ukrainian report on these. That doesn't mean they never happened here.

- **Warlock:** Ransomware that enters through SharePoint; hit a water utility and a telecom operator ([The Record, 2026-10-02](https://therecord.media/warlock-ransomware-used-in-critical-infrastructure-attacks))
- **MSP360:** Phishing installs this legitimate remote-access tool, then ScreenConnect as a second way in ([Microsoft, 2026-09-29](https://www.microsoft.com/en-us/security/blog/2026/09/29/phishing-abuses-rmm-tools-persistent-access/))
- **Storm-3068:** Takes over one account through self-service password reset, then the cloud servers ([Microsoft, 2026-09-29](https://www.microsoft.com/en-us/security/blog/2026/09/29/beyond-source-code-a-path-to-the-keys-to-the-kingdom/))

## Tools used by more than one group

| Tool | Groups | Last report |
| --- | --- | --- |
| POST | APT28, Ember Bear, Gamaredon Group, Ghostwriter, UAC-0099, UAC-0170, UAC-0218 | 2026-05-21 |
| Cobalt Strike | Ember Bear, FRwL, Ghostwriter, UAC-0006, UAC-0098 | 2026-10-28 |
| DOCX | Ember Bear, Gamaredon Group, UAC-0063, UAC-0098, UAC-0184 | 2024-07-21 |
| EXCEL.EXE | Ember Bear, UAC-0098, UAC-0149, UAC-0245 | 2025-09-30 |
| GZIP | UAC-0149, UAC-0154, UAC-0173, UAC-0184 | 2024-02-24 |
| CHISEL | Ghostwriter, Sandworm, UAC-0244 | 2026-10-28 |
| OPENSSH | APT28, Sandworm, UAC-0241 | 2026-07-15 |
| Remcos | UAC-0050, UAC-0184, UAC-0245 | 2026-12-27 |
| WINWORD.EXE | Ember Bear, Gamaredon Group, UAC-0098 | 2022-04-26 |
| CSIRT-NBU | UAC-0102, UAC-0188 | 2024-05-30 |
| DCRat | UAC-0173, UAC-0200 | 2026-09-30 |
| DPAPI | APT28, UAC-0099 | 2025-08-04 |
| ESET | APT28, Sandworm | 2025-06-21 |
| GIFTEDCROOK | Gorbag, UAC-0226 | 2026-11-03 |
| GUID | APT28, UAC-0245 | 2025-09-30 |
| Impacket | APT28, Sandworm | 2023-12-28 |
| KHTML | Ember Bear, UAC-0018 | 2023-02-23 |
| LiteManager | BuhTrap, UAC-0050 | 2026-10-30 |
| Lumma Stealer | UAC-0006, UAC-0050 | 2024-10-15 |
| MeshAgent | UAC-0198, UNC4221 | 2024-12-07 |
| Metasploit | APT28, UAC-0098 | 2024-10-25 |
| NSIS | Sandworm, UAC-0219 | 2025-04-01 |
| PEAKLIGHT | Sandworm, UAC-0173 | 2025-02-25 |
| RARSFX | UAC-0200, Vermin | 2024-06-05 |
| RDP Wrapper | UAC-0006, UAC-0173 | 2025-02-25 |
| UltraVNC | Ghostwriter, UNC4221 | 2026-10-28 |
| XenoRAT | UAC-0050, UAC-0246 | 2026-09-30 |
| XWorm | UAC-0173, UAC-0184 | 2025-02-25 |

## Not attributed to a group

- 2026-10-28: HELLAGE, HELLTAG ([Campaign against MDaemon mail servers in Ukraine](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf))
- 2026-09-30: DarkSword ([iOS exploit kit on Ukrainian news and government sites](https://highload.tech/uk/fejkovi-sajty-brygad-zsu-ta-zastosunky-pro-tryvogu-derzhspetszv-yazku-poperedzhaye-pro-novi-zagrozy/))
- 2025-01-17: AnyDesk ([Спроби здійснення кібератак з використанням AnyDesk, нібито, від імені CERT-UA](https://cert.gov.ua/article/6282069))
- 2024-10-16: Meduza Stealer ([Розповсюдження MEDUZASTEALER засобами Telegram, начебто, від імені технічної підтримки Рез](https://cert.gov.ua/article/6281018))
- 2024-09-04: GRISELDA, HYDRA, MILCERT ([Спроби кібератак на військові системи за допомогою шкідливих програм для мобільних пристро](https://cert.gov.ua/article/6280563))
- 2024-05-30: CSIRT-NBU ([Тематика голосування в месенджерах - новий спосіб викрадення акаунтів набирає обертів (CER](https://cert.gov.ua/article/6279491))
- 2024-02-28: MISP, SIEM ([АНОНС: Практичний семінар для кіберфахівців](https://cert.gov.ua/article/6277896))
- 2023-08-09: ESET, HIPS, MAIL ([Як бути відповідальним та втримати кіберфронт](https://cert.gov.ua/article/5436463))
- 2023-07-05: DOCX, MAGICSPELL ([Цільова атака з використанням тематики членства України в Організації Північноатлантичного](https://cert.gov.ua/article/5077168))
- 2023-06-02: CSIRT-NBU ([Розсилання SMS-повідомлень з темою судових повісток з використанням шахрайського альфа-іме](https://cert.gov.ua/article/4789582))
- 2023-04-03: PinkyAgent ([Використання неліцензійних програм Microsoft Office як вектор первинної компрометації ІКС](https://cert.gov.ua/article/4279195))
- 2023-02-23: GOST, KHTML, P0wnyShell, POST ([Кібератака, спрямована на порушення цілісності та доступності державних інформаційних ресу](https://cert.gov.ua/article/3947787))
- 2022-12-08: DolphinCape, PPSX ([Кібератака на державні організації з використанням тематики іранських дронів-камікадзе Sha](https://cert.gov.ua/article/3192088))
- 2022-11-09: ESET, LICENSE, SFTP ([Розповсюдження електронних листів з фейковим сканером, начебто, від імені CERT-UA (CERT-UA](https://cert.gov.ua/article/2698320))
- 2022-09-12: Log4Shell, ProxyShell ([Щодо невідкладних заходів кіберзахисту](https://cert.gov.ua/article/1751036))
- 2022-07-20: JPEG ([Кібератака на державні організації України з використанням теми ОК "Південь" та шкідливої](https://cert.gov.ua/article/861292))
- 2022-06-24: KHTML ([Кібератака у відношенні операторів телекомунікацій України з використанням шкідливої прогр](https://cert.gov.ua/article/405538))
- 2022-06-02: Cobalt Strike ([Кібератака на державні організації України з використанням шкідливої програми Cobalt Strik](https://cert.gov.ua/article/40559))
- 2022-04-29: MISP, WHITE ([Щодо обміну інформацією про кіберзагрози](https://cert.gov.ua/article/39962))
- 2022-04-28: CSIRT-NBU ([Дослідження DDoS-атак, що здійснюються в результаті ураження веб-сайтів за допомогою шкідл](https://cert.gov.ua/article/39923))

## How the groups are linked

The rating follows the Admiralty scale. The letter is the source: A reliable, B usually reliable, C fairly reliable, D not usually reliable, E unreliable, F can't be judged. The number is the claim: 1 confirmed by a second source, 2 probably true, 3 possibly true, 4 doubtful, 5 improbable, 6 can't be judged.

| Group | Link | Group | Rating | Source and comment |
| --- | --- | --- | --- | --- |
| Gamaredon Group | passes access to | InvisiMole (Storm-0593) | B2 | [ESET, 2020-06](https://web-assets.esetstatic.com/blog/2020/06/ESET_InvisiMole.pdf). ESET: in February 2020 Gamaredon's downloader brought in InvisiMole on a few victims' machines. Microsoft: access to 34 Ukrainian devices appears to have been handed over in June and July 2023. ESET treats InvisiMole as a separate espionage group, Microsoft as criminals |
| BadPilot | passes access to | Sandworm | B3 | [Microsoft, 2025-02-12](https://www.microsoft.com/en-us/security/blog/2025/02/12/the-badpilot-campaign-seashell-blizzard-subgroup-conducts-multiyear-global-access-operation/). BadPilot is the campaign. Microsoft: its access likely enabled at least three destructive attacks in Ukraine since 2023 |
| UAC-0099 | passes access to | Sandworm | B2 | [ESET, 2026-10-22](https://www.eset.com/blog/en/research/mythicratatoskr-yggdrasil-enabled-backdoor-deployed-uac0099-sandworm-collaboration/). One intrusion at a grain logistics company: entry on 16 July 2025, wiping detected on 17 September |
| Gamaredon Group | passes access to | Turla | B2 | [ESET, 2025-09-19](https://www.eset.com/blog/en/research/gamaredon-x-turla-collab/). Turla's backdoor on defence sector machines, February to June 2025. ESET calls two other explanations unlikely. Again in March, April and June 2026: Gamaredon ran Turla's script Rezzuar, which checks a machine before Kazuar |
| Turla | uses tools of | Storm-1837 (Flying Yeti) | B3 | [Microsoft, 2024-12-11](https://www.microsoft.com/en-us/security/blog/2024/12/11/frequent-freeloader-part-ii-russian-actor-secret-blizzard-using-tools-of-other-groups-to-attack-ukraine/). January 2024. Microsoft calls it likely, from timing, and didn't see it directly |
| Turla | uses tools of | Storm-1919 (Amadey) | B2 | [Microsoft, 2024-12-11](https://www.microsoft.com/en-us/security/blog/2024/12/11/frequent-freeloader-part-ii-russian-actor-secret-blizzard-using-tools-of-other-groups-to-attack-ukraine/). Criminal botnet, March and April 2024. Microsoft doesn't know if access was bought or taken over |
| Gorbag | uses tools of | UAC-0226 | B2 | [ESET, 2026-11-03](https://www.eset.com/blog/en/research/gorbag-orcs-border-harvesting-intelligence-ukraine/). ESET found GIFTEDCROOK in Gorbag's attacks and says CERT-UA attributes it to UAC-0226. ESET doesn't call them one group |
| UAC-0001 | known as | APT28 | A2 | [CERT-UA, 2024-07](https://cert.gov.ua/article/6280129) |
| UAC-0029 | known as | APT29 | A2 | [SSSCIP, 2023-09](https://cip.gov.ua/services/cm/api/attachment/download?id=60068) |
| UAC-0008 | known as | BuhTrap | A2 | [CERT-UA, 2022-02](https://cert.gov.ua/article/37246) |
| UAC-0036 | known as | Callisto | A3 | [SSSCIP, 2025](https://cip.gov.ua/services/cm/api/attachment/download?id=69131). Named in the chart on page 4, where some labels carry question marks |
| UAC-0255 | known as | Cyber Serp | A2 | [CERT-UA, 2026-03-29](https://cert.gov.ua/article/6288047) |
| UAC-0056 | known as | Ember Bear | A1 | [CISA and partners, 2024-09-05](https://www.cisa.gov/news-events/cybersecurity-advisories/aa24-249a) ([confirmed here](https://cert.gov.ua/article/3947787)) |
| UAC-0118 | known as | FRwL | A2 | [CERT-UA, 2022-11-11](https://cert.gov.ua/article/2724253) |
| UAC-0010 | known as | Gamaredon Group | A2 | [CERT-UA, 2023-07](https://cert.gov.ua/article/5160737) |
| UAC-0057 | known as | Ghostwriter | A2 | [CERT-UA, 2023-07](https://cert.gov.ua/article/5098518) |
| UAC-0035 | known as | InvisiMole | A2 | [CERT-UA, 2022-03-18](https://cert.gov.ua/article/37829) |
| UAC-0177 | known as | Joker DPR | A2 | [CERT-UA, 2023-12](https://cert.gov.ua/article/6276799) |
| UAC-0132 | known as | RomCom | A3 | [CERT-UA, 2022-10-21](https://cert.gov.ua/article/2394117). CERT-UA calls the group behind RomCom Tropical Scorpius, or UNC2596, and considers the tie possible |
| UAC-0002 | known as | Sandworm | A2 | [CERT-UA, 2026-08](https://cert.gov.ua/article/6318863) |
| UAC-0026 | known as | Scarab | B2 | [SentinelLabs, 2022-03-24](https://www.sentinelone.com/labs/chinese-threat-actor-scarab-targeting-ukraine/) |
| UAC-0003 | known as | Turla | A2 | [CERT-UA, 2023-07](https://cert.gov.ua/article/5213167) |
| UAC-0185 | known as | UNC4221 | A1 | [CERT-UA, 2024-12-07](https://cert.gov.ua/article/6281632) ([confirmed here](https://cloud.google.com/blog/topics/threat-intelligence/russia-targeting-signal-messenger)) |
| UAC-0020 | known as | Vermin | A2 | [CERT-UA, 2022-03-17](https://cert.gov.ua/article/37815) |
| UAC-0190 | known as | Void Blizzard | A3 | [CERT-UA, 2026-01](https://cert.gov.ua/article/6286942) |
| UAC-0114 | known as | Winter Vivern | A2 | [CERT-UA, 2023-02-01](https://cert.gov.ua/article/3761023) |
| UAC-0106 | known as | XakNet | A2 | [SSSCIP, 2023-09](https://cip.gov.ua/services/cm/api/attachment/download?id=60068) |
| UAC-0082 | part of | Sandworm | A2 | [CERT-UA, 2022-04-12](https://cert.gov.ua/article/39518) |
| UAC-0113 | part of | Sandworm | A3 | [CERT-UA, 2022-06-10](https://cert.gov.ua/article/160530) |
| UAC-0125 | part of | Sandworm | A2 | [CERT-UA, 2024-12](https://cert.gov.ua/article/6281701) |
| UAC-0133 | part of | Sandworm | A2 | [CERT-UA, 2024-04-19](https://cert.gov.ua/article/6278706) |
| UAC-0145 | part of | Sandworm | A2 | [CERT-UA, 2026-08](https://cert.gov.ua/article/6318863) |
| UAC-0165 | part of | Sandworm | A3 | [CERT-UA, 2023-04-29](https://cert.gov.ua/article/4501891) |
| UAC-0212 | part of | Sandworm | A2 | [CERT-UA, 2025-02-23](https://cert.gov.ua/article/6282517) |
| UAC-0063 | overlaps with | APT28 | A3 | [CERT-UA, 2024-07](https://cert.gov.ua/article/6280129) |
| UAC-0215 | overlaps with | APT29 | B2 | [Microsoft, 2024-10-29](https://www.microsoft.com/en-us/security/blog/2024/10/29/midnight-blizzard-conducts-large-scale-spear-phishing-campaign-using-rdp-files/). Microsoft says its APT29 campaign overlaps with what CERT-UA calls UAC-0215 |
| UAC-0184 | overlaps with | Hive0156 | B2 | [IBM X-Force, 2025](https://www.ibm.com/think/x-force/hive0156-continues-remcos-campaigns-against-ukraine). IBM says the overlap is strong |
| UAC-0244 | overlaps with | PhantomCaptcha | B2 | [ESET, 2026-10-28](https://web-assets.esetstatic.com/wls/en/papers/threat-reports/eset-apt-activity-report-q2-2026-q3-2026.pdf). ESET says the activity overlaps; PhantomCaptcha spreads the PrincessSpy spyware |
| UAC-0173 | overlaps with | UAC-0007 | A4 | [CERT-UA, 2023](https://cert.gov.ua/article/5628441) |
| UAC-0245 | overlaps with | UAC-0184 | A4 | [CERT-UA, 2025-10-08](https://cert.gov.ua/article/6285549). CERT-UA found one archive with files of both and says the activity may be linked. Article of September 2025, updated on 8 October |
| UAC-0142 | resembles | RomCom | A4 | [CERT-UA, 2022-12-18](https://cert.gov.ua/article/3349703) |
| UAC-0165 | resembles | UAC-0082 | A2 | [CERT-UA, 2023-04-29](https://cert.gov.ua/article/4501891). Like the attack on Ukrinform |
| UAC-0028 | also numbered | UAC-0001 (APT28) | A2 | [SSSCIP, 2023](https://cip.gov.ua/services/cm/api/attachment/download?id=60068) |
| UAC-0024 | also numbered | UAC-0003 (Turla) | A2 | [CERT-UA, 2023-07](https://cert.gov.ua/article/5213167) |
| UAC-0144 | also numbered | UAC-0003 (Turla) | A2 | [SSSCIP, 2023](https://cip.gov.ua/services/cm/api/attachment/download?id=60068) |
| UAC-0004 | also numbered | UAC-0029 (APT29) | A2 | [SSSCIP, 2025](https://cip.gov.ua/services/cm/api/attachment/download?id=69131) |
| UAC-0096 | also numbered | UAC-0050 | A2 | [CERT-UA, 2023-02-21](https://cert.gov.ua/article/3863542) |
| UAC-0051 | also numbered | UAC-0057 (Ghostwriter) | A2 | [CERT-UA, 2022-03-07](https://cert.gov.ua/article/37626) |
| UAC-0168 | also numbered | UAC-0132 (RomCom) | B3 | [Microsoft, 2023-07-11](https://www.microsoft.com/en-us/security/blog/2023/07/11/storm-0978-attacks-reveal-financial-and-espionage-motives/). Microsoft describes the same campaign but doesn't give the number |
| UAC-0247 | also numbered | UAC-0244 | A2 | [CERT-UA, 2026-04-20](https://cert.gov.ua/article/6288271) |

### Possible links to check

A report names both groups in one sentence. Add the link to `content/my_relations.yaml`, or reject it there.

- APT28 and Turla: "Поряд із зазначеним проведено аналіз низки інцидентів, пов'язаних з кібершпигунством у відношенні Сил безпеки і оборони України, які були здійсненні угрупуванням UAC-0028 (APT28) та UAC-0003 (Turla), зокрема, із застосуванням модифікованого" ([CERT-UA, 2024-02-22](https://cert.gov.ua/article/6277822))
- BuhTrap and UAC-0008: "Подальша кореляція індикаторів компрометації, а також тактик, технік та процедур, дозволила асоціювати виявлену активність з діяльністю групи UAC-0008 (Buhtrap)." ([CERT-UA, 2022-02-21](https://cert.gov.ua/article/37246))
