"""Chinese → English title translation (Helsinki-NLP opus-mt-zh-en), so Taobao titles can be compared with
English ones by the title model (all-MiniLM-L6-v2 is English-only). Synchronous; run in a worker thread."""

import re
import threading

_CJK = re.compile(r"[㐀-鿿]")


def has_chinese(text: str) -> bool:
    return bool(_CJK.search(text))


class Translator:
    def __init__(self, model_name: str, max_cache: int = 5000) -> None:
        self._model_name = model_name
        self._lock = threading.Lock()
        self._model = None
        self._tokenizer = None
        self._cache: dict[str, str] = {}
        self._max_cache = max_cache

    def _load(self) -> None:
        with self._lock:
            if self._model is None:
                from transformers import MarianMTModel, MarianTokenizer

                self._tokenizer = MarianTokenizer.from_pretrained(self._model_name)
                self._model = MarianMTModel.from_pretrained(self._model_name)
                self._model.eval()

    def warm_up(self) -> None:
        self._load()

    def to_english(self, texts: list[str]) -> list[str]:
        """Translate titles containing Chinese; others are returned unchanged."""
        pending = [t for t in dict.fromkeys(texts) if has_chinese(t) and t not in self._cache]
        if pending:
            import torch

            self._load()
            batch = self._tokenizer(pending, return_tensors="pt", padding=True, truncation=True, max_length=96)
            with torch.inference_mode():
                output = self._model.generate(**batch, max_new_tokens=96, num_beams=1)
            for original, english in zip(pending, self._tokenizer.batch_decode(output, skip_special_tokens=True),
                                         strict=True):
                if len(self._cache) >= self._max_cache:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[original] = english
        return [self._cache.get(t, t) for t in texts]
