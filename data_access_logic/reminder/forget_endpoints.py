#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from data_access_logic.entrypoint import AllRemindersEntrypoint
from data_access_logic.reminder.record import DeletedReminders
from db.schema import Reminder


class ForgetEndpoints(AllRemindersEntrypoint):
    """プッシュサービスが、もう無いと答えた届け先(知らせの許可を取り消した・サインアウトした端末)の知らせを消す。
    `ClaimDueReminders` と同じく、知らせを送る側だけが呼ぶ。"""

    def __init__(self, endpoints: list[str]):
        self.endpoints = endpoints

    def execute(self, s: Session) -> DeletedReminders:
        gone = s.scalars(delete(Reminder).where(Reminder.endpoint.in_(self.endpoints)).returning(Reminder.id)).all()
        return DeletedReminders(reminders=len(gone))
