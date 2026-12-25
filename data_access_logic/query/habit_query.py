#!/usr/bin/env python3
"""日記を書いた日と、続けて書いた日数。日記を書く習慣の画面と、書いていない日の知らせが共に使う。"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from data_access_logic.constants import JST
from db.schema import Diary

ONE_DAY = timedelta(days=1)


def today() -> date:
    return datetime.now(JST).date()


def written_days(s: Session, user_id: str) -> list[date]:
    """`user_id` の人が日記を書いた日(日本時間の暦の日)を、日の順に。

    未来へ送った日記は、届く日ではなく書いた日に数える(本文は読まないので、封をした日記も含めてよい)。
    あとから書き足した過去の日の日記は、その日記の日に数える(いつ書き足したかは db に残らない)。"""
    # timezone() は時差付きの時刻を、その地域の時差の無い時刻にする。その日付が日本時間の暦の日
    day = func.date(func.timezone("Asia/Tokyo", func.coalesce(Diary.written_at, Diary.time)))
    return list(s.scalars(select(day).where(Diary.user_id == user_id, day <= today()).distinct().order_by(day)))


def runs(days: list[date]) -> list[tuple[date, date]]:
    """日の順の `days` を、続いた日のひとまとまり(始めの日と終わりの日)に分ける。"""
    found: list[tuple[date, date]] = []
    for day in days:
        if found and day - found[-1][1] == ONE_DAY:
            found[-1] = (found[-1][0], day)
        else:
            found.append((day, day))
    return found


def run_length(run: tuple[date, date]) -> int:
    first, last = run
    return (last - first).days + 1


def current_streak(days: list[date]) -> int:
    """今も続いている日数。今日まだ書いていなくても、昨日まで続いていれば途切れたことにしない。"""
    if not days or today() - days[-1] > ONE_DAY:
        return 0
    return run_length(runs(days)[-1])
