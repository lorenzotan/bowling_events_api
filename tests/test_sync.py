CAL_BOWL = {
    "name": "Cal Bowl",
    "address": "2500 E Carson St",
    "city": "Lakewood",
    "state": "CA",
    "zip": "90712",
}


def make_event(source_id="a", **overrides):
    """Build one scraped event for a sync request."""
    return {
        "source_id": source_id,
        "name": f"League {source_id}",
        "category": "league",
        "start_date": "2026-09-14",
        "game_day": "Monday",
        "game_time": "18:30:00",
        "location": CAL_BOWL,
        **overrides,
    }


def sync(client, events, source="calbowl"):
    response = client.put(f"/api/v1/sync/{source}", json={"events": events})
    assert response.status_code == 200
    return response.json()


def all_events(client):
    params = {"include_inactive": "true"}
    return client.get("/api/v1/events/", params=params).json()


def test_sync_creates_events_and_location(client):
    result = sync(client, [make_event("a"), make_event("b")])

    assert result == {
        "created": 2,
        "updated": 0,
        "deactivated": 0,
        "locations_created": 1,
        "missing_coordinates": [],
    }
    events = client.get("/api/v1/events/").json()
    assert {e["name"] for e in events} == {"League a", "League b"}
    assert events[0]["location"]["name"] == "Cal Bowl"


def test_resync_updates_instead_of_duplicating(client):
    sync(client, [make_event("a")])

    result = sync(client, [make_event("a", name="Renamed")])

    assert result["created"] == 0
    assert result["updated"] == 1
    events = all_events(client)
    assert len(events) == 1
    assert events[0]["name"] == "Renamed"


def test_sync_stores_event_details(client):
    details = {
        "subcategory": "vegas",
        "description": "Season ends with a trip to Las Vegas.",
        "image_url": "https://example.com/league.jpg",
        "registration_url": "https://example.com/join",
    }
    sync(client, [make_event("a", **details)])

    sync(client, [make_event("a", **{**details, "subcategory": "senior"})])

    event = all_events(client)[0]
    assert event["subcategory"] == "senior"
    assert event["description"] == details["description"]
    assert event["image_url"] == details["image_url"]
    assert event["registration_url"] == details["registration_url"]


def test_missing_event_is_marked_inactive(client):
    sync(client, [make_event("a"), make_event("b")])

    result = sync(client, [make_event("a")])

    assert result["deactivated"] == 1
    listed = client.get("/api/v1/events/").json()
    assert [e["name"] for e in listed] == ["League a"]
    inactive = [e for e in all_events(client) if not e["is_active"]]
    assert [e["name"] for e in inactive] == ["League b"]


def test_event_that_returns_is_reactivated(client):
    sync(client, [make_event("a")])
    sync(client, [])

    sync(client, [make_event("a")])

    assert all_events(client)[0]["is_active"] is True


def test_other_sources_and_manual_events_are_untouched(client):
    client.post(
        "/api/v1/events/", json={"name": "Manual", "category": "league"}
    )
    sync(client, [make_event("a")], source="luckystrike")

    result = sync(client, [], source="calbowl")

    assert result["deactivated"] == 0
    assert all(e["is_active"] for e in all_events(client))


def test_sync_reuses_existing_location_by_name(client):
    location_id = client.post("/api/v1/locations/", json=CAL_BOWL).json()["id"]

    result = sync(client, [make_event("a")])

    assert result["locations_created"] == 0
    assert all_events(client)[0]["location_id"] == location_id


def test_sync_geocodes_new_locations(client):
    sync(client, [make_event("a")])

    location = client.get("/api/v1/locations/").json()[0]
    assert location["latitude"] == 33.8303
    assert location["longitude"] == -118.1386


def test_sync_reports_locations_that_cannot_be_geocoded(client, geocoded):
    geocoded.failing.add("Cal Bowl")

    result = sync(client, [make_event("a"), make_event("b")])

    assert [loc["name"] for loc in result["missing_coordinates"]] == [
        "Cal Bowl"
    ]
    assert client.get("/api/v1/events/").json()[0]["location"]["latitude"] is (
        None
    )


def test_sync_retries_geocoding_until_it_succeeds(client, geocoded):
    geocoded.failing.add("Cal Bowl")
    sync(client, [make_event("a")])
    geocoded.failing.clear()

    result = sync(client, [make_event("a")])

    assert result["missing_coordinates"] == []
    assert geocoded == ["Cal Bowl", "Cal Bowl"]


def test_sync_keeps_hand_set_coordinates(client, geocoded):
    geocoded.failing.add("Cal Bowl")
    sync(client, [make_event("a")])
    location_id = all_events(client)[0]["location_id"]
    client.patch(
        f"/api/v1/locations/{location_id}",
        json={"latitude": 33.8, "longitude": -118.1},
    )

    result = sync(client, [make_event("a")])

    assert result["missing_coordinates"] == []
    assert geocoded == ["Cal Bowl"]
