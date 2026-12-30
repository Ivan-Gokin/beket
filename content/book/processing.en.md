# Processing

## Check before you block {#why}

Nobody wants to block a legitimate service that people need: a public DNS server or the domain of a commercial cloud.

- OTX (formerly AlienVault) is handy for checking indicators, but you still have to look through the list yourself: no tool can decide for you whether it holds false positives.
- Not everything that reaches you is true. A rating of the source and confirmation from an independent one help.
- It is good practice to rate the information itself on the [Admiralty scale](analysis.html#scales) too.

{steps}

## The Pyramid of Pain {#pain: The Pyramid of Pain}

An indicator of compromise is an artefact in a network or an operating system that points to an intrusion with high confidence. The higher it is in the pyramid, the more it hurts the attacker to change it.

{pyramid}
| Indicator | To change it is |
| --- | --- |
| TTPs | Tough |
| Tools | Challenging |
| Network and host artefacts | Annoying |
| Domain names | Simple |
| IP addresses | Easy |
| Hash values | Trivial |

The most valuable are TTPs, which you probably know from [MITRE ATT&CK](https://attack.mitre.org/).

Source: [Pyramid of Pain](https://detect-respond.blogspot.com/2013/03/the-pyramid-of-pain.html), David Bianco.

{skills}
