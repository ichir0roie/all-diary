#!/usr/bin/env python3
from __future__ import annotations

from sqlalchemy.orm import Session

from data_access_logic.entrypoint import CommitEntrypoint
from data_access_logic.query.common_query import own_row
from data_access_logic.reminder.record import DeletedReminders
from db.schema import Reminder


class DeleteReminder(CommitEntrypoint):
    """端末一つの知らせをやめる。"""

    def __init__(self, user_id: str, reminder_id: int):
        self.user_id = user_id
        self.reminder_id = reminder_id

    def execute(self, s: Session) -> DeletedReminders:
        s.delete(own_row(s, Reminder, self.reminder_id, self.user_id))
        return DeletedReminders(reminders=1)
