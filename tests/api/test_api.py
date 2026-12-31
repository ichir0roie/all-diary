"""API(`gui/api/app.py`)。エンドポイントごとに、なるべく多くの値を渡す一件を通す。"""
import base64
from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from data_access_logic.constants import EMBEDDING_MODEL, JST
from gui.api.app import app
from tests.legacy_files import LEGACY, OLD_ME, OLD_OTHER


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def as_user(user_id: str) -> dict[str, str]:
    """画面の route handler が、確かめた Cognito のユーザーの sub を入れて流す見出し。"""
    return {"x-diary-user": user_id}


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"dialect": "postgresql"}


def test_user_required(client):
    response = client.get("/api/diaries")

    assert response.status_code == 401


def test_list_diaries(client, book):
    response = client.get("/api/diaries", params={"start_date": "2024-07-01", "end_date": "2024-07-02"},
                          headers=as_user(book.user_id))

    assert response.status_code == 200
    assert [diary["id"] for diary in response.json()] == book.diary_ids[:2]


def test_list_diaries_in_spans(client, book):
    response = client.post("/api/diaries/spans", json={"spans": [{"start_date": "2024-07-03", "end_date": "2024-07-03"},
                                                                 {"start_date": "2024-07-01", "end_date": "2024-07-02"}]},
                           headers=as_user(book.user_id))

    assert response.status_code == 200
    assert [[diary["id"] for diary in span["diaries"]] for span in response.json()] == [
        book.diary_ids[2:], book.diary_ids[:2]]


def test_list_diaries_in_too_many_spans(client, book):
    response = client.post("/api/diaries/spans", json={"spans": [{"start_date": "2024-07-01", "end_date": "2024-07-01"}] * 101},
                           headers=as_user(book.user_id))

    assert response.status_code == 400


def test_read_diary(client, book):
    response = client.get(f"/api/diaries/{book.diary_ids[1]}", headers=as_user(book.user_id))

    assert response.status_code == 200
    assert [comment["id"] for comment in response.json()["comments"]] == [book.comment_id]


def test_read_other_users_diary(client, book):
    response = client.get(f"/api/diaries/{book.other_diary_id}", headers=as_user(book.user_id))

    assert response.status_code == 404


def test_commit_diary(client, book):
    response = client.post("/api/diaries", json={"text": "API から書く", "time": "2024-07-06T07:00:00+09:00"},
                           headers=as_user(book.user_id))

    assert response.status_code == 201
    assert (response.json()["text"], response.json()["time"]) == ("API から書く", "2024-07-06T07:00:00+09:00")


def test_commit_diary_unknown_field(client, book):
    response = client.post("/api/diaries", json={"text": "欄が多い", "user_id": book.other_user_id},
                           headers=as_user(book.user_id))

    assert response.status_code == 422


def test_comments(client, book):
    created = client.post("/api/comments", json={"diary_id": book.diary_ids[2], "text": "API からのコメント"},
                          headers=as_user(book.user_id))
    listed = client.get(f"/api/diaries/{book.diary_ids[2]}/comments", headers=as_user(book.user_id))
    read = client.get(f"/api/comments/{created.json()['id']}", headers=as_user(book.user_id))

    assert created.status_code == 201
    assert [comment["text"] for comment in listed.json()] == ["API からのコメント"]
    assert read.json() == created.json()


def test_comment_to_other_users_diary(client, book):
    response = client.post("/api/comments", json={"diary_id": book.other_diary_id, "text": "書けない"},
                           headers=as_user(book.user_id))

    assert response.status_code == 404


def test_update_and_delete_diary(client, book):
    updated = client.patch(f"/api/diaries/{book.diary_ids[1]}", json={"text": "書き直した"}, headers=as_user(book.user_id))
    deleted = client.delete(f"/api/diaries/{book.diary_ids[1]}", headers=as_user(book.user_id))
    read = client.get(f"/api/diaries/{book.diary_ids[1]}", headers=as_user(book.user_id))

    assert (updated.status_code, updated.json()["text"]) == (200, "書き直した")
    assert deleted.json() == {"id": book.diary_ids[1], "comments": 1}
    assert read.status_code == 404


def test_delete_other_users_diary(client, book):
    response = client.delete(f"/api/diaries/{book.other_diary_id}", headers=as_user(book.user_id))

    assert response.status_code == 404


def test_update_and_delete_comment(client, book):
    updated = client.patch(f"/api/comments/{book.comment_id}", json={"text": "書き直した"}, headers=as_user(book.user_id))
    deleted = client.delete(f"/api/comments/{book.comment_id}", headers=as_user(book.user_id))

    assert (updated.status_code, updated.json()["text"]) == (200, "書き直した")
    assert deleted.json() == {"id": book.comment_id, "diary_id": book.diary_ids[1]}
    assert client.get(f"/api/comments/{book.comment_id}", headers=as_user(book.user_id)).status_code == 404


