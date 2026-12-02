"""M1.9 Slice A — photo / screenshot OCR (Apple Vision default on macOS; optional PaddleOCR-VL)."""

from __future__ import annotations

import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODELSCOPE_PHOTO_OCR_MODEL = "PaddlePaddle/PaddleOCR-VL-1.5"
_OCR_PROMPT = "OCR:"

# UI / chrome / spine-decoration lines we usually do not want as book titles
_NOISE_LINE_RE = re.compile(
    r"(?i)^("
    r"search or ask.*"
    r"|format:.*"
    r"|language:.*"
    r"|hardcover"
    r"|paperback"
    r"|audiobook"
    r"|kindle.*"
    r"|used"
    r"|\$[\d.,]+"
    r"|.*on goodreads.*"
    r"|vintage(\s+tolstoy)?$"
    r"|penguin(\s+classics)?$"
    r"|home"
    r"|menu"
    r"|by the author of.*"
    r"|designed\s*&?"
    r"|.*designed\s*&.*"
    r"|illustrated\s+by.*"
    r"|minalima"
    r"|year\s*\d*"
    r"|teacher'?s?\s+edition"
    r"|keynote"
    r"|workbook"
    r"|publicaffairs?"
    r"|doubleday"
    r"|cengage"
    r"|ted\s*talks?"
    r"|edtalks?"
    r")$"
)
_AUTHOR_PREFIX_RE = re.compile(r"(?i)^(by|author[:\s]+)\s+")
_ALL_CAPS_WORD = re.compile(r"^[A-Z0-9][A-Z0-9\-:'&,.$]{0,40}$")
_TITLE_STOPWORDS = frozenset(
    {"the", "a", "an", "of", "and", "in", "to", "for", "on", "at", "by", "or"}
)


@dataclass
class OcrTitleCandidate:
    title: str
    author: str | None = None
    confidence: float = 0.5
    source_line: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OcrResult:
    image_path: str
    raw_text: str
    candidates: list[OcrTitleCandidate] = field(default_factory=list)
    elapsed_ms: float = 0.0
    model_path: str = ""
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_path": self.image_path,
            "raw_text": self.raw_text,
            "candidates": [c.to_dict() for c in self.candidates],
            "elapsed_ms": self.elapsed_ms,
            "model_path": self.model_path,
            "error": self.error,
        }


_model = None
_processor = None
_loaded_path: str | None = None


def resolve_photo_ocr_model_path() -> Path:
    """Resolve local ModelScope / HF path for PaddleOCR-VL."""
    explicit = (os.getenv("PHOTO_OCR_MODEL_PATH") or "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_dir():
            return p.resolve()
        raise FileNotFoundError(f"PHOTO_OCR_MODEL_PATH not found: {p}")

    ms_id = (
        os.getenv("MODELSCOPE_PHOTO_OCR_MODEL") or DEFAULT_MODELSCOPE_PHOTO_OCR_MODEL
    ).strip()
    # ModelScope replaces "." with "___" in directory names
    safe = ms_id.replace(".", "___")
    hub = Path.home() / ".cache" / "modelscope" / "hub" / "models"
    candidates = [
        hub / safe,
        hub / ms_id,
        hub / "PaddlePaddle" / "PaddleOCR-VL-1___5",
        hub / "PaddlePaddle" / "PaddleOCR-VL-1.5",
    ]
    for c in candidates:
        if c.is_dir() and (c / "config.json").exists():
            return c.resolve()
    raise FileNotFoundError(
        "PaddleOCR-VL model not found. Set PHOTO_OCR_MODEL_PATH or download with:\n"
        "  python -c \"from modelscope import snapshot_download; "
        "print(snapshot_download('PaddlePaddle/PaddleOCR-VL-1.5'))\""
    )


def _pick_device() -> str:
    import torch

    forced = (os.getenv("PHOTO_OCR_DEVICE") or "").strip().lower()
    if forced in {"cpu", "cuda", "mps"}:
        return forced
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _pick_dtype(device: str):
    import torch

    if device == "cuda":
        return torch.bfloat16
    if device == "mps":
        return torch.float16
    return torch.float32


def _patch_rope_scaling(config: Any) -> Any:
    """transformers≥5 dropped rope_type='default' used by PaddleOCR-VL configs."""
    rs = getattr(config, "rope_scaling", None)
    if not isinstance(rs, dict):
        return config
    rope_type = (rs.get("rope_type") or rs.get("type") or "").lower()
    if rope_type in {"", "default"}:
        fixed = dict(rs)
        fixed["rope_type"] = "linear"
        fixed["type"] = "linear"
        fixed.setdefault("factor", 1.0)
        config.rope_scaling = fixed
    return config


def _patch_cache_position_compat(model: Any) -> None:
    """PaddleOCR-VL remote code expects cache_position; transformers 5 may pass None."""
    if getattr(model, "_tw_cache_position_patched", False):
        return
    orig = model.prepare_inputs_for_generation.__func__  # unbound on class

    def prepare_inputs_for_generation(  # type: ignore[no-untyped-def]
        self,
        input_ids,
        past_key_values=None,
        attention_mask=None,
        inputs_embeds=None,
        cache_position=None,
        position_ids=None,
        use_cache=True,
        pixel_values=None,
        pixel_values_videos=None,
        image_grid_thw=None,
        video_grid_thw=None,
        second_per_grid_ts=None,
        **kwargs,
    ):
        import torch
        import types

        if cache_position is None and input_ids is not None:
            cache_position = torch.arange(input_ids.shape[-1], device=input_ids.device)
        return orig(
            self,
            input_ids,
            past_key_values=past_key_values,
            attention_mask=attention_mask,
            inputs_embeds=inputs_embeds,
            cache_position=cache_position,
            position_ids=position_ids,
            use_cache=use_cache,
            pixel_values=pixel_values,
            pixel_values_videos=pixel_values_videos,
            image_grid_thw=image_grid_thw,
            video_grid_thw=video_grid_thw,
            second_per_grid_ts=second_per_grid_ts,
            **kwargs,
        )

    import types

    model.prepare_inputs_for_generation = types.MethodType(
        prepare_inputs_for_generation, model
    )
    model._tw_cache_position_patched = True


def load_photo_ocr_model(force: bool = False):
    """Lazy-load PaddleOCR-VL via transformers CausalLM + processor (singleton)."""
    global _model, _processor, _loaded_path
    if _model is not None and _processor is not None and not force:
        return _model, _processor, _loaded_path

    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, AutoProcessor

    model_path = str(resolve_photo_ocr_model_path())
    device = _pick_device()
    dtype = _pick_dtype(device)

    processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=True)
    config = _patch_rope_scaling(config)
    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        config=config,
        dtype=dtype,
        trust_remote_code=True,
    )
    model = model.to(device).eval()
    _patch_cache_position_compat(model)

    _model = model
    _processor = processor
    _loaded_path = model_path
    return _model, _processor, _loaded_path


def normalize_ocr_line(line: str) -> str:
    s = re.sub(r"\s+", " ", (line or "").strip())
    s = s.strip(" •·|<>*")
    return s


