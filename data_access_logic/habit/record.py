from datetime import date

from data_access_logic.material import Material


class Streak(Material):
    """続けて書いた日のひとまとまり。両端を含む。"""

    days: int
    start_date: date
    end_date: date


class Habit(Material):
    """日記を書く習慣の記録。日は日本時間の暦の日。"""

    today: date
    wrote_today: bool
    # 今も続いている日数。今日まだ書いていなければ、昨日までの日数
    streak: int
    longest: Streak | None
    # 書いた日の数
    written_days: int
    recent_days: list[date]
