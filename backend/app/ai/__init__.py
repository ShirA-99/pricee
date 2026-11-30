"""Buying advice and review insights: rules decide the facts; Claude or a local model may reword them."""

import asyncio
import logging
import re
from typing import Protocol

from app.ai import rules
from app.ai.writers import build_prompt
from app.schemas import Advice, ComparisonJob, ReviewInsight, ReviewSet

log = logging.getLogger(__name__)


class Writer(Protocol):
    name: str

    async def write(self, prompt: str) -> dict | None: ...


_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def grounded(text: str, facts: str) -> bool:
    """True when every number in `text` also appears in `facts`: the writers may reword, not invent figures."""
    known = {n.replace(",", "") for n in _NUMBER.findall(facts)}
    return all(n.replace(",", "") in known for n in _NUMBER.findall(text))


MIN_REVIEW_TEXTS = 3  # below this a review summary would be guesswork, so the rule text stays


class Enricher:
    """Rules first (always), then the first writer that answers in time rewords the text. Claude is tried before the
    local model; any failure, refusal, timeout or malformed reply leaves the rule-based text in place."""

    def __init__(self, writers: list[Writer], timeout: float = 90) -> None:
        self._writers = writers
        self._timeout = timeout

    @property
    def has_writers(self) -> bool:
        return bool(self._writers)

    @staticmethod
    def base(job: ComparisonJob, reviews: dict[int, ReviewSet],
             language: str) -> tuple[Advice, dict[int, ReviewInsight]]:
        """The rule-based advice and insights: instant, shown while a writer rewords them."""
        return rules.advice(job, language), {rank: rules.review_insight(rs, language) for rank, rs in reviews.items()}

    async def enrich(self, job: ComparisonJob, reviews: dict[int, ReviewSet],
                     language: str) -> tuple[Advice, dict[int, ReviewInsight]]:
        advice, insights = self.base(job, reviews, language)
        return await self.reword(job, reviews, advice, insights, language)

    async def reword(self, job: ComparisonJob, reviews: dict[int, ReviewSet], advice: Advice,
                     insights: dict[int, ReviewInsight], language: str) -> tuple[Advice, dict[int, ReviewInsight]]:
        snippets = {rank: [r.text[:120] for r in rs.reviews[:3]] for rank, rs in reviews.items()}
        prompt = build_prompt(job, advice, insights, snippets, language)
        for writer in self._writers:
            try:
                async with asyncio.timeout(self._timeout):
                    reply = await writer.write(prompt)
            except Exception:
                log.exception("%s writer failed", writer.name)
                reply = None
            if not reply:
                log.info("%s writer gave no usable reply", writer.name)
                continue
            advice_facts = " ".join([advice.headline, *advice.points])
            headline = reply["headline"].strip()
            points = [p.strip() for p in reply.get("points", []) if isinstance(p, str) and p.strip()][:3]
            if headline and grounded(headline, advice_facts) and all(grounded(p, advice_facts) for p in points):
                advice = advice.model_copy(update={"source": writer.name, "headline": headline,
                                                   "points": points or advice.points})
            else:
                unknown = [n for s in [headline, *points] for n in _NUMBER.findall(s) if not grounded(n, advice_facts)]
                log.warning("%s advice not grounded in the facts (numbers %s, headline %r, points %r); rule text "
                            "kept", writer.name, unknown or "none", headline, points)
            for item in reply.get("reviews", []) if isinstance(reply.get("reviews"), list) else []:
                rank = item.get("rank") if isinstance(item, dict) else None
                summary = (item.get("summary") or "").strip() if isinstance(item, dict) else ""
                if rank not in insights or not summary or insights[rank].sample_size < MIN_REVIEW_TEXTS:
                    continue
                facts = " ".join([insights[rank].summary, *snippets.get(rank, []), str(reviews[rank].count),
                                  str(reviews[rank].rating)])
                if grounded(summary, facts):
                    insights[rank] = insights[rank].model_copy(update={"source": writer.name, "summary": summary})
            break
        return advice, insights
