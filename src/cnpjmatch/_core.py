"""Deterministic entity resolution; candidates are not verified identities."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal, TypedDict

from ._version import __version__

KeyState = Literal["valid", "invalid", "missing"]
Status = Literal["exact_key", "review", "unmatched"]
KeyEvidence = Literal["same_valid_cnpj", "different_valid_cnpj", "missing_or_invalid"]
_RAW = re.compile(r"[A-Z0-9]{12}[0-9]{2}", re.ASCII)
_MASK = re.compile(r"[A-Z0-9]{2}\.[A-Z0-9]{3}\.[A-Z0-9]{3}/[A-Z0-9]{4}-[0-9]{2}", re.ASCII)
_STOP = frozenset({"ltda", "me", "epp", "sa", "s", "a", "de", "da", "do", "das", "dos", "e"})


@dataclass(frozen=True, slots=True)
class Record:
    """An establishment with a stable source-local textual ID."""

    id: str
    cnpj: str | None
    name: str | None
    municipality: str | None
    trade_name: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("Record ID must be nonempty text")
        for field in ("cnpj", "name", "municipality", "trade_name"):
            value = getattr(self, field)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{field} must be text or null; do not coerce numeric identifiers")


class Candidate(TypedDict):
    right_id: str
    score: float
    name_similarity: float | None
    name_pair: str | None
    cnpj_evidence: KeyEvidence
    municipality_match: bool | None
    warnings: list[str]


class MatchResult(TypedDict):
    left_id: str
    left_cnpj_state: KeyState
    status: Status
    reason: str
    candidate_count: int
    truncated: bool
    candidates: list[Candidate]


class Report(TypedDict):
    version: str
    parameters: dict[str, int | float]
    summary: dict[str, int]
    input_key_states: dict[str, dict[str, int]]
    results: list[MatchResult]


def _check_digit(body: str, weights: tuple[int, ...]) -> str:
    remainder = sum((ord(c) - 48) * w for c, w in zip(body, weights, strict=True)) % 11
    return str(0 if remainder < 2 else 11 - remainder)


def normalize_cnpj(value: str | None) -> tuple[str | None, KeyState]:
    """Normalize and verify numeric/alphanumeric CNPJ checksums, not registry status."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, "missing"
    if not isinstance(value, str):
        raise ValueError("CNPJ must be text or null")
    value = value.strip()
    if not value.isascii():
        return None, "invalid"
    value = value.upper()
    if _MASK.fullmatch(value):
        value = value.replace(".", "").replace("/", "").replace("-", "")
    if not _RAW.fullmatch(value) or len(set(value)) == 1:
        return None, "invalid"
    first = _check_digit(value[:12], (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    second = _check_digit(value[:12] + first, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    return (value, "valid") if value[-2:] == first + second else (None, "invalid")


def _normalize(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    clean = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", clean, flags=re.UNICODE))


def _name(value: str | None) -> str:
    return " ".join(token for token in _normalize(value).split() if token not in _STOP)


@dataclass(frozen=True, slots=True)
class _Prepared:
    record: Record
    key: str | None
    state: KeyState
    municipality: str
    names: tuple[tuple[str, str], ...]
    tokens: frozenset[str]


def _prepare(records: Iterable[Record]) -> list[_Prepared]:
    result: list[_Prepared] = []
    ids: set[str] = set()
    for record in records:
        if record.id in ids:
            raise ValueError(f"Duplicate record ID: {record.id!r}")
        ids.add(record.id)
        key, state = normalize_cnpj(record.cnpj)
        names = tuple(
            (label, name)
            for label, name in (
                ("name", _name(record.name)),
                ("trade_name", _name(record.trade_name)),
            )
            if name
        )
        result.append(
            _Prepared(
                record,
                key,
                state,
                _normalize(record.municipality),
                names,
                frozenset(token for _, name in names for token in name.split()),
            )
        )
    return sorted(result, key=lambda item: item.record.id)


def _similarity(left: _Prepared, right: _Prepared) -> tuple[float | None, str | None]:
    best: float | None = None
    pair: str | None = None
    for l_label, l_name in left.names:
        for r_label, r_name in right.names:
            # Sort inputs to make the SequenceMatcher component symmetric.
            a, b = sorted((l_name, r_name))
            seq = SequenceMatcher(None, a, b, autojunk=False).ratio()
            lt, rt = set(a.split()), set(b.split())
            jaccard = len(lt & rt) / len(lt | rt)
            score = (seq + jaccard) / 2
            if best is None or score > best:
                best, pair = score, f"{l_label}:{r_label}"
    return best, pair


def _candidate(left: _Prepared, right: _Prepared, duplicate: bool) -> Candidate:
    similarity, pair = _similarity(left, right)
    evidence: KeyEvidence = "missing_or_invalid"
    if left.key and right.key:
        evidence = "same_valid_cnpj" if left.key == right.key else "different_valid_cnpj"
    municipality_match = (
        left.municipality == right.municipality
        if left.municipality and right.municipality
        else None
    )
    warnings = []
    if duplicate:
        warnings.append("duplicate_valid_cnpj")
    if evidence == "different_valid_cnpj":
        warnings.append("different_valid_cnpj")
    if municipality_match is False:
        warnings.append("different_municipality")
    if evidence == "same_valid_cnpj" and similarity is not None and similarity < 0.5:
        warnings.append("low_name_similarity")
    if left.state == "invalid" or right.state == "invalid":
        warnings.append("invalid_cnpj")
    if similarity is None:
        warnings.append("missing_comparable_name")
    return {
        "right_id": right.record.id,
        "score": 1.0 if evidence == "same_valid_cnpj" else (similarity or 0.0),
        "name_similarity": similarity,
        "name_pair": pair,
        "cnpj_evidence": evidence,
        "municipality_match": municipality_match,
        "warnings": warnings,
    }


def match(
    left: Iterable[Record],
    right: Iterable[Record],
    *,
    min_score: float = 0.7,
    top_k: int = 5,
) -> Report:
    """Match unique valid textual keys; return fuzzy or ambiguous candidates for review."""
    if isinstance(min_score, bool) or not math.isfinite(min_score) or not 0 <= min_score <= 1:
        raise ValueError("min_score must be finite and between 0 and 1")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer")
    l_records, r_records = _prepare(left), _prepare(right)
    l_counts = Counter(x.key for x in l_records if x.key)
    r_keys: dict[str, list[_Prepared]] = defaultdict(list)
    blocks: dict[tuple[str, str], list[_Prepared]] = defaultdict(list)
    for item in r_records:
        if item.key:
            r_keys[item.key].append(item)
        if item.municipality:
            for token in item.tokens:
                blocks[(item.municipality, token)].append(item)

    results: list[MatchResult] = []
    for item in l_records:
        exact = r_keys.get(item.key, []) if item.key else []
        duplicate = bool(item.key and exact and (len(exact) > 1 or l_counts[item.key] > 1))
        status: Status
        candidates: list[Candidate] = []
        if exact:
            candidates = [_candidate(item, other, duplicate) for other in exact]
            if duplicate:
                status, reason = "review", "duplicate_valid_cnpj"
            elif any(
                flag in candidates[0]["warnings"]
                for flag in ("different_municipality", "low_name_similarity")
            ):
                status, reason = "review", "conflicting_exact_key_evidence"
            else:
                status, reason = "exact_key", "unique_valid_cnpj"
        else:
            blocked = {
                other.record.id: other
                for token in item.tokens
                for other in blocks.get((item.municipality, token), [])
            }
            for other in blocked.values():
                candidate = _candidate(item, other, False)
                if candidate["score"] >= min_score:
                    candidates.append(candidate)
            if candidates:
                status, reason = "review", "fuzzy_name_candidates"
            else:
                status = "unmatched"
                reason = "below_threshold" if blocked else "no_block_candidates"
        candidates.sort(key=lambda x: (-x["score"], x["right_id"]))
        results.append(
            {
                "left_id": item.record.id,
                "left_cnpj_state": item.state,
                "status": status,
                "reason": reason,
                "candidate_count": len(candidates),
                "truncated": len(candidates) > top_k,
                "candidates": candidates[:top_k],
            }
        )
    counts = Counter(x["status"] for x in results)
    return {
        "version": __version__,
        "parameters": {"min_score": min_score, "top_k": top_k},
        "summary": {
            "left_records": len(l_records),
            "right_records": len(r_records),
            "exact_key": counts["exact_key"],
            "review": counts["review"],
            "unmatched": counts["unmatched"],
        },
        "input_key_states": {
            side: {state: counts_[state] for state in ("valid", "invalid", "missing")}
            for side, counts_ in (
                ("left", Counter(str(x.state) for x in l_records)),
                ("right", Counter(str(x.state) for x in r_records)),
            )
        },
        "results": results,
    }
