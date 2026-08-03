def _create_portfolio(client, headers, **overrides):
    payload = {"name": "Test Portfolio", "base_currency": "USD"}
    payload.update(overrides)
    resp = client.post("/api/v1/portfolios", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_create_and_get_portfolio(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    resp = fake_provider_client.get(f"/api/v1/portfolios/{portfolio['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Test Portfolio"


def test_list_portfolios_shows_position_count(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "10", "currency": "USD"},
        headers=auth_headers,
    )
    resp = fake_provider_client.get("/api/v1/portfolios", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert any(p["id"] == portfolio["id"] and p["position_count"] == 1 for p in items)


def test_duplicate_position_rejected(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    first = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "10", "currency": "USD"},
        headers=auth_headers,
    )
    assert first.status_code == 201
    second = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "5", "currency": "USD"},
        headers=auth_headers,
    )
    assert second.status_code == 409


def test_short_position_rejected_when_not_permitted(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers, allow_short_positions=False)
    resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "-10", "currency": "USD"},
        headers=auth_headers,
    )
    assert resp.status_code == 422


def test_short_position_allowed_when_permitted(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers, allow_short_positions=True)
    resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "-10", "currency": "USD"},
        headers=auth_headers,
    )
    assert resp.status_code == 201


def test_unknown_ticker_rejected(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "NOTAREALTICKER", "quantity": "10", "currency": "USD"},
        headers=auth_headers,
    )
    assert resp.status_code == 404


def test_update_delete_position(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    created = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "10", "currency": "USD"},
        headers=auth_headers,
    ).json()

    updated = fake_provider_client.patch(
        f"/api/v1/positions/{created['id']}", json={"quantity": "20"}, headers=auth_headers
    )
    assert updated.status_code == 200
    assert float(updated.json()["quantity"]) == 20

    deleted = fake_provider_client.delete(
        f"/api/v1/positions/{created['id']}", headers=auth_headers
    )
    assert deleted.status_code == 204

    remaining = fake_provider_client.get(
        f"/api/v1/portfolios/{portfolio['id']}/positions", headers=auth_headers
    )
    assert remaining.json() == []


def test_csv_import_valid_and_invalid_rows(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    csv_content = "symbol,quantity,currency\nAAPL,10,USD\nMSFT,5,USD\nNOTAREALTICKER,1,USD\n"
    resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions/import-csv",
        files={"file": ("positions.csv", csv_content, "text/csv")},
        headers=auth_headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["imported_count"] == 2
    assert body["skipped_count"] == 1
    assert len(body["errors"]) == 1


def test_portfolio_duplicate_and_archive(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/positions",
        json={"symbol": "AAPL", "quantity": "10", "currency": "USD"},
        headers=auth_headers,
    )

    dup_resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/duplicate?new_name=Cloned",
        headers=auth_headers,
    )
    assert dup_resp.status_code == 201
    clone_id = dup_resp.json()["id"]
    clone_positions = fake_provider_client.get(
        f"/api/v1/portfolios/{clone_id}/positions", headers=auth_headers
    )
    assert len(clone_positions.json()) == 1

    archive_resp = fake_provider_client.post(
        f"/api/v1/portfolios/{portfolio['id']}/archive", headers=auth_headers
    )
    assert archive_resp.status_code == 200
    assert archive_resp.json()["status"] == "archived"


def test_portfolio_versions_increment_on_update(fake_provider_client, auth_headers):
    portfolio = _create_portfolio(fake_provider_client, auth_headers)
    fake_provider_client.patch(
        f"/api/v1/portfolios/{portfolio['id']}", json={"name": "Renamed"}, headers=auth_headers
    )
    versions_resp = fake_provider_client.get(
        f"/api/v1/portfolios/{portfolio['id']}/versions", headers=auth_headers
    )
    assert versions_resp.status_code == 200
    version_numbers = [v["version_number"] for v in versions_resp.json()]
    assert version_numbers == sorted(version_numbers)
    assert len(version_numbers) >= 2


def test_instrument_search(fake_provider_client, auth_headers):
    resp = fake_provider_client.get("/api/v1/instruments/search?q=AAPL", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["results"][0]["symbol"] == "AAPL"
