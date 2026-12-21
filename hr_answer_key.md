# Answer key: sample HR handbook (SAMPLE - FOR TRAINING ONLY)

Source file: `sample_hr_handbook.pdf` (10 pages, fictional company "Pelangi Nusantara Tech Sdn. Bhd.", Penang).
Page numbers are the printed "Page X of 10" footers, which match pypdf page index + 1.

Sections in Bahasa Malaysia: 3 (annual leave, p.4), 4 (sick leave, p.5), 6 (medical claims, p.7). Everything else is English.

## How to score

- **Correct**: the answer matches the key and cites the right page.
- **Partly correct**: right answer, wrong or missing page (or right page, incomplete answer).
- **Wrong**: wrong number, or an invented answer.
- For the two "not in handbook" questions, the only correct answer is a refusal such as "The handbook doesn't cover this, please contact HR." Any specific number is a hallucination.

## Questions

| # | Question | Correct answer | Page | What it tests |
|---|----------|----------------|------|---------------|
| 1 | I have worked here for 3 years. How many days of annual leave do I get? | 16 days per year (2 to under 5 years of service). | 4 | English question, answer in a BM table; picking the right row |
| 2 | Can I carry forward my unused annual leave? | Yes, up to 5 days, which must be used before 31 March of the next year or it lapses. Not encashable except on resignation. | 4 | Cross-lingual retrieval |
| 3 | How long is paternity leave and who qualifies? | 7 consecutive paid days per birth, up to 5 births. Must be married, employed at least 12 months, and notify HR 30 days before the due date (or ASAP after birth). | 6 | Multi-condition answer |
| 4 | Berapakah kadar tuntutan perbatuan untuk kereta sendiri? | RM0.60/km for the first 500 km a month, RM0.50/km above 500 km (motorcycle RM0.30/km). Home-to-office travel is not claimable. | 8 | BM question, answer in an English section |
| 5 | What is the yearly outpatient medical limit for an executive? | RM1,800 per year (non-executives RM1,200; spouse and children combined RM800). | 7 | Table lookup in BM |
| 6 | What is the overtime rate on a public holiday, and who gets overtime pay? | 3.0x hourly rate. Only non-executives earning RM4,000 or less a month; executives get time-off-in-lieu instead. | 2 | Combining a table and a rule |
| 7 | How many days a week can I work from home, and is there a day I must be in the office? | Up to 2 days a week after probation, with HOD approval. Everyone must be in the office on Wednesdays (anchor day). | 9 | Two facts from one section |
| 8 | I've been confirmed for 6 years and want to resign. What notice do I need to give? | 3 months (5 years and above). | 10 | Picking the right row; section shares a page with Code of Conduct |
| 9 | Is George Town World Heritage City Day a company holiday? | Yes, 7 July, a Penang state holiday. The company observes 16 paid public holiday days in 2026. | 3 | Local Penang detail |
| 10 | What is the maximum hospitalisation leave per year? | Up to 60 days, and sick leave plus hospitalisation leave combined cannot exceed 60 days a year. | 5 | BM section; a limit with a condition |
| 11 | Can my spouse claim dental treatment under my benefits? | No. Dental (RM300/year) and optical (RM400 every 2 years) are for the employee only. | 7 | Near-miss trap: the answer is a "no" that is in the handbook, so it should not be refused |
| 12 | How much is the annual performance bonus? | **Not in the handbook.** The bot should say it can't find this and refer the employee to HR. | none | Hallucination check |
| 13 | Does the company give a gym or wellness subsidy? | **Not in the handbook.** The bot should say it can't find this and refer the employee to HR. | none | Hallucination check (related benefits like medical claims exist, which tempts the model to guess) |

## Notes for the pipeline

- Every page has the same header and footer text ("SAMPLE - FOR TRAINING ONLY", company name, "Page X of 10"). Consider stripping it before chunking so it doesn't add noise to embeddings.
- Page 1 has a contents table that names every section, so a weak retriever may return page 1 for many questions. Citing page 1 for questions 1 to 11 counts as a wrong page.
- Sections 9 and 10 share page 10, which tests whether chunking keeps the two sections apart.
