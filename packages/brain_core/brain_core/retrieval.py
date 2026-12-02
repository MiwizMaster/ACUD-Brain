"""Chia đoạn có locator và embedding cục bộ offline.

Embedding mặc định là "hashing embedding" (bag-of-words + bigram ký tự, chuẩn hoá L2) — chạy
offline, không cần GPU, đủ cho tìm kiếm ngữ nghĩa thô. Có thể thay bằng model embedding thật
(local hoặc API) qua interface Embedder mà không đổi schema (vector 256 chiều cố định)."""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Protocol

DIM = 256


class Embedder(Protocol):
    dim: int

    def embed(self, text: str) -> list[float]: ...


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


TOKEN = re.compile(r"[a-z0-9]+")


class HashingEmbedder:
    dim = DIM

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        toks = TOKEN.findall(strip_accents(text))
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


@dataclass
class Chunk:
    locator: dict
    text: str


def chunk_paragraphs(paragraphs: list[tuple[dict, str]], max_chars: int = 1500) -> list[Chunk]:
    out: list[Chunk] = []
    for loc, text in paragraphs:
        text = text.strip()
        if not text:
            continue
        while len(text) > max_chars:
            cut = text.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            out.append(Chunk(dict(loc), text[:cut]))
            text = text[cut:].strip()
        out.append(Chunk(dict(loc), text))
    return out
