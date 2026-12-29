# The table

One table, one line for a product. Several CVEs of one product stand in one line. The order is by type of software: operating systems, office and server applications, libraries and tools, developers' tools. The type has no column of its own.

| Система | Рекомендовані дії | Тип вразливості (CVE) |
| --- | --- | --- |
| The product's own name | **Оновити:** до 2.4.1 або новішої, перезапустити службу. **До оновлення:** the vendor's workaround, one short action. **Advisory:** [link](https://vendor.example/notice) | RCE ([CVE-2026-0000](https://www.cve.org/CVERecord?id=CVE-2026-0000), **KEV**) |

In English the columns are System, Recommended actions, Type of vulnerability (CVE).

**Actions** are two to four short points with bold labels:

- **Update:** the target version "or newer", and a restart or rebuild if it is needed. Long lists of KBs stay behind the link: "the KB for each version is in the table at the link".
- **Exceptions only if critical:** there is no fix yet, something must be installed first, a part is updated separately, the product is no longer supported.
- **Until the update:** the vendor's workaround only, as one action or command.
- **Advisory:** links that open the notice, never a pattern of an address.

Leave out, unless asked: conditions of the flaw, limits of workarounds, lists of affected versions, rotation of secrets, general advice.

**Type:** the vendor's class of impact (RCE, LPE, Security Feature Bypass). A researcher's name for the flaw may stand beside it. More than one CVE makes a numbered list.

**Above the table** stands only the title with a date: «Перелік дій для усунення актуальних вразливостей станом на ДД.ММ.РРРР», or "Actions for current vulnerabilities as of YYYY-MM-DD". No notes and no legend in the final document.
