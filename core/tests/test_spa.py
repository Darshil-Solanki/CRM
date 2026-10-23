import pytest
from django.test import Client


@pytest.fixture
def dist(settings, tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<!doctype html><title>app</title>")
    (folder / "assets" / "app-abc123.js").write_text("console.log(1)")
    settings.SPA_DIST = folder
    return folder


def test_index_is_served_without_login(dist):
    response = Client().get("/app/")
    assert response.status_code == 200
    assert b"<title>app</title>" in b"".join(response.streaming_content)


def test_hashed_assets_are_served_with_long_cache(dist):
    response = Client().get("/app/assets/app-abc123.js")
    assert response.status_code == 200
    assert "immutable" in response["Cache-Control"]


def test_unknown_routes_fall_back_to_index_for_the_client_router(dist):
    response = Client().get("/app/customers/42")
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-cache"


def test_paths_outside_the_build_folder_are_never_served(dist, tmp_path):
    (tmp_path / "secret.txt").write_text("do not serve")
    response = Client().get("/app/../secret.txt")
    body = b"".join(response.streaming_content) if response.streaming else response.content
    assert b"do not serve" not in body


def test_missing_build_gives_a_clear_message(settings, tmp_path):
    settings.SPA_DIST = tmp_path / "nowhere"
    response = Client().get("/app/")
    assert response.status_code == 503
    assert b"npm run build" in response.content


def test_health_check_is_public_and_cheap():
    response = Client().get("/healthz/")
    assert response.status_code == 200
    assert response.content == b"ok"
