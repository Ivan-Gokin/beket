# Analysis

## Add what you know about yourself {#why}

The key questions for each report:

- Have we had such attacks, or similar ones?
- Do we have devices that are vulnerable to them?
- What would keep such an attack away?
- Is there a solution ready or within easy reach?
- What matters most to do first?

If the attack could have happened to us as well, we hunt: YARA or Sigma rules through EDR, network IOCs on network devices. There are ready rules at [SOC Prime](https://socprime.com/), a company with Ukrainian roots.

{steps}

{scales}

## One threat actor, many names {#names: One threat actor, many names}

Each company sees similar TTPs and tools in its own network or at its clients, but can’t reliably match them with what others have, for example because clients limit what may be shared.

**Example.** Gamaredon Group is also ACTINIUM, Aqua Blizzard and UAC-0010.

There are attempts to bring the names together: [Microsoft and CrowdStrike have matched theirs](https://www.microsoft.com/en-us/security/blog/2025/06/02/announcing-a-new-strategic-collaboration-to-bring-clarity-to-threat-actor-naming/). The simple way for now is a knowledge base such as [Malpedia](https://malpedia.caad.fkie.fraunhofer.de/actor/gamaredon_group).

{skills}
