"""書いていない日の知らせの入口。"""
import base64
import uuid
from datetime import datetime, time, timedelta

import pytest
from pydantic import ValidationError

from data_access_logic.constants import JST
from data_access_logic.diary.commit_diary import CommitDiary
from data_access_logic.diary.form import DiaryCreateForm
from data_access_logic.entrypoint import UnknownRecordError
from data_access_logic.reminder import claim_due_reminders, set_reminder
from data_access_logic.reminder.claim_due_reminders import ClaimDueReminders
from data_access_logic.reminder.delete_reminder import DeleteReminder
from data_access_logic.reminder.forget_endpoints import ForgetEndpoints
from data_access_logic.reminder.form import ReminderForm
from data_access_logic.reminder.list_reminders import ListReminders
from data_access_logic.reminder.set_reminder import SetReminder
from db.schema import Diary, Reminder, user_session

TODAY = datetime.now(JST).date()
P256DH = base64.urlsafe_b64encode(b"\x04" + b"k" * 64).rstrip(b"=").decode()
AUTH = base64.urlsafe_b64encode(b"a" * 16).rstrip(b"=").decode()


def form(remind_at: time = time(21, 0), endpoint: str | None = None) -> ReminderForm:
    return ReminderForm(endpoint=endpoint or f"https://fcm.googleapis.com/fcm/send/{uuid.uuid4()}", p256dh=P256DH, auth=AUTH, remind_at=remind_at)


@pytest.fixture
def at(monkeypatch):
    """今日の、日本時間の時刻を決める。"""
    def set_time(hour: int, minute: int = 0) -> None:
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.combine(TODAY, time(hour, minute), JST)
        for module in (claim_due_reminders, set_reminder):
            monkeypatch.setattr(module, "datetime", Clock)
    return set_time


def claimed(shown, endpoint: str) -> list[dict]:
    """引き取った知らせのうち `endpoint` のもの(ほかのテストの行も引き取るので)。"""
    return [due for due in shown(ClaimDueReminders()) if due["endpoint"] == endpoint]


def test_set_reminder(shown, book, at):
    at(12)
    reminder = form()

    added = shown(SetReminder(book.user_id, reminder))
    moved = shown(SetReminder(book.user_id, form(time(22, 30), reminder.endpoint)))

    assert added == {"id": added["id"], "endpoint": reminder.endpoint, "remind_at": "21:00:00"}
    assert shown(ListReminders(book.user_id)) == [moved] == [{**added, "remind_at": "22:30:00"}]


def test_reminder_moves_to_the_next_user_of_the_device(shown, book, at):
    at(12)
    reminder = form()
    SetReminder(book.user_id, reminder).run()

    SetReminder(book.other_user_id, reminder).run()

    assert shown(ListReminders(book.user_id)) == []
    assert [row["endpoint"] for row in shown(ListReminders(book.other_user_id))] == [reminder.endpoint]


def test_delete_reminder(shown, book, at):
    at(12)
    added = shown(SetReminder(book.user_id, form()))

    with pytest.raises(UnknownRecordError):
        DeleteReminder(book.other_user_id, added["id"]).run()
    assert shown(DeleteReminder(book.user_id, added["id"])) == {"reminders": 1}
    assert shown(ListReminders(book.user_id)) == []


def test_claim_once_a_day_after_the_time(shown, book, at):
    with user_session(book.user_id) as s, s.begin():
        s.add_all([Diary(user_id=book.user_id, time=datetime.combine(TODAY - timedelta(days=ago), time(21, 0), JST), text="日記")
                   for ago in (1, 2)])
    at(12)
    reminder = form()
    SetReminder(book.user_id, reminder).run()

    at(20, 59)
    assert claimed(shown, reminder.endpoint) == []
    at(21)
    assert claimed(shown, reminder.endpoint) == [{"endpoint": reminder.endpoint, "p256dh": P256DH, "auth": AUTH, "streak": 2}]
    at(21, 30)
    assert claimed(shown, reminder.endpoint) == []


def test_claimed_again_the_next_day(shown, book, at):
    reminder = form()
    with user_session(book.user_id) as s, s.begin():
        s.add(Reminder(user_id=book.user_id, done_on=TODAY - timedelta(days=1), **reminder.model_dump()))

    at(21)
    assert [due["streak"] for due in claimed(shown, reminder.endpoint)] == [0]


def test_no_reminder_once_written_today(shown, book, at):
    at(12)
    reminder = form()
    SetReminder(book.user_id, reminder).run()
    CommitDiary(book.user_id, DiaryCreateForm(text="今日は書いた")).run()

    at(21)
    assert claimed(shown, reminder.endpoint) == []


def test_reminder_set_after_the_time_starts_tomorrow(shown, book, at):
    at(21, 10)
    reminder = form()
    SetReminder(book.user_id, reminder).run()

    at(21, 30)
    assert claimed(shown, reminder.endpoint) == []


def test_forget_endpoints(shown, book, at):
    at(12)
    gone, kept = form(), form()
    for reminder in (gone, kept):
        SetReminder(book.user_id, reminder).run()

    assert shown(ForgetEndpoints([gone.endpoint, "https://fcm.googleapis.com/unknown"])) == {"reminders": 1}
    assert [row["endpoint"] for row in shown(ListReminders(book.user_id))] == [kept.endpoint]


@pytest.mark.parametrize("endpoint", ["https://updates.push.services.mozilla.com/wpush/v2/x", "https://web.push.apple.com/x",
                                      "https://wns2-by3p.notify.windows.com/w/?token=x"])
def test_known_push_services(endpoint):
    assert form(endpoint=endpoint).endpoint == endpoint


@pytest.mark.parametrize("changed", [
    {"endpoint": "http://fcm.googleapis.com/x"}, {"endpoint": "https://example.com/x"}, {"endpoint": "https://fcm.googleapis.com.example.com/x"},
    {"endpoint": "https://fcm.googleapis.com@example.com/x"}, {"endpoint": "https://fcm.googleapis.com:8443/x"},
    {"p256dh": AUTH}, {"auth": "?"}, {"remind_at": "21:00+09:00"}])
def test_bad_subscription(changed):
    with pytest.raises(ValidationError):
        ReminderForm.model_validate({**form().model_dump(), **changed})
