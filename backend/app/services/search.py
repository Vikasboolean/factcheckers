import os
from typing import List

import httpx
from duckduckgo_search import DDGS

from ..schemas import Evidence


async def search_web(query: str, max_results: int = 5) -> List[Evidence]:
    if os.getenv("TAVILY_API_KEY"):
        try:
            return await _search_tavily(query, max_results)
        except Exception:
            pass
    try:
        return await _search_duckduckgo(query, max_results)
    except Exception:
        return []


async def _search_tavily(query: str, max_results: int) -> List[Evidence]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            "https://api.tavily.com/search",
            json={
                "api_key": os.getenv("TAVILY_API_KEY"),
                "query": query,
                "search_depth": "advanced",
                "include_answer": True,
                "max_results": max_results,
            },
        )
        response.raise_for_status()
        payload = response.json()

    evidence = []
    if payload.get("answer"):
        evidence.append(
            Evidence(
                title="Tavily answer",
                url="https://tavily.com",
                snippet=payload["answer"],
            )
        )
    for item in payload.get("results", [])[:max_results]:
        evidence.append(
            Evidence(
                title=item.get("title") or "Search result",
                url=item.get("url") or "",
                snippet=item.get("content") or "",
            )
        )
    return evidence[:max_results]


async def _search_duckduckgo(query: str, max_results: int) -> List[Evidence]:
    def run_search() -> List[Evidence]:
        with DDGS() as ddgs:
            results = ddgs.text(query, max_results=max_results)
            return [
                Evidence(
                    title=item.get("title") or "Search result",
                    url=item.get("href") or "",
                    snippet=item.get("body") or "",
                )
                for item in results
            ]

    import asyncio

    return await asyncio.to_thread(run_search)
