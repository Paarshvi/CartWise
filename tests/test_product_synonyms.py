
import pytest

from ml.pipeline.product_synonyms import normalize_with_synonyms


@pytest.mark.parametrize(
    "original, expected",
    [
        ("Laung", "clove"),
        ("Cloves", "clove"),
        ("Lavang", "clove"),
        ("Dhaniya", "coriander"),
        ("Dhania", "coriander"),
        ("Dalchini", "cinnamon"),
        ("Haldi", "turmeric"),
        ("Jeera", "cumin"),
        ("Saunf", "fennel"),
        ("Methi", "fenugreek"),
        ("Sarson", "mustard"),
        ("Lal Mirch", "red_chilli"),
        ("Kali Mirch", "black_pepper"),
    ],
)
def test_product_aliases_map_to_canonical_terms(original, expected):
    assert normalize_with_synonyms(original) == expected


def test_synonym_replacement_preserves_other_product_words():
    result = normalize_with_synonyms("Organic Haldi Powder 200 g")

    assert result == "organic turmeric powder 200 g"


def test_synonym_matching_is_case_insensitive():
    assert normalize_with_synonyms("HALDI") == "turmeric"


def test_synonym_matching_respects_word_boundaries():
    result = normalize_with_synonyms("jeerafood")

    assert result == "jeerafood"


def test_original_text_is_not_modified():
    original = "Organic Haldi Powder"

    normalize_with_synonyms(original)

    assert original == "Organic Haldi Powder"
