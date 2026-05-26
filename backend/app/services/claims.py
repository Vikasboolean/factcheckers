import json
import os
import re
from typing import List

from openai import AsyncOpenAI

from ..schemas import Claim


CLAIM_PROMPT = """Extract checkable factual claims from the PDF text.
Focus only on claims with statistics, dates, market sizes, rankings, financial figures, technical metrics, percentages, named organizations, or time-sensitive facts.
Ignore opinions and vague marketing language.
Return JSON only as an array of objects with: text, claim_type, page.
Use page when the text includes markers like [Page 3], otherwise null.
Limit to the 20 most important claims.
"""


async def extract_claims(pdf_text: str) -> List[Claim]:
    if os.getenv("OPENAI_API_KEY"):
        try:
            return await _extract_with_openai(pdf_text)
        except Exception:
            pass
    return _extract_with_rules(pdf_text)


async def _extract_with_openai(pdf_text: str) -> List[Claim]:
    client = AsyncOpenAI()
    response = await client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
        messages=[
            {"role": "system", "content": CLAIM_PROMPT},
            {"role": "user", "content": pdf_text[:45000]},
        ],
    )
    content = response.choices[0].message.content or "[]"
    data = json.loads(_strip_json_fence(content))
    return [Claim(**item) for item in data if item.get("text")]


def _extract_with_rules(pdf_text: str) -> List[Claim]:
    claims: List[Claim] = []
    page = None
    current = []
    for line in pdf_text.splitlines():
        page_match = re.match(r"\[Page\s+(\d+)\]", line.strip())
        if page_match:
            page = int(page_match.group(1))
            continue
        current.append((line, page))

    text = " ".join(line for line, _ in current)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    claim_patterns = re.compile(
        r"(\b\d{4}\b|\b\d+(?:\.\d+)?\s?(?:%|percent|million|billion|trillion|x|ms|gb|tb|usd|\$|users|customers|countries)\b|"
        r"\b(first|largest|fastest|highest|lowest|most|least|only|ranked|market share|revenue|valuation|cagr)\b)",
        re.IGNORECASE,
    )
    seen = set()
    for sentence in sentences:
        cleaned = re.sub(r"\s+", " ", sentence).strip()
        if len(cleaned) < 25 or len(cleaned) > 350:
            continue
        if not claim_patterns.search(cleaned):
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        claims.append(Claim(text=cleaned, claim_type=_guess_type(cleaned), page=None))
        if len(claims) >= 20:
            break
    return claims


def _guess_type(text: str) -> str:
    lowered = text.lower()
    if any(token in lowered for token in ["$", "revenue", "valuation", "market", "cagr"]):
        return "financial"
    if any(token in lowered for token in ["ms", "gb", "tb", "api", "model", "latency"]):
        return "technical"
    if re.search(r"\b\d{4}\b", text):
        return "date"
    return "statistic"


def _strip_json_fence(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content).strip()
        content = re.sub(r"```$", "", content).strip()
    return content
