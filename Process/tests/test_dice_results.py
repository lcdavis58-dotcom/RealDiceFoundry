import pytest
from Process.app import create_app

@pytest.fixture
def client():
    app = create_app()
    app.config['TESTING'] = True

    with app.test_client() as client:
        yield client


def test_valid_input(client):
    payload = {
        "0": {"dX": 10, "count": 3, "damage_type": "A"}
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 200

    data = response.get_json()

    assert "0" in data
    assert data["0"]["damage_type"] == "A"
    assert len(data["0"]["values"]) == 3

    for val in data["0"]["values"]:
        assert 1 <= val <= 10


def test_multiple_entries(client):
    payload = {
        "0": {"dX": 10, "count": 2, "damage_type": "A"},
        "1": {"dX": 6, "count": 1, "damage_type": "B"}
    }

    response = client.post('/dice/generate', json=payload)
    data = response.get_json()

    assert response.status_code == 200
    assert len(data["0"]["values"]) == 2
    assert len(data["1"]["values"]) == 1


def test_invalid_missing_field(client):
    payload = {
        "0": {"dX": 10, "damage_type": "A"}  # missing count
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_invalid_types(client):
    payload = {
        "0": {"dX": "bad", "count": 3, "damage_type": "A"}
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_negative_values(client):
    payload = {
        "0": {"dX": -1, "count": 3, "damage_type": "A"}
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_not_a_dice(client):
    payload = {
        "0": {"dX": 5, "count": 4, "damage_type": "Piercing"}
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_count_too_high(client):
    payload = {
        "0": {"dX": 20, "count": 21, "damage_type": "Piercing"}
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_too_many_requests(client):
    payload = {
        str(i): {"dX": 20, "count": 1, "damage_type": "Piercing"}
        for i in range(21)
    }

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data


def test_zero_count(client):
    payload = {
        "0": {"dX": 10, "count": 0, "damage_type": "A"}
    }

    response = client.post('/dice/generate', json=payload)
    data = response.get_json()

    assert response.status_code == 200
    assert data["0"]["values"] == []


def test_non_dict_input(client):
    payload = ["not", "a", "dict"]

    response = client.post('/dice/generate', json=payload)

    assert response.status_code == 400
    data = response.get_json()

    assert data["error"] == "Invalid request"
    assert "details" in data