"""日記を書く習慣(続いている日数・書いた日)の入口。"""
from datetime import date, datetime, time, timedelta

import pytest

from data_access_logic.constants import JST
from data_access_logic.habit.read_habit import ReadHabit
from data_access_logic.query.habit_query import runs
from db.schema import Diary, user_session

TODAY = datetime.now(JST).date()


def write(user_id: str, *days_ago: int, at: time = time(0, 0), written_at: datetime | None = None) -> None:
    """`days_ago` 日前の `at` の日記。既定の 0 時は、UTC ではまだ前の日。"""
    with user_session(user_id) as s, s.begin():
        s.add_all([Diary(user_id=user_id, time=datetime.combine(TODAY - timedelta(days=ago), at, JST), text="日記", written_at=written_at)
                   for ago in days_ago])


def test_runs():
    assert runs([]) == []
    assert runs([date(2024, 2, 28), date(2024, 2, 29), date(2024, 3, 1), date(2024, 3, 3)]) == [
        (date(2024, 2, 28), date(2024, 3, 1)), (date(2024, 3, 3), date(2024, 3, 3))]


def test_read_habit(shown, book):
    # 同じ日に二件書いても一日。book の日記は 2024-07-01 から三日続いている
    write(book.user_id, 0, 1, 1, 3)

    assert shown(ReadHabit(book.user_id)) == {
        "today": TODAY.isoformat(), "wrote_today": True, "streak": 2,
        "longest": {"days": 3, "start_date": "2024-07-01", "end_date": "2024-07-03"}, "written_days": 6,
        "recent_days": [(TODAY - timedelta(days=ago)).isoformat() for ago in (3, 1, 0)]}


@pytest.mark.parametrize(("days_ago", "streak"), [((1, 2, 3), 3), ((2, 3), 0), ((), 0)])
def test_streak_before_writing_today(shown, book, days_ago, streak):
    write(book.user_id, *days_ago)

    habit = shown(ReadHabit(book.user_id))

    assert (habit["wrote_today"], habit["streak"]) == (False, streak)


def test_future_diary_counts_on_the_day_written(shown, book):
    # 昨日書いて、今日届いた日記と、まだ届いていない日記
    yesterday = datetime.combine(TODAY - timedelta(days=1), time(21, 0), JST)
    write(book.user_id, 0, -10, written_at=yesterday)

    habit = shown(ReadHabit(book.user_id))

    assert (habit["wrote_today"], habit["recent_days"]) == (False, [(TODAY - timedelta(days=1)).isoformat()])


def test_habit_without_diaries(shown, book):
    assert shown(ReadHabit(f"{book.user_id}-none")) == {
        "today": TODAY.isoformat(), "wrote_today": False, "streak": 0, "longest": None, "written_days": 0, "recent_days": []}
