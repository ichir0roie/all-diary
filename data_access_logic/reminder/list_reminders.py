#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_access_logic.entrypoint import SessionEntrypoint
from data_access_logic.reminder.record import ReminderRecord
from db.schema import Reminder


class ListReminders(SessionEntrypoint):
    """`user_id` の人の、書いていない日の知らせを端末ごとに。"""

    def __init__(self, user_id: str):
        self.user_id = user_id

    def execute(self, s: Session) -> list[ReminderRecord]:
        query = select(Reminder).where(Reminder.user_id == self.user_id).order_by(Reminder.id)
        return [ReminderRecord.model_validate(row) for row in s.scalars(query)]
