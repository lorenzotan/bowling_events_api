LOCATION_PAYLOAD = {
    "name": "Cal Bowl",
    "address": "2500 E Carson St",
    "city": "Lakewood",
    "state": "CA",
    "zip": "90712",
}


def test_create_location(client):
    response = client.post("/api/v1/locations/", json=LOCATION_PAYLOAD)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] is not None
    assert data["name"] == LOCATION_PAYLOAD["name"]
    assert data["zip"] == LOCATION_PAYLOAD["zip"]


def test_read_locations_empty(client):
    response = client.get("/api/v1/locations/")

    assert response.status_code == 200
    assert response.json() == []


def test_read_locations_returns_created(client):
    client.post("/api/v1/locations/", json=LOCATION_PAYLOAD)

    response = client.get("/api/v1/locations/")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == LOCATION_PAYLOAD["name"]


def test_create_location_missing_field_is_rejected(client):
    payload = {k: v for k, v in LOCATION_PAYLOAD.items() if k != "zip"}

    response = client.post("/api/v1/locations/", json=payload)

    assert response.status_code == 422


def test_create_location_geocodes_its_address(client, geocoded):
    data = client.post("/api/v1/locations/", json=LOCATION_PAYLOAD).json()

    assert geocoded == ["Cal Bowl"]
    assert (data["latitude"], data["longitude"]) == (33.8303, -118.1386)


def test_create_location_with_coordinates_skips_geocoding(client, geocoded):
    payload = {**LOCATION_PAYLOAD, "latitude": 34.0, "longitude": -118.0}

    data = client.post("/api/v1/locations/", json=payload).json()

    assert geocoded == []
    assert data["latitude"] == 34.0


def test_create_location_that_cannot_be_geocoded(client, geocoded):
    geocoded.failing.add("Cal Bowl")

    data = client.post("/api/v1/locations/", json=LOCATION_PAYLOAD).json()

    assert data["latitude"] is None
    assert data["longitude"] is None


def test_read_locations_missing_coordinates(client, geocoded):
    geocoded.failing.add("Nowhere Lanes")
    client.post("/api/v1/locations/", json=LOCATION_PAYLOAD)
    client.post(
        "/api/v1/locations/",
        json={**LOCATION_PAYLOAD, "name": "Nowhere Lanes"},
    )

    response = client.get(
        "/api/v1/locations/", params={"missing_coordinates": "true"}
    )

    assert [loc["name"] for loc in response.json()] == ["Nowhere Lanes"]


def test_set_location_coordinates(client, geocoded):
    geocoded.failing.add("Cal Bowl")
    location_id = client.post(
        "/api/v1/locations/", json=LOCATION_PAYLOAD
    ).json()["id"]

    response = client.patch(
        f"/api/v1/locations/{location_id}",
        json={"latitude": 33.83, "longitude": -118.14},
    )

    assert response.status_code == 200
    assert response.json()["latitude"] == 33.83
    missing = client.get(
        "/api/v1/locations/", params={"missing_coordinates": "true"}
    ).json()
    assert missing == []


def test_set_coordinates_of_unknown_location_is_404(client):
    response = client.patch(
        "/api/v1/locations/999", json={"latitude": 1, "longitude": 2}
    )

    assert response.status_code == 404


def test_set_out_of_range_coordinates_is_rejected(client):
    location_id = client.post(
        "/api/v1/locations/", json=LOCATION_PAYLOAD
    ).json()["id"]

    response = client.patch(
        f"/api/v1/locations/{location_id}",
        json={"latitude": 91, "longitude": 0},
    )

    assert response.status_code == 422
