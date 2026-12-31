#!/usr/bin/env python3
from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from data_access_logic.constants import JST
from data_access_logic.entrypoint import CommitEntrypoint
from data_access_logic.reminder.form import ReminderForm
from data_access_logic.reminder.record import ReminderRecord
from db.schema import Reminder, all_reminders


class SetReminder(CommitEntrypoint):
    """端末(ブラウザの購読)に、書いていない日の知らせを付ける。既に付いていれば時刻を変える。
    同じ端末を別の人が使い始めたら、その人の知らせに替える(前の人の知らせを出し続けない)。"""

    def __init__(self, user_id: str, reminder: ReminderForm):
        self.user_id = user_id
        self.reminder = reminder

    def execute(self, s: Session) -> ReminderRecord:
        with all_reminders(s):
            s.execute(delete(Reminder).where(Reminder.endpoint == self.reminder.endpoint, Reminder.user_id != self.user_id))
        record = s.scalar(select(Reminder).where(Reminder.endpoint == self.reminder.endpoint)) or Reminder()
        self.reminder.write_to(record)
        record.user_id = self.user_id
        # 選んだ時刻を今日はもう過ぎていれば、付けた途端に知らせず、明日から始める
        now = datetime.now(JST)
        record.done_on = now.date() if self.reminder.remind_at <= now.time() else None
        s.add(record)
        self.finalize(s, record)
        return ReminderRecord.model_validate(record)
