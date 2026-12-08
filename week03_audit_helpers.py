from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import desk

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
PARTS = ["Overview", "Market Positioning and Growth Outlook", "Valuation Insights", "Future Developments and Strategic Recommendations", "Investment Recommendation"]

def analyst_insight_audit(outputs: dict[str, str],
                          companies: list[dict[str, Any]] | None = None) -> list[dict[str, str]]:
    """Check analyst outputs for one sourced insight line each."""
    required = {
        "Research Analyst": "Market Positioning and Growth Outlook",
        "Financial Analyst": "Valuation Insights",
        "Investment Advisor": "Investment Recommendation",
    }
    issues: list[dict[str, str]] = []
    for role, part in required.items():
        text = outputs.get(role, "") or ""
        lines = [line.strip() for line in text.splitlines()
                 if re.match(r"(?i)^\*{0,2}Insight\s*:\*{0,2}", line.strip())]
        issue = None
        if len(lines) != 1:
            issue = f"{role} output must contain exactly one Insight: line; found {len(lines)}."
        else:
            insight = re.sub(r"(?i)^\*{0,2}Insight\s*:\*{0,2}", "", lines[0]).strip()
            if not insight:
                issue = f"{role} Insight: line is empty."
            elif not re.search(r"(?i)\b(?:10[-‐‑–—]K|10[-‐‑–—]Q|8[-‐‑–—]K)\b", insight) or not re.search(
                    r"(?i)\d{10}[-‐‑–—]\d{2}[-‐‑–—]\d{6}.*\bline\s+\d+\b", insight):
                issue = f"{role} Insight: line must cite the filing, accession, and exact saved-text line."
        if issue:
            issues.append({"role": role, "part": part, "issue": issue})
    if companies:
        seen_insights: set[str] = set()
        seen_sources: set[tuple[str, str, int | None]] = set()
        for claim in insight_claims(outputs, companies):
            role = claim["role"]
            part = required[role]
            normalized_text = re.sub(r"\W+", " ", claim.get("claim_text", "").casefold()).strip()
            source_key = (claim.get("filing", ""), claim.get("accession", ""), claim.get("source_line"))
            duplicate = bool(normalized_text and normalized_text in seen_insights) or (
                bool(source_key[0] and source_key[1] and source_key[2]) and source_key in seen_sources)
            if duplicate:
                issues.append({"role": role, "part": part,
                               "issue": f"{role} Insight must add a distinct claim; it duplicates another analyst's Insight."})
            if normalized_text:
                seen_insights.add(normalized_text)
            if source_key[0] and source_key[1] and source_key[2]:
                seen_sources.add(source_key)
            citation_form = re.search(r"\b(10[-‐‑–—]K|10[-‐‑–—]Q|8[-‐‑–—]K)\b",
                                      normalize_citation(claim.get("report_line", "")), re.I)
            normalized_form = normalize_citation(citation_form.group(1)).upper() if citation_form else ""
            if not claim.get("source_line") or not claim.get("source_excerpt") or not claim.get("accession"):
                issues.append({"role": role, "part": part,
                               "issue": f"{role} Insight must cite a real saved filing line and accession."})
            elif not normalized_form or normalized_form != claim.get("filing", "").upper():
                issues.append({"role": role, "part": part,
                               "issue": f"{role} Insight filing form must match the cited accession and saved-text line."})
            elif not insight_values_supported(claim):
                issues.append({"role": role, "part": part,
                               "issue": f"{role} Insight numbers must appear on the cited line, using its stated table scale."})
    return issues


