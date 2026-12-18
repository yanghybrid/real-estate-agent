from urllib.parse import parse_qs, urlparse

import pytest

from core import addresses
from core.database.manager import DatabaseManager


def test_match_and_refresh(temp_db_path, monkeypatch):
    db = DatabaseManager(temp_db_path)
    db.execute_non_query("INSERT INTO properties(apn, jurisdiction) VALUES ('001-02-003','Cupertino')")
    assert addresses.candidates(db) == {}
    assert addresses.normalize("00102003") == "001 02 003"
    features = []
    monkeypatch.setattr(addresses, "fetch", lambda client, batch: features)
    prop = lambda: db.execute_query("SELECT address FROM properties")[0]["address"]
    assert addresses.refresh(db) == {"Unmatched": 1}
    for number in (10, 10, 12):
        features.append({"attributes": {"APN_SPACE": "001 02 003", "ADDRESS": f"{number} A & B DR"},
                         "geometry": {"x": -122, "y": 37}})
        addresses.refresh(db)
        if number == 10:
            assert prop().startswith("10 A & B")
    assert prop() is None
    lookup = addresses.candidates(db)
    assert len(lookup[1]) == 2
    filtered = addresses.enrich([{"property_id": 1}], lookup, "a & b", "Multiple")
    assert len(filtered) == 1 and "Maps" not in filtered[0]
    assert addresses.enrich(filtered, lookup, "unknown") == []
    urls = addresses.links(lookup[1][0])
    assert parse_qs(urlparse(urls["Maps"]).query)["query"] == ["10 A & B DR, Cupertino, CA"]
    assert parse_qs(urlparse(urls["Street View"]).query)["viewpoint"] == ["37,-122"]
    for site in ("Zillow", "Redfin"):
        assert f"site:{site.lower()}.com" in parse_qs(urlparse(urls[site]).query)["q"][0]
    def fail(client, batch):
        raise ValueError("bad response")
    monkeypatch.setattr(addresses, "fetch", fail)
    with pytest.raises(ValueError):
        addresses.refresh(db)
    assert addresses.candidates(db) == lookup
