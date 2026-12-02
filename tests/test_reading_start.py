from app.reading_start import extract_started_reading_title


def test_extract_started_reading():
    assert extract_started_reading_title("I started reading The Firm") == "The Firm"
    assert (
        extract_started_reading_title("I'm currently reading Klara and the Sun")
        == "Klara and the Sun"
    )
    assert extract_started_reading_title("I finished The Firm") is None
