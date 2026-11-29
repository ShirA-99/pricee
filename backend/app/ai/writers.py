"""AI writers that reword the rule-based advice and review insights into natural sentences.

- ClaudeWriter: the Claude API (claude-opus-5-5 by default), only when PRICEE_ANTHROPIC_API_KEY is set.
- LocalWriter: a free open model (Qwen2.5-1.5B-Instruct) running on this PC's CPU through transformers.

Both get the same facts and must return the same JSON. The facts (pick, prices, ratings) come from the rules,
so the writers can't change the recommendation or invent numbers; they only make the text read naturally.
"""

import asyncio
import json
import logging
import re
import threading
from typing import Any

from app.ai import rules
from app.schemas import Advice, ComparisonJob, ReviewInsight

log = logging.getLogger(__name__)

LANGUAGES = {"en": "English", "ms": "Bahasa Melayu", "zh": "Simplified Chinese"}

SYSTEM = (
    "You write short, friendly shopping advice for Pricee, a Malaysian price-comparison app. You are given facts "
    "already worked out by Pricee: the recommended listing, prices in ringgit (RM), delivery times, ratings and "
    "what reviews say. Reword them clearly and naturally. Never change the recommendation, never add numbers, "
    "prices or claims that are not in the facts, and keep each sentence short. Answer only with the JSON asked for."
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "points": {"type": "array", "items": {"type": "string"}},
        "reviews": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"rank": {"type": "integer"}, "summary": {"type": "string"}},
                "required": ["rank", "summary"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["headline", "points", "reviews"],
    "additionalProperties": False,
}


def build_prompt(job: ComparisonJob, advice: Advice, insights: dict[int, ReviewInsight],
                 snippets: dict[int, list[str]], language: str) -> str:
    facts = {
        "product": job.source.title if job.source else None,
        "advice": {"headline": advice.headline, "points": advice.points},
        "results": [
            {"rank": r.rank, "platform": rules.NAMES[r.listing.platform], "title": r.listing.title[:90],
             "true_total_rm": str(r.landed_cost.total_myr), "rating": r.listing.rating,
             "review_insight": insights[r.rank].summary, "review_snippets": snippets.get(r.rank, [])[:3]}
            for r in job.results if r.rank in insights
        ],
    }
    return (
        f"Facts (JSON):\n{json.dumps(facts, ensure_ascii=False)}\n\n"
        f"Write in {LANGUAGES.get(language, 'English')}. Return JSON with: \"headline\" (one sentence restating the "
        "advice headline), \"points\" (at most 3 short sentences restating the advice points), and \"reviews\" "
        "(for each result: its \"rank\" and a one or two sentence \"summary\" of what its reviews say, based only on "
        "its review_insight and review_snippets)."
    )


def parse_reply(text: str) -> dict[str, Any] | None:
    """The first JSON object in the reply, if it has the expected fields."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("headline"), str):
        return None
    if not isinstance(data.get("points", []), list) or not isinstance(data.get("reviews", []), list):
        return None
    return data


class ClaudeWriter:
    name = "claude"

    def __init__(self, api_key: str, model: str, timeout: float = 60) -> None:
        import anthropic  # optional dependency: pip install -e ".[ai]"

        self._anthropic = anthropic
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout)
        self._model = model

    async def write(self, prompt: str) -> dict[str, Any] | None:
        try:
            response = await self._client.beta.messages.create(
                model=self._model,
                max_tokens=4000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # on a policy decline the API re-runs the request on a fallback model
                system=SYSTEM,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            )
        except self._anthropic.APIError as exc:
            log.warning("Claude advice failed: %s", exc)
            return None
        if response.stop_reason == "refusal":
            return None
        text = next((b.text for b in response.content if b.type == "text"), "")
        return parse_reply(text)


REPLY_START = '{"headline": "'


class LocalWriter:
    """A small instruction model on the CPU. Loaded once, in the background; generations run one at a time."""

    name = "local"

    def __init__(self, model_id: str, max_new_tokens: int = 256) -> None:
        self._model_id = model_id
        self._max_new_tokens = max_new_tokens
        self._model: Any = None
        self._tokenizer: Any = None
        self._load_lock = threading.Lock()
        self._run_lock = asyncio.Lock()
        self.failed = False

    def load(self) -> bool:
        with self._load_lock:
            if self._model is not None or self.failed:
                return self._model is not None
            try:
                from transformers import AutoModelForCausalLM, AutoTokenizer

                self._tokenizer = AutoTokenizer.from_pretrained(self._model_id)
                self._model = AutoModelForCausalLM.from_pretrained(self._model_id, dtype="auto")
                self._model.eval()
                log.info("Local writer %s loaded", self._model_id)
                return True
            except Exception:  # missing model files, out of memory, offline on first run...
                log.exception("Local writer %s could not be loaded; rule-based text is used", self._model_id)
                self.failed = True
                return False

    @property
    def ready(self) -> bool:
        return self._model is not None

    def _generate(self, prompt: str) -> str:
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        text = self._tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        # A 1.5B model often answers "headline: ..." in prose. Starting its reply with the JSON object's first key
        # makes it continue the structure instead.
        inputs = self._tokenizer(text + REPLY_START, return_tensors="pt")
        output = self._model.generate(**inputs, max_new_tokens=self._max_new_tokens, do_sample=False)
        reply = self._tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        return REPLY_START + reply

    async def write(self, prompt: str) -> dict[str, Any] | None:
        if not self.ready:  # still loading in the background: the rules answer this time
            return None
        # One generation at a time, and never a queue: a waiting generation would keep the CPU busy for a minute
        # each while new comparisons need it for matching (found in the simulated UAT, where back-to-back
        # comparisons slowed to 30-90 s). When busy, the rule-based text stands.
        if self._run_lock.locked():
            log.info("Local writer busy; rule-based text kept")
            return None
        async with self._run_lock:
            text = await asyncio.to_thread(self._generate, prompt)
        reply = parse_reply(text)
        if reply is None:
            log.info("Local writer reply wasn't valid JSON: %.300s", text)
        return reply
