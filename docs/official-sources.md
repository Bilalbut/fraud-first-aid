# Official sources

Checked on 26 December 2026. The rules come only from the State Bank of Pakistan
(SBP), the Banking Mohtasib and the Pakistan Code. A lawyer has not checked
this project.

## The five links the project started with

| Link | What happens now |
|---|---|
| `sbp.org.pk/bprd/2023/C4.htm` | Works. Redirects to the [new circular page](https://www.sbp.org.pk/circulars/bprd-circular-no-04-of-2023) |
| `sbp.org.pk/bprd/2023/C4-Annex.pdf` | No longer opens the PDF. Use [Annexure A](https://www.sbp.org.pk/assets/documents/circulars/BPRD-2023-CL4-Annex-A.pdf) and [Annexure B](https://www.sbp.org.pk/assets/documents/circulars/BPRD-2023-CL4-AnnexB.pdf) |
| `sbp.org.pk/cpd/2021/C2.htm` | Works, but the circular was **withdrawn** on 17 October 2025 |
| `sbp.org.pk/cpd/cpd-mech.asp` | Broken: shows the SBP home page. Closest page now: [Consumer Protection](https://www.sbp.org.pk/our-operations/consumer-protection) |
| `bankingmohtasib.gov.pk/Documents/complaint_form_eng2011.PDF` | Works, but its 45-day limit is out of date |

## Newer documents that were added

- [BPRD Circular No. 04 of 2025](https://www.sbp.org.pk/circulars/bprd-circular-no-04-of-2025)
  with its [framework](https://www.sbp.org.pk/assets/documents/circulars/BPRD-2025-C4-BCFRF.pdf).
  It withdrew 30 older circulars and letters, including No. 02 of 2021. It did
  not withdraw BPRD Circular No. 04 of 2023, and tells banks to keep following
  its rules on who pays for a loss.
- [SBP Consumer Protection FAQ](https://www.sbp.org.pk/faqs/faqs-consumer-protection),
  for what the State Bank can and cannot do with a complaint
- [Banking Companies Ordinance, 1962](https://pakistancode.gov.pk/pdffiles/administrator53b33d7c0ff80d13e0b8f5e4bd578970.pdf),
  with changes up to [Act No. XXIX of 2024](https://na.gov.pk/uploads/documents/6729cfe698ea9_873.pdf).

## The deadline is 30 days, not 45

The project brief says 45 days. That limit is out of date.

| Source | Says |
|---|---|
| Banking Companies Ordinance, section 82D(2), in this form since 30 October 2024 | A customer can go to the Banking Mohtasib if the bank is silent for 30 days or gives an unsatisfactory answer. There are 30 more days to do it |
| Banking Mohtasib procedure page | 30 days for the bank. No waiting if the bank has already rejected the complaint |
| SBP 2025 framework, 5.1.1.5 (6) | Final reply in fraud cases within 30 days |
| SBP Consumer Protection page and its FAQ | **Still say 45 days** |
| Banking Mohtasib form from 2011 | 45 days |

This project follows the law. The Mohtasib may accept a late complaint if there
was a good reason for the delay.

**Not clear in the law:** if the bank refuses early, do the second 30 days start
on that day? The app should assume they do, because that is the safer choice.

Three kinds of complaint have other time limits:

- credit card disputes about transactions made in Pakistan: 45 working days at
  most. The framework does not say how this fits with the 30 days for fraud
  cases, so the search always returns both rules together
- ATM claims: separate SBP instructions, **not collected yet**. For cards kept by
  the machine, the FAQ of the 2025 circular names PSD Circulars No. 01 of 2008
  and No. 05 of 2018
- international transactions: the limits of the outside company involved

## Where to complain, and what can close that way

The bank always comes first. After that:

| Where | Not possible when | Source |
|---|---|---|
| Banking Mohtasib | The State Bank or a court has already disposed of the complaint | Ordinance, section 82B(5)(c) |
| Banking Mohtasib | A court or another legal forum is still dealing with it | Ordinance, section 82D(4) |
| State Bank | It is before a court, or with a law enforcement agency such as the FIA or NAB | [Consumer Protection](https://www.sbp.org.pk/our-operations/consumer-protection) |
| State Bank | A court or the Mohtasib has already decided it | [FAQ](https://www.sbp.org.pk/faqs/faqs-consumer-protection) |

So the order matters: once the State Bank has closed a complaint, the Mohtasib
cannot take it any more, and the other way round. The app must ask what the
person has already done before it names a next step.

The State Bank also says that it cannot award compensation, and that a customer
can go to court for that. Customers of microfinance banks cannot go to the
Mohtasib, so this matters most for them.

**Not clear in the law:** does a report to the FIA count as "another legal forum"?

## Who has to follow each rule

The tag `applies_to` records this, because the rules are not the same for all.

| Rules | Banks | Microfinance banks | E-money companies |
|---|---|---|---|
| SBP circular of 2023 | Yes | Yes | No |
| SBP framework of 2025, transaction alerts (2.6) | Yes | Yes | Yes |
| SBP framework of 2025, complaints (5.1.1) | Yes | Yes | No |
| SBP framework of 2025, data security (4.5) and call centres (5.3) | Yes | Yes | Encouraged, not required |
| SBP framework of 2025, e-money disputes (5.1.2) | No | No | Yes |
| Banking Mohtasib | Yes | No, go to the SBP | No rule found |

The 2023 circular and part 5 of the 2025 framework (complaints and call centres)
cover retail customers only, so not company accounts.

Section 5.1.1 speaks of banks. Its clause 5.1.1.5 (14) shows that this includes
microfinance banks. Digital banks and banks with fewer than 50 branches may
adapt it to their size.

## The rules file

`ai/data/rules.json` holds the exact words of 48 rules, 45 of them in force. It
is not in this repository, because permission to republish the text has not been
confirmed. To make your own, save the documents in `ai/data/raw/` and write a
list of entries like this made-up one:

```json
[
  {
    "id": "EXAMPLE-1",
    "title": "One plain sentence that says what the rule means",
    "text": "The exact words from the document.",
    "source": "Name of the document",
    "url": "https://www.sbp.org.pk/...",
    "date": "2025-10-17",
    "section": "5.1",
    "fraud_type": ["card", "atm"],
    "applies_to": ["bank", "microfinance_bank"],
    "limits": [],
    "in_force": true,
    "replaced_by": null,
    "raw_file": "file-name-in-raw-folder.pdf",
    "checked_on": "2026-12-26"
  }
]
```

- `fraud_type`: the kinds of fraud the rule is mostly about: `card`, `atm`,
  `online_transfer`, `phishing_otp`, `sim_swap`, `mobile_wallet` or `general`.
  It only moves a rule up in the results and is never used as a filter. Still,
  only four rules are kept, so a wrong type can push the right one out.
- `applies_to`: `bank`, `microfinance_bank` or `emi` (e-money company)
- `limits`: ids of other rules that restrict this one, or `[]`. The search always
  returns them together. For example, every rule about going to the Mohtasib
  brings the limits in the table above.
- `date`: when the quoted wording was issued. For a section of the law, when that
  section was last changed. For a web page without a date, the day it was read.
  The FAQ of the 2023 circular has no printed date but mentions a 2025 circular,
  so the date of its file (September 2025) is used.

`python -m app.rules` refuses the file if a tag is missing or wrong, an id is
used twice, a limit is not a rule in force, the link is not an https link to an
official site, or the words are not in the saved document. It ignores the heading
and page number on top of each page, so a sentence may run over two pages.

**What this check cannot do:** it proves that the words are in the document. It
does not prove that a title is a fair summary, or that no limit was forgotten.
A person has to read those. The titles are plain-English summaries
written for this project, not official text.

**Not collected yet:** the SBP instructions for ATM claims, and the clause on
disputes over branchless (wallet) accounts (2023 circular, 4.iv).

**Waiting for a decision by a person:** the 2023 circular (3.F.ii) extends a
one-minute limit for answering calls to wallets and mobile banking. It refers to
a circular that has been withdrawn, so it is marked as not in force for now. On
the other hand, the 2023 circular itself is in force and names the one minute in
its own words. The same limit for lost or stolen cards is in the 2025 framework
and is in force.
