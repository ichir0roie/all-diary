"""日記の埋め込みの作り直しと、意味の近さで探す入口。ベクトルは、向きの分かる短い成分だけを入れた作り物を使う。"""
from datetime import date, datetime, timedelta

import pytest

from data_access_logic.constants import EMBEDDING_MODEL, JST
from data_access_logic.diary.delete_diary import DeleteDiary
from data_access_logic.diary.form import (DiaryUpdateForm, EmbeddingForm, EmbeddingsForm, FutureDiaryCreateForm,
                                          VectorSearchForm)
from data_access_logic.diary.list_nearby_diaries import ListNearbyDiaries
from data_access_logic.diary.list_similar_diaries import ListSimilarDiaries
from data_access_logic.diary.list_stale_embeddings import ListStaleEmbeddings
from data_access_logic.diary.record import StoredEmbeddings
from data_access_logic.diary.search_diaries_by_vector import SearchDiariesByVector
from data_access_logic.diary.send_future_diary import SendFutureDiary
from data_access_logic.diary.store_embeddings import StoreEmbeddings
from data_access_logic.diary.update_diary import UpdateDiary
from data_access_logic.entrypoint import UnknownRecordError
from db.schema import EMBEDDING_DIMENSIONS, Diary, DiaryEmbedding, user_session


def vector(*head: float) -> list[float]:
    return [*head, *[0.0] * (EMBEDDING_DIMENSIONS - len(head))]


def store(user_id: str, vectors: dict[int, list[float]]) -> StoredEmbeddings:
    """`vectors` の日記に、今の本文から作ったことにしてベクトルを書く。"""
    with user_session(user_id) as s:
        stale = ListStaleEmbeddings(user_id, limit=1000).execute(s)
    hashes = {diary.diary_id: diary.source_hash for diary in stale.diaries}
    entrypoint = StoreEmbeddings(user_id, EmbeddingsForm(model=EMBEDDING_MODEL, embeddings=[
        EmbeddingForm(diary_id=diary_id, source_hash=hashes.get(diary_id, ""), embedding=embedding)
        for diary_id, embedding in vectors.items()]))
    with user_session(user_id) as s, s.begin():
        return entrypoint.execute(s)


def add_diaries(user_id: str, times: list[datetime]) -> list[int]:
    with user_session(user_id) as s:
        rows = [Diary(user_id=user_id, time=time, text=f"{number} 件目") for number, time in enumerate(times)]
        s.add_all(rows)
        s.commit()
        return [row.id for row in rows]


def test_stale_embeddings(shown, book):
    SendFutureDiary(book.user_id, FutureDiaryCreateForm(
        text="封をした日記", deliver_on=(datetime.now(JST) + timedelta(days=10)).date())).run()

    stale = shown(ListStaleEmbeddings(book.user_id, limit=2))

    # 封をした日記は数にも出さない
    assert stale["total"] == 3
    assert [diary["diary_id"] for diary in stale["diaries"]] == [book.diary_ids[2], book.diary_ids[1]]
    assert store(book.user_id, {diary_id: vector(1) for diary_id in book.diary_ids}).stored == 3
    assert shown(ListStaleEmbeddings(book.user_id)) == {"total": 0, "diaries": []}


def test_updated_diary_is_stale_until_stored_again(shown, book):
    store(book.user_id, {diary_id: vector(1) for diary_id in book.diary_ids})
    UpdateDiary(book.user_id, book.diary_ids[0], DiaryUpdateForm(text="書き直した日記")).run()

    stale = shown(ListStaleEmbeddings(book.user_id))

    assert [(diary["diary_id"], diary["text"]) for diary in stale["diaries"]] == [(book.diary_ids[0], "書き直した日記")]
    store(book.user_id, {book.diary_ids[0]: vector(0, 1)})
    assert shown(ListStaleEmbeddings(book.user_id))["total"] == 0
    with user_session(book.user_id) as s:
        rows = s.query(DiaryEmbedding).filter_by(diary_id=book.diary_ids[0]).all()
        assert [row.embedding for row in rows] == [vector(0, 1)]


def test_store_skips_other_users_and_deleted_diaries(book):
    DeleteDiary(book.user_id, book.diary_ids[0]).run()

    result = store(book.user_id, {book.diary_ids[0]: vector(1), book.other_diary_id: vector(1), book.diary_ids[1]: vector(1)})

    assert result.stored == 1


def test_delete_diary_with_embedding(shown, book):
    store(book.user_id, {book.diary_ids[1]: vector(1)})

    shown(DeleteDiary(book.user_id, book.diary_ids[1]))

    with user_session(book.user_id) as s:
        assert s.query(DiaryEmbedding).filter_by(diary_id=book.diary_ids[1]).count() == 0


def test_other_model_is_refused(book):
    with pytest.raises(ValueError):
        StoreEmbeddings(book.user_id, EmbeddingsForm(model="other", embeddings=[])).run()
    with pytest.raises(ValueError):
        SearchDiariesByVector(book.user_id, VectorSearchForm(model="other", embedding=vector(1), letters=5)).run()


