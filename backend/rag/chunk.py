"""Section-aware chunker.

We don't have the pplx-embed tokenizer locally, so approximate with
~4 chars/token. Aim for ~800-token chunks (3200 chars) with 100-token overlap
(400 chars). Splits on paragraph boundaries; never crosses sections.
"""

from __future__ import annotations

from dataclasses import dataclass

CHARS_PER_TOKEN = 4


@dataclass
class TextChunk:
    section: str
    raw_item: str
    chunk_index: int  # index within (section), 0-based
    text: str


def _target_chars(target_tokens: int) -> int:
    return target_tokens * CHARS_PER_TOKEN


def _split_paragraphs(text: str) -> list[str]:
    parts = [p.strip() for p in text.split("\n\n")]
    return [p for p in parts if p]


def chunk_section(
    section: str,
    raw_item: str,
    text: str,
    *,
    target_tokens: int = 800,
    overlap_tokens: int = 100,
) -> list[TextChunk]:
    target = _target_chars(target_tokens)
    overlap = _target_chars(overlap_tokens)
    paragraphs = _split_paragraphs(text)

    if not paragraphs:
        return []

    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0

    def flush() -> None:
        nonlocal buf, buf_len
        if buf:
            chunks.append("\n\n".join(buf))
            buf = []
            buf_len = 0

    for para in paragraphs:
        if len(para) > target and not buf:
            # Single paragraph is larger than target — slice it.
            for i in range(0, len(para), target - overlap):
                piece = para[i : i + target]
                chunks.append(piece)
            continue
        if buf_len + len(para) + 2 > target and buf:
            flush()
            # Seed next buffer with tail of previous chunk for overlap.
            if chunks and overlap > 0:
                tail = chunks[-1][-overlap:]
                buf = [tail]
                buf_len = len(tail)
        buf.append(para)
        buf_len += len(para) + 2

    flush()

    return [
        TextChunk(section=section, raw_item=raw_item, chunk_index=i, text=c)
        for i, c in enumerate(chunks)
    ]
