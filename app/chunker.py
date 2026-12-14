"""Turns a token stream into speakable phrases for streaming TTS.

The first phrase is cut aggressively (first clause boundary after >= 3 words, or
after 7 words) so audio can start while the LLM is still generating. Later
phrases are cut at sentence boundaries for better prosody.
"""
from __future__ import annotations

import asyncio
import re
from typing import AsyncIterator

_MD = re.compile(r"[*_`#>\[\]]+")
_SENT_END = re.compile(r"[.!?](?:[\"')\]]+)?\s")
_CLAUSE_END = re.compile(r"[,;:—](?:\s)")


def clean(text: str) -> str:
    return _MD.sub("", text).replace("\n", " ")


async def phrase_chunks(
    tokens: AsyncIterator[str], first_min_words: int = 3, first_max_words: int = 7, max_words: int = 28,
    first_flush_ms: float = 0,
) -> AsyncIterator[str]:
    """``first_flush_ms`` > 0: if the first phrase has no boundary yet that long after the first
    token, speak the complete words so far (at least two). Helps models that write slowly, where
    waiting for a clause or 7 words took about 170 ms; 0 keeps the word rules only."""
    buf = ""
    first = True
    t_first = None
    expired = False  # the first-phrase time limit has passed: speak as soon as two words are whole
    loop = asyncio.get_running_loop()
    it = tokens.__aiter__()
    nxt: asyncio.Future | None = None
    try:
        while True:
            if nxt is None:
                nxt = asyncio.ensure_future(it.__anext__())
            timeout = None
            if first and first_flush_ms > 0 and t_first is not None and not expired:
                timeout = max(0.0, first_flush_ms / 1000 - (loop.time() - t_first))
            done, _ = await asyncio.wait({nxt}, timeout=timeout)
            if not done:  # first phrase is taking too long: speak the finished words now
                cut = _word_cut(buf, 2)
                if cut is not None:
                    phrase, buf = buf[:cut].strip(), buf[cut:]
                    yield phrase + " "
                    first = False
                else:
                    expired = True  # not two whole words yet: speak the moment there are
                continue
            task, nxt = nxt, None
            try:
                tok = task.result()
            except StopAsyncIteration:
                break
            if t_first is None:
                t_first = loop.time()
            buf += clean(tok)
            if first and expired:
                cut = _word_cut(buf, 2)
                if cut is not None:
                    phrase, buf = buf[:cut].strip(), buf[cut:]
                    yield phrase + " "
                    first = False
            while True:
                cut = _find_cut(buf, first, first_min_words, first_max_words, max_words)
                if cut is None:
                    break
                phrase, buf = buf[:cut].strip(), buf[cut:]
                if phrase:
                    yield phrase + " "
                    first = False
    finally:
        if nxt is not None and not nxt.done():
            nxt.cancel()
    if buf.strip():
        yield buf.strip() + " "


def _word_cut(buf: str, min_words: int) -> int | None:
    """Index just after the last complete word (one followed by whitespace), if there are at
    least ``min_words`` complete words; never splits a word that may still be growing."""
    end = max(buf.rfind(" "), buf.rfind("\t"))
    if end <= 0 or len(buf[:end].split()) < min_words:
        return None
    return end + 1


def _find_cut(buf: str, first: bool, fmin: int, fmax: int, maxw: int) -> int | None:
    m = _SENT_END.search(buf)
    if m and len(buf[: m.end()].split()) >= (2 if first else 1):
        return m.end()
    words = buf.split()
    if first:
        c = _CLAUSE_END.search(buf)
        if c and len(buf[: c.end()].split()) >= fmin:
            return c.end()
        if len(words) > fmax and buf.endswith((" ", "\t")):
            return len(buf)
    else:
        c = _CLAUSE_END.search(buf)
        if len(words) > maxw:
            return c.end() if c else (len(buf) if buf.endswith(" ") else None)
    return None