def test_list_similar_diaries(shown, book):
    first, second, third = book.diary_ids
    store(book.user_id, {first: vector(1), second: vector(1, 1), third: vector(0, 0, 1)})
    store(book.other_user_id, {book.other_diary_id: vector(1)})

    result = shown(ListSimilarDiaries(book.user_id, first))

    # 元の日記・他の人の日記・遠い日記は出さない
    assert [(diary["diary"]["id"], diary["score"]) for diary in result] == [(second, 0.707)]
    assert result[0]["diary"]["comments"][0]["id"] == book.comment_id


def test_similar_to_diary_without_embedding(shown, book):
    store(book.user_id, {book.diary_ids[1]: vector(1)})

    assert shown(ListSimilarDiaries(book.user_id, book.diary_ids[0])) == []


def test_similar_to_unreadable_diary(shown, book):
    sealed = shown(SendFutureDiary(book.user_id, FutureDiaryCreateForm(
        text="封をした日記", deliver_on=(datetime.now(JST) + timedelta(days=10)).date())))

    for diary_id in (book.other_diary_id, sealed["id"]):
        with pytest.raises(UnknownRecordError):
            ListSimilarDiaries(book.user_id, diary_id).run()


def test_search_by_vector(shown, book):
    first, second, third = book.diary_ids
    store(book.user_id, {first: vector(1), second: vector(1, 1), third: vector(0, 0, 1)})

    result = shown(SearchDiariesByVector(book.user_id, VectorSearchForm(
        model=EMBEDDING_MODEL, embedding=vector(0.9, 0.1), letters=5)))

    assert [diary["diary"]["id"] for diary in result] == [first, second]


def test_common_direction_is_ignored(shown, book):
    # どの日記も同じ向きを大きく持つ。それだけで比べるとどれも「似ている」になる
    ids = add_diaries(book.user_id, [datetime(2022, 1, day, 21, tzinfo=JST) for day in range(1, 25)])
    store(book.user_id, {id_: vector(3, *[float(number // 2 == topic) for topic in range(12)]) for number, id_ in enumerate(ids)})

    result = shown(ListSimilarDiaries(book.user_id, ids[0]))

    assert [diary["diary"]["id"] for diary in result] == [ids[1]]


def test_shortness_is_ignored(shown, book):
    # 先頭の成分が短さ、次が長さ、残りが話題。ひとつの平均を引くだけでは、話題より短さの同じ日記が近い
    ids = add_diaries(book.user_id, [datetime(2022, 1 + number // 25, 1 + number % 25, tzinfo=JST) for number in range(48)])
    with user_session(book.user_id) as s, s.begin():
        for diary in s.query(Diary).filter(Diary.id.in_(ids[24:])):
            diary.text = "十二文字より長い、ふつうの日記"
    topics = [[float(number % 24 == topic) for topic in range(24)] for number in range(48)]
    store(book.user_id, {id_: vector(*((3, 0) if number < 24 else (0, 3)), *topics[number]) for number, id_ in enumerate(ids)})

    similar = shown(ListSimilarDiaries(book.user_id, ids[0]))
    found = shown(SearchDiariesByVector(book.user_id, VectorSearchForm(
        model=EMBEDDING_MODEL, embedding=vector(3, 0, *topics[0]), letters=2)))

    assert [diary["diary"]["id"] for diary in similar] == [ids[24]]
    assert {diary["diary"]["id"] for diary in found} == {ids[0], ids[24]}


def test_identical_embeddings(shown, book):
    # 平均を引くと長さが 0 になり、近さが決まらない(NaN)。JSON にできない値を返さず、似たものが無いとする
    ids = add_diaries(book.user_id, [datetime(2022, 1, day, 21, tzinfo=JST) for day in range(1, 25)])
    store(book.user_id, {id_: vector(1) for id_ in ids})

    assert shown(ListSimilarDiaries(book.user_id, ids[0])) == []


def test_nearby_diaries_have_similar_one(shown, book):
    first, second, third = book.diary_ids
    # 表は 3 年分なので、2010 年の日記は表に出ない
    old_near, old_far = add_diaries(book.user_id, [datetime(2010, 1, 1, tzinfo=JST), datetime(2010, 1, 2, tzinfo=JST)])
    store(book.user_id, {first: vector(1), second: vector(1), third: vector(0, 0, 1),
                         old_near: vector(1, 0.5), old_far: vector(0, 1)})

    years = shown(ListNearbyDiaries(book.user_id, date(2024, 7, 2)))

    similar = [near["similar"] and near["similar"]["id"] for near in years[0]["diaries"]]
    # 一日目と二日目は同じ向きだが、どちらも表に出ているので互いには添えない
    assert similar == [old_near, old_near, None]
    assert years[0]["diaries"][0]["similar"] == {"id": old_near, "time": "2010-01-01T00:00:00+09:00", "text": "0 件目"}
