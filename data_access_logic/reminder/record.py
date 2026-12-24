from datetime import time

from data_access_logic.material import Material


class ReminderRecord(Material):
    """端末(ブラウザ)一つの、書いていない日の知らせ。"""

    id: int
    # 画面が、開いている端末の購読と照らすのに使う
    endpoint: str
    # 日本時間
    remind_at: time


class DueReminder(Material):
    """今送る知らせの届け先と、本文を暗号にする鍵。"""

    endpoint: str
    p256dh: str
    auth: str
    # 昨日まで続いている日数
    streak: int


class DeletedReminders(Material):
    reminders: int
