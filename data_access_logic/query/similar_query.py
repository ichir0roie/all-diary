#!/usr/bin/env python3
"""日記の埋め込み(`DiaryEmbedding`)を、意味の近さで比べる。"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import ColumnElement, Float, Select, and_, case, func, literal, select, true
from sqlalchemy.orm import Session

from data_access_logic.constants import EMBEDDING_MODEL
from data_access_logic.query.common_query import delivered
from db.schema import EMBEDDING_DIMENSIONS, Diary, DiaryEmbedding, VectorType

# これより近ければ「似ている」とする。平均を引いたあとの近さで、作り物の日記 148 件(19 の話題)に一語から一文までの 81 個を問うと、
# 出たものの 7〜8 割が同じ話題だった。似たものが無ければ、数をそろえずに少なく出す
MIN_SCORE = 0.15
# 頼まれずに日記へ添える分は、外れを見せないよう厳しくする(同じ日記で、添えたものの 8〜9 割が同じ話題)
ATTACHED_MIN_SCORE = 0.2
# この文字数までの日記は、別に平均を取る。「会社」のような一語は、中身よりも短さで「ねむい」「腹減った」と近く出る。
# 分けると、一語の問いで上位 5 件が同じ話題になる割合が、作り物の日記で 5 割から 7 割に上がった
SHORT_LETTERS = 12
# 分けて取った平均に、全部の平均を何件分まぜるか。片方の日記が数件しか無くても、その数件の中身に引きずられない
OVERALL_WEIGHT = 5
# 平均を引くのに要る日記の数。少ないと、平均が一件ごとの中身に引きずられる
MIN_DIARIES_TO_CENTER = 20


@dataclass
class Near:
    source_id: int
    diary_id: int
    score: float


def _own(user_id: str) -> ColumnElement[bool]:
    return and_(Diary.user_id == user_id, delivered(), DiaryEmbedding.model == EMBEDDING_MODEL)


@dataclass
class Means:
    """短い日記と長い日記の平均。平均を引くには日記が足りなければ None。"""
    short: list[float]
    long: list[float]


def _means(s: Session, user_id: str) -> Means | None:
    is_short = _is_short()
    rows = s.execute(select(is_short, func.count(), func.avg(DiaryEmbedding.embedding, type_=VectorType()))
                     .join(Diary, Diary.id == DiaryEmbedding.diary_id).where(_own(user_id)).group_by(is_short)).all()
    total = sum(count for _, count, _ in rows)
    if total < MIN_DIARIES_TO_CENTER:
        return None
    overall = [sum(parts) / total for parts in zip(*([part * count for part in mean] for _, count, mean in rows))]
    blended = {short: [(part * count + whole * OVERALL_WEIGHT) / (count + OVERALL_WEIGHT)
                       for part, whole in zip(mean, overall)] for short, count, mean in rows}
    return Means(short=blended.get(True, overall), long=blended.get(False, overall))


def _is_short() -> ColumnElement[bool]:
    return func.char_length(Diary.text) <= SHORT_LETTERS


def _minus(embedding: ColumnElement, mean: list[float]) -> ColumnElement:
    return embedding.op("-", return_type=VectorType())(literal(mean, VectorType(EMBEDDING_DIMENSIONS)))


def _own_directions(user_id: str, means: Means | None) -> Select:
    """日記の平均を引いた向き。同じくらいの長さの日記に共通する「日記らしさ」が消え、中身の違いで比べられる。"""
    embedding = DiaryEmbedding.embedding
    direction = (case((_is_short(), _minus(embedding, means.short)), else_=_minus(embedding, means.long))
                 if means else embedding)
    return (select(DiaryEmbedding.diary_id.label("diary_id"), direction.label("direction"))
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
    own = _own_directions(user_id, _means(s, user_id))
    return _nearest(s, own.where(DiaryEmbedding.diary_id.in_(diary_ids)), own, limit, exclude_ids, min_score)


def near_vector(s: Session, user_id: str, vector: list[float], letters: int, limit: int) -> list[Near]:
    """日記ではない、`letters` 文字の文章のベクトルに近い日記を、近い順に `limit` 件。`source_id` は 0。"""
    means = _means(s, user_id)
    asked = literal(vector, VectorType(EMBEDDING_DIMENSIONS))
    if means:
        asked = _minus(asked, means.short if letters <= SHORT_LETTERS else means.long)
    return _nearest(s, select(literal(0).label("diary_id"), asked.label("direction")), _own_directions(user_id, means),
                    limit, [], MIN_SCORE)
