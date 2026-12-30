#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from data_access_logic.diary.form import DiarySearchForm
from data_access_logic.diary.record import DiaryRecord, FoundDiaries
from data_access_logic.entrypoint import SessionEntrypoint, loading
from data_access_logic.query.common_query import delivered, in_days
from db.schema import Comment, Diary


class SearchDiaries(SessionEntrypoint):
    """空白で区切った言葉のどれもが、本文かコメントに含まれる日記を、新しい順に `limit` 件まで返す(英字の大小は分けない)。
    `total` は当てはまる日記の全部の数。期間は日記の日付で絞る。言い回しの近さで探すのは `SearchSimilarDiaries`。"""

    def __init__(self, user_id: str, search: DiarySearchForm):
        if not search.words.split():
            raise ValueError("探す言葉が無い")
        if search.start_date is not None and search.end_date is not None and search.start_date > search.end_date:
            raise ValueError("start_date は end_date より後にしない")
        self.user_id = user_id
        self.search = search

    def execute(self, s: Session) -> FoundDiaries:
        def contains(word: str) -> ColumnElement[bool]:
            commented = select(Comment.diary_id).where(Comment.user_id == self.user_id, Comment.text.icontains(word, autoescape=True))
            return or_(Diary.text.icontains(word, autoescape=True), Diary.id.in_(commented))

        query = (select(Diary, func.count().over().label("total"))
                 .where(Diary.user_id == self.user_id, delivered(), *in_days(Diary.time, self.search.start_date, self.search.end_date),
                        *(contains(word) for word in self.search.words.split()))
                 .order_by(Diary.time.desc(), Diary.id.desc())
                 .limit(self.search.limit))
        rows = s.execute(loading(query, DiaryRecord)).all()
        return FoundDiaries(total=rows[0].total if rows else 0, diaries=[DiaryRecord.model_validate(row.Diary) for row in rows])
