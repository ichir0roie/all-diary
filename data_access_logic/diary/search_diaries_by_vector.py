#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_access_logic.constants import EMBEDDING_MODEL
from data_access_logic.diary.form import VectorSearchForm
from data_access_logic.diary.record import DiaryRecord, SimilarDiary
from data_access_logic.entrypoint import SessionEntrypoint, loading
from data_access_logic.query.similar_query import Near, near_vector
from db.schema import Diary


class SearchDiariesByVector(SessionEntrypoint):
    """文章を埋め込んだベクトルに意味の近い日記を、近い順に返す。ベクトルは画面のサーバーが作る(この入口は Bedrock を呼ばない)。"""

    def __init__(self, user_id: str, search: VectorSearchForm):
        self.user_id = user_id
        self.search = search

    def execute(self, s: Session) -> list[SimilarDiary]:
        require_current_model(self.search.model)
        return similar_diaries(s, near_vector(s, self.user_id, self.search.embedding, self.search.letters,
                                            limit=self.search.limit))


def require_current_model(model: str) -> None:
    if model != EMBEDDING_MODEL:
        raise ValueError(f"埋め込みのモデルは {EMBEDDING_MODEL} にする({model} のベクトルとは比べられない)")


def similar_diaries(s: Session, near: list[Near]) -> list[SimilarDiary]:
    """近い順のまま、日記の行を読んで詰める。"""
    query = select(Diary).where(Diary.id.in_([found.diary_id for found in near]))
    rows = {row.id: row for row in s.scalars(loading(query, DiaryRecord))}
    return [SimilarDiary(score=round(found.score, 3), diary=DiaryRecord.model_validate(rows[found.diary_id])) for found in near]
