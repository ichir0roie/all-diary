#!/usr/bin/env python3
from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from data_access_logic.constants import JST
from data_access_logic.entrypoint import AllRemindersEntrypoint
from data_access_logic.query.habit_query import current_streak, written_days
from data_access_logic.reminder.record import DueReminder
from db.schema import Reminder, act_as


class ClaimDueReminders(AllRemindersEntrypoint):
    """知らせる時刻を過ぎ、今日まだ日記を書いていない人の知らせを、今日の分は済んだことにして引き取る。

    送るのは呼んだ側(`infra/lambda/reminder`)。同じ知らせを二度出すより、送り損ねた日は出ない方を取り、送る前に済ませる。
    ほかの入口と違い、人で絞らずに全員の分を返すので、画面の API(`/api/*`)からは呼べる所に置かない。日記の本文は返さない。"""

    def execute(self, s: Session) -> list[DueReminder]:
        now = datetime.now(JST)
        due = s.scalars(select(Reminder)
                        .where(Reminder.remind_at <= now.time(), or_(Reminder.done_on.is_(None), Reminder.done_on < now.date()))
                        .order_by(Reminder.id)
                        .with_for_update(skip_locked=True)).all()
        days = {}
        for user_id in {reminder.user_id for reminder in due}:
            act_as(s, user_id)
            days[user_id] = written_days(s, user_id)
        claimed = []
        for reminder in due:
            written = days[reminder.user_id]
            if written and written[-1] == now.date():
                continue
            reminder.done_on = now.date()
            claimed.append(DueReminder(endpoint=reminder.endpoint, p256dh=reminder.p256dh, auth=reminder.auth,
                                       streak=current_streak(written)))
        return claimed
