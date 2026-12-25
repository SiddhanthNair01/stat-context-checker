from src.pipeline import official_publisher


def test_official_publisher():
    assert official_publisher("https://www.pib.gov.in/PressReleasePage.aspx?PRID=2348984") == "PIB, Government of India"
    assert official_publisher("https://dea.gov.in/report") == "Government of India website (dea.gov.in)"
    assert official_publisher("https://www.businesstoday.in/india/story/x") is None
    assert official_publisher(None) is None
