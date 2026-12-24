# Product aliases mapped to a common canonical term.
# Keep these domain-specific; do not replace the original product name.

PRODUCT_SYNONYMS = {
    "clove": [
        "laung",
        "cloves",
        "lavang",
        "lavanga"
    ],

    "coriander": [
        "dhaniya",
        "dhania"
    ],

    "cinnamon": [
        "dalchini",
        "cassia"
    ],

    "turmeric": [
        "haldi"
    ],

    "cumin": [
        "jeera",
        "jira"
    ],

    "fennel": [
        "saunf"
    ],

    "fenugreek": [
        "methi"
    ],

    "mustard": [
        "sarson",
        "rai"
    ],

    "red_chilli": [
        "lal mirch",
        "red chili"
    ],

    "black_pepper": [
        "kali mirch"
    ]
}

import re

from ml.normalize_products import normalize_text


def normalize_with_synonyms(text):
    """
    Normalize product text and replace known aliases
    with canonical terms.
    """

    normalized = normalize_text(text)

    for canonical_term, aliases in PRODUCT_SYNONYMS.items():
        for alias in aliases:
            alias = normalize_text(alias)

            pattern = r"\b" + re.escape(alias) + r"\b"

            normalized = re.sub(
                pattern,
                canonical_term,
                normalized
            )

    # Remove duplicate adjacent words.
    words = normalized.split()
    deduplicated = []

    for word in words:
        if not deduplicated or deduplicated[-1] != word:
            deduplicated.append(word)

    return " ".join(deduplicated)
