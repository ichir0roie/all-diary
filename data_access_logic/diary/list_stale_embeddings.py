#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from data_access_logic.constants import EMBEDDING_MODEL
from data_access_logic.diary.record import StaleDiaries, StaleDiary
from data_access_logic.entrypoint import SessionEntrypoint
from data_access_logic.query.common_query import delivered
from db.schema import Diary, DiaryEmbedding


class ListStaleEmbeddings(SessionEntrypoint):
    """埋め込みを作り直す日記の本文を、新しい順に `limit` 件まで返す。作ったベクトルは `StoreEmbeddings` で書く。
    封をした未来の日記は、届くまで出さない。"""

    def __init__(self, user_id: str, limit: int = 96):
        self.user_id = user_id
        self.limit = limit

    def execute(self, s: Session) -> StaleDiaries:
        source_hash = func.encode(func.sha256(func.convert_to(Diary.text, "UTF8")), "hex")
        stale = (select(Diary.id.label("diary_id"), Diary.text, source_hash.label("source_hash"))
                 .outerjoin(DiaryEmbedding, DiaryEmbedding.diary_id == Diary.id)
                 .where(Diary.user_id == self.user_id, delivered(),
                        or_(DiaryEmbedding.id.is_(None), DiaryEmbedding.model != EMBEDDING_MODEL,
                            DiaryEmbedding.source_hash != source_hash)))
        total = s.scalars(select(func.count()).select_from(stale.subquery())).one()
        rows = s.execute(stale.order_by(Diary.time.desc(), Diary.id).limit(self.limit)).all()
        return StaleDiaries(total=total, diaries=[StaleDiary.model_validate(row) for row in rows])
