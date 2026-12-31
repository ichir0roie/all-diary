#!/usr/bin/env python3
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.orm import Session

from data_access_logic.constants import JST
from data_access_logic.diary.list_on_this_day import same_day_in
from data_access_logic.diary.record import DiaryNote, DiaryRecord, NearbyDiary, NearbyYear
from data_access_logic.entrypoint import SessionEntrypoint, loading
from data_access_logic.query.common_query import delivered, in_days
from data_access_logic.query.similar_query import ATTACHED_MIN_SCORE, near_diaries
from db.schema import Diary

MAX_YEARS = 10
MAX_PER_YEAR = 50
# 近い日記を探す幅。半年より広げると、日記の少ない年が隣の年と同じ日記を拾う
WITHIN = timedelta(days=182)


class ListNearbyDiaries(SessionEntrypoint):
    """`day` と同じ月日に近い日記を、`day` の年から `years` 年分、年ごとに `per_year` 件ずつ、新しい年から並べる。年の中は時刻の順。
    前後どちらでも、日の近いものから取り、同じ日のうちでは新しいものから取る(一日に何件書いても、書いたばかりの日記が落ちない)。日記の無い日は飛ばして次に近い日記を取るが、前後半年より遠くへは探しに行かない。
    日記には、いちばん似た日記を一件ずつ添える(ここに並ぶ日記どうしは添えない)。"""

    def __init__(self, user_id: str, day: date, years: int = 3, per_year: int = 6):
        if not 1 <= years <= MAX_YEARS:
            raise ValueError(f"years は 1 から {MAX_YEARS} にする")
        if not 1 <= per_year <= MAX_PER_YEAR:
            raise ValueError(f"per_year は 1 から {MAX_PER_YEAR} にする")
        # 前後半年と、うるう日の寄せ先まで暦に収まる年だけを受ける
        if not date.min.year + years < day.year < date.max.year:
            raise ValueError("day の年が範囲の外")
        self.user_id = user_id
        self.day = day
        self.years = years
        self.per_year = per_year

    def execute(self, s: Session) -> list[NearbyYear]:
        results = [NearbyYear(day=same_day_in(self.day.year - ago, self.day), diaries=[]) for ago in range(self.years)]
        nearest = []
        for result in results:
            midnight = datetime.combine(result.day, time(), JST)
            days_apart = func.abs(func.floor(extract("epoch", Diary.time - midnight) / 86400))
            nearest.append(select(Diary.id)
                           .where(Diary.user_id == self.user_id, delivered(),
                                  and_(*in_days(Diary.time, result.day - WITHIN, result.day + WITHIN)))
                           .order_by(days_apart, Diary.time.desc(), Diary.id.desc())
                           .limit(self.per_year))
        query = select(Diary).where(or_(*(Diary.id.in_(ids) for ids in nearest))).order_by(Diary.time, Diary.id)
        rows = s.scalars(loading(query, DiaryRecord)).all()
        ids = [row.id for row in rows]
        near = near_diaries(s, self.user_id, ids, limit=1, exclude_ids=ids, min_score=ATTACHED_MIN_SCORE)
        similar_ids = {found.source_id: found.diary_id for found in near}
        notes = {diary.id: diary for diary in s.scalars(select(Diary).where(Diary.id.in_(similar_ids.values())))}
        for row in rows:
            written_on = row.time.astimezone(JST).date()
            result = next(result for result in results if abs(written_on - result.day) <= WITHIN)
            similar = notes[similar_ids[row.id]] if row.id in similar_ids else None
            result.diaries.append(NearbyDiary(
                diary=DiaryRecord.model_validate(row), similar=DiaryNote.model_validate(similar) if similar else None))
        return results