def test_future_diaries(client, book):
    deliver_on = (datetime.now(JST) + timedelta(days=3)).date().isoformat()

    sent = client.post("/api/future-diaries", json={"text": "三日後へ", "deliver_on": deliver_on}, headers=as_user(book.user_id))
    listed = client.get("/api/future-diaries", headers=as_user(book.user_id))
    read = client.get(f"/api/diaries/{sent.json()['id']}", headers=as_user(book.user_id))

    assert sent.status_code == 201
    assert listed.json() == [sent.json()]
    assert read.status_code == 404


def test_future_diary_to_past(client, book):
    response = client.post("/api/future-diaries", json={"text": "過去へは送れない", "deliver_on": "2020-01-01"},
                           headers=as_user(book.user_id))

    assert response.status_code == 400


def test_db_error_does_not_log_text(client, book, caplog):
    # NUL は PostgreSQL の文字列に入らないので、db に渡すところではじかれる
    response = client.post("/api/diaries", json={"text": "漏らしてはいけない本文\x00"}, headers=as_user(book.user_id))

    assert response.status_code == 500
    assert "db がはじいた" in caplog.text
    assert "漏らしてはいけない本文" not in caplog.text + response.text


def test_nearby_diaries(client, book):
    response = client.get("/api/diaries/nearby", params={"day": "2025-07-02"}, headers=as_user(book.user_id))

    assert response.status_code == 200
    assert [(year["day"], [near["diary"]["id"] for near in year["diaries"]]) for year in response.json()] == [
        ("2025-07-02", []), ("2024-07-02", book.diary_ids), ("2023-07-02", [])]


def test_on_this_day(client, book):
    response = client.get("/api/on-this-day", params={"day": "2025-07-02", "around_days": 1}, headers=as_user(book.user_id))

    assert response.status_code == 200
    assert [(year["year"], len(year["diaries"])) for year in response.json()] == [(2025, 0), (2024, 3)]


def test_on_this_day_too_wide(client, book):
    response = client.get("/api/on-this-day", params={"day": "2025-07-02", "around_days": 100}, headers=as_user(book.user_id))

    assert response.status_code == 400


def test_diary_counts(client, book):
    response = client.get("/api/diary-counts", params={"end_date": "2024-07-02"}, headers=as_user(book.user_id))

    assert [(day["day"], day["diaries"]) for day in response.json()] == [("2024-07-01", 1), ("2024-07-02", 1)]


def test_search_diaries(client, book):
    response = client.post("/api/diaries/search", json={"words": "日記 コメント", "start_date": "2024-07-01", "end_date": "2024-07-31",
                                                        "limit": 10}, headers=as_user(book.user_id))
    reversed_days = client.post("/api/diaries/search", json={"words": "日記", "start_date": "2024-07-02", "end_date": "2024-07-01"},
                                headers=as_user(book.user_id))

    assert response.status_code == 200
    assert (response.json()["total"], [diary["id"] for diary in response.json()["diaries"]]) == (1, [book.diary_ids[1]])
    assert reversed_days.status_code == 400


def test_habit(client, book):
    response = client.get("/api/habit", headers=as_user(book.user_id))

    assert response.status_code == 200
    assert response.json()["longest"] == {"days": 3, "start_date": "2024-07-01", "end_date": "2024-07-03"}


def test_reminders(client, book, monkeypatch):
    reminder = {"endpoint": f"https://fcm.googleapis.com/fcm/send/{book.user_id}", "remind_at": "21:00",
                "p256dh": base64.urlsafe_b64encode(bytes(65)).decode(), "auth": base64.urlsafe_b64encode(bytes(16)).decode()}
    user = as_user(book.user_id)

    added = client.put("/api/reminders", json=reminder, headers=user)
    not_set_up = client.get("/api/reminders", headers=user)
    monkeypatch.setattr("gui.api.app._PUSH_PUBLIC_KEY", "public")
    listed = client.get("/api/reminders", headers=user)
    claimed = client.post("/internal/reminders/claim")
    deleted = client.delete(f"/api/reminders/{added.json()['id']}", headers=user)

    assert added.status_code == 200
    assert not_set_up.json() == {"public_key": None, "reminders": []}
    assert listed.json() == {"public_key": "public", "reminders": [added.json()]}
    assert claimed.status_code == 200
    assert deleted.json() == {"reminders": 1}


def test_embeddings(client, book):
    user = as_user(book.user_id)
    stale = client.post("/api/embeddings/stale", headers=user).json()
    near, far = [1.0, *[0.0] * 1023], [0.0, *[0.0] * 1022, 1.0]
    vectors = {book.diary_ids[0]: near, book.diary_ids[1]: near, book.diary_ids[2]: far}
    body = {"model": EMBEDDING_MODEL, "embeddings": [
        {"diary_id": diary["diary_id"], "source_hash": diary["source_hash"], "embedding": vectors[diary["diary_id"]]}
        for diary in stale["diaries"]]}

    stored = client.put("/api/embeddings", json=body, headers=user)
    short = client.put("/api/embeddings", json={"model": EMBEDDING_MODEL, "embeddings": [
        {"diary_id": book.diary_ids[0], "source_hash": "", "embedding": [1.0]}]}, headers=user)
    similar = client.get(f"/api/diaries/{book.diary_ids[0]}/similar", headers=user)
    limited = client.get(f"/api/diaries/{book.diary_ids[0]}/similar", params={"limit": 0}, headers=user)
    other = client.get(f"/api/diaries/{book.other_diary_id}/similar", headers=user)
    found = client.post("/api/embeddings/search", json={"model": EMBEDDING_MODEL, "embedding": far, "letters": 5}, headers=user)
    other_model = client.post("/api/embeddings/search", json={"model": "other", "embedding": far, "letters": 5}, headers=user)

    assert (stale["total"], stored.json()) == (3, {"stored": 3})
    assert client.post("/api/embeddings/stale", headers=user).json() == {"total": 0, "diaries": []}
    assert [diary["diary"]["id"] for diary in similar.json()] == [book.diary_ids[1]]
    assert [diary["diary"]["id"] for diary in found.json()] == [book.diary_ids[2]]
    assert (short.status_code, limited.status_code, other.status_code, other_model.status_code) == (422, 422, 404, 400)


