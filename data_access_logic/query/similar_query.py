#!/usr/bin/env python3
"""日記の埋め込み(`DiaryEmbedding`)を、意味の近さで比べる。"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import ColumnElement, Float, Select, and_, func, literal, select, true
from sqlalchemy.orm import Session

from data_access_logic.constants import EMBEDDING_MODEL
from data_access_logic.query.common_query import delivered
from db.schema import EMBEDDING_DIMENSIONS, Diary, DiaryEmbedding, VectorType

# これより近ければ「似ている」とする。平均を引いたあとの近さで、作り物の日記 55 件(11 の話題)では、違う話題どうしの 95% が 0.07 に満たない
MIN_SCORE = 0.1
# 頼まれずに日記へ添える分は、外れを見せないよう厳しくする(同じ 55 件で、添えた 19 件のうち 17 件が同じ話題)
ATTACHED_MIN_SCORE = 0.2
# 平均を引くのに要る日記の数。少ないと、平均が一件ごとの中身に引きずられる
MIN_DIARIES_TO_CENTER = 20


@dataclass
class Near:
    source_id: int
    diary_id: int
    score: float


def _own(user_id: str) -> ColumnElement[bool]:
    return and_(Diary.user_id == user_id, delivered(), DiaryEmbedding.model == EMBEDDING_MODEL)


def _mean(s: Session, user_id: str) -> list[float] | None:
    count, mean = s.execute(select(func.count(), func.avg(DiaryEmbedding.embedding, type_=VectorType()))
                            .join(Diary, Diary.id == DiaryEmbedding.diary_id).where(_own(user_id))).one()
    return mean if count >= MIN_DIARIES_TO_CENTER else None


def _direction(embedding: ColumnElement, mean: list[float] | None) -> ColumnElement:
    """日記の平均を引いた向き。どの日記にも共通する「日記らしさ」が消え、中身の違いで比べられる。"""
    if mean is None:
        return embedding
    return embedding.op("-", return_type=VectorType())(literal(mean, VectorType(EMBEDDING_DIMENSIONS)))


def _own_directions(user_id: str, mean: list[float] | None) -> Select:
    return (select(DiaryEmbedding.diary_id.label("diary_id"), _direction(DiaryEmbedding.embedding, mean).label("direction"))
            .join(Diary, Diary.id == DiaryEmbedding.diary_id).where(_own(user_id)))


def _nearest(s: Session, sources: Select, own: Select, limit: int, exclude_ids: list[int], min_score: float) -> list[Near]:
    """`sources` の一件ごとに、`own` から近い順に `limit` 件。"""
    # MATERIALIZED が無いと、平均を引く計算とベクトルの読み出しを、組み合わせごとにやり直す
    source = sources.cte("source").prefix_with("MATERIALIZED", dialect="postgresql")
    other = own.cte("other").prefix_with("MATERIALIZED", dialect="postgresql")
    score = (1 - source.c.direction.op("<=>", return_type=Float)(other.c.direction)).label("score")
    ranked = (select(source.c.diary_id.label("source_id"), other.c.diary_id.label("diary_id"), score,
                     func.row_number().over(partition_by=source.c.diary_id, order_by=(score.desc(), other.c.diary_id)).label("rank"))
              .select_from(source.join(other, true()))
              # 長さが 0 の向きとの近さは NaN になり、PostgreSQL の NaN はどの数よりも大きいので、上も切る
              .where(other.c.diary_id.not_in(exclude_ids), score.between(min_score, 1.5))
              .subquery())
    rows = s.execute(select(ranked).where(ranked.c.rank <= limit).order_by(ranked.c.source_id, ranked.c.rank))
    return [Near(source_id=row.source_id, diary_id=row.diary_id, score=row.score) for row in rows]


def near_diaries(s: Session, user_id: str, diary_ids: list[int], limit: int, exclude_ids: list[int],
                 min_score: float = MIN_SCORE) -> list[Near]:
    """`diary_ids` の日記ごとに、`exclude_ids` を除いて近い順に `limit` 件。まだ埋め込みの無い日記の分は出ない。"""
    own = _own_directions(user_id, _mean(s, user_id))
    return _nearest(s, own.where(DiaryEmbedding.diary_id.in_(diary_ids)), own, limit, exclude_ids, min_score)


def near_vector(s: Session, user_id: str, vector: list[float], limit: int) -> list[Near]:
    """日記ではない文章のベクトルに近い日記を、近い順に `limit` 件。`source_id` は 0。"""
    mean = _mean(s, user_id)
    asked = _direction(literal(vector, VectorType(EMBEDDING_DIMENSIONS)), mean)
    return _nearest(s, select(literal(0).label("diary_id"), asked.label("direction")), _own_directions(user_id, mean),
                    limit, [], MIN_SCORE)
