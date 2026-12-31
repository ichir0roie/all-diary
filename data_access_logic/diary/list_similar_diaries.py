#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy.orm import Session

from data_access_logic.diary.record import SimilarDiary
from data_access_logic.diary.search_diaries_by_vector import similar_diaries
from data_access_logic.entrypoint import SessionEntrypoint
from data_access_logic.query.common_query import own_diary
from data_access_logic.query.similar_query import near_diaries


class ListSimilarDiaries(SessionEntrypoint):
    """日記一件に意味の近い日記を、近い順に `limit` 件まで返す(元の日記は除く)。元の日記にまだ埋め込みが無ければ空。"""

    def __init__(self, user_id: str, diary_id: int, limit: int = 20):
        self.user_id = user_id
        self.diary_id = diary_id
        self.limit = limit

    def execute(self, s: Session) -> list[SimilarDiary]:
        diary = own_diary(s, self.diary_id, self.user_id)
        return similar_diaries(s, near_diaries(s, self.user_id, [diary.id], limit=self.limit, exclude_ids=[diary.id]))
