"""Turns a token stream into speakable phrases for streaming TTS.

The first phrase is cut aggressively (first clause boundary after >= 3 words, or
after 7 words) so audio can start while the LLM is still generating. Later
phrases are cut at sentence boundaries for better prosody.
"""
from __future__ import annotations

import re
from typing import AsyncIterator

_MD = re.compile(r"[*_`#>\[\]]+")
_SENT_END = re.compile(r"[.!?](?:[\"')\]]+)?\s")
_CLAUSE_END = re.compile(r"[,;:—](?:\s)")


def clean(text: str) -> str:
    return _MD.sub("", text).replace("\n", " ")


async def phrase_chunks(
    tokens: AsyncIterator[str], first_min_words: int = 3, first_max_words: int = 7, max_words: int = 28
) -> AsyncIterator[str]:
    buf = ""
    first = True
    async for tok in tokens:
        buf += clean(tok)
        while True:
            cut = _find_cut(buf, first, first_min_words, first_max_words, max_words)
            if cut is None:
                break
            phrase, buf = buf[:cut].strip(), buf[cut:]
            if phrase:
                yield phrase + " "
                first = False
    if buf.strip():
        yield buf.strip() + " "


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
