"""人ごとの行の、db の側の守り(`db/schema.py` の `ROW_POLICIES` と、`user_id` を含む外部キー)。

どのテストも、入口が `user_id` で絞り忘れた形の問い合わせを、わざとそのまま流す。"""
import base64
import uuid
from datetime import datetime, time

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError

from data_access_logic.constants import EMBEDDING_MODEL, JST
from data_access_logic.diary.list_diaries import ListDiaries
from data_access_logic.reminder.form import ReminderForm
from data_access_logic.reminder.set_reminder import SetReminder
from data_access_logic.tag.commit_tag import CommitTag
from data_access_logic.tag.form import TagCreateForm
from data_access_logic.tag.list_tags import ListTags
from data_access_logic.user.delete_user_rows import DeleteUserRows
from db.schema import (EMBEDDING_DIMENSIONS, Base, Comment, Diary, DiaryEmbedding, Reminder, Tag, all_reminders_session, engine,
                       get_env_session, user_session)

NOW = datetime(2024, 7, 5, 21, 0, tzinfo=JST)


@pytest.fixture
def filled(book):
    """どちらの人にも、どの表の行も一件以上ある。"""
    for user_id, diary_id in ((book.user_id, book.diary_ids[0]), (book.other_user_id, book.other_diary_id)):
        CommitTag(user_id, TagCreateForm(name="旅行")).run()
        SetReminder(user_id, ReminderForm(
            endpoint=f"https://fcm.googleapis.com/fcm/send/{uuid.uuid4()}", p256dh=base64.urlsafe_b64encode(bytes(65)).decode(),
            auth=base64.urlsafe_b64encode(bytes(16)).decode(), remind_at=time(21))).run()
        with user_session(user_id) as s, s.begin():
            s.add(Comment(user_id=user_id, diary_id=diary_id, time=NOW, text="コメント"))
            s.add(DiaryEmbedding(diary_id=diary_id, model=EMBEDDING_MODEL, source_hash="", embedding=[1.0] * EMBEDDING_DIMENSIONS))
    return book


def test_every_table_is_guarded():
    # 表を足してポリシーを忘れたら、ここで気付く
    with engine.connect() as conn:
        guarded = set(conn.scalars(text(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND rowsecurity"
            " AND tablename IN (SELECT tablename FROM pg_policies WHERE schemaname = 'public')")))

    assert guarded == set(Base.metadata.tables)


def test_only_own_rows_are_visible(filled):
    with user_session(filled.user_id) as s:
        for model in (Diary, Comment, Tag, Reminder):
            assert set(s.scalars(select(model.user_id))) == {filled.user_id}
        assert list(s.scalars(select(DiaryEmbedding.diary_id))) == [filled.diary_ids[0]]


def test_nothing_is_visible_without_user(filled):
    with get_env_session() as s:
        for model in (Diary, Comment, Tag, Reminder, DiaryEmbedding):
            assert s.scalar(select(func.count()).select_from(model)) == 0


def test_user_does_not_stay_on_pooled_connection(filled):
    with user_session(filled.user_id) as s:
        used = s.scalar(select(func.pg_backend_pid()))
        assert s.scalar(select(func.count()).select_from(Diary)) == 3
    with get_env_session() as s:
        assert s.scalar(select(func.pg_backend_pid())) == used
        assert s.scalar(select(func.count()).select_from(Diary)) == 0


def test_user_stays_after_commit(filled):
    with user_session(filled.user_id) as s:
        s.scalar(select(func.count()).select_from(Diary))
        s.commit()
        assert s.scalar(select(func.count()).select_from(Diary)) == 3


def test_other_users_rows_are_not_changed(filled):
    with user_session(filled.user_id) as s, s.begin():
        assert s.scalars(update(Diary).where(Diary.id == filled.other_diary_id).values(text="書き換え").returning(Diary.id)).all() == []
        assert s.scalars(delete(Tag).where(Tag.user_id == filled.other_user_id).returning(Tag.id)).all() == []

    assert [diary["text"] for diary in ListDiaries(filled.other_user_id).run()] == ["別の人の日記"]


def test_row_for_other_user_is_refused(filled):
    with user_session(filled.user_id) as s, pytest.raises(ProgrammingError, match="row-level security"):
        s.add(Diary(user_id=filled.other_user_id, time=NOW, text="なりすまし"))
        s.flush()


def test_comment_and_tag_across_users_are_refused(filled):
    [other_tag] = ListTags(filled.other_user_id).run()

    with user_session(filled.user_id) as s, pytest.raises(IntegrityError, match="comment_diary_id_user_id_fkey"):
        s.add(Comment(user_id=filled.user_id, diary_id=filled.other_diary_id, time=NOW, text="ほかの人の日記へ"))
        s.flush()
    with user_session(filled.user_id) as s, pytest.raises(IntegrityError, match="diary_tag_id_user_id_fkey"):
        s.execute(update(Diary).where(Diary.id == filled.diary_ids[0]).values(tag_id=other_tag["tag"]["id"]))


def test_all_reminders_session_does_not_show_diaries(filled):
    with all_reminders_session() as s:
        assert {filled.user_id, filled.other_user_id} <= set(s.scalars(select(Reminder.user_id)))
        assert s.scalar(select(func.count()).select_from(Diary)) == 0


def test_delete_user_rows(shown, filled):
    with pytest.raises(ValueError, match="3 件ある"):
        DeleteUserRows(filled.user_id, expected_diaries=1).run()

    assert shown(DeleteUserRows(filled.user_id, expected_diaries=3)) == {"diaries": 3, "comments": 2, "tags": 1, "reminders": 1}
    with user_session(filled.user_id) as s:
        for model in (Diary, Comment, Tag, Reminder, DiaryEmbedding):
            assert s.scalar(select(func.count()).select_from(model)) == 0
    assert len(ListDiaries(filled.other_user_id).run()) == 1
