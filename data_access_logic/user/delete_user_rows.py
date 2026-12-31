#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from data_access_logic.entrypoint import CommitEntrypoint
from data_access_logic.user.record import DeletedUserRows
from db.schema import Comment, Diary, Reminder, Tag


class DeleteUserRows(CommitEntrypoint):
    """使うのをやめた人の、日記・コメント・タグ・知らせを残らず消す(まだ届いていない未来の日記も)。戻せない。
    人を取り違えて消さないよう、`expected_diaries` が今の日記の数と違えば、何も消さずに止まる。API には出さない。"""

    def __init__(self, user_id: str, expected_diaries: int):
        self.user_id = user_id
        self.expected_diaries = expected_diaries

    def execute(self, s: Session) -> DeletedUserRows:
        diaries = s.scalars(select(func.count()).select_from(Diary).where(Diary.user_id == self.user_id)).one()
        if diaries != self.expected_diaries:
            raise ValueError(f"日記の数が {self.expected_diaries} 件でなく {diaries} 件ある。消す人を確かめる")

        def deleted(model: type[Diary | Comment | Tag | Reminder]) -> int:
            return len(s.scalars(delete(model).where(model.user_id == self.user_id).returning(model.id)).all())

        # コメントは日記を、日記とコメントはタグを指しているので、指す側から消す
        comments = deleted(Comment)
        return DeletedUserRows(comments=comments, diaries=deleted(Diary), tags=deleted(Tag), reminders=deleted(Reminder))
