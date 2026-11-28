"""Estimate prompt size before calling the model, so a prompt never overflows.

The served model (Qwen3-14B under vLLM) has a fixed context window
(``max_model_len``, 32768 in our jobs).  A request whose prompt plus
``max_tokens`` exceeds it is rejected by the server, which used to surface as
an API error and an empty prediction.  Harnesses with ``context_guard=True``
measure every request first (see ``agent.prepare_messages``) and fall back to a
smaller graph view, or record a clean ``context_overflow`` result.

Token counting:

* If ``GRAPH_HARNESS_TOKENIZER`` (or, failing that, ``MODEL_PATH``) points at a
  local Hugging Face model directory, its tokenizer is loaded once per process
  with ``transformers.AutoTokenizer`` (about 30 s, mostly the import) and used
  for exact content counts.  Our job scripts set ``MODEL_PATH`` in env.sh.
* Otherwise (unit tests, login nodes), or with ``GRAPH_HARNESS_TOKENIZER=heuristic``,
  a conservative character-class estimate is used.  Qwen tokenizes every digit
  separately, so digits count one token each; it over-estimates the real
  tokenizer on our prompts (checked in tests/test_scale_harness.py).

Budget (tokens available for the prompt):
``max_model_len - max_tokens - margin`` where ``max_model_len`` comes from
``GRAPH_HARNESS_MAX_MODEL_LEN`` / ``MAX_MODEL_LEN`` (default 32768),
``max_tokens`` from the model client (default 1024) and ``margin`` from
``GRAPH_HARNESS_CONTEXT_MARGIN`` (default 512, covers the chat template).  A
harness can pin its own budget with ``context_budget_tokens > 0``.
"""

from __future__ import annotations

import math
import os
import re
import threading
from pathlib import Path

DEFAULT_MAX_MODEL_LEN = 32768
DEFAULT_MAX_TOKENS = 1024
DEFAULT_MARGIN = 512
PER_MESSAGE_OVERHEAD = 8  # role markers of the chat template

_WORD = re.compile(r"[A-Za-z]+")
_PUNCT = re.compile(r"[^\sA-Za-z0-9]")
_DIGIT = re.compile(r"[0-9]")
_SPACE_DIGIT = re.compile(r" (?=[0-9])")


def heuristic_tokens(text: str) -> int:
    """Conservative token estimate: digits 1 each, words ~1.3, punctuation 1."""
    if not text:
        return 0
    digits = len(_DIGIT.findall(text))
    # Qwen splits every digit off, so the space before a number is its own token
    spaced_numbers = len(_SPACE_DIGIT.findall(text))
    words = len(_WORD.findall(text))
    punct = len(_PUNCT.findall(text))
    newlines = text.count("\n")
    return int(math.ceil(1.1 * (digits + spaced_numbers + 1.3 * words + punct
                                + 0.5 * newlines))) + 1


class TokenCounter:
    """Counts tokens of strings and chat messages.

    With a tokenizer, ``count_messages(messages, budget)`` first takes the cheap
    heuristic estimate, which over-estimates Qwen's tokenizer on our prompts:
    if that already fits the budget the exact count is not needed.  Only
    prompts near or over the budget are tokenized exactly (and the tokenizer is
    only loaded the first time that happens).
    """

    def __init__(self, tokenizer=None, source: str = "heuristic", loader=None):
        self.tokenizer = tokenizer
        self.source = source
        self._loader = loader
        self._lock = threading.Lock()   # HF fast tokenizers are not reentrant

    def _exact_tokenizer(self):
        if self.tokenizer is None and self._loader is not None:
            with self._lock:
                if self.tokenizer is None and self._loader is not None:
                    self.tokenizer = self._loader()
                    self._loader = None
        return self.tokenizer

    @property
    def exact_available(self) -> bool:
        return self.tokenizer is not None or self._loader is not None

    def count_text(self, text: str, exact: bool = True) -> int:
        if not text:
            return 0
        tok = self._exact_tokenizer() if exact else None
        if tok is not None:
            with self._lock:
                return len(tok.encode(text, add_special_tokens=False))
        return heuristic_tokens(text)

    def measure(self, messages: list[dict], budget: int | None = None) -> tuple[int, str]:
        """(token count, how it was obtained: "heuristic" or "exact")."""
        def total(exact: bool) -> int:
            return PER_MESSAGE_OVERHEAD + sum(
                PER_MESSAGE_OVERHEAD + self.count_text(str(m.get("content") or ""), exact)
                for m in messages
            )
        if budget is not None or not self.exact_available:
            estimate = total(False)
            if not self.exact_available or estimate <= budget:
                return estimate, "heuristic"
        n = total(True)
        return n, ("exact" if self.tokenizer is not None else "heuristic")

    def count_messages(self, messages: list[dict], budget: int | None = None) -> int:
        return self.measure(messages, budget)[0]


_LOCK = threading.Lock()
_COUNTERS: dict[str, TokenCounter] = {}


def _tokenizer_path() -> str:
    explicit = os.environ.get("GRAPH_HARNESS_TOKENIZER", "").strip()
    if explicit:
        return explicit
    return os.environ.get("MODEL_PATH", "").strip()


def get_token_counter() -> TokenCounter:
    """Process-wide counter: the served model's tokenizer when available."""
    path = _tokenizer_path()
    key = path or "heuristic"
    with _LOCK:
        if key in _COUNTERS:
            return _COUNTERS[key]
        counter = TokenCounter()
        if path and path != "heuristic" and (Path(path) / "tokenizer_config.json").exists():
            def load(path=path):
                try:
                    from transformers import AutoTokenizer  # noqa: PLC0415 (slow import)

                    return AutoTokenizer.from_pretrained(path)
                except Exception:  # fall back to the conservative estimate
                    return None
            counter = TokenCounter(source=f"tokenizer:{Path(path).name}", loader=load)
        _COUNTERS[key] = counter
        return counter


def model_max_tokens(model) -> int:
    """max_tokens of a model client (unwrapping CachingModel), default 1024."""
    seen = 0
    while model is not None and seen < 5:
        value = getattr(model, "max_tokens", None)
        if isinstance(value, int) and value > 0:
            return value
        model = getattr(model, "inner", None)
        seen += 1
    return DEFAULT_MAX_TOKENS


def _env_int(*names: str, default: int) -> int:
    for name in names:
        raw = os.environ.get(name, "").strip()
        if raw:
            try:
                return int(raw)
            except ValueError:
                pass
    return default


def context_budget(harness_budget: int = 0, model=None) -> int:
    """Tokens available for the prompt of one request."""
    if harness_budget and harness_budget > 0:
        return int(harness_budget)
    max_len = _env_int("GRAPH_HARNESS_MAX_MODEL_LEN", "MAX_MODEL_LEN",
                       default=DEFAULT_MAX_MODEL_LEN)
    margin = _env_int("GRAPH_HARNESS_CONTEXT_MARGIN", default=DEFAULT_MARGIN)
    return max_len - model_max_tokens(model) - margin