def enrich_insight_source_lines(outputs: dict[str, str],
                               companies: list[dict[str, Any]]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Complete source citations when a role names a filing line or XBRL fact."""
    enriched = dict(outputs)
    changes: list[dict[str, Any]] = []
    line_citation = re.compile(r"\b(?:saved[- ]text\s+)?line\s+\d+\b", re.I)
    for role, output in list(enriched.items()):
        lines = output.splitlines()
        for index, row in enumerate(lines):
            if not re.match(r"(?i)^\s*Insight\s*:", row):
                continue
            normalized = normalize_citation(row)
            accession_match = re.search(r"(\d{10})-(\d{2})-(\d{6})", normalized)
            if not accession_match:
                cited_line = re.search(r"\bline\s+(\d+)\b", normalized, re.I)
                form_match = re.search(r"\b(10-K|10-Q|8-K)\b", normalized, re.I)
                if not form_match and re.search(r"earnings\s+release", normalized, re.I):
                    form_name = "8-K"
                else:
                    form_name = form_match.group(1).upper() if form_match else ""
                if not cited_line or form_name not in {"10-K", "10-Q", "8-K"}:
                    continue
                source_company = next((company for company in companies
                                       if company["facts"].get("filings", {}).get(form_name)), None)
                if not source_company:
                    continue
                filing_meta = source_company["facts"]["filings"][form_name]
                source_line = int(cited_line.group(1))
                source_rows = source_company.get("filing_texts", {}).get(form_name, "").splitlines()
                if source_line < 1 or source_line > len(source_rows) or not source_rows[source_line - 1].strip():
                    continue
                old_citation = re.search(
                    r"\s*\([^)]*(?:earnings\s+release|10-K|10-Q|8-K)[^)]*\bline\s+\d+[^)]*\)",
                    row, re.I)
                base = row[:old_citation.start()] + row[old_citation.end():] if old_citation else row
                updated = (base.rstrip() +
                           f" ({form_name} accession {filing_meta['accession']}, saved-text line {source_line})")
                lines[index] = updated
                changes.append({"role": role, "filing": form_name,
                                "accession": filing_meta["accession"],
                                "saved_text_line": source_line,
                                "citation_added": updated})
                continue
            advisor_eps_citation = (role == "Investment Advisor" and
                                    bool(re.search(r"EarningsPerShareDiluted|diluted\s+EPS", normalized, re.I)))
            financial_cash_citation = (role == "Financial Analyst" and bool(re.search(
                r"(?:net cash provided by operating activities|operating cash flow|cash from operations)",
                normalized, re.I)))
            if not accession_match or (line_citation.search(normalized) and
                                       not (advisor_eps_citation or financial_cash_citation)):
                continue
            accession = "-".join(accession_match.groups())
            source_company = next((company for company in companies
                                   if accession in {item.get("accession") for item in
                                                    company["facts"].get("filings", {}).values()}), None)
            if not source_company:
                continue
            form = next(name for name, item in source_company["facts"].get("filings", {}).items()
                        if item.get("accession") == accession)
            source_text = source_company.get("filing_texts", {}).get(form, "")
            if role == "Financial Analyst" and re.search(
                    r"(?:net cash provided by operating activities|operating cash flow|cash from operations)",
                    normalized, re.I):
                cash_line, cash_text = cash_operations_narrative_line(source_company)
                if not cash_line:
                    cash_line, cash_text = source_lines(source_company, "cash_from_operations")
                cited_line = re.search(r"\bline\s+(\d+)\b", normalized, re.I)
                if cash_line and cash_text and cited_line:
                    old_citation = re.search(
                        r"\s*\([^()]*\baccession\b[^()]*\)\s*\.?\s*$", row, re.I)
                    if old_citation:
                        base = row[:old_citation.start()] + row[old_citation.end():]
                        updated = (base.rstrip() +
                                   f" (10-K accession {source_company['facts']['filings']['10-K']['accession']}, "
                                   f"saved-text line {cash_line})")
                        lines[index] = updated
                        changes.append({"role": role, "filing": "10-K",
                                        "accession": source_company["facts"]["filings"]["10-K"]["accession"],
                                        "saved_text_line": cash_line,
                                        "citation_normalized": updated})
                        continue
            if role == "Investment Advisor" and re.search(r"EarningsPerShareDiluted|diluted\s+EPS", normalized, re.I):
                eps_line, eps_text = source_lines(source_company, "diluted_eps")
                cited_line = re.search(r"\bline\s+(\d+)\b", normalized, re.I)
                if eps_line and eps_text and cited_line and int(cited_line.group(1)) != eps_line:
                    filing_meta = source_company["facts"]["filings"][form]
                    old_citation = re.search(
                        r"\s*\([^()]*\baccession\b[^()]*\)\s*(?:,\s*line\s+\d+\)?)?\s*\.?\s*$",
                        row, re.I)
                    base = row[:old_citation.start()] + row[old_citation.end():] if old_citation else row
                    updated = (base.rstrip() +
                               f" (10-K accession {filing_meta['accession']}, saved-text line {eps_line})")
                    lines[index] = updated
                    changes.append({"role": role, "filing": "10-K",
                                    "accession": filing_meta["accession"],
                                    "saved_text_line": eps_line,
                                    "citation_corrected_from": int(cited_line.group(1)),
                                    "citation_added": updated})
                    continue
            tags = [fact.get("tag") for fact in source_company["facts"].get("facts", {}).values()
                    if fact.get("tag") and fact.get("tag") in normalized]
            if not tags:
                continue
            tag = tags[0]
            fact = next(item for item in source_company["facts"]["facts"].values()
                        if item.get("tag") == tag)
            value = float(fact["value"])
            label_pattern = {
                "NetCashProvidedByUsedInOperatingActivities": re.compile(r"net cash provided by operating activities", re.I),
                "EarningsPerShareDiluted": re.compile(r"^\s*diluted\b", re.I),
            }.get(tag)
            if not label_pattern:
                continue
            raw_lines = source_text.splitlines()
            target_line = None
            target_value = None
            for line_no, text in enumerate(raw_lines, 1):
                if not label_pattern.search(text):
                    continue
                tokens = re.findall(r"(?<!\w)\d[\d,]*(?:\.\d+)?", text)
                for scale in (1.0, 1_000.0, 1_000_000.0, 1_000_000_000.0):
                    candidate = value / scale
                    matches = [token for token in tokens if float(token.replace(",", "")) == candidate]
                    if matches:
                        target_line, target_value = line_no, matches[-1]
                        break
                if target_line:
                    break
            if not target_line or not target_value:
                continue
            updated = row
            citation_match = re.search(
                r"[\(\[\u3010]([^\)\]\u3011]*\d{10}[-‐‑–—]\d{2}[-‐‑–—]\d{6}[^\)\]\u3011]*)[\)\]\u3011]",
                row)
            if citation_match:
                content = citation_match.group(1).rstrip()
                updated = (row[:citation_match.start()] + "(" + content +
                           f", saved-text line {target_line})" + row[citation_match.end():])
            else:
                continue
            # Normalize a converted amount to the exact figure and unit scale in the statement.
            insight_text = re.sub(r"(?i)^\s*Insight\s*:\s*", "", normalized)
            numeric_matches = list(re.finditer(r"(?<!\w)\$?\d[\d,]*(?:\.\d+)?", insight_text))
            for numeric_match in numeric_matches:
                reported = float(numeric_match.group(0).replace("$", "").replace(",", ""))
                if reported == value:
                    unit = " million" if value / float(target_value.replace(",", "")) == 1_000_000 else ""
                    old_number = numeric_match.group(0)
                    replacement = target_value + unit
                    updated = re.sub(re.escape(old_number), replacement, updated, count=1)
                    break
            lines[index] = updated
            changes.append({"role": role, "accession": accession, "tag": tag,
                            "saved_text_line": target_line, "statement_value": target_value,
                            "updated_insight": updated})
        enriched[role] = "\n".join(lines)
    return enriched, changes

def save_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def save_node_record(run_dir: Path, name: str, node_input: Any, node_output: Any) -> None:
    """Save input and output for a deterministic Flow node."""
    node_dir = run_dir / "nodes"
    node_dir.mkdir(exist_ok=True)
    save_json(node_dir / f"{name}_input.json", node_input)
    save_json(node_dir / f"{name}_output.json", node_output)


def omit_report_part(report: str, heading: str) -> str:
    """Remove one Markdown section before sending a report copy to the Verifier."""
    lines = report.splitlines()
    target = f"## {heading}".casefold()
    start = next((i for i, line in enumerate(lines) if line.strip().casefold() == target), None)
    if start is None:
        return report
    end = next((i for i in range(start + 1, len(lines))
                if re.match(r"^##\s+", lines[i])), len(lines))
    return "\n".join(lines[:start] + ["## Investment Advisor thesis omitted for verification."] + lines[end:])


def verifier_report_copy(report: str) -> str:
    """Keep only the Advisor's Insight line; omit the Advisor's thesis."""
    lines = report.splitlines()
    heading = "## Investment Recommendation"
    start = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if start is None:
        return report
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^##\s+", lines[i])), len(lines))
    section = lines[start + 1:end]
    insight = [line for line in section if re.match(r"(?i)^\s*Insight\s*:", line.strip())]
    return "\n".join(lines[:start] + [heading, "", "Investment Advisor thesis omitted.", *insight] + lines[end:])


def numeric_tokens(text: str) -> list[tuple[float, bool]]:
    """Return numeric values and whether each value is stated as a percent."""
    pattern = r"(?<![\w])\$?(-?\d[\d,]*(?:\.\d+)?)\s*(%)?"
    return [(float(value.replace(",", "")), bool(percent))
            for value, percent in re.findall(pattern, text)]


def normalize_citation(text: str) -> str:
    """Normalize typographic spaces and dashes used by model-written citations."""
    return re.sub(r"[\u2000-\u200f\u202f\u205f\u00a0]", " ", text).translate(
        str.maketrans({"‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-"}))


def _insight_claim_text(text: str) -> str:
    """Remove source citations and period dates before reading claim numbers."""
    text = normalize_citation(text)
    text = re.sub(r"(?i)^\s*Insight\s*:\s*", "", text)
    text = re.sub(r"<!--\s*claim:[^>]+-->", "", text)
    # A citation may place the period before the accession, or the accession
    # before the line. Remove the complete citation group in either order.
    text = re.sub(
        r"\([^)]*(?:accession\s+\d{10}[-‐‑–—]\d{2}[-‐‑–—]\d{6}|"
        r"(?:saved-text\s+)?line\s+\d+)[^)]*\)",
        " ", text, flags=re.I,
    )
    text = re.sub(
        r"(?i)\b(?:10-K|10-Q|8-K)\s*,?\s*(?:accession\s+)?\d{10}-\d{2}-\d{6}"
        r"(?:\s*,?\s*(?:saved-text\s+)?line\s+\d+)?",
        " ", text,
    )
    text = re.sub(r"(?i)\baccession\s+\d{10}-\d{2}-\d{6}\b", " ", text)
    text = re.sub(r"(?i)\b(?:saved-text\s+)?line\s+\d+\b", " ", text)
    # SEC form names contain digits, but those digits are not claim amounts.
    text = re.sub(r"(?i)\b(?:10|8)[-‐‑–—][KQ]\b", " ", text)
    text = re.sub(
        r"(?i)\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
        r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+"
        r"\d{1,2},?\s+(?:19|20)\d{2}\b",
        " ", text,
    )
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", text)
    return re.sub(r"(?i)\b(?:FY\s*)?(?:19|20)\d{2}\b", " ", text)


def _insight_amounts(text: str) -> list[tuple[float, bool, float]]:
    """Read claim numbers with their stated scale; percentages have no scale."""
    units = {
        "%": 1.0, "percent": 1.0,
        "billion": 1_000_000_000.0, "bn": 1_000_000_000.0,
        "million": 1_000_000.0, "mm": 1_000_000.0,
        "thousand": 1_000.0, "k": 1_000.0,
    }
    pattern = re.compile(
        r"(?<![\w])\$?(-?\d[\d,]*(?:\.\d+)?)\s*"
        r"(%|percent\b|billions?\b|bn\b|millions?\b|mm\b|thousands?\b|k\b)?",
        re.I,
    )
    values = []
    for match in pattern.finditer(_insight_claim_text(text)):
        unit = (match.group(2) or "").casefold().rstrip("s")
        is_percent = unit in {"%", "percent"}
        values.append((float(match.group(1).replace(",", "")), is_percent, units.get(unit, 1.0)))
    return values


def insight_claims(outputs: dict[str, str], companies: dict[str, Any] | list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Create a sourced claim for each analyst Insight line."""
    roles = {"Research Analyst": "research", "Financial Analyst": "financial",
             "Investment Advisor": "advisor"}
    company_list = companies if isinstance(companies, list) else [companies]
    primary_facts = company_list[0]["facts"]
    claims = []
    for role, slug in roles.items():
        output = outputs.get(role, "") or ""
        line = next((row.strip() for row in output.splitlines()
                     if re.match(r"(?i)^\s*Insight\s*:", row.strip())), "")
        claim_id = f"claim:{primary_facts['ticker'].lower()}_insight_{slug}"
        normalized = normalize_citation(line)
        citation = re.search(
            r"[\(\[\u3010]([^\)\]\u3011]*(?:\d{10}-\d{2}-\d{6}|\bline\s+\d+)[^\)\]\u3011]*)[\)\]\u3011]",
            normalized, re.I)
        accession_match = re.search(r"(\d{10})-(\d{2})-(\d{6})", normalized)
        line_match = re.search(r"\bline\s+(\d+)\b", normalized, re.I)
        accession = "-".join(accession_match.groups()) if accession_match else None
        source_company = next((c for c in company_list
                               if accession and any(meta.get("accession") == accession
                                                    for meta in c["facts"].get("filings", {}).values())), None)
        filing = next((form for form, meta in source_company["facts"].get("filings", {}).items()
                       if meta.get("accession") == accession), None) if source_company else None
        source_ticker = source_company["facts"]["ticker"] if source_company else primary_facts["ticker"]
        source_line = int(line_match.group(1)) if line_match else None
        source_text = source_company.get("filing_texts", {}).get(filing or "", "") if source_company else ""
        rows = source_text.splitlines()
        source_excerpt = rows[source_line - 1] if source_line and source_line <= len(rows) else ""
        source_context = "\n".join(rows[max(0, source_line - 40):source_line]) if source_line else ""
        claim_text = re.sub(r"(?i)^\s*Insight\s*:\s*", "", normalized)
        claim_text = re.sub(r"<!--\s*claim:[^>]+-->", "", claim_text).strip()
        if citation:
            claim_text = claim_text.replace(citation.group(0), "").strip()
        claim_text = re.sub(r"(?i)^(?:the\s+)?(?:10-K|10-Q|8-K)\s+", "", claim_text)
        # A fiscal/calendar year identifies the period. It is not a reported
        # amount. Remove citation numbers in either citation style as well.
        claim_text_for_values = _insight_claim_text(claim_text)
        claims.append({
            "id": claim_id, "kind": "insight", "ticker": source_ticker, "role": role,
            "report_line": line, "claim_text": claim_text, "insight_numbers": numeric_tokens(claim_text_for_values),
            "filing": filing, "accession": accession, "source_line": source_line,
            "source_excerpt": source_excerpt, "source_context": source_context,
            "source_file": (f"{source_ticker}/{filing.replace('-', '')}_{accession}.txt"
                            if filing and accession else ""),
        })
    return claims


def insight_values_supported(claim: dict[str, Any]) -> bool:
    """Check insight values against its cited row and the stated unit scales."""
    source = claim.get("source_excerpt", "")
    context = claim.get("source_context", "")
    # Read the report line so old claim ledgers do not retain citation numbers
    # as financial amounts after this parser is fixed.
    report_line = claim.get("report_line") or claim.get("claim_text", "")
    tokens = _insight_amounts(report_line)
    if not tokens:
        # A qualitative insight can be supported by a cited line without
        # stating a number. The semantic verifier checks the claim itself.
        return True

    source_tokens = numeric_tokens(source)
    unit_text = source if re.search(
        r"(?i)\b(?:in\s+)?(?:millions?|thousands?|billions?)\b", source
    ) else context
    source_scale = 1.0
    if re.search(r"(?i)\b(?:in\s+)?millions?\b", unit_text):
        source_scale = 1_000_000.0
    elif re.search(r"(?i)\b(?:in\s+)?thousands?\b", unit_text):
        source_scale = 1_000.0
    elif re.search(r"(?i)\b(?:in\s+)?billions?\b", unit_text):
        source_scale = 1_000_000_000.0
    # Income-statement table captions may say "in millions", but EPS remains
    # a per-share amount and is reported at its own scale.
    if re.search(r"(?i)\b(?:EPS|per\s+share)\b", report_line):
        source_scale = 1.0

    return all(
        any(
            is_percent == source_is_percent
            and (
                abs(value - source_value) <= 1e-6
                or abs((value if is_percent else value * claim_scale / source_scale) - source_value) <= 1e-6
            )
            for source_value, source_is_percent in source_tokens
        )
        for value, is_percent, claim_scale in tokens
    )


def cited_filing_evidence(claims: list[dict[str, Any]],
                          companies: list[dict[str, Any]],
                          context_lines: int = 2) -> dict[str, dict[str, str]]:
    """Return numbered excerpts around cited lines from the saved filings.

    Keep the Verifier's input focused on evidence already cited in the report.
    This avoids sending full 10-Ks to a model with a finite context window.
    The filing files themselves remain unchanged in the run folder.
    """
    by_ticker = {company["facts"]["ticker"]: company for company in companies}
    excerpts: dict[str, dict[str, list[str]]] = {}
    seen: dict[tuple[str, str], set[int]] = {}
    for claim in claims:
        ticker = claim.get("ticker")
        company = by_ticker.get(ticker)
        filing = claim.get("filing")
        line_number = claim.get("source_line")
        if not company or not filing or not isinstance(line_number, int):
            continue
        source = company.get("filing_texts", {}).get(filing, "")
        lines = source.splitlines()
        if not (1 <= line_number <= len(lines)):
            continue
        key = (ticker, filing)
        included = seen.setdefault(key, set())
        start, end = max(1, line_number - context_lines), min(len(lines), line_number + context_lines)
        new_lines = [n for n in range(start, end + 1) if n not in included]
        if not new_lines:
            continue
        meta = company["facts"].get("filings", {}).get(filing, {})
        accession = claim.get("accession") or meta.get("accession", "unknown accession")
        bucket = excerpts.setdefault(ticker, {}).setdefault(filing, [])
        bucket.append(f"{filing} accession {accession}; saved-text lines {start}-{end}:")
        bucket.extend(f"{number} | {lines[number - 1]}" for number in new_lines)
        included.update(new_lines)
    return {ticker: {filing: "\n".join(chunks)
                     for filing, chunks in filings.items()}
            for ticker, filings in excerpts.items()}

def model_name(env: dict[str, str], key: str, base_url: str) -> str:
    selected = env.get("GENAI_MODEL", "").strip()
    if selected:
        return selected
    from openai import OpenAI
    client = OpenAI(api_key=key, base_url=base_url, timeout=45.0, max_retries=0)
    try:
        models = [item.id for item in client.models.list().data]
    finally:
        client.close()
    selected = next((name for name in ("gpt-oss:120b", "qwen3.8:27b") if name in models),
                    models[0] if models else "")
    if not selected:
        raise RuntimeError("Purdue GenAI Studio returned no available models. Set GENAI_MODEL in .env.")
    return selected

def claim_ledger(companies: list[dict[str, Any]], price: float | None,
                 role_outputs: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Build claims from deterministic SEC inputs and ratio calculations."""
    claims: list[dict[str, Any]] = []
    for company_index, company in enumerate(companies):
        symbol = company["facts"]["ticker"]
        facts = company["facts"]["facts"]
        filing_map = company["facts"]["filings"]
        for key, fact in facts.items():
            if not fact:
                continue
            if company_index > 0 and key not in {"revenue", "operating_income"}:
                continue
            marker = f"claim:{symbol.lower()}_{key}"
            line_no, excerpt = source_lines(company, key)
            claims.append({
                "id": marker, "kind": "xbrl", "ticker": symbol, "fact_key": key,
                "reported_value": fact["value"], "expected_value": fact["value"],
                "tag": fact["tag"], "period_end": fact.get("period_end"),
                "accession": fact.get("accession"), "filing": fact.get("filing"),
                "unit": fact.get("unit"), "source_line": line_no,
                "source_excerpt": excerpt,
            })
        ratios = company.get("ratios") or desk.calc_ratios(company, price if company_index == 0 else None)
        ratio_inputs = {
            "revenue": (facts.get("revenue") or {}).get("value"),
            "revenue_prior_year": (facts.get("revenue_prior_year") or {}).get("value"),
            "operating_income": (facts.get("operating_income") or {}).get("value"),
            "net_income": (facts.get("net_income") or {}).get("value"),
            **ratios.get("inputs", {}),
        }
        ratio_names = ("revenue_growth", "operating_margin", "return_on_average_equity", "debt_to_equity", "free_cash_flow", "pe") if company_index == 0 else ("operating_margin",)
        for name in ratio_names:
            value = ratios.get(name)
            if value is None:
                continue
            claims.append({
                "id": f"claim:{symbol.lower()}_ratio_{name}", "kind": "ratio",
                "ticker": symbol, "ratio": name, "reported_value": value,
                "expected_value": value, "inputs": ratio_inputs,
                "formula": {
                    "revenue_growth": "revenue / revenue_prior_year - 1",
                    "operating_margin": "operating_income / revenue",
                    "return_on_average_equity": "net_income / ((current_equity + prior_equity) / 2)",
                    "debt_to_equity": "(long_term_debt + current_portion_debt) / current_equity",
                    "free_cash_flow": "cash_from_operations - additions_to_property_and_equipment",
                    "pe": "price / diluted_eps",
                }[name],
                "definition": {
                    "revenue_growth": "(latest fiscal-year revenue / prior fiscal-year revenue) - 1",
                    "operating_margin": "operating income / latest fiscal-year revenue",
                    "return_on_average_equity": "net income / average of current and prior year-end equity",
                    "debt_to_equity": "(long-term debt + current portion of long-term debt) / current year-end equity",
                    "free_cash_flow": "cash from operations - additions to property and equipment",
                    "pe": "supplied share price / diluted EPS for the selected fiscal year",
                }[name],
            })
        quarter = company.get("quarter", {})
        if company_index == 0 and quarter.get("revenue_current") is not None:
            release_lines = company.get("filing_texts", {}).get("8-K", "").splitlines()
            line_fields = (
                ("quarter_revenue", "revenue_release_line", "revenue_number_line_number",
                 "revenue_release_line_number", "revenue_current"),
                ("quarter_diluted_eps", "eps_release_line", "eps_number_line_number",
                 "eps_release_line_number", "diluted_eps_current"),
            )
            for name, key, value_line_field, label_line_field, value_field in line_fields:
                line = quarter.get(value_line_field) or quarter.get(label_line_field)
                excerpt = release_lines[line - 1] if isinstance(line, int) and 1 <= line <= len(release_lines) else (quarter.get(key) or "")
                value = quarter.get(value_field)
                claims.append({
                    "id": f"claim:{symbol.lower()}_{name}", "kind": "line",
                    "ticker": symbol, "reported_value": value, "expected_value": value,
                    "filing": "8-K", "accession": filing_map["8-K"]["accession"],
                    "source_file": f"{symbol}/8K_{filing_map['8-K']['accession']}.txt",
                    "source_line": line, "source_excerpt": excerpt,
                })
    if role_outputs and companies:
        claims.extend(insight_claims(role_outputs, companies))
    return claims

def calc_expected_ratio(claim: dict[str, Any]) -> float | None:
    i = claim.get("inputs", {})
    name = claim.get("ratio")
    formulas = {
        "revenue_growth": lambda: i["revenue"] / i["revenue_prior_year"] - 1,
        "operating_margin": lambda: i["operating_income"] / i["revenue"],
        "return_on_average_equity": lambda: i["net_income"] / ((i["current_equity"] + i["prior_equity"]) / 2),
            "debt_to_equity": lambda: (i["long_term_debt"] + i["current_portion_debt"]) / i["current_equity"],
            "free_cash_flow": lambda: i["cash_from_operations"] - i["additions_to_property_and_equipment"],
        "pe": lambda: i["price"] / i["diluted_eps"],
    }
    try:
        return float(formulas[name]())
    except (KeyError, TypeError, ZeroDivisionError):
        return None

def percentage_claim_audit(text: str, companies: list[dict[str, Any]]) -> list[str]:
    """Flag percentage values in Financial Analyst prose that code did not calculate."""
    allowed: list[float] = []
    for company in companies:
        ratios = company.get("ratios", {})
        for name in ("revenue_growth", "operating_margin", "return_on_average_equity"):
            value = ratios.get(name)
            if value is not None:
                allowed.append(float(value) * 100)
        quarter_growth = company.get("quarter", {}).get("revenue_growth")
        if quarter_growth is not None:
            allowed.append(float(quarter_growth) * 100)
    issues = []
    for match in re.finditer(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*%", text):
        value = float(match.group(1))
        if not any(abs(value - expected) <= 0.06 for expected in allowed):
            issues.append(f"Unsupported percentage {match.group(1)}%; use only percentages from the code-calculated evidence.")
    return issues


def financial_amount_audit(text: str, companies: list[dict[str, Any]], price: float | None) -> list[str]:
    """Flag dollar amounts in finance prose that are not facts or code outputs."""
    known: list[float] = []

    def add(value: Any) -> None:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return
        if number >= 0:
            known.append(number)

    for company_index, company in enumerate(companies):
        facts = company.get("facts", {}).get("facts", {})
        for fact in facts.values():
            if fact:
                add(fact.get("value"))
        ratios = company.get("ratios", {})
        for value in ratios.values():
            if isinstance(value, (int, float)):
                add(value)
        inputs = ratios.get("inputs", {})
        for value in inputs.values():
            if isinstance(value, (int, float)):
                add(value)
        if company_index == 0:
            current_equity = inputs.get("current_equity")
            prior_equity = inputs.get("prior_equity")
            if current_equity is not None and prior_equity is not None:
                add((float(current_equity) + float(prior_equity)) / 2)
            quarter = company.get("quarter", {})
            for key in ("revenue_current", "revenue_prior_quarter"):
                if quarter.get(key) is not None:
                    add(float(quarter[key]) * 1_000_000)
            for key in ("diluted_eps_current", "diluted_eps_prior_quarter"):
                add(quarter.get(key))
    if price is not None:
        add(price)

    scale_for = {"": 1.0, "k": 1_000.0, "thousand": 1_000.0,
                 "m": 1_000_000.0, "million": 1_000_000.0,
                 "b": 1_000_000_000.0, "bn": 1_000_000_000.0, "billion": 1_000_000_000.0}
    issues = []
    pattern = r"(?<![\w.])\$\s*([\d,]+(?:\.\d+)?)\s*(billion|million|thousand|bn|[bmk])?\b"
    for match in re.finditer(pattern, text, flags=re.I):
        displayed = float(match.group(1).replace(",", ""))
        scale = scale_for[(match.group(2) or "").lower()]
        actual = displayed * scale
        decimals = len(match.group(1).partition(".")[2])
        tolerance = 0.5 * scale * (10 ** -decimals) + 1e-6
        if not any(abs(actual - expected) <= tolerance for expected in known):
            issues.append(f"Unsupported dollar amount {match.group(0).strip()}; use only filing facts or code-calculated amounts.")
    return issues


def financial_period_audit(text: str, company: dict[str, Any]) -> list[str]:
    """Catch quarter growth mislabeled as sequential-quarter growth."""
    quarter = company.get("quarter", {})
    if quarter.get("revenue_current") is None or quarter.get("revenue_prior_quarter") is None:
        return []
    if re.search(r"\b(?:QoQ|Q/Q|quarter[- ]over[- ]quarter|quarter on quarter)\b", text, re.I):
        return ["Quarter revenue growth compares the same quarter last year; label it YoY, not QoQ."]
    return []

def code_verify_claims(claims: list[dict[str, Any]], run_dir: Path,
                       report_text: str) -> list[dict[str, Any]]:
    """Verify source existence, exact tags/periods, report values, and arithmetic."""
    marks = []
    for claim in claims:
        reason = ""
        corrected = None
        marker = f"<!-- {claim['id']} -->"
        if marker not in report_text:
            mark = "unsupported"
            reason = "The claim marker is missing from the report."
        elif claim["kind"] == "xbrl":
            fact_file = run_dir / claim["ticker"] / f"{claim['ticker']}_facts.json"
            if not fact_file.exists():
                mark, reason = "unsupported", "The saved facts file is missing."
            else:
                facts = json.loads(fact_file.read_text(encoding="utf-8"))["facts"]
                saved = facts.get(claim["fact_key"])
                if not saved:
                    mark, reason = "unsupported", "The cited fact is absent from saved facts."
                elif (saved.get("value") != claim.get("reported_value") or saved.get("tag") != claim.get("tag")
                      or saved.get("period_end") != claim.get("period_end") or saved.get("accession") != claim.get("accession")):
                    mark, reason = "wrong", "The claim does not match the saved fact, tag, period, or filing."
                    corrected = saved.get("value")
                else:
                    report_line = next((line for line in report_text.splitlines() if marker in line), "")
                    cited = (str(claim["reported_value"]) in report_line
                             and str(claim["tag"]) in report_line
                             and str(claim["period_end"]) in report_line
                             and str(claim["accession"]) in report_line)
                    if claim.get("source_line"):
                        cited = cited and f"saved-text line {claim['source_line']}" in report_line
                    if not cited:
                        mark, reason = "wrong", "The report value or its tag, period, or accession differs from the cited XBRL fact."
                        corrected = saved.get("value")
                    else:
                        mark, reason = "correct", "Report value, tag, period, and accession match the saved XBRL fact."
        elif claim["kind"] == "ratio":
            expected = calc_expected_ratio(claim)
            report_line = next((line for line in report_text.splitlines() if marker in line), "")
            if expected is None:
                mark, reason = "unsupported", "The ratio inputs do not support the stated formula."
            elif abs(float(claim["reported_value"]) - expected) > max(1e-8, abs(expected) * 1e-8):
                mark, reason, corrected = "wrong", "Recalculation from the quoted inputs does not match the reported ratio.", expected
            elif (f"{expected:.8g}" not in report_line or claim.get("formula", "") not in report_line
                  or claim.get("definition", claim.get("formula", "")) not in report_line
                  or json.dumps(claim.get("inputs", {}), sort_keys=True) not in report_line):
                mark, reason, corrected = "wrong", "The report line does not state the recomputed ratio.", expected
            else:
                mark, reason = "correct", "Ratio recomputed from its saved inputs and formula."
        elif claim["kind"] == "insight":
            path = run_dir / claim.get("source_file", "")
            report_line = next((line for line in report_text.splitlines() if marker in line), "")
            if not path.is_file() or not claim.get("source_line") or not claim.get("accession"):
                mark, reason = "unsupported", "The insight has no saved filing line or accession."
            else:
                filing_text = path.read_text(encoding="utf-8").splitlines()
                line_number = claim["source_line"]
                excerpt = claim.get("source_excerpt", "")
                cited_accession = re.sub(r"\D", "", str(claim["accession"])) in re.sub(
                    r"\D", "", str(claim.get("report_line", "")))
                cited_source = (1 <= line_number <= len(filing_text)
                                and filing_text[line_number - 1] == excerpt
                                and cited_accession)
                tokens = claim.get("insight_numbers", [])
                values_supported = insight_values_supported(claim)
                report_has_insight = claim.get("report_line", "") in report_line
                if not cited_source:
                    mark, reason = "unsupported", "The cited accession or exact filing line is missing or does not match."
                elif not report_has_insight:
                    mark, reason = "unsupported", "The marked Insight line is missing from the report."
                elif not values_supported:
                    mark, reason = "wrong", "One or more numbers in the Insight line do not appear on its cited filing line."
                else:
                    mark, reason = "correct", "Insight number(s) match the cited saved filing line."
            if mark in {"wrong", "unsupported"}:
                corrected = claim.get("source_excerpt")
        else:
            path = run_dir / claim["source_file"]
            if not path.exists():
                mark, reason = "unsupported", "The cited filing text is missing."
            else:
                text = path.read_text(encoding="utf-8")
                norm = lambda value: re.sub(r"[^a-z0-9.$%-]", "", value.casefold())
                report_line = next((line for line in report_text.splitlines() if marker in line), "")
                lines = text.splitlines()
                cited_line = claim.get("source_line")
                exact_line = (isinstance(cited_line, int) and 1 <= cited_line <= len(lines)
                              and norm(claim.get("source_excerpt", "")) in norm(lines[cited_line - 1]))
                if (exact_line and norm(claim["source_excerpt"]) in norm(text)
                        and str(claim["reported_value"]) in report_line
                        and str(claim["accession"]) in report_line
                        and f"line {cited_line}" in report_line):
                    mark, reason = "correct", "Quoted filing text and report value are present."
                else:
                    mark, reason, corrected = "wrong", "The quote or value does not match the saved filing text.", claim.get("expected_value")
        if claim["kind"] == "xbrl":
            source = f"{claim['ticker']} {claim.get('filing')} accession {claim.get('accession')}; tag {claim.get('tag')}, period ending {claim.get('period_end')}"
            if claim.get("source_line"):
                source += f", saved-text line {claim['source_line']}"
        elif claim["kind"] == "line":
            source = f"{claim['ticker']} {claim.get('filing')} accession {claim.get('accession')}, saved-text line {claim.get('source_line')}"
        elif claim["kind"] == "insight":
            source = f"{claim.get('ticker')} {claim.get('filing')} accession {claim.get('accession')}, saved-text line {claim.get('source_line')}"
        else:
            source = f"{claim['ticker']} ratio formula {claim.get('formula')}"
        marks.append({"id": claim["id"], "mark": mark, "reason": reason,
                      "source": source, "correction": corrected})
    return marks

def report_claim_lines(claims: list[dict[str, Any]]) -> list[str]:
    lines = ["## Verifiable claims", ""]
    for c in claims:
        marker = f"<!-- {c['id']} -->"
        if c["kind"] == "xbrl":
            line = f" | saved-text line {c['source_line']}" if c.get("source_line") else ""
            detail = f"{c['reported_value']} {c['unit']} | {c['tag']} | period {c['period_end']} | {c['filing']} accession {c['accession']}{line}"
        elif c["kind"] == "ratio":
            detail = f"{float(c['reported_value']):.8g} | definition: {c.get('definition', c['formula'])} | formula: {c['formula']} | inputs: {json.dumps(c['inputs'], sort_keys=True)}"
        elif c["kind"] == "insight":
            detail = f"{c.get('report_line', '')} | source excerpt: {c.get('source_excerpt', '')}"
        else:
            detail = f"{c['reported_value']} | {c['filing']} accession {c['accession']} line {c['source_line']} | quote: {c['source_excerpt']}"
        lines.append(f"- {marker} {c['id'].split(':',1)[-1]}: {detail}")
    return lines


def source_lines(company: dict[str, Any], key: str) -> tuple[int | None, str]:
    """Find the statement row that supports one saved XBRL fact."""
    fact = company["facts"]["facts"].get(key)
    if not fact:
        return None, ""
    form = fact.get("filing", "10-K")
    text = company["filing_texts"].get(form, "")
    value = abs(float(fact["value"]))
    lines = text.splitlines()
    statement = {
        "revenue": (r"^(?:Consolidated|Condensed) Statements of (?:Income|Operations|Earnings)(?: and Comprehensive Income)?$", r"total revenues?|net sales"),
        "revenue_prior_year": (r"^(?:Consolidated|Condensed) Statements of (?:Income|Operations|Earnings)(?: and Comprehensive Income)?$", r"total revenues?|net sales"),
        "operating_income": (r"^(?:Consolidated|Condensed) Statements of (?:Income|Operations|Earnings)(?: and Comprehensive Income)?$", r"operating income"),
        "net_income": (r"^(?:Consolidated|Condensed) Statements of (?:Income|Operations|Earnings)(?: and Comprehensive Income)?$", r"net income"),
        "diluted_eps": (r"^(?:Consolidated|Condensed) Statements of (?:Income|Operations|Earnings)(?: and Comprehensive Income)?$", r"diluted"),
        "equity": (r"^Consolidated Balance Sheets$", r"total (?:stockholders.? equity|equity|walmart shareholders.? equity)"),
        "long_term_debt": (r"^Consolidated Balance Sheets$", r"long.term debt"),
        "current_debt": (r"^Consolidated Balance Sheets$", r"current portion of long.term debt"),
        "cash_from_operations": (r"^Consolidated Statements of Cash Flows$", r"net cash (?:provided by|used in) operating activities"),
        "capex": (r"^Consolidated Statements of Cash Flows$", r"(?:payments to acquire|additions to) property"),
    }
    heading_pattern, label_pattern = statement.get(key, (r"Consolidated Statements", r"."))
    starts = [i for i, line in enumerate(lines) if re.fullmatch(heading_pattern, line.strip(), re.I)]
    amounts = [value, value / 1_000, value / 1_000_000, value / 1_000_000_000]
    for start in starts:
        end = min(len(lines), start + 180)
        for index in range(start, end):
            numbers = re.findall(r"(?<![\w])\(?-?\$?\s*(\d[\d,]*(?:\.\d+)?)\)?", lines[index])
            parsed = [float(number.replace(",", "")) for number in numbers]
            if not any(any(abs(number - target) < 0.001 for target in amounts) for number in parsed):
                continue
            context = " ".join(lines[max(start, index - 4):min(end, index + 2)])
            if re.search(label_pattern, context, re.I):
                return index + 1, lines[index]
    return None, ""


def cash_operations_narrative_line(company: dict[str, Any]) -> tuple[int | None, str]:
    """Find the 10-K narrative sentence that states annual operating cash flow and period."""
    fact = company.get("facts", {}).get("facts", {}).get("cash_from_operations")
    if not fact:
        return None, ""
    year = str(fact.get("period_end", ""))[:4]
    text = company.get("filing_texts", {}).get(fact.get("filing", "10-K"), "")
    for line_no, line in enumerate(text.splitlines(), 1):
        if (re.search(r"net cash provided by operating activities was", line, re.I)
                and re.search(rf"year ended December 31,?\s*{re.escape(year)}", line, re.I)):
            return line_no, line
    return None, ""

def save_verified_report(path: Path, first_line: str, timestamp: str, body: str,
                         marks: list[dict[str, Any]]) -> None:
    table = ["## Verifier marks", "", "| Claim | Mark | Reason | Source | Correction |", "|---|---|---|---|---|"]
    table.extend(f"| {m['id']} | {m['mark']} | {m['reason'].replace('|', '/')} | {m.get('source', '').replace('|', '/')} | {m.get('correction')} |" for m in marks)
    content = f"{first_line}\n\n" + "\n".join(table) + f"\n\nRun time: {timestamp}\n\n" + body.strip() + "\n"
    path.write_text(content, encoding="utf-8")

def numbered_sections(company: dict[str, Any]) -> tuple[str, str, str]:
    tenk = company["filing_texts"]["10-K"]
    facts = company["facts"]
    business = re.search(r"ITEM\s+1\.?\s+BUSINESS", tenk, re.I)
    mda = re.search(r"ITEM\s+7\.?\s+MANAGEMENT.{0,30}DISCUSSION", tenk, re.I)
    rows = tenk.splitlines()

    def extract(match: re.Match[str] | None, limit: int) -> str:
        if not match:
            return "Section not found."
        start = tenk[:match.start()].count("\n")
        selected, size = [], 0
        for idx in range(start, len(rows)):
            row = f"10-K accession {facts['filings']['10-K']['accession']} line {idx + 1}: {rows[idx]}"
            if size + len(row) > limit:
                break
            selected.append(row)
            size += len(row)
        return "\n".join(selected)

    business_text = extract(business, 15000)
    mda_text = extract(mda, 17000)
    release = company["filing_texts"].get("8-K", "")
    relevant = "\n".join(desk.release_claims(release))
    return business_text, mda_text, relevant
