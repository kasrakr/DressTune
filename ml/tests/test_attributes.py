from dresstune_ml.inference import usable

FOUND = [{"name": n, "confidence": c} for n, c in [("regular (fit)", 0.75), ("loose (fit)", 0.9), ("printed", 0.95), ("plain (pattern)", 0.7)]]


def test_unannotated_categories_get_nothing():
    assert usable("shoe", FOUND) == []


def test_contradictions_keep_the_strongest():
    assert [a["name"] for a in usable("top, t-shirt, sweatshirt", FOUND)] == ["printed", "loose (fit)"]
