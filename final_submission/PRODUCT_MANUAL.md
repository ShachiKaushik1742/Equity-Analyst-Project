# Three Checks Equity Research Desk — Product Manual

**Audience:** A client or reviewer who wants to understand a company report without reading Python code.

**Client and decision:** The desk serves an investor seeking absolute return. It compares the company's value evidence with the market price and supports a view on whether the stock appears worth more or less than its price. It does not guarantee returns.

## What the desk does

Enter a U.S. public-company ticker. The desk collects SEC filings and available LSEG data, creates an evidence-backed research report, runs deterministic calculations, compares the result with a peer valuation when the needed data exist, and displays the work in Streamlit.

The peer comparison is a cross-check. It can add context when a DCF result differs substantially from the market price. It does not replace the DCF and does not set the recommendation by itself.

## How one run works

```mermaid
flowchart LR
  A[User enters ticker] --> B[SEC filing and fact collection]
  B --> C[Research Analyst]
  C --> D[Financial Analyst]
  D --> E[Investment Advisor]
  E --> F[Strategy Manager]
  F --> G[Verifier]
  B --> H[LSEG price, consensus and market inputs when available]
  H --> D
  D --> I[Deterministic valuation and peer checks]
  G --> J[Verified report and evidence]
  I --> J
  J --> K[Worksheet, output hooks and Streamlit tabs]
```

The roles run in a fixed order. The Strategy Manager can request a repair. The Verifier runs after the analysis. The verifier checks evidence and required output rules. A completed assignment verifier score does not prove that a forecast or valuation is correct.

The joined workflow uses a **pipeline**. Each stage saves its output in the run folder. The next stage reads that saved output. The worksheet reads saved facts; it does not independently retrieve or verify those facts. Output hooks can refuse unsupported output.

## What the user sees

The Streamlit page has these tabs:

- **Overview:** recommendation, market price, valuation range, valuation explanation, and peer comparison.
- **Final report:** integrated research report and verification marks.
- **Worksheet:** saved valuation and owner-cash-flow worksheet.
- **LSEG market data:** retrieved or imported market inputs and their dates.
- **Evidence:** saved filing facts and arithmetic checks.
- **Research Analyst:** business model, competition, catalysts, and recent developments.
- **Financial Analyst:** reported facts, calculated metrics, and valuation inputs.
- **Investment Advisor:** recommendation and thesis.
- **Strategy Manager:** review or repair record.
- **Verifier:** claim marks, source references, and corrections.
- **Evidence Guide / AskAlpha:** quick help for interpreting the saved run.

## What “Three Checks” means in this project

1. **Source check:** SEC and LSEG inputs retain source, period, and date where available.
2. **Calculation check:** Python functions calculate ratios and valuation outputs from saved inputs.
3. **Review check:** agent review, verifier marks, and output hooks identify unsupported or invalid output.

The checks improve traceability. They do not guarantee that market data are current, that every assumption is correct, or that an investment outcome will match the forecast.

## Valuation and peer comparison

The valuation method depends on the available inputs and the implemented company classification. For the saved MSFT prepared example, the run used a five-period FCFE-proxy screening DCF. The report labels it as a proxy, not a full FCFF valuation. A dated peer P/E comparison is shown only when the peer close and a usable point-in-time TTM EPS are available. A peer-implied value is a cross-check, not a price target.

The user should read the **valuation signal**, **investment recommendation**, and **model confidence** as separate items. A “Buy” or “Sell” threshold maps a price to the saved valuation range. It is not a promise or assurance.

## Run instructions

### Streamlit interface

From the repository root, activate the project environment using the setup instructions in [`../README.md`](../README.md), then run:

```sh
streamlit run app.py
```

Enter the ticker in **Company ticker or SCREEN**. Add peer tickers under **Optional peer comparison**. Select **Run joined desk**. The page saves run evidence under `runs/`.

### Command line

The integrated runner is [`../one_desk.py`](../one_desk.py). For example:

```sh
python one_desk.py MSFT --peers AAPL --lseg-csv-dir /path/to/MSFT
```

The local LSEG folder must belong to the ticker being analyzed. The run validates the issuer identity before using a bundle. Do not use another company's exports as a fallback. The run metadata, inputs, reports, verifier marks, and hooks are saved in the run folder.

### Required local configuration

Use the setup steps in the repository `README.md`. Set `SEC_USER_AGENT` and the Purdue model credentials in a local `.env` file. Do not commit `.env` or disclose API keys. The external model service can time out. A timeout can prevent a final report from being saved and verified.

## How to read a run

