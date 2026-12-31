#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from data_access_logic.diary.form import EmbeddingsForm
from data_access_logic.diary.record import StoredEmbeddings
from data_access_logic.diary.search_diaries_by_vector import require_current_model
from data_access_logic.entrypoint import CommitEntrypoint
from db.schema import Diary, DiaryEmbedding


class StoreEmbeddings(CommitEntrypoint):
    """`ListStaleEmbeddings` の本文から作ったベクトルを書く。前の行があれば置き換える。
    作っているあいだに消された日記と、他の人の日記は飛ばす。"""

    def __init__(self, user_id: str, embeddings: EmbeddingsForm):
        self.user_id = user_id
        self.embeddings = embeddings

    def execute(self, s: Session) -> StoredEmbeddings:
        require_current_model(self.embeddings.model)
        # 書き終えるまでに消されて外部キーで止まらないよう、日記の行を押さえておく
        own_ids = set(s.scalars(select(Diary.id).where(
            Diary.user_id == self.user_id, Diary.id.in_([made.diary_id for made in self.embeddings.embeddings]),
        ).with_for_update(read=True, key_share=True)))
        rows = [{"diary_id": made.diary_id, "model": self.embeddings.model, "source_hash": made.source_hash,
                 "embedding": made.embedding} for made in self.embeddings.embeddings if made.diary_id in own_ids]
        if rows:
            upsert = insert(DiaryEmbedding)
            s.execute(upsert.on_conflict_do_update(index_elements=[DiaryEmbedding.diary_id], set_={
                "model": upsert.excluded.model, "source_hash": upsert.excluded.source_hash,
                "embedding": upsert.excluded.embedding}), rows)
        return StoredEmbeddings(stored=len(rows))
