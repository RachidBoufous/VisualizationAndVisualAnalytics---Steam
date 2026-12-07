"""Exploratory document-frequency analysis of game descriptions."""

import html
import math
import re
from collections import Counter

import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

TOKEN = re.compile(r"(?<!\w)[a-z]+(?:'[a-z]+)?(?!\w)")
TAGS = re.compile(r"<[^>]*>")
STOPWORDS = set(ENGLISH_STOP_WORDS) | {
    "game", "games", "gaming", "play", "player", "players", "steam",
    "new", "feature", "features", "including", "includes", "include",
    "available", "version", "experience", "get", "use", "using",
}


def description_terms(value, mode="Words"):
    """Return unique terms; two-word phrases must be adjacent in the text."""
    if not isinstance(value, str) or not value.strip():
        return set()
    text = html.unescape(TAGS.sub(" ", value)).lower()
    tokens = TOKEN.findall(text)
    def useful(word):
        return len(word) >= 3 and word not in STOPWORDS
    if mode == "Two-word phrases":
        return {f"{a} {b}" for a, b in zip(tokens, tokens[1:]) if useful(a) and useful(b)}
    return {word for word in tokens if useful(word)}


def compare_descriptions(games, mode="Words", min_group=30):
    """Count term presence per game within disjoint review groups."""
    if mode not in ("Words", "Two-word phrases"):
        raise ValueError("Unknown term mode")
    data = games.copy()
    reviews = pd.to_numeric(data["source_reviews"], errors="coerce")
    text = data["short_description"].fillna("").astype(str).str.strip()
    has_text = text.ne("")
    known = reviews.notna() & reviews.ge(0)
    if "source_count_missing" in data.columns:
        known &= ~data["source_count_missing"].fillna(True).astype(bool)
    low = known & reviews.le(9)
    high = known & reviews.ge(100)
    eligible = low | high
    result = {
        "low_total": int(low.sum()), "high_total": int(high.sum()),
        "low_n": int((low & has_text).sum()), "high_n": int((high & has_text).sum()),
        "excluded_missing_reviews": int((~known).sum()),
        "excluded_middle": int((known & ~eligible).sum()),
        "table": pd.DataFrame(), "cloud": {},
    }
    if result["low_n"] < min_group or result["high_n"] < min_group:
        return result
    counter_a, counter_b = Counter(), Counter()
    for value in text[low & has_text]:
        counter_a.update(description_terms(value, mode))
    for value in text[high & has_text]:
        counter_b.update(description_terms(value, mode))
    support = max(10, math.ceil((result["low_n"] + result["high_n"]) * 0.01))
    rows = []
    for term in counter_a.keys() | counter_b.keys():
        a, b = counter_a[term], counter_b[term]
        if a + b < support:
            continue
        pa, pb = 100 * a / result["low_n"], 100 * b / result["high_n"]
        rows.append({"term": term, "low_count": a, "high_count": b,
                     "low_pct": pa, "high_pct": pb, "difference_pp": pb - pa,
                     "support": a + b})
    table = pd.DataFrame(rows)
    if not table.empty:
        table["absolute_gap"] = table["difference_pp"].abs()
        table = table.sort_values(["absolute_gap", "support", "term"], ascending=[False, False, True]).reset_index(drop=True)
        result["cloud"] = {row.term: row.support for row in table.sort_values(["support", "term"], ascending=[False, True]).head(55).itertuples()}
    result["table"], result["minimum_support"] = table, support
    return result
