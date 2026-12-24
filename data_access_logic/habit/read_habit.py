#!/usr/bin/env python3
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from data_access_logic.entrypoint import SessionEntrypoint
from data_access_logic.habit.record import Habit, Streak
from data_access_logic.query.habit_query import current_streak, run_length, runs, today, written_days

# 画面が並べる、今週までの 6 週間を覆う日数
RECENT_DAYS = 42


class ReadHabit(SessionEntrypoint):
    """日記を書く習慣の記録。今続いている日数・いちばん長く続いた日数・書いた日の数と、この 6 週間で書いた日。本文は返さない。
    何を「書いた日」とするかは `habit_query.written_days`。"""

    def __init__(self, user_id: str):
        self.user_id = user_id

    def execute(self, s: Session) -> Habit:
        days = written_days(s, self.user_id)
        now = today()
        # 同じ長さなら新しい方
        longest = max(runs(days), key=lambda run: (run_length(run), run), default=None)
        return Habit(
            today=now,
            wrote_today=bool(days) and days[-1] == now,
            streak=current_streak(days),
            longest=longest and Streak(days=run_length(longest), start_date=longest[0], end_date=longest[1]),
            written_days=len(days),
            recent_days=[day for day in days if day > now - timedelta(days=RECENT_DAYS)])
