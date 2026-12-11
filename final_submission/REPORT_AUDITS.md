# Two Report Audits — Draft for Team Review

**Ready check:** Command: [exact command]; date: [date]; run by: [name]; help needed: [yes/no and brief detail]. **This line must be completed at the top before submission.**

The course asks for two reports to be checked against their SEC filings. Each audit must show wrong/unsupported and missing-claim counts at the top. These audit drafts use saved reports and saved filing text. The team must review the source lines, record the names of the student reviewers, and correct the counts if that review finds more issues.

## Audit 1 — UBER report, November 22, 2026

**Report:** [UBER_20261122_140108/verified_report.md](evidence/UBER_20261122_140108/verified_report.md)
**Source filings:** UBER 10-K accession `0001543151-26-000015`; 10-Q `0001543151-26-000041`; 8-K `0001543151-26-000039`.
**Desk verifier:** 34 of 34 marks were `correct`.
**Manual audit count:** Wrong/unsupported claims: **not yet counted**. Missing claims: **not yet counted**.
**Human review status:** Draft; team reviewer and review date are required.

| Claim selected for source check | Report value / statement | Filing evidence saved with run | Review result |
|---|---|---|---|
| Annual revenue | Report's FY2025 revenue | 10-K accession `0001543151-26-000015`, `Revenues`, period ending 2025-12-31; fact appears in `UBER/UBER_facts.json` | Team to confirm the number and units in the filing text |
| Annual operating income | Report's FY2025 operating income | Same 10-K; `OperatingIncomeLoss`, period ending 2025-12-31 | Team to confirm value and period |
| Annual net income | Report's FY2025 net income | Same 10-K; `NetIncomeLoss`, saved-text line 1304 | Team to compare value with line 1304 |
| Diluted EPS | Report's FY2025 diluted EPS | Same 10-K; `EarningsPerShareDiluted`, saved-text line 1307 | Team to compare value with line 1307 |
| Operating cash flow | Report's FY2025 operating cash flow | Same 10-K; `NetCashProvidedByUsedInOperatingActivities`, saved-text line 1423 | Team to compare amount and period |
| Latest-quarter revenue | Report's Q3 2026 revenue | 8-K accession `0001543151-26-000039`, saved-text line 35 | Team to check line and unit (USD millions) |
| Latest-quarter diluted EPS | Report's Q3 2026 diluted EPS | Same 8-K, saved-text line 39 | Team to check line and quarter |
| Revenue growth | Calculated ratio in report | Recompute as current annual revenue / prior annual revenue − 1; inputs are in the saved UBER facts file | Team to recalculate and record the result |
| Operating margin | Calculated ratio in report | Recompute as operating income / revenue using same-period 10-K facts | Team to recalculate and record the result |
| Free cash flow | Calculated ratio in report | Recompute as operating cash flow − capital expenditures; 10-K facts are saved in run folder | Team to check capex sign and arithmetic |

**Audit conclusion:** The automated verifier marks are positive. They are not a substitute for the required student source review. Complete the review table and counts before submission.

## Audit 2 — GOOGL report, November 29, 2026

**Report:** [GOOGL_page_20261129_104436_EST/verified_report.md](evidence/GOOGL_page_20261129_104436_EST/verified_report.md)
**Source filings:** GOOGL 10-K accession `0001652044-26-000018`; 10-Q `0001652044-26-000084`; 8-K `0001652044-26-000080`.
**Desk verifier:** **22 of 22 claims were marked `unsupported`**.
**Automated verifier count (not a manual audit):** Unsupported claims: **22**. Missing claims: **not assessed**.
**Human review status:** Draft; team reviewer and review date are required.

| Finding from saved verifier | Evidence in the run | Required correction |
|---|---|---|
| Claims C001–C002 have quoted material whose cited saved-text lines do not match the report's citation references. | `verification_marks.json`; verifier states cited lines were absent or quote matching failed | Replace citations with exact source lines, or remove unsupported quotes |
| Claims C003–C006 give ratios but do not attach source tags/periods to all underlying inputs in the claim text. | `verification_marks.json`; annual facts are in `facts.json` and `GOOGL_facts.json` | Cite each numerator and denominator, fiscal period, and formula |
| Claims C007–C010 cite the wrong or unresolved filing locations for quarterly/peer facts. | `verification_marks.json`; saved 8-K and 10-K text are in the run folder | Cite the correct filing and exact line for each claim |
| Claims C011 onward include ratios, valuation values, or worksheet items that lack a complete source chain in the report. | Saved `verification_marks.json` contains 22 `unsupported` marks | Rebuild the evidence links and rerun verification before presenting this report as verified |

**Audit conclusion:** The saved report is **not verified**. Its arithmetic may be correct in places, but the evidence chain does not support a verified report. Keep it as a failure case and do not use it as a successful live report.

## Final reviewer sign-off

| Audit | Student reviewer | Review date | Wrong/unsupported count after manual review | Missing count after manual review | Signed off? |
|---|---|---|---:|---:|---|
| UBER | [name required] | [date required] | [count required] | [count required] | [yes/no] |
| GOOGL | [name required] | [date required] | [count required] | [count required] | [yes/no] |