1. Confirm the company name and ticker.
2. Check the saved run ID and source dates.
3. Read the recommendation and its concise reasoning.
4. Compare the DCF range with the market price.
5. Review the peer valuation only if the table has valid peer data.
6. Open the Verifier and Evidence tabs for source-level review.
7. Treat warnings, missing inputs, and low confidence as limits on the conclusion.

If the page says **Run stopped with errors**, or says no final report was saved, that run is not a verified analysis. Do not present it as a completed recommendation.

## What the desk cannot claim

- It cannot guarantee a Buy, Hold, or Sell outcome.
- It cannot claim that consensus is correct or that a market price is fair.
- It cannot claim that an automated verifier has replaced a human filing audit.
- It cannot produce a defensible valuation when critical inputs are missing.
- The current spinoff seeker screens a curated registry. It does not automatically discover all SEC spin-offs.
- The saved MSFT example is a screening valuation, not a full FCFF model.
- One month of live records cannot establish long-term accuracy or investment performance.

## Product evaluation and decision log

The saved live-record evidence in this repository does not provide three of four on-time weekly reports. It therefore does not support a meaningful hit-rate comparison against a base rate or a returns analysis. Four weekly observations would also be too small to establish a reliable long-term success rate. The course says that investment returns are not a ranking criterion; this table reports what can be measured and avoids claiming performance.

| Client-call comparison | Count supported by this repository |
|---|---:|
| On-time weekly live reports in Weeks 4–7 | 0 shown by available run metadata; commit timestamps are also absent |
| Correct/incorrect client calls | Not calculable from the saved live record |
| Base-rate comparison | Not calculable; there is no complete set of eligible weekly calls and outcomes |
| What four weeks can show | Whether the desk ran on recent filings, whether source claims held up, and whether the team recorded its calls |
| What four weeks cannot show | Reliable long-term forecasting accuracy, causal skill, or investment performance |

The project page's required report audits and the client-call table are different. Audit counts must come from checking each selected report against its filing. The call table needs later outcomes and a stated base rate. Neither should be inferred from verifier scores.

Known decision and failure records:

| Event | Evidence | Decision or correction |
|---|---|---|
| GOOGL report failed source verification | `runs/GOOGL_page_20261129_104436_EST/verification_marks.json`: 22 of 22 claims were marked unsupported | Preserve as a failure. Do not present as a verified report. Correct source-line and period citations before reuse. |
| NVDA live attempts failed at external model call | Saved NVDA run folders show no final verified report | Treat as a failed run. Do not invent a fallback recommendation. Use the prepared MSFT run for the prepared example and the permitted retry for a live service failure. |
| UBER run passed its automated checks | `runs/UBER_20261122_140108/verification_marks.json`: 34 of 34 marks were correct | Keep the distinction between automated marks and a student's manual filing audit. The live record shows the run was late. |

The team should not delegate final source sign-off, interpretation of unresolved warnings, company-specific forecast judgment, or the decision to present a run as verified. The code uses external filing text and market-data exports as data; the team must still check that the company, dates, units, and source periods match the question.

**Attack testing:** No saved adversarial prompt-injection test or complete security audit was found in the final-project evidence. Do not claim that the desk has passed such a test. The team can add a short attack test before submission if time permits.

**Three-column join comparison:** The repository has a template at [`../week05/three_column_comparison_template.md`](../week05/three_column_comparison_template.md), but no completed parts-alone versus joined-report versus filing comparison was found.

| Parts alone | Joined report | Filing and what changed |
|---|---|---|
| Not recorded for the partner-picked Lab 09 tickers | Not recorded | No completed comparison is saved; the team must fill this table using its partner-selected reports and filings. |

## Team roles and contribution

The final manual needs one paragraph per team member. Each member must write their own paragraph with their role and contribution. This repository does not contain those member-authored paragraphs.

- **[Member 1]:** [member writes their own paragraph]
- **[Member 2]:** [member writes their own paragraph]
- **[Member 3]:** [member writes their own paragraph]

## Prepared example

The saved MSFT run with AAPL as peer is [included with the review evidence](evidence/MSFT_20261210_001018/final_report.md). Its saved market price is **$457.89 dated December 9, 2026**. Its saved DCF screening range is **$406.59 bear, $454.32 base, and $501.97 bull**. The valuation-based rating is **Hold**. The run is marked **26/26 assignment verifier marks correct**, while financial model confidence is **Low**. Present both facts. Do not describe 26/26 as proof that the valuation is right.

The run also has a peer P/E cross-check. It uses the saved dated AAPL close of **$354.05 on December 8, 2026**. Review the saved peer table and its EPS basis before presenting the peer-implied value.

## Current operational limitation

Recent NVDA attempts stopped during the external Purdue model call. The saved attempts did not produce a final verified report. If the live demonstration has a model-service failure, show the error in plain language, use the prepared MSFT report, and do not label the failed run as verified.
