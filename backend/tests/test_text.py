from app.services.text import extract_featured_artists, normalize, strip_features


def test_normalize_strips_accents_and_punctuation():
    assert normalize("Sarködie — Country Side!") == "sarkodie country side"


def test_normalize_empty():
    assert normalize("") == ""


def test_strip_features():
    assert strip_features("Adom (feat. Ama Serwaa)") == "Adom"
    assert strip_features("Terminator ft. Sarkodie") == "Terminator"


def test_extract_featured_artists():
    assert extract_featured_artists("Kwaku feat. Ama & Beatz GH") == ["Ama", "Beatz GH"]
    assert extract_featured_artists("Forever") == []
