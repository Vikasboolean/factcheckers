import json
import os
import re

from openai import AsyncOpenAI

from ..schemas import CheckedClaim, Claim, Evidence
from .search import search_web


VERIFY_PROMPT = """You are a rigorous fact checker.
Compare the claim against the web evidence. Return JSON only with:
status: one of verified, inaccurate, false
confidence: number between 0 and 1
corrected_fact: corrected current fact if inaccurate or false, otherwise null
explanation: concise reason

Definitions:
verified = evidence directly supports the claim.
inaccurate = evidence shows a nearby but different number/date/fact, or the claim is outdated.
false = no credible evidence supports it or evidence contradicts it strongly.
"""


async def verify_claim(claim: Claim) -> CheckedClaim:
    query = f"{claim.text} current official source"
    evidence = await search_web(query)

    if os.getenv("OPENAI_API_KEY"):
        try:
            return await _verify_with_openai(claim, evidence)
        except Exception:
            pass
    return _verify_with_rules(claim, evidence)


async def _verify_with_openai(claim: Claim, evidence: list[Evidence]) -> CheckedClaim:
    client = AsyncOpenAI()
    evidence_text = "\n".join(
        f"{index + 1}. {item.title}\nURL: {item.url}\nSnippet: {item.snippet}"
        for index, item in enumerate(evidence)
    )
    response = await client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
        messages=[
            {"role": "system", "content": VERIFY_PROMPT},
            {"role": "user", "content": f"Claim: {claim.text}\n\nEvidence:\n{evidence_text}"},
        ],
    )
    data = json.loads(_strip_json_fence(response.choices[0].message.content or "{}"))
    return CheckedClaim(
        claim=claim.text,
        status=data.get("status", "false"),
        confidence=float(data.get("confidence", 0.35)),
        corrected_fact=data.get("corrected_fact"),
        explanation=data.get("explanation", "The available evidence was inconclusive."),
        evidence=evidence,
    )


def _verify_with_rules(claim: Claim, evidence: list[Evidence]) -> CheckedClaim:
    if not evidence:
        return CheckedClaim(
            claim=claim.text,
            status="false",
            confidence=0.25,
            corrected_fact=None,
            explanation="No live web evidence was found for this claim.",
            evidence=[],
        )

    claim_numbers = set(_numbers(claim.text))
    evidence_blob = " ".join(f"{item.title} {item.snippet}" for item in evidence)
    evidence_numbers = set(_numbers(evidence_blob))
    overlap = bool(claim_numbers & evidence_numbers) if claim_numbers else False
    text_overlap = _token_overlap(claim.text, evidence_blob)

    if overlap and text_overlap >= 0.22:
        status = "verified"
        confidence = 0.68
        explanation = "Search evidence contains matching figures and related context."
        corrected = None
    elif text_overlap >= 0.18 and evidence_numbers and claim_numbers:
        status = "inaccurate"
        confidence = 0.55
        explanation = "Search evidence discusses the same topic but shows different figures or dates."
        corrected = _best_corrected_fact(evidence)
    else:
        status = "false"
        confidence = 0.45
        explanation = "Search evidence did not clearly support the claim."
        corrected = _best_corrected_fact(evidence)

    return CheckedClaim(
        claim=claim.text,
        status=status,
        confidence=confidence,
        corrected_fact=corrected,
        explanation=explanation,
        evidence=evidence,
    )


def _numbers(text: str) -> list[str]:
    return re.findall(r"\$?\b\d+(?:\.\d+)?(?:\s?%|\s?percent|\s?million|\s?billion|\s?trillion)?\b", text, re.I)


def _token_overlap(left: str, right: str) -> float:
    stop = {"the", "and", "for", "with", "that", "this", "from", "has", "have", "was", "were", "are", "its"}
    left_tokens = {t for t in re.findall(r"[a-zA-Z]{3,}", left.lower()) if t not in stop}
    right_tokens = {t for t in re.findall(r"[a-zA-Z]{3,}", right.lower()) if t not in stop}
    if not left_tokens:
        return 0
    return len(left_tokens & right_tokens) / len(left_tokens)


def _best_corrected_fact(evidence: list[Evidence]) -> str | None:
    for item in evidence:
        if item.snippet:
            return item.snippet[:280]
    return None


def _strip_json_fence(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content).strip()
        content = re.sub(r"```$", "", content).strip()
    return content