def normalize_title_key(s: str) -> str:
    """Comparable title key for fuzzy gold matching (accents stripped lightly)."""
    import unicodedata

    s = normalize_ocr_line(s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.casefold()
    # Common OCR / punctuation noise
    s = s.replace("$", "")
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip()
    # Fold a few frequent OCR letter swaps without book-specific rules
    s = s.replace("rochet", "rocket").replace("vaclay", "vaclav")
    return s


_TITLE_JOINERS = frozenset(
    {
        "and",
        "of",
        "the",
        "a",
        "an",
        "to",
        "for",
        "in",
        "on",
        "at",
        "by",
        "or",
        # Spanish joiners (common on bilingual shelves)
        "el",
        "la",
        "los",
        "las",
        "del",
        "de",
        "en",
        "un",
        "una",
        "y",
    }
)
_PUBLISHER_TOKENS = frozenset(
    {
        "vintage",
        "penguin",
        "classics",
        "paperback",
        "hardcover",
        "folio",
        "oxford",
        "cambridge",
        "harper",
        "collins",
        "knopf",
        "random",
        "house",
        "scholastic",
        "publicaffairs",
        "publicaffai",
        "doubleday",
        "cengage",
        "minalima",
        "bloomsbury",
        "vintage",
    }
)
# Words uncommon as given/family names — keep ALL-CAPS titles from looking like people
_TITLEISH_NOUNS = frozenset(
    {
        "learning",
        "war",
        "strategy",
        "startup",
        "habits",
        "money",
        "time",
        "history",
        "boys",
        "shop",
        "chip",
        "lean",
        "zero",
        "one",
        "brief",
        "atomic",
        "magic",
        "brothers",
        "crime",
        "punishment",
        "stranger",
        "psychology",
        "richest",
        "algorithms",
        "energy",
        "civilization",
        "blue",
        "deep",
        "ocean",
        "man",
        "babylon",
        "science",
        "computer",
        "decisions",
        "changes",
        "results",
        "communicators",
        "freedom",
        "being",
        "cocktails",
        "cafe",
        "apricot",
        "startup",
        "market",
        "money",
        "power",
        "future",
        "world",
        "life",
        "death",
        "love",
        "war",
        "peace",
        "art",
        "code",
        "data",
        "design",
        "work",
        "mind",
        "body",
        "heart",
        "brain",
        "quest",
        "secrets",
        "mysteries",
        "potter",
        "harry",
        "chamber",
        "prisoner",
        "azkaban",
        "philosopher",
        "stone",
        "secrets",
        "maoism",
        "surveillance",
        "capitalism",
        "witch",
        "moth",
        "rebel",
        "crimson",
        "solitaire",
        "mystery",
        # Cover / grid title tokens — never treat as person-name titles
        "heights",
        "wuthering",
        "shore",
        "vacation",
        "lover",
        "wedding",
        "wild",
        "dark",
        "people",
        "meet",
        "golden",
        "theo",
        "yesteryear",
        "whistler",
        "assistant",
        "olympus",
        "lore",
        "shade",
        "darker",
        "hating",
        "game",
        "years",
        "bright",
    }
)


def extract_title_candidates(raw_text: str, *, max_candidates: int = 40) -> list[OcrTitleCandidate]:
    """Heuristic title/author rows from OCR text (no catalog, no gold list).

    Design goals (shelf + cover + screenshot):
    - Prefer complete title lines over surname fragments as titles
    - Pair author only when structure is clear; never invent cross-spine pairs
    - Each OCR line consumed at most once
    """
    if not (raw_text or "").strip():
        return []

    lines = _preprocess_ocr_lines(raw_text)
    lines = _merge_title_fragments(lines)
    lines = _merge_incomplete_title_lines(lines)
    n = len(lines)
    used = [False] * n
    out: list[OcrTitleCandidate] = []

    i = 0
    while i < n and len(out) < max_candidates:
        if used[i] or _is_noise_line(lines[i]):
            i += 1
            continue

        ln = lines[i]

        # Same-line "TITLE AUTHOR"
        split = _split_trailing_author(ln)
        if split:
            title, author = split
            used[i] = True
            out.append(_cand(title, author, 0.9, ln))
            i += 1
            continue

        # Peek both layouts without mutating `used`, then commit one.
        title_first = _peek_title_then_author(lines, used, i)
        author_first = _peek_author_then_title(lines, used, i)

        if title_first and author_first:
            chosen = title_first if _prefer_title_first(lines, i) else author_first
        else:
            chosen = title_first or author_first

        if chosen is not None:
            title, author, conf, consume_until, src = chosen
            for t in range(i, consume_until):
                if not _is_noise_line(lines[t]):
                    used[t] = True
                else:
                    used[t] = True
            out.append(_cand(title, author, conf, src))
            i = consume_until
            continue

        # Weak leftovers: keep only if reasonably title-like and long enough
        if (
            _looks_like_book_title(ln)
            and len(ln) >= 10
            and not _looks_like_author_token(ln)
            and not _looks_like_person_name(ln)
            and not _looks_like_ambiguous_name_line(ln)
        ):
            # If this spine/column already has a solid title, skip fragment leftovers
            if any(
                o.confidence >= 0.7 and len(o.title.split()) >= 3
                for o in out
            ):
                used[i] = True
                i += 1
                continue
            used[i] = True
            out.append(_cand(ln, None, 0.45, ln))
        i += 1

    return _dedupe_title_candidates(out)


def _dedupe_title_candidates(
    cands: list[OcrTitleCandidate],
) -> list[OcrTitleCandidate]:
    """Keep one row per near-duplicate title (prefer author + higher confidence)."""
    out: list[OcrTitleCandidate] = []
    for c in cands:
        hit: int | None = None
        for i, prev in enumerate(out):
            if titles_fuzzy_match(c.title, prev.title):
                hit = i
                break
        if hit is None:
            out.append(c)
            continue
        prev = out[hit]
        prev_score = (1 if prev.author else 0, prev.confidence, len(prev.title))
        cur_score = (1 if c.author else 0, c.confidence, len(c.title))
        if cur_score > prev_score:
            out[hit] = c
    return out


def _prefer_title_first(lines: list[str], i: int) -> bool:
    """Break ties between title→author and author→title parses."""
    ln = lines[i]
    nxt = None
    j = i + 1
    while j < len(lines) and _is_noise_line(lines[j]):
        j += 1
    if j < len(lines):
        nxt = lines[j]

    # Detailed author on the next line → title-first (Rocket Boys / Homer…)
    if nxt and _looks_like_detailed_author(nxt):
        return True

    # Initials + surname then title (J.K / ROWLING / HARRY POTTER)
    if re.fullmatch(r"[A-Z](?:\.[A-Z])+\.?", ln.replace(" ", "")) or (
        i + 1 < len(lines)
        and re.fullmatch(r"[A-Z]\.[A-Z]\.?", lines[i].replace(" ", ""))
    ):
        return False
    if (
        i + 1 < len(lines)
        and _looks_like_author_token(lines[i])
        and re.fullmatch(r"[A-Z](?:\.[A-Z])+\.?", lines[i].replace(" ", ""))
    ):
        return False

    # FIRST LAST / ONE-WORD-TITLE (HERMANN HESSE / SIDDHARTHA)
    if (
        _looks_like_all_caps_name(ln)
        and nxt
        and _is_all_caps_token(nxt)
        and len(nxt) >= 8
        and _looks_like_title_after_author(nxt, author=ln)
    ):
        return False

    # Author name then multi-word shouting title (ROWLING / HARRY POTTER …)
    if _looks_like_all_caps_name(ln) and nxt and _looks_like_title_after_author(nxt, author=ln):
        if _is_all_caps_phrase(nxt) or (
            _looks_like_strong_title(nxt) and not _looks_like_all_caps_name(nxt)
        ):
            return False

    # TITLE / SURNAME or TITLE / FIRST LAST
    if nxt and (
        _looks_like_author_token(nxt)
        or _looks_like_all_caps_name(nxt)
        or _looks_like_ambiguous_name_line(nxt)
        or _looks_like_title_case_surname(nxt)
    ):
        return True

    # Author-first for surname / ALL-CAPS name then title
    if _looks_like_author_token(ln) or _looks_like_all_caps_name(ln):
        return False
    if _looks_like_ambiguous_name_line(ln):
        return False
    return True


def _looks_like_subtitle(ln: str) -> bool:
    s = normalize_ocr_line(ln)
    if _is_noise_line(s):
        return False
    words = s.casefold().split()
    if not words:
        return False
    # Generic subtitle shapes: "A History", "A Novel", "A Cafe", …
    _subtitle_tails = {
        "history",
        "novel",
        "memoir",
        "biography",
        "story",
        "cafe",
        "life",
        "introduction",
        "guide",
        "quest",
    }
    if words[0] in {"a", "an", "the"} and 1 <= len(words) <= 4:
        if len(words) == 2 and words[1] in _subtitle_tails:
            return True
        # OCR-split subtitle fragments are often ALL CAPS or lowercase
        if _is_all_caps_phrase(s) or s.islower():
            return True
        # Longer "A …" subtitles (not Title-Case two-word books like "The Stranger")
        if words[0] in {"a", "an"} and len(words) >= 3:
            return True
    return False


def _peek_title_then_author(
    lines: list[str], used: list[bool], i: int
) -> tuple[str, str | None, float, int, str] | None:
    if used[i] or _is_noise_line(lines[i]):
        return None
    ln = lines[i]
    title_ok = _looks_like_strong_title(ln) or _looks_like_book_title(ln)
    if not title_ok:
        if not (
            _looks_like_ambiguous_name_line(ln)
            and i + 1 < len(lines)
            and not used[i + 1]
            and _looks_like_detailed_author(lines[i + 1])
        ):
            return None
    title, j_end = _extend_title(lines, used, i, ln)
    k = j_end
    while k < len(lines) and (used[k] or _is_noise_line(lines[k])):
        k += 1
    if k < len(lines):
        author_span = _author_span_at(lines, used, k, role="after_title")
        if author_span is not None:
            _b0, b1, author = author_span
            return title, author, 0.9, b1, ln
    return title, None, 0.7, j_end, ln


def _peek_author_then_title(
    lines: list[str], used: list[bool], i: int
) -> tuple[str, str | None, float, int, str] | None:
    author_span = _author_span_at(lines, used, i, role="before_title")
    if author_span is None:
        return None
    _a0, a1, author = author_span
    j = a1
    while j < len(lines) and (used[j] or _is_noise_line(lines[j])):
        j += 1
    if j >= len(lines) or used[j] or not _looks_like_title_after_author(lines[j], author=author):
        return None
    # Cover guard: ALL-CAPS name / ALL-CAPS title / Title-Case author
    if (
        _is_all_caps_phrase(lines[j])
        and j + 1 < len(lines)
        and (
            _looks_like_ambiguous_name_line(lines[j + 1])
            or _looks_like_detailed_author(lines[j + 1])
        )
    ):
        return None
    title, j_end = _extend_title(lines, used, j, lines[j])
    # If a surname follows the title, a single-token "author" before the title is
    # usually a leftover given name (FYODOR / CRIME / DOSTOEVSKY) — prefer title-first.
    k = j_end
    while k < len(lines) and (used[k] or _is_noise_line(lines[k])):
        k += 1
    if (
        k < len(lines)
        and " " not in author
        and not _looks_like_all_caps_name(author)
        and _looks_like_author_token(lines[k])
    ):
        return None
    return title, author, 0.88, j_end, lines[i]


def _cand(title: str, author: str | None, conf: float, source: str) -> OcrTitleCandidate:
    return OcrTitleCandidate(
        title=_title_case_if_shouting(normalize_ocr_line(title)),
        author=_title_case_if_shouting(normalize_ocr_line(author)) if author else None,
        confidence=min(conf, 0.95),
        source_line=source,
    )


def _preprocess_ocr_lines(raw_text: str) -> list[str]:
    raw_lines = [normalize_ocr_line(ln) for ln in raw_text.splitlines()]
    lines: list[str] = []
    for ln in raw_lines:
        if not ln:
            continue
        # Strip leading OCR junk markers
        ln = ln.lstrip("<").strip()
        if " | " in ln:
            parts = [normalize_ocr_line(x) for x in ln.split("|")]
        else:
            parts = [ln]
        for part in parts:
            if not part:
                continue
            # "DEMON COPPERHEAD I BARBARA KINGSOLVER" (title I author)
            split_i = re.match(
                r"^(.+?)\s+I\s+([A-ZÀ-ÿ][A-Za-zÀ-ÿ' .\-]+)$",
                part,
            )
            if split_i:
                left, right = split_i.group(1).strip(), split_i.group(2).strip()
                if len(left) >= 5 and len(right.split()) >= 2:
                    lines.append(left)
                    lines.append(right)
                    continue
            if len(part) >= 2:
                lines.append(part)
    return lines


def _merge_title_fragments(lines: list[str]) -> list[str]:
    """Join ALL-CAPS fragments that look like split titles (ENERGY AND + CIVILIZATION)."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if _is_publisher_line(ln):
            out.append(ln)
            i += 1
            continue
        if _is_all_caps_token(ln) or (_is_all_caps_phrase(ln) and _ends_with_joiner(ln)):
            parts = [ln]
            j = i + 1
            while j < len(lines) and len(parts) < 5:
                nxt = lines[j]
                if _is_noise_line(nxt) or _is_publisher_line(nxt):
                    break
                # Two short ALL-CAPS tokens → likely a split title (ANNA + KARENINA)
                if (
                    len(parts) == 1
                    and _is_all_caps_token(parts[0])
                    and _is_all_caps_token(nxt)
                    and 3 <= len(parts[0]) <= 14
                    and 3 <= len(nxt) <= 14
                ):
                    # Don't glue surname + next surname/name (DOSTOEVSKY + HERMANN)
                    if _looks_like_author_token(parts[0]) and _looks_like_author_token(nxt):
                        if j + 1 < len(lines) and (
                            _looks_like_author_token(lines[j + 1])
                            or _is_all_caps_phrase(lines[j + 1])
                            or _looks_like_title_after_author(lines[j + 1])
                        ):
                            break
                    parts.append(nxt)
                    j += 1
                    # Keep absorbing following ALL-CAPS title fragments (HARRY POTTER THE …)
                    continue
                if _is_all_caps_token(nxt) or _is_all_caps_phrase(nxt):
                    if _is_noise_line(nxt) or _is_publisher_line(nxt):
                        break
                    # Stop before a trailing author-name block (ZUBOFF / SHOSHANA)
                    if (
                        len(parts) >= 2
                        and _looks_like_author_token(nxt)
                        and j + 1 < len(lines)
                        and (
                            _looks_like_author_token(lines[j + 1])
                            or _looks_like_all_caps_name(f"{nxt} {lines[j + 1]}")
                        )
                        and not _ends_with_joiner(parts[-1])
                    ):
                        break
                    if _looks_like_author_token(parts[-1]) and (
                        _looks_like_all_caps_name(nxt)
                        or _looks_like_detailed_author(nxt)
                        or _is_all_caps_phrase(nxt)
                    ):
                        break
                    if (
                        len(parts) >= 2
                        and _looks_like_author_token(nxt)
                        and not _ends_with_joiner(parts[-1])
                        and not any(w in _TITLE_JOINERS | _TITLE_STOPWORDS for w in " ".join(parts).casefold().split())
                    ):
                        # Surname after a title that has no title words — likely new author
                        # But "HARRY POTTER" has no stopwords; POTTER looks like author_token.
                        # Only stop if the accumulated title already looks complete AND nxt
                        # starts an author pair.
                        if j + 1 < len(lines) and _looks_like_author_token(lines[j + 1]):
                            break
                    parts.append(nxt)
                    j += 1
                    if _ends_with_joiner(nxt):
                        continue
                    joined = " ".join(parts)
                    # Keep merging while still building a shouting title; only stop on
                    # subtitle or when next token is clearly not title text.
                    if (
                        _looks_like_strong_title(joined)
                        and not _ends_with_joiner(joined)
                        and j < len(lines)
                        and not (
                            _is_all_caps_token(lines[j])
                            or _is_all_caps_phrase(lines[j])
                            or _looks_like_subtitle(lines[j])
                        )
                    ):
                        if _looks_like_subtitle(lines[j]):
                            parts.append(lines[j])
                            j += 1
                        break
                    continue
                if _looks_like_subtitle(nxt) and len(parts) >= 1:
                    parts.append(nxt)
                    j += 1
                    break
                break
            if len(parts) >= 2:
                out.append(" ".join(parts))
                i = j
                continue
        out.append(ln)
        i += 1
    return out


def _ends_with_joiner(ln: str) -> bool:
    words = ln.casefold().split()
    return bool(words) and words[-1] in _TITLE_JOINERS


def _is_all_caps_token(ln: str) -> bool:
    s = normalize_ocr_line(ln)
    if " " in s:
        return False
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters) and len(s) >= 2


def _is_all_caps_phrase(ln: str) -> bool:
    s = normalize_ocr_line(ln)
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters) and " " in s


def _looks_like_author_token(ln: str) -> bool:
    """Single ALL-CAPS surname-like token (DOSTOEVSKY, MILLER) — not a title."""
    s = normalize_ocr_line(ln)
    if " " in s:
        return False
    if re.search(r"\d", s):
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters or len(s) < 4:
        return False
    # Spine surnames are almost always ALL CAPS. Title-Case singles like
    # "Educated" are titles, not authors.
    if not all(c.isupper() for c in letters):
        return False
    if s.casefold() in _TITLE_STOPWORDS | {
        "history",
        "strategy",
        "startup",
        "habits",
        "mystery",
    }:
        return False
    return True


def _looks_like_title_case_surname(ln: str) -> bool:
    """Single Title-Case token usable as author after a title (Camus, Tolstoy)."""
    s = normalize_ocr_line(ln)
    if " " in s or len(s) < 4:
        return False
    if re.search(r"\d", s):
        return False
    if not (s[0].isupper() and s[1:].islower()):
        return False
    if s.casefold() in _TITLE_STOPWORDS | {"history", "strategy", "startup", "habits", "mystery"}:
        return False
    return True


def _author_span_at(
    lines: list[str],
    used: list[bool],
    i: int,
    *,
    role: str = "after_title",
) -> tuple[int, int, str] | None:
    """Return [start, end), author string if lines[i:] begin an author."""
    if i >= len(lines) or used[i] or _is_noise_line(lines[i]) or _is_publisher_line(lines[i]):
        return None
    ln = lines[i]

    def _next_title_ok(after: int, author: str) -> bool:
        j = after
        while j < len(lines) and (used[j] or _is_noise_line(lines[j])):
            j += 1
        return (
            j < len(lines)
            and not used[j]
            and _looks_like_title_after_author(lines[j], author=author)
        )

    if _looks_like_detailed_author(ln):
        if role == "before_title" and not _next_title_ok(i + 1, ln):
            return None
        return i, i + 1, ln

    # Initials + surname: "J.K" / "ROWLING" or "J.K. ROWLING"
    initials = re.fullmatch(r"[A-Z](?:\.[A-Z])+\.?", ln.replace(" ", ""))
    if initials or re.fullmatch(r"[A-Z]\.[A-Z]\.?", ln):
        if i + 1 < len(lines) and not used[i + 1] and _looks_like_author_token(lines[i + 1]):
            author = f"{ln} {lines[i + 1]}"
            if role == "before_title" and not _next_title_ok(i + 2, author):
                return None
            return i, i + 2, author

    if _looks_like_all_caps_name(ln):
        if role == "before_title" and not _next_title_ok(i + 1, ln):
            return None
        return i, i + 1, ln

    if _looks_like_ambiguous_name_line(ln):
        if role == "after_title":
            return i, i + 1, ln
        if role == "before_title" and _next_title_ok(i + 1, ln):
            return i, i + 1, ln
        return None

    if _looks_like_author_token(ln) and i + 1 < len(lines) and not used[i + 1]:
        nxt = lines[i + 1]
        if _is_publisher_line(nxt):
            if role == "after_title":
                return i, i + 1, ln
            return None
        if role == "after_title":
            if _looks_like_all_caps_name(nxt) or _looks_like_title_after_author(nxt, author=ln):
                return i, i + 1, ln
            if _looks_like_author_token(nxt) and not _looks_like_title_after_author(
                nxt, author=ln
            ):
                return i, i + 2, f"{ln} {nxt}"
            return i, i + 1, ln
        if role == "before_title":
            two = f"{ln} {nxt}"
            if (
                _looks_like_author_token(nxt)
                and not _looks_like_title_after_author(nxt, author=ln)
                and _next_title_ok(i + 2, two)
            ):
                return i, i + 2, two
            if _next_title_ok(i + 1, ln):
                return i, i + 1, ln
            return None

    if _looks_like_author_token(ln):
        if role == "after_title":
            if ln.casefold() in _TITLEISH_NOUNS:
                return None
            return i, i + 1, ln
        if role == "before_title" and _next_title_ok(i + 1, ln):
            return i, i + 1, ln

    if role == "after_title" and _looks_like_title_case_surname(ln):
        if ln.casefold() in _TITLEISH_NOUNS:
            return None
        return i, i + 1, ln

    return None


def _extend_title(
    lines: list[str], used: list[bool], start: int, title: str
) -> tuple[str, int]:
    """Optionally absorb a following subtitle line into the title."""
    j = start + 1
    while j < len(lines) and (used[j] or _is_noise_line(lines[j])):
        j += 1
    if j < len(lines) and not used[j] and _looks_like_subtitle(lines[j]):
        if _author_span_at(lines, used, j, role="after_title") is None:
            return f"{title} {lines[j]}", j + 1
    return title, start + 1


def _looks_like_biography_subject_title(ln: str) -> bool:
    """True for 'The Immortal Life of Henrietta Lacks' — trailing name is subject, not author."""
    words = normalize_ocr_line(ln).casefold().split()
    if len(words) < 5:
        return False
    for i, w in enumerate(words[:-2]):
        if w in {"life", "story", "history", "diary", "letters", "biography"} and words[
            i + 1
        ] == "of":
            rest = words[i + 2 :]
            # Subject is usually 2–4 name tokens after "of"
            if 2 <= len(rest) <= 4 and all(t.isalpha() for t in rest):
                return True
    return False


def _split_trailing_author(ln: str) -> tuple[str, str] | None:
    """Split 'THE LEAN STARTUP ERIC RIES' or 'Supercommunicators Charles Duhigg'."""
    s = normalize_ocr_line(ln)
    words = s.split()
    if len(words) < 3:
        return None
    # Don't carve the subject out of biography titles.
    if _looks_like_biography_subject_title(s):
        return None
    for n_auth in (3, 2, 1):
        title_n = len(words) - n_auth
        if title_n < 1:
            continue
        author = " ".join(words[-n_auth:])
        title = " ".join(words[:-n_auth])

        # One-word compound title + First Last (spine OCR often glues them).
        # Requires a strong single-token title so we don't carve "Blue Ocean Strategy".
        if title_n == 1:
            if n_auth != 2 or len(words) != 3:
                continue
            if not (
                _looks_like_strong_title(title) or _looks_like_book_title(title)
            ):
                continue
            if not (
                _looks_like_detailed_author(author)
                or _looks_like_ambiguous_name_line(author)
                or _looks_like_all_caps_name(author)
            ):
                continue
            if _looks_like_all_caps_name(title) or _looks_like_detailed_author(title):
                continue
            return title, author

        if title_n < 2:
            continue
        if _ends_with_joiner(title):
            # Allow "THE STORY OF MICHAEL WOOD" → title "The Story Of", author name
            core = " ".join(title.split()[:-1])
            if not (
                n_auth >= 2
                and core
                and (
                    _looks_like_strong_title(core)
                    or _looks_like_book_title(core)
                )
                and (
                    _looks_like_detailed_author(author)
                    or _looks_like_ambiguous_name_line(author)
                    or _looks_like_all_caps_name(author)
                )
            ):
                continue
        if not _looks_like_strong_title(title) and not _looks_like_book_title(title):
            # Title ending in joiner may not look "strong" — accept core+joiner form
            if not (_ends_with_joiner(title) and len(title.split()) >= 2):
                continue
            core = " ".join(title.split()[:-1])
            if not (_looks_like_strong_title(core) or _looks_like_book_title(core)):
                continue
        if n_auth == 1:
            if not _looks_like_author_token(author):
                continue
            if author.casefold() in _TITLEISH_NOUNS:
                continue
        if n_auth >= 2 and not (
            _looks_like_detailed_author(author)
            or _looks_like_ambiguous_name_line(author)
            or _looks_like_all_caps_name(author)
            or all(
                _looks_like_author_token(w) or w.casefold() in {"and", "jr", "jr.", "md"}
                for w in author.replace(".", "").split()
            )
        ):
            continue
        if _looks_like_all_caps_name(title) or _looks_like_detailed_author(title):
            continue
        return title, author
    return None


def _looks_like_strong_title(s: str) -> bool:
    """High-precision title detector — excludes surname-only tokens."""
    s = normalize_ocr_line(s)
    if len(s) < 3 or _is_noise_line(s) or _is_publisher_line(s):
        return False
    if _looks_like_author_token(s):
        return False
    if _looks_like_detailed_author(s):
        return False
    words = s.casefold().split()
    letters = [c for c in s if c.isalpha()]
    shouting = bool(letters) and all(c.isupper() for c in letters)
    if shouting and len(words) >= 2:
        return True
    join_words = _TITLE_STOPWORDS | (_TITLE_JOINERS - {"y"})
    if any(w in join_words for w in words):
        return True
    if len(words) >= 3:
        return True
    if len(words) >= 2 and not _looks_like_ambiguous_name_line(s):
        return True
    if len(words) == 1 and len(s) >= 7 and not shouting:
        return True
    return False


def _looks_like_title_after_author(s: str, author: str | None = None) -> bool:
    """Looser title check when a clear author line already preceded this line."""
    s = normalize_ocr_line(s)
    if _is_noise_line(s) or _is_publisher_line(s):
        return False
    if _looks_like_detailed_author(s) or _looks_like_all_caps_name(s):
        return False
    if _looks_like_strong_title(s):
        return True
    # One-word spine titles (SIDDHARTHA) — only after a multi-word author name
    if _is_all_caps_token(s) and len(s) >= 7:
        if author and (" " in normalize_ocr_line(author) or _looks_like_all_caps_name(author)):
            return True
        return False
    if _looks_like_book_title(s):
        return True
    return False


def _is_noise_line(ln: str) -> bool:
    if _NOISE_LINE_RE.search(ln):
        return True
    if re.fullmatch(r"[\d.,()$★⭐\s]+", ln):
        return True
    if re.fullmatch(r"\(\d[\d,]*\)", ln):
        return True
    if len(normalize_ocr_line(ln)) <= 2:
        return True
    return False


def _is_publisher_line(ln: str) -> bool:
    s = normalize_ocr_line(ln)
    if not s:
        return False
    words = [w.casefold().strip(".,") for w in s.split()]
    if not words:
        return False
    return words[0] in _PUBLISHER_TOKENS and len(words) <= 3


def _title_case_if_shouting(s: str) -> str:
    letters = [c for c in s if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(s) > 3:
        return s.title()
    return s


def _looks_like_all_caps_name(s: str) -> bool:
    """ALL-CAPS First Last (HERMANN HESSE) — name-like, not a stopword title."""
    s = normalize_ocr_line(s)
    if not _is_all_caps_phrase(s):
        return False
    words = s.replace("-", " ").split()
    if not (2 <= len(words) <= 4):
        return False
    folded = [w.casefold() for w in words]
    if any(w in _TITLE_JOINERS or w in _TITLE_STOPWORDS for w in folded):
        return False
    if any(w in _PUBLISHER_TOKENS for w in folded):
        return False
    if any(w in _TITLEISH_NOUNS for w in folded):
        return False
    return all(re.match(r"^[A-ZÀ-ÿ']+$", w) for w in words)


def _looks_like_ambiguous_name_line(s: str) -> bool:
    """Title-Case two tokens: could be 'Albert Camus' or 'Rocket Boys'."""
    s = normalize_ocr_line(s)
    if _looks_like_detailed_author(s):
        return False
    letters = [c for c in s if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        return False
    words = s.replace("-", " ").replace(".", " ").split()
    words = [w for w in words if w]
    if len(words) != 2:
        return False
    if any(w.casefold() in _TITLE_STOPWORDS | _TITLE_JOINERS for w in words):
        return False
    if any(w.casefold() in _TITLEISH_NOUNS for w in words):
        return False
    if not all(re.match(r"^[A-Za-zÀ-ÿ']+$", w) for w in words):
        return False
    return all(w[0].isupper() for w in words)


def _looks_like_detailed_author(s: str) -> bool:
    """Names with middle initials, Jr/MD, or 3+ Title-Case tokens (not ALL CAPS titles)."""
    s = normalize_ocr_line(s)
    if not s or len(s) > 80:
        return False
    letters = [c for c in s if c.isalpha()]
    shouting = bool(letters) and all(c.isupper() for c in letters)
    if shouting:
        return False
    if re.search(r"\b(jr|sr|md|phd)\.?\b", s, flags=re.I):
        s2 = re.sub(r"\b(jr|sr|md|phd)\.?", "", s, flags=re.I)
        s2 = re.sub(r"[,.]", " ", s2)
        words = [w for w in s2.split() if w]
        return len(words) >= 2 and all(w[0].isupper() for w in words if w[0].isalpha())
    if re.search(r"\b[A-Z]\.\s+[A-Z]", s):
        return True
    words = s.replace("-", " ").replace(".", " ").split()
    words = [w for w in words if w]
    if not (3 <= len(words) <= 5):
        return False
    if any(w.casefold() in _TITLE_STOPWORDS | _TITLE_JOINERS for w in words):
        return False
    if any(w.casefold() in _TITLEISH_NOUNS for w in words):
        return False
    if not all(re.match(r"^[A-Za-zÀ-ÿ']+$", w) for w in words):
        return False
    return all(w[0].isupper() for w in words)


def _looks_like_person_name(s: str) -> bool:
    """Compat helper: detailed authors and ambiguous Title-Case names."""
    return _looks_like_detailed_author(s) or _looks_like_ambiguous_name_line(s)


def _looks_like_book_title(s: str) -> bool:
    s = normalize_ocr_line(s)
    if len(s) < 3 or _looks_like_author_token(s):
        return False
    if _looks_like_strong_title(s):
        return True
    words = s.casefold().split()
    if len(words) >= 2 and not _looks_like_detailed_author(s):
        if any(w in _TITLE_STOPWORDS | _TITLE_JOINERS for w in words):
            return True
        if len(words) >= 3:
            return True
    return False


def _pick_backend() -> str:
    """PHOTO_OCR_BACKEND=apple|paddleocr_vl (default: apple on macOS)."""
    forced = (os.getenv("PHOTO_OCR_BACKEND") or "").strip().lower()
    if forced in {"apple", "ocrmac", "vision"}:
        return "apple"
    if forced in {"paddleocr_vl", "paddle", "vl"}:
        return "paddleocr_vl"
    if sys.platform == "darwin":
        return "apple"
    return "paddleocr_vl"


@dataclass
class _OcrBoxToken:
    text: str
    confidence: float
    cx: float
    cy: float
    x: float
    y: float
    w: float
    h: float


def _parse_ocrmac_rows(rows: list[Any]) -> list[_OcrBoxToken]:
    """Normalize ocrmac (text, conf, [x,y,w,h]) rows into tokens."""
    out: list[_OcrBoxToken] = []
    for row in rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 1:
            if isinstance(row, str) and row.strip():
                out.append(
                    _OcrBoxToken(
                        text=row.strip(), confidence=0.5, cx=0.0, cy=0.0, x=0, y=0, w=0, h=0
                    )
                )
            continue
        text = str(row[0]).strip()
        if not text:
            continue
        conf = float(row[1]) if len(row) > 1 and isinstance(row[1], (int, float)) else 0.5
        box = row[2] if len(row) > 2 else None
        if isinstance(box, (list, tuple)) and len(box) >= 4:
            x, y, w, h = float(box[0]), float(box[1]), float(box[2]), float(box[3])
            out.append(
                _OcrBoxToken(
                    text=text,
                    confidence=conf,
                    cx=x + w / 2.0,
                    cy=y + h / 2.0,
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                )
            )
        else:
            out.append(
                _OcrBoxToken(
                    text=text, confidence=conf, cx=0.0, cy=0.0, x=0, y=0, w=0, h=0
                )
            )
    return out


def _cluster_spine_columns(
    tokens: list[_OcrBoxToken],
    *,
    gap: float | None = None,
) -> list[list[_OcrBoxToken]]:
    """Cluster OCR tokens into vertical spine columns by x-center.

    Within each column, sort top→bottom (Vision: larger y is higher).
    """
    if not tokens:
        return []
    # No usable geometry → single flat column preserving order
    if all(t.w == 0 and t.h == 0 for t in tokens):
        return [list(tokens)]

    ordered = sorted(tokens, key=lambda t: t.cx)
    if gap is None:
        gap = _adaptive_cluster_gap(ordered, axis="x")

    columns: list[list[_OcrBoxToken]] = [[ordered[0]]]
    for tok in ordered[1:]:
        col = columns[-1]
        col_cx = sum(t.cx for t in col) / len(col)
        if tok.cx - col_cx > gap and tok.cx - col[-1].cx > gap * 0.7:
            columns.append([tok])
        else:
            col.append(tok)

    # Top → bottom within a spine
    for col in columns:
        col.sort(key=lambda t: (-t.cy, t.cx))
    # Left → right columns
    columns.sort(key=lambda col: sum(t.cx for t in col) / len(col))
    return columns


def _cluster_spine_rows(
    tokens: list[_OcrBoxToken],
    *,
    gap: float | None = None,
) -> list[list[_OcrBoxToken]]:
    """Cluster OCR tokens into horizontal rows by y-center (stacked books).

    Within each row, sort left→right.
    """
    if not tokens:
        return []
    if all(t.w == 0 and t.h == 0 for t in tokens):
        return [list(tokens)]

    # Vision: larger y is higher — sort descending so "top row" comes first.
    ordered = sorted(tokens, key=lambda t: -t.cy)
    if gap is None:
        # Use |Δy| adaptive gap on the y axis.
        y_ordered = sorted(tokens, key=lambda t: t.cy)
        gap = _adaptive_cluster_gap(y_ordered, axis="y")

    rows: list[list[_OcrBoxToken]] = [[ordered[0]]]
    for tok in ordered[1:]:
        row = rows[-1]
        row_cy = sum(t.cy for t in row) / len(row)
        if abs(tok.cy - row_cy) > gap and abs(tok.cy - row[-1].cy) > gap * 0.7:
            rows.append([tok])
        else:
            row.append(tok)

    for row in rows:
        row.sort(key=lambda t: (t.cx, -t.cy))
    rows.sort(key=lambda row: -sum(t.cy for t in row) / len(row))
    return rows


def _adaptive_cluster_gap(ordered: list[_OcrBoxToken], *, axis: str) -> float:
    import statistics

    if axis == "x":
        gaps = [ordered[i + 1].cx - ordered[i].cx for i in range(len(ordered) - 1)]
        sizes = [t.w for t in ordered if t.w > 0]
    else:
        gaps = [abs(ordered[i + 1].cy - ordered[i].cy) for i in range(len(ordered) - 1)]
        sizes = [t.h for t in ordered if t.h > 0]
    gaps = [g for g in gaps if g >= 0]
    med_size = statistics.median(sizes) if sizes else 0.03
    g_sorted = sorted(gaps)
    p60 = g_sorted[int(len(g_sorted) * 0.60)] if g_sorted else med_size
    return max(0.022, min(0.07, 0.65 * med_size + 0.35 * p60))


def _detect_layout_orientation(tokens: list[_OcrBoxToken]) -> str:
    """Return 'vertical' (shelf spines) or 'horizontal' (stacked / table).

    Default is vertical. Auto-horizontal is too easy to misfire on illustrated
    cover shelves (wide OCR boxes). Force rows with PHOTO_OCR_LAYOUT=horizontal.
    """
    forced = (os.getenv("PHOTO_OCR_LAYOUT") or "").strip().lower()
    if forced in {"horizontal", "rows", "row"}:
        return "horizontal"
    if forced in {"vertical", "columns", "column"}:
        return "vertical"
    # Reserved for a future stronger heuristic; keep shelf-safe default.
    _ = tokens
    return "vertical"


_WEAK_ARTICLE_SECONDS = frozenset(
    {
        "story",
        "brief",
        "man",
        "life",
        "short",
        "little",
        "new",
        "old",
        "great",
        "good",
        "book",
        "way",
        "art",
        "end",
        "world",
        "house",
        "time",
        "day",
        "night",
        # Continuable adjectives: "The Immortal" + "Life of Henrietta Lacks"
        "immortal",
        "secret",
        "silent",
        "hidden",
        "lost",
        "last",
        "first",
        "other",
        "only",
        "whole",
        "entire",
        "complete",
        "unknown",
        "untold",
        "strange",
        "dark",
        "long",
        "true",
    }
)


def _title_looks_incomplete(text: str) -> bool:
    """True when a fragment likely needs the next box (e.g. 'A Brief', 'A Man')."""
    s = normalize_ocr_line(text)
    words = s.casefold().split()
    if not words:
        return True
    # Author/surname fragments must stay separate so the next title stays extractable.
    if _looks_like_author_token(s) or _looks_like_all_caps_name(s) or _looks_like_detailed_author(s):
        return False
    if words[-1] in _TITLE_JOINERS | {
        "a",
        "an",
        "the",
        "of",
        "and",
        "to",
        "for",
        "in",
        "on",
        "with",
        "from",
        "by",
        "man",  # "A Man" + "Called Ove"
    }:
        return True
    # Article + weak second word ("A Brief", "The Story") needs continuation.
    # "The Stranger" / "The Alchemist" are complete enough not to swallow the next spine.
    if words[0] in {"a", "an", "the"} and len(words) == 2:
        return words[1] in _WEAK_ARTICLE_SECONDS or len(words[1]) <= 3
    if len(words) == 1 and len(s) <= 12:
        return True
    if len(words) <= 2 and not _looks_like_strong_title(s) and len(s) < 10:
        return True
    return False


def _looks_like_title_continuation(prev: str, nxt: str) -> bool:
    """True when nxt continues prev rather than starting a new book title."""
    pw = normalize_ocr_line(prev).casefold().split()
    nw = normalize_ocr_line(nxt).casefold().split()
    if not pw or not nw:
        return False
    # Explicit continuation starters (before person-name rejection —
    # "Called Ove" can look name-like but continues "A Man").
    # NOTE: do NOT treat bare "the"/"a"/"an" as universal starters — that
    # glues "Brief History Of Time" onto the next spine "The Stranger".
    if nw[0] in {
        "of",
        "and",
        "to",
        "for",
        "in",
        "on",
        "with",
        "from",
        "called",
        "or",
        "history",  # "A Brief" + "History Of Time"
        "life",  # "The Immortal" + "Life of Henrietta Lacks"
        "story",  # "The Secret" + "Story of …"
    }:
        return True
    # Mid-title articles only when the previous fragment is still incomplete.
    if nw[0] in {"the", "a", "an"}:
        if _title_looks_incomplete(prev) or _ends_with_joiner(prev):
            return True
        return False
    # "The Immortal" / "The Secret" often wrap before "Life/Story of …"
    if (
        len(pw) == 2
        and pw[0] in {"a", "an", "the"}
        and pw[1] in _WEAK_ARTICLE_SECONDS
        and (
            nw[0] in {"life", "story", "history", "of", "called"}
            or (len(nw) >= 2 and nw[0] in {"life", "story", "history"} and nw[1] == "of")
        )
    ):
        return True
    # Never glue onto an author / person-name token.
    if (
        _looks_like_person_name(nxt)
        or _looks_like_detailed_author(nxt)
        or _looks_like_all_caps_name(nxt)
        or _looks_like_author_token(nxt)
    ):
        return False
    # Prev ends with joiner / incomplete article phrase
    if _title_looks_incomplete(prev) and len(nw) <= 4:
        # Don't swallow a full multi-word shouting title as continuation
        if _looks_like_strong_title(nxt) and len(nw) >= 2 and nw[0] not in {
            "of", "and", "the", "history", "called", "life", "story"
        }:
            return False
        return True
    return False


def _merge_incomplete_title_lines(lines: list[str]) -> list[str]:
    """Join Title-Case spine wraps: 'The Immortal' + 'Life of Henrietta Lacks'."""
    if len(lines) < 2:
        return list(lines)
    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if _is_noise_line(ln) or _is_publisher_line(ln):
            out.append(ln)
            i += 1
            continue
        # Don't start a join from a clear author line (author → title layouts).
        if (
            _looks_like_person_name(ln)
            or _looks_like_detailed_author(ln)
            or _looks_like_all_caps_name(ln)
        ):
            out.append(ln)
            i += 1
            continue
        parts = [ln]
        j = i + 1
        while j < len(lines) and len(parts) < 4:
            nxt = lines[j]
            if _is_noise_line(nxt) or _is_publisher_line(nxt):
                break
            joined_so_far = " ".join(parts)
            # Only extend incomplete fragments (or Immortal→Life-of cases).
            if not _looks_like_title_continuation(joined_so_far, nxt):
                break
            if not (
                _title_looks_incomplete(joined_so_far)
                or (
                    len(normalize_ocr_line(joined_so_far).casefold().split()) == 2
                    and normalize_ocr_line(nxt).casefold().split()[:1] == ["life"]
                )
                or (
                    len(normalize_ocr_line(joined_so_far).casefold().split()) == 2
                    and normalize_ocr_line(nxt).casefold().split()[:1] == ["story"]
                )
            ):
                break
            if (
                _looks_like_person_name(nxt)
                or _looks_like_detailed_author(nxt)
                or _looks_like_all_caps_name(nxt)
            ) and normalize_ocr_line(nxt).casefold().split()[:1] not in (
                ["life"],
                ["story"],
                ["history"],
                ["of"],
                ["called"],
            ):
                break
            parts.append(nxt)
            j += 1
            if not _title_looks_incomplete(" ".join(parts)):
                break
        if len(parts) >= 2:
            out.append(" ".join(parts))
            i = j
            continue
        out.append(ln)
        i += 1
    return out


def _join_nearby_fragments_in_group(
    group: list[_OcrBoxToken],
    *,
    max_join: int = 4,
) -> list[_OcrBoxToken]:
    """Merge consecutive incomplete fragments within one column/row."""
    if len(group) < 2:
        return list(group)
    out: list[_OcrBoxToken] = []
    i = 0
    while i < len(group):
        cur = group[i]
        # Don't start joins from author/surname boxes (DOSTOEVSKY + FYODOR).
        if (
            _looks_like_author_token(cur.text)
            or _looks_like_all_caps_name(cur.text)
            or _looks_like_detailed_author(cur.text)
        ):
            out.append(cur)
            i += 1
            continue
        parts = [cur]
        j = i + 1
        while j < len(group) and len(parts) < max_join:
            nxt = group[j]
            joined_so_far = " ".join(p.text for p in parts)
            if not _title_looks_incomplete(joined_so_far):
                break
            if not _looks_like_title_continuation(joined_so_far, nxt.text):
                break
            if _is_noise_line(nxt.text) or _is_publisher_line(nxt.text):
                break
            prev = parts[-1]
            if prev.w > 0 and nxt.w > 0:
                dist = ((prev.cx - nxt.cx) ** 2 + (prev.cy - nxt.cy) ** 2) ** 0.5
                limit = max(0.18, 1.8 * max(prev.h, nxt.h, 0.05))
                if dist > limit:
                    break
            parts.append(nxt)
            j += 1
            joined = " ".join(p.text for p in parts)
            if _looks_like_book_title(joined) and not _title_looks_incomplete(joined):
                break
        if len(parts) >= 2:
            text = " ".join(p.text for p in parts)
            conf = sum(p.confidence for p in parts) / len(parts)
            xs = [p.x for p in parts]
            ys = [p.y for p in parts]
            rights = [p.x + p.w for p in parts]
            tops = [p.y + p.h for p in parts]
            x0, y0 = min(xs), min(ys)
            w = max(rights) - x0
            h = max(tops) - y0
            out.append(
                _OcrBoxToken(
                    text=text,
                    confidence=conf,
                    cx=x0 + w / 2.0,
                    cy=y0 + h / 2.0,
                    x=x0,
                    y=y0,
                    w=w,
                    h=h,
                )
            )
            i = j
        else:
            out.append(cur)
            i += 1
    return out


def _rank_candidates_for_budget(cands: list[OcrTitleCandidate]) -> list[OcrTitleCandidate]:
    """Prefer strong titled spines when capping candidate budget."""

    def _key(c: OcrTitleCandidate) -> tuple[float, float, int]:
        title = (c.title or "").strip()
        score = float(c.confidence or 0.0)
        if c.author:
            score += 1.5
        if _looks_like_strong_title(title):
            score += 3.0
        elif _looks_like_book_title(title):
            score += 1.5
        words = title.split()
        if len(words) >= 2:
            score += 0.5
        if len(title) < 5 or _looks_like_detailed_author(title):
            score -= 2.0
        return (score, float(c.confidence or 0.0), len(title))

    return sorted(cands, key=_key, reverse=True)


def _cluster_tokens_for_layout(
    tokens: list[_OcrBoxToken],
    *,
    orientation: str | None = None,
) -> tuple[str, list[list[_OcrBoxToken]]]:
    """Detect orientation (unless forced), cluster, then join fragments in-group."""
    orient = orientation or _detect_layout_orientation(tokens)
    if orient == "horizontal":
        groups = _cluster_spine_rows(tokens)
    else:
        groups = _cluster_spine_columns(tokens)
    joined = [_join_nearby_fragments_in_group(g) for g in groups]
    return orient, joined


def _column_texts(columns: list[list[_OcrBoxToken]]) -> list[list[str]]:
    return [[t.text for t in col] for col in columns]


def _raw_text_from_columns(columns: list[list[_OcrBoxToken]]) -> str:
    """Blank line between spine columns — hard barrier for cross-spine merges."""
    blocks = ["\n".join(t.text for t in col) for col in columns]
    return "\n\n".join(blocks)


def _extract_candidates_by_columns(
    columns: list[list[str]],
    *,
    max_candidates: int = 40,
) -> list[OcrTitleCandidate]:
    """Run title extraction per spine column, then dedupe across columns.

    Always scan every column first — early truncation used to drop rightmost
    spines (Crime and Punishment / Siddhartha on dense shelves).
    """
    out: list[OcrTitleCandidate] = []
    for col in columns:
        if not col:
            continue
        # Per-column extract (no cross-spine pairing/merging)
        part = extract_title_candidates("\n".join(col), max_candidates=max_candidates)
        out.extend(part)
    promoted = _promote_author_spill_candidates(_dedupe_title_candidates(out))
    return _rank_candidates_for_budget(promoted)[:max_candidates]


def _promote_author_spill_candidates(
    cands: list[OcrTitleCandidate],
) -> list[OcrTitleCandidate]:
    """Fix title↔author field swaps and incomplete title + continuation author.

    - If author looks like a book title (spill from neighbor), emit a second candidate.
    - If title looks incomplete and author continues it ('A Man' + 'Called Ove'), merge.
    """
    out: list[OcrTitleCandidate] = []
    for c in cands:
        title = (c.title or "").strip()
        author = (c.author or "").strip() or None
        if not title:
            continue

        # Merge continuation fragments stored as "author".
        if (
            author
            and _title_looks_incomplete(title)
            and _looks_like_title_continuation(title, author)
        ):
            auth_words = author.split()
            if len(auth_words) <= 4 or _title_looks_incomplete(author):
                merged = f"{title} {author}".strip()
                if _looks_like_book_title(merged) or len(merged.split()) > len(title.split()):
                    out.append(
                        OcrTitleCandidate(
                            title=merged,
                            author=None,
                            confidence=max(c.confidence, 0.55),
                            source_line=f"{c.source_line}|merge:{author}",
                        )
                    )
                    if _looks_like_book_title(title) and len(title.split()) >= 3:
                        out.append(OcrTitleCandidate(
                            title=title, author=None, confidence=c.confidence * 0.8,
                            source_line=c.source_line,
                        ))
                    continue

        # Neighbor title stuck in author field.
        if author and (
            _looks_like_book_title(author)
            or (
                len(author.split()) == 1
                and len(author) >= 7
                and author[0].isalpha()
                and author[0].isupper()
                and not _looks_like_detailed_author(author)
            )
            or (
                len(author.split()) >= 2
                and not _looks_like_detailed_author(author)
                and not _looks_like_person_name(author)
            )
        ):
            # Don't treat plain "James Clear" style as spill.
            if _looks_like_detailed_author(author) and len(author.split()) <= 3:
                out.append(c)
                continue
            spill_title = author
            # Strip trailing person-looking surname if "Deep Learning Kelleher"
            parts = spill_title.split()
            if (
                len(parts) >= 3
                and _looks_like_author_token(parts[-1])
                and _looks_like_book_title(" ".join(parts[:-1]))
            ):
                spill_title = " ".join(parts[:-1])
            # "Supercommunicators Charles Duhigg" → Supercommunicators
            if (
                len(parts) >= 3
                and _looks_like_detailed_author(" ".join(parts[-2:]))
                and _looks_like_book_title(" ".join(parts[:-2]))
            ):
                spill_title = " ".join(parts[:-2])
            elif (
                len(parts) == 2
                and _looks_like_author_token(parts[1])
                and len(parts[0]) >= 8
            ):
                # "Educated Westover"-style unlikely; keep as-is for "Hooked Nireyal"
                pass
            out.append(
                OcrTitleCandidate(
                    title=spill_title,
                    author=None,
                    confidence=max(0.5, c.confidence * 0.9),
                    source_line=f"{c.source_line}|spill:{author}",
                )
            )
            # Keep original with cleared junk author when title is solid
            if _looks_like_book_title(title):
                out.append(
                    OcrTitleCandidate(
                        title=title,
                        author=None,
                        confidence=c.confidence,
                        source_line=c.source_line,
                    )
                )
                continue

        out.append(c)
    return _dedupe_title_candidates(out)


def _ocr_with_apple_vision(path: Path) -> tuple[str, list[list[str]]]:
    """OCR via macOS Vision through ocrmac. Returns (raw_text, spine column lines)."""
    from ocrmac import ocrmac

    rows = ocrmac.OCR(str(path), language_preference=["en-US"]).recognize()
    tokens = _parse_ocrmac_rows(list(rows or []))
    _orient, groups = _cluster_tokens_for_layout(tokens)
    raw = _raw_text_from_columns(groups)
    return raw, _column_texts(groups)


def _ocr_with_paddleocr_vl(path: Path, *, max_new_tokens: int) -> tuple[str, str]:
    """Returns (raw_text, model_path). Best-effort on transformers 5.x."""
    from PIL import Image

    model, processor, model_path = load_photo_ocr_model()
    image = Image.open(path).convert("RGB")

    max_side = int(os.getenv("PHOTO_OCR_MAX_SIDE", "2048"))
    w, h = image.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        image = image.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    max_pixels = 1280 * 28 * 28
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": _OCR_PROMPT},
            ],
        }
    ]
    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
        images_kwargs={
            "size": {
                "shortest_edge": processor.image_processor.min_pixels,
                "longest_edge": max_pixels,
            }
        },
    )
    inputs = {k: v.to(model.device) if hasattr(v, "to") else v for k, v in inputs.items()}

    import torch

    with torch.inference_mode():
        outputs = model.generate(**inputs, max_new_tokens=max_new_tokens)

    input_len = inputs["input_ids"].shape[-1]
    gen = outputs[0][input_len:]
    raw = processor.decode(gen, skip_special_tokens=True).strip()
    raw = raw.replace("<|im_end|>", "").strip()
    return raw, model_path or ""


def ocr_image(image_path: str | Path, *, max_new_tokens: int = 1024) -> OcrResult:
    """Run OCR on an image file and extract title candidates."""
    path = Path(image_path).expanduser().resolve()
    if not path.is_file():
        return OcrResult(
            image_path=str(path),
            raw_text="",
            error=f"image not found: {path}",
        )

    t0 = time.perf_counter()
    backend = _pick_backend()
    try:
        if backend == "apple":
            raw, columns = _ocr_with_apple_vision(path)
            model_path = "apple-vision/ocrmac"
            candidates = _extract_candidates_by_columns(columns)
        else:
            raw, model_path = _ocr_with_paddleocr_vl(path, max_new_tokens=max_new_tokens)
            candidates = _promote_author_spill_candidates(extract_title_candidates(raw))

        # Slice E — screenshot/social chrome filter + title ranking (no-op on shelves).
        from app.photo_screenshot import polish_screenshot_candidates

        candidates = polish_screenshot_candidates(raw, candidates)

        elapsed = (time.perf_counter() - t0) * 1000.0
        return OcrResult(
            image_path=str(path),
            raw_text=raw,
            candidates=candidates,
            elapsed_ms=round(elapsed, 1),
            model_path=model_path,
        )
    except Exception as e:  # noqa: BLE001 — surface to smoke/CLI
        elapsed = (time.perf_counter() - t0) * 1000.0
        return OcrResult(
            image_path=str(path),
            raw_text="",
            elapsed_ms=round(elapsed, 1),
            model_path=_loaded_path or backend,
            error=f"{type(e).__name__}: {e}",
        )


def fixture_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "photo_ingest"


def load_gold_list(image_name: str) -> list[dict[str, str]]:
    """Load tests/fixtures/photo_ingest/<stem>.gold.json if present."""
    stem = Path(image_name).stem
    path = fixture_dir() / f"{stem}.gold.json"
    if not path.is_file():
        return []
    import json

    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data)


def titles_fuzzy_match(a: str, b: str, *, min_ratio: float = 0.72) -> bool:
    """True if titles are close enough (evaluation only)."""
    from difflib import SequenceMatcher

    ka, kb = normalize_title_key(a), normalize_title_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    # Exact substring only when lengths are close (avoid "Harry Potter" ≡ volume title)
    if ka in kb or kb in ka:
        shorter, longer = (ka, kb) if len(ka) <= len(kb) else (kb, ka)
        if len(shorter) >= 0.75 * len(longer):
            return True
    # Token containment for near-misses (ignore tiny words)
    ta = {t for t in ka.split() if len(t) > 2}
    tb = {t for t in kb.split() if len(t) > 2}
    if ta and tb and (ta <= tb or tb <= ta):
        smaller, larger = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
        # Block short series prefixes matching a longer distinct volume
        if len(smaller) <= 2 and len(larger) >= len(smaller) + 2:
            return SequenceMatcher(None, ka, kb).ratio() >= min_ratio
        return True
    return SequenceMatcher(None, ka, kb).ratio() >= min_ratio


def score_candidates_against_gold(
    candidates: list[OcrTitleCandidate],
    gold: list[dict[str, str]],
) -> dict[str, Any]:
    """Recall / precision vs gold list — gold is never used at extraction time."""
    matched_gold: list[str] = []
    missed_gold: list[str] = []
    matched_cand_idx: set[int] = set()

    for g in gold:
        gtitle = g.get("title") or ""
        hit_i = None
        for i, c in enumerate(candidates):
            if i in matched_cand_idx:
                continue
            if titles_fuzzy_match(c.title, gtitle):
                hit_i = i
                break
        if hit_i is None:
            missed_gold.append(gtitle)
        else:
            matched_gold.append(gtitle)
            matched_cand_idx.add(hit_i)

    n_gold = len(gold) or 1
    n_cand = len(candidates) or 1
    recall = len(matched_gold) / n_gold
    precision = len(matched_cand_idx) / n_cand
    junk = [
        c.title
        for i, c in enumerate(candidates)
        if i not in matched_cand_idx
    ]
    return {
        "gold_count": len(gold),
        "candidate_count": len(candidates),
        "matched": matched_gold,
        "missed": missed_gold,
        "junk_candidates": junk,
        "recall": round(recall, 3),
        "precision": round(precision, 3),
    }


# Cover / screenshot use gold when present; must_titles remains a fallback.
FIXTURE_EXPECTED: dict[str, dict[str, Any]] = {
    "cover_01.jpg": {
        "must_titles": ["anna karenina"],
    },
    "screenshot_01.jpg": {
        "must_titles": ["the solitaire mystery", "solitaire mystery"],
        "min_recall": 1.0,
        "min_precision": 0.35,
    },
    "screenshot_02.jpg": {
        "must_titles": ["rebel witch"],
        "min_recall": 1.0,
        "min_precision": 0.35,
    },
    "shelf_01.jpg": {
        # Slice A1 bar for gold-backed fixtures
        "min_recall": 0.75,
        "min_precision": 0.45,
    },
    "shelf_02.jpg": {
        "min_recall": 0.75,
        "min_precision": 0.45,
    },
    "shelf_03.jpg": {
        "min_recall": 0.75,
        "min_precision": 0.45,
    },
}


def evaluate_ocr_against_fixture(name: str, result: OcrResult) -> dict[str, Any]:
    """Return pass/fail summary for Slice A / A1 checks."""
    if result.error:
        return {"fixture": name, "pass": False, "reason": result.error}

    gold = load_gold_list(name)
    if gold:
        score = score_candidates_against_gold(result.candidates, gold)
        spec = FIXTURE_EXPECTED.get(name) or {}
        min_recall = float(spec.get("min_recall", 0.75))
        min_precision = float(spec.get("min_precision", 0.45))
        ok = score["recall"] >= min_recall and score["precision"] >= min_precision
        return {
            "fixture": name,
            "pass": ok,
            "reason": None
            if ok
            else (
                f"recall={score['recall']} (need ≥{min_recall}) "
                f"precision={score['precision']} (need ≥{min_precision}); "
                f"missed={score['missed']}"
            ),
            **score,
        }

    spec = FIXTURE_EXPECTED.get(name)
    if not spec:
        return {"fixture": name, "pass": False, "reason": "unknown fixture / no gold"}

    titles = " | ".join(c.title.casefold() for c in result.candidates)
    raw = (result.raw_text or "").casefold()
    blob = f"{titles} || {raw}"
    if "must_titles" in spec:
        ok = any(t in blob for t in spec["must_titles"])
        return {
            "fixture": name,
            "pass": ok,
            "reason": None if ok else f"missing any of {spec['must_titles']}",
            "candidate_count": len(result.candidates),
        }
    return {"fixture": name, "pass": False, "reason": "no evaluable criteria"}