def test_csv(client, book):
    exported = client.get("/api/csv/diary", headers=as_user(book.user_id))
    imported = client.post("/api/csv/diary", json={"text": exported.text}, headers=as_user(book.other_user_id))

    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert exported.headers["content-disposition"] == 'attachment; filename="diary.csv"'
    # 別の人にも 7 月 2 日 21 時の日記があるが、本文が違うので足す
    assert imported.json() == {"added": 3, "skipped": 0}


def test_csv_unknown_kind(client, book):
    response = client.get("/api/csv/episode", headers=as_user(book.user_id))

    assert response.status_code == 422


def test_legacy_db(client, book):
    file_headers = {**as_user(book.user_id), "content-type": "application/octet-stream"}
    summary = client.post("/api/legacy-db/summary", content=LEGACY, headers=file_headers)
    imported = client.post("/api/legacy-db/import", params={"source_user_id": OLD_ME}, content=LEGACY, headers=file_headers)

    assert summary.status_code == 200
    assert [user["user_id"] for user in summary.json()["users"]] == [OLD_ME, OLD_OTHER]
    assert imported.json() == {"diaries": {"added": 3, "skipped": 0}, "comments": {"added": 3, "skipped": 0}}


def test_legacy_db_not_sqlite(client, book):
    response = client.post("/api/legacy-db/summary", content=b"not a db",
                           headers={**as_user(book.user_id), "content-type": "application/octet-stream"})

    assert response.status_code == 400


def test_tags(client, book):
    created = client.post("/api/tags", json={"name": "旅行"}, headers=as_user(book.user_id))
    tag = created.json()
    tagged_diary = client.put(f"/api/diaries/{book.diary_ids[1]}/tag", json={"tag_id": tag["id"]},
                              headers=as_user(book.user_id))
    tagged_comment = client.put(f"/api/comments/{book.comment_id}/tag", json={"tag_id": tag["id"]},
                                headers=as_user(book.user_id))
    renamed = client.patch(f"/api/tags/{tag['id']}", json={"name": "旅"}, headers=as_user(book.user_id))
    listed = client.get("/api/tags", headers=as_user(book.user_id))
    tagged_diaries = client.get("/api/diaries/tagged", params={"tag_id": [tag["id"]]}, headers=as_user(book.user_id))

    assert created.status_code == 201
    assert (tagged_diary.status_code, tagged_diary.json()["tag"]) == (200, tag)
    assert (tagged_comment.status_code, tagged_comment.json()["tag"]) == (200, tag)
    assert renamed.json() == {"id": tag["id"], "name": "旅"}
    assert listed.json() == [{"tag": {"id": tag["id"], "name": "旅"}, "diaries": 1, "comments": 1}]
    assert [diary["id"] for diary in tagged_diaries.json()] == [book.diary_ids[1]]

    deleted = client.delete(f"/api/tags/{tag['id']}", headers=as_user(book.user_id))
    diary = client.get(f"/api/diaries/{book.diary_ids[1]}", headers=as_user(book.user_id)).json()

    assert deleted.json() == {"id": tag["id"], "diaries": 1, "comments": 1}
    assert (diary["tag"], diary["comments"][0]["tag"]) == (None, None)


def test_taken_tag_name(client, book):
    client.post("/api/tags", json={"name": "旅行"}, headers=as_user(book.user_id))
    response = client.post("/api/tags", json={"name": "旅行"}, headers=as_user(book.user_id))

    assert response.status_code == 400


def test_other_users_tag(client, book):
    tag = client.post("/api/tags", json={"name": "旅行"}, headers=as_user(book.other_user_id)).json()

    tagged = client.put(f"/api/diaries/{book.diary_ids[0]}/tag", json={"tag_id": tag["id"]}, headers=as_user(book.user_id))
    deleted = client.delete(f"/api/tags/{tag['id']}", headers=as_user(book.user_id))
    diaries = client.get("/api/diaries/tagged", params={"tag_id": [tag["id"]]}, headers=as_user(book.user_id))
    no_tag = client.get("/api/diaries/tagged", headers=as_user(book.user_id))

    assert (tagged.status_code, deleted.status_code, diaries.status_code) == (404, 404, 404)
    assert no_tag.status_code == 422
