#!/usr/bin/env python3
"""日記の API。リポジトリのルートから次で起動する(`DIARY_DATABASE_URL` などは他の python と同じ)。

    .venv/bin/python -m uvicorn gui.api.app:app --port 8766 --reload
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
from collections.abc import Iterator
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session

from data_access_logic.comment.commit_comment import CommitComment
from data_access_logic.comment.delete_comment import DeleteComment
from data_access_logic.comment.form import CommentCreateForm, CommentUpdateForm
from data_access_logic.comment.list_comments import ListComments
from data_access_logic.comment.read_comment import ReadComment
from data_access_logic.comment.record import CommentRecord, DeletedComment
from data_access_logic.comment.set_comment_tag import SetCommentTag
from data_access_logic.comment.update_comment import UpdateComment
from data_access_logic.csv_file.export_comment_csv import ExportCommentCsv
from data_access_logic.csv_file.export_diary_csv import ExportDiaryCsv
from data_access_logic.csv_file.import_comment_csv import ImportCommentCsv
from data_access_logic.csv_file.import_diary_csv import ImportDiaryCsv
from data_access_logic.csv_file.record import Imported
from data_access_logic.diary.commit_diary import CommitDiary
from data_access_logic.diary.count_diaries_by_day import CountDiariesByDay
from data_access_logic.diary.delete_diary import DeleteDiary
from data_access_logic.diary.form import (DiaryCreateForm, DiarySearchForm, DiaryUpdateForm, EmbeddingsForm, FutureDiaryCreateForm,
                                          VectorSearchForm)
from data_access_logic.diary.list_diaries import ListDiaries
from data_access_logic.diary.list_diaries_in_spans import ListDiariesInSpans
from data_access_logic.diary.list_future_diaries import ListFutureDiaries
from data_access_logic.diary.list_nearby_diaries import ListNearbyDiaries
from data_access_logic.diary.list_on_this_day import ListOnThisDay
from data_access_logic.diary.list_similar_diaries import ListSimilarDiaries
from data_access_logic.diary.list_stale_embeddings import ListStaleEmbeddings
from data_access_logic.diary.list_tagged_diaries import ListTaggedDiaries
from data_access_logic.diary.read_diary import ReadDiary
from data_access_logic.diary.record import (DayCount, DeletedDiary, DiaryRecord, DiarySpan, FoundDiaries,
                                            FutureDiaryRecord, NearbyYear, OnThisDayYear, SimilarDiary, StaleDiaries, StoredEmbeddings)
from data_access_logic.diary.search_diaries import SearchDiaries
from data_access_logic.diary.search_diaries_by_vector import SearchDiariesByVector
from data_access_logic.diary.send_future_diary import SendFutureDiary
from data_access_logic.diary.set_diary_tag import SetDiaryTag
from data_access_logic.diary.store_embeddings import StoreEmbeddings
from data_access_logic.diary.update_diary import UpdateDiary
from data_access_logic.entrypoint import UnknownRecordError
from data_access_logic.habit.read_habit import ReadHabit
from data_access_logic.habit.record import Habit
from data_access_logic.legacy_db.import_legacy_db import ImportLegacyDb
from data_access_logic.legacy_db.record import LegacyDbSummary, LegacyImported
from data_access_logic.legacy_db.summarize_legacy_db import SummarizeLegacyDb
from data_access_logic.logs import configure_logging
from data_access_logic.reminder.claim_due_reminders import ClaimDueReminders
from data_access_logic.reminder.delete_reminder import DeleteReminder
from data_access_logic.reminder.forget_endpoints import ForgetEndpoints
from data_access_logic.reminder.form import ReminderForm
from data_access_logic.reminder.list_reminders import ListReminders
from data_access_logic.reminder.record import DeletedReminders, DueReminder, ReminderRecord
from data_access_logic.reminder.set_reminder import SetReminder
from data_access_logic.tag.commit_tag import CommitTag
from data_access_logic.tag.delete_tag import DeleteTag
from data_access_logic.tag.form import TagChoiceForm, TagCreateForm, TagUpdateForm
from data_access_logic.tag.list_tags import ListTags
from data_access_logic.tag.record import DeletedTag, TagRecord, TagUsage
from data_access_logic.tag.update_tag import UpdateTag
from db.schema import all_reminders_session, engine, user_session
from gui.api.models import (FILE_BODY, CsvImportRequest, CsvKind, DiarySpansRequest, EndpointsRequest, Health, Reminders)
from gui.api.user import user_id_dep

logger = logging.getLogger(__name__)
configure_logging()

app = FastAPI(title="all-diary API", version="0.1.0")

# 公開の URL(Lambda の関数 URL)に置くときの合言葉。呼ぶ側ごとに `名前=sha256:<鍵の SHA-256 の 16 進>` をカンマで区切って持つ。
# 鍵の本体は SSM にだけ置き、ここ(Lambda の環境変数・CloudFormation の template)にはハッシュだけを置く。鍵は 32 バイトの乱数なので、
# ハッシュから割り出せない。`名前=鍵` の平文も読む(ハッシュの形へ移るまでの間、古い環境変数のままでも止まらないように)。
# 画面の Next.js のサーバー(`gui/web/app/api`)が付けて流す。空ならローカル向けとして確かめない
API_KEY_HEADER = "x-diary-api-key"
_SHA256_PREFIX = "sha256:"


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _parse_api_keys(raw: str) -> dict[str, str]:
    """呼ぶ側の名前ごとの、鍵の SHA-256(16 進)。"""
    digests: dict[str, str] = {}
    for entry in filter(None, (entry.strip() for entry in raw.split(","))):
        name, _, key = (part.strip() for part in entry.partition("="))
        if not name or not key:
            raise ValueError("DIARY_API_KEYS は `名前=sha256:<16 進>` をカンマで区切って書く")
        if key.startswith(_SHA256_PREFIX):
            digest = key.removeprefix(_SHA256_PREFIX).lower()
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError(f"DIARY_API_KEYS の {name} の SHA-256 が 64 桁の 16 進でない")
            digests[name] = digest
        else:
            digests[name] = _digest(key)
    return digests


def _caller(given: str, digests: dict[str, str]) -> str | None:
    """`given` が合う呼ぶ側の名前。合わなければ None。"""
    given_digest = _digest(given)
    return next((name for name, digest in digests.items() if hmac.compare_digest(given_digest, digest)), None)


_API_KEYS = _parse_api_keys(os.environ.get("DIARY_API_KEYS", ""))
# 合言葉なしで通すパス。Lambda Web Adapter の起動確認が叩く
_PUBLIC_PATHS = {"/api/ping"}
# 知らせを送る側(infra/lambda/reminder)の合言葉の名前。この合言葉で呼べるのは `/internal/*` だけで、`/internal/*` を呼べるのもこの合言葉だけ。
# `/internal/*` は人で絞らずに全員の分を扱う。画面の route handler は `/api/*` へしか流さないので、ブラウザからも届かない
_REMINDER_CALLER = "reminder"
_INTERNAL_PREFIX = "/internal/"
# 知らせを送る側の公開鍵(VAPID)。infra の DiaryApi が置く。無ければ知らせを使わない
_PUSH_PUBLIC_KEY = os.environ.get("DIARY_PUSH_PUBLIC_KEY") or None


@app.middleware("http")
async def _require_api_key(request: Request, call_next):
    if _API_KEYS and request.url.path not in _PUBLIC_PATHS:
        caller = _caller(request.headers.get(API_KEY_HEADER, ""), _API_KEYS)
        if caller is None:
            return JSONResponse(status_code=401, content={"detail": f"{API_KEY_HEADER} が無いか違う"})
        if (caller == _REMINDER_CALLER) != request.url.path.startswith(_INTERNAL_PREFIX):
            return JSONResponse(status_code=403, content={"detail": "この合言葉では呼べない"})
        logger.info(f"{caller}: {request.method} {request.url.path}")
    return await call_next(request)


UserId = Annotated[str, Depends(user_id_dep)]


def session_dep(user_id: UserId) -> Iterator[Session]:
    with user_session(user_id) as s:
        yield s


def all_reminders_dep() -> Iterator[Session]:
    with all_reminders_session() as s:
        yield s


# 要求を出した人の行だけが見えるセッション
Db = Annotated[Session, Depends(session_dep)]
# 全員の知らせが見えるセッション。`/internal/*` だけで使う
AllRemindersDb = Annotated[Session, Depends(all_reminders_dep)]


@app.exception_handler(UnknownRecordError)
async def _unknown_record(_request: Request, error: UnknownRecordError):
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(ValueError)
async def _bad_value(_request: Request, error: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(error)})


@app.exception_handler(OperationalError)
async def _db_unreachable(_request: Request, error: OperationalError):
    # ドライバの文言は db のエンドポイントや内側の IP を含むので、ログにだけ出して画面には返さない
    logger.error(f"db に繋げない: {error.orig or error}")
    return JSONResponse(status_code=503, content={"detail": "db に繋げない"})


@app.exception_handler(DBAPIError)
async def _db_refused(_request: Request, error: DBAPIError):
    # PostgreSQL の文言は、はじいた行の中身(日記の本文)を含むことがあるので、ログにも画面にも出さない
    logger.error(f"db がはじいた: {type(error.orig).__name__} sqlstate={getattr(error.orig, 'sqlstate', None)} {error.statement}")
    return JSONResponse(status_code=500, content={"detail": "db の処理に失敗した"})


@app.get("/api/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


@app.get("/api/health", response_model=Health)
def health() -> Health:
    return Health(dialect=engine.dialect.name)


@app.get("/api/diaries", response_model=list[DiaryRecord])
def list_diaries(user_id: UserId, s: Db, start_date: date | None = None, end_date: date | None = None) -> list[DiaryRecord]:
    """日本時間の `start_date` から `end_date` まで(両端を含む)の日記を、コメント付きで時刻の順に返す。"""
    return ListDiaries(user_id, start_date=start_date, end_date=end_date).execute(s)


@app.post("/api/diaries/spans", response_model=list[DiarySpan])
def list_diaries_in_spans(request: DiarySpansRequest, user_id: UserId, s: Db) -> list[DiarySpan]:
    """`spans` の日付の範囲ごとの日記を、頼んだ順に。日記の画面が、見えている年の列の分を一度に読む。"""
    return ListDiariesInSpans(user_id, request.spans).execute(s)


@app.get("/api/diaries/nearby", response_model=list[NearbyYear])
def list_nearby_diaries(day: date, user_id: UserId, s: Db) -> list[NearbyYear]:
    """`day` と同じ月日に近い日記を 6 件ずつ、`day` の年から 3 年分、新しい年から。初期画面の表。それぞれに、いちばん似た日記を一件添える。"""
    return ListNearbyDiaries(user_id, day).execute(s)


@app.get("/api/diaries/tagged", response_model=list[DiaryRecord])
def list_tagged_diaries(user_id: UserId, s: Db, tag_id: Annotated[list[int], Query(min_length=1)]) -> list[DiaryRecord]:
    """`tag_id`(いくつでも)のどれかが、日記か、そのコメントに付いた日記と、本文にその名前が含まれる日記を、コメント付きで新しい順に。"""
    return ListTaggedDiaries(user_id, tag_id).execute(s)


@app.post("/api/diaries/search", response_model=FoundDiaries)
def search_diaries(search: DiarySearchForm, user_id: UserId, s: Db) -> FoundDiaries:
    """`words` のどれもが本文かコメントに含まれる日記の数と、新しい順の頭の何件か。探す言葉はアクセスログに残さないよう、本文で受ける。"""
    return SearchDiaries(user_id, search).execute(s)


@app.post("/api/embeddings/stale", response_model=StaleDiaries)
def list_stale_embeddings(user_id: UserId, s: Db) -> StaleDiaries:
    """埋め込みを作り直す日記の本文。画面のサーバー(`/api/embeddings/refresh`)が読み、Bedrock で作って下の口で書く。"""
    return ListStaleEmbeddings(user_id).execute(s)


@app.put("/api/embeddings", response_model=StoredEmbeddings)
def store_embeddings(embeddings: EmbeddingsForm, user_id: UserId, s: Db) -> StoredEmbeddings:
    with s.begin():
        return StoreEmbeddings(user_id, embeddings).execute(s)


@app.post("/api/embeddings/search", response_model=list[SimilarDiary])
def search_diaries_by_vector(search: VectorSearchForm, user_id: UserId, s: Db) -> list[SimilarDiary]:
    """ベクトルに意味の近い日記。文章からベクトルを作るのは画面のサーバー(`/api/diaries/similar`)。"""
    return SearchDiariesByVector(user_id, search).execute(s)


@app.get("/api/on-this-day", response_model=list[OnThisDayYear])
def list_on_this_day(day: date, user_id: UserId, s: Db, around_days: int = 0) -> list[OnThisDayYear]:
    """`day` と同じ月日の前後 `around_days` 日の日記を、年ごとに新しい年から。"""
    return ListOnThisDay(user_id, day, around_days).execute(s)


@app.get("/api/diary-counts", response_model=list[DayCount])
def count_diaries_by_day(user_id: UserId, s: Db, start_date: date | None = None,
                         end_date: date | None = None) -> list[DayCount]:
    """日本時間の暦の日ごとの、日記の件数と文字数。書いた日だけ。"""
    return CountDiariesByDay(user_id, start_date=start_date, end_date=end_date).execute(s)


@app.get("/api/habit", response_model=Habit)
def read_habit(user_id: UserId, s: Db) -> Habit:
    """日記を続けて書いている日数と、書いた日。"""
    return ReadHabit(user_id).execute(s)


@app.get("/api/future-diaries", response_model=list[FutureDiaryRecord])
def list_future_diaries(user_id: UserId, s: Db) -> list[FutureDiaryRecord]:
    """まだ届いていない未来の日記の、届く時刻と書いた時刻。本文は返さない。"""
    return ListFutureDiaries(user_id).execute(s)


@app.post("/api/future-diaries", response_model=FutureDiaryRecord, status_code=201)
def send_future_diary(diary: FutureDiaryCreateForm, user_id: UserId, s: Db) -> FutureDiaryRecord:
    with s.begin():
        return SendFutureDiary(user_id, diary).execute(s)


@app.get("/api/diaries/{diary_id}", response_model=DiaryRecord)
def read_diary(diary_id: int, user_id: UserId, s: Db) -> DiaryRecord:
    return ReadDiary(user_id, diary_id).execute(s)


@app.post("/api/diaries", response_model=DiaryRecord, status_code=201)
def commit_diary(diary: DiaryCreateForm, user_id: UserId, s: Db) -> DiaryRecord:
    """日記を書く。本文に自分のタグの名前が含まれていれば、そのタグを付ける。"""
    with s.begin():
        return CommitDiary(user_id, diary).execute(s)


@app.patch("/api/diaries/{diary_id}", response_model=DiaryRecord)
def update_diary(diary_id: int, diary: DiaryUpdateForm, user_id: UserId, s: Db) -> DiaryRecord:
    with s.begin():
        return UpdateDiary(user_id, diary_id, diary).execute(s)


@app.delete("/api/diaries/{diary_id}", response_model=DeletedDiary)
def delete_diary(diary_id: int, user_id: UserId, s: Db) -> DeletedDiary:
    """日記を、付いたコメントごと消す。"""
    with s.begin():
        return DeleteDiary(user_id, diary_id).execute(s)


@app.put("/api/diaries/{diary_id}/tag", response_model=DiaryRecord)
def set_diary_tag(diary_id: int, tag: TagChoiceForm, user_id: UserId, s: Db) -> DiaryRecord:
    """日記にタグを付ける。`tag_id` が null なら外す。"""
    with s.begin():
        return SetDiaryTag(user_id, diary_id, tag).execute(s)


@app.get("/api/diaries/{diary_id}/similar", response_model=list[SimilarDiary])
def list_similar_diaries(diary_id: int, user_id: UserId, s: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[SimilarDiary]:
    """日記一件に意味の近い日記を、近い順に(元の日記は除く)。"""
    return ListSimilarDiaries(user_id, diary_id, limit).execute(s)


@app.get("/api/diaries/{diary_id}/comments", response_model=list[CommentRecord])
def list_comments(diary_id: int, user_id: UserId, s: Db) -> list[CommentRecord]:
    return ListComments(user_id, diary_id).execute(s)


@app.get("/api/comments/{comment_id}", response_model=CommentRecord)
def read_comment(comment_id: int, user_id: UserId, s: Db) -> CommentRecord:
    return ReadComment(user_id, comment_id).execute(s)


@app.post("/api/comments", response_model=CommentRecord, status_code=201)
def commit_comment(comment: CommentCreateForm, user_id: UserId, s: Db) -> CommentRecord:
    with s.begin():
        return CommitComment(user_id, comment).execute(s)


@app.patch("/api/comments/{comment_id}", response_model=CommentRecord)
def update_comment(comment_id: int, comment: CommentUpdateForm, user_id: UserId, s: Db) -> CommentRecord:
    with s.begin():
        return UpdateComment(user_id, comment_id, comment).execute(s)


@app.delete("/api/comments/{comment_id}", response_model=DeletedComment)
def delete_comment(comment_id: int, user_id: UserId, s: Db) -> DeletedComment:
    with s.begin():
        return DeleteComment(user_id, comment_id).execute(s)


@app.put("/api/comments/{comment_id}/tag", response_model=CommentRecord)
def set_comment_tag(comment_id: int, tag: TagChoiceForm, user_id: UserId, s: Db) -> CommentRecord:
    """コメントにタグを付ける。`tag_id` が null なら外す。"""
    with s.begin():
        return SetCommentTag(user_id, comment_id, tag).execute(s)


@app.get("/api/tags", response_model=list[TagUsage])
def list_tags(user_id: UserId, s: Db) -> list[TagUsage]:
    """タグを名前の順に、付けた日記・コメントの数と。"""
    return ListTags(user_id).execute(s)




@app.post("/api/tags", response_model=TagRecord, status_code=201)
def commit_tag(tag: TagCreateForm, user_id: UserId, s: Db) -> TagRecord:
    with s.begin():
        return CommitTag(user_id, tag).execute(s)


@app.patch("/api/tags/{tag_id}", response_model=TagRecord)
def update_tag(tag_id: int, tag: TagUpdateForm, user_id: UserId, s: Db) -> TagRecord:
    with s.begin():
        return UpdateTag(user_id, tag_id, tag).execute(s)


@app.delete("/api/tags/{tag_id}", response_model=DeletedTag)
def delete_tag(tag_id: int, user_id: UserId, s: Db) -> DeletedTag:
    """タグを消す。付いていた日記・コメントはタグ無しに戻す。"""
    with s.begin():
        return DeleteTag(user_id, tag_id).execute(s)


@app.get("/api/reminders", response_model=Reminders)
def list_reminders(user_id: UserId, s: Db) -> Reminders:
    """書いていない日の知らせを端末ごとに。知らせを用意していなければ、表が無くても動くよう db を読まない。"""
    return Reminders(public_key=_PUSH_PUBLIC_KEY, reminders=ListReminders(user_id).execute(s) if _PUSH_PUBLIC_KEY else [])


@app.put("/api/reminders", response_model=ReminderRecord)
def set_reminder(reminder: ReminderForm, user_id: UserId, s: Db) -> ReminderRecord:
    """端末に知らせを付ける。既に付いていれば時刻を変える。"""
    with s.begin():
        return SetReminder(user_id, reminder).execute(s)


@app.delete("/api/reminders/{reminder_id}", response_model=DeletedReminders)
def delete_reminder(reminder_id: int, user_id: UserId, s: Db) -> DeletedReminders:
    with s.begin():
        return DeleteReminder(user_id, reminder_id).execute(s)


@app.post("/internal/reminders/claim", response_model=list[DueReminder], include_in_schema=False)
def claim_due_reminders(s: AllRemindersDb) -> list[DueReminder]:
    """今送る知らせを、全員の分まとめて引き取る。"""
    with s.begin():
        return ClaimDueReminders().execute(s)


@app.post("/internal/reminders/forget", response_model=DeletedReminders, include_in_schema=False)
def forget_endpoints(request: EndpointsRequest, s: AllRemindersDb) -> DeletedReminders:
    with s.begin():
        return ForgetEndpoints(request.endpoints).execute(s)


@app.post("/api/csv/{kind}", response_model=Imported)
def import_csv(kind: CsvKind, request: CsvImportRequest, user_id: UserId, s: Db) -> Imported:
    """CSV を取り込む。コメントは、先に取り込んだ日記の CSV の id を `diary_id` で指す。"""
    entrypoint = ImportDiaryCsv if kind == "diary" else ImportCommentCsv
    with s.begin():
        return entrypoint(user_id, request.text).execute(s)


@app.get("/api/csv/{kind}", response_class=Response,
         responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}})
def export_csv(kind: CsvKind, user_id: UserId, s: Db) -> Response:
    """取り込み直せる形の CSV を返す。"""
    entrypoint = ExportDiaryCsv if kind == "diary" else ExportCommentCsv
    dump = entrypoint(user_id).execute(s)
    return Response(content=dump.text, media_type="text/csv; charset=utf-8",
                    headers={"content-disposition": f'attachment; filename="{kind}.csv"'})


@app.post("/api/legacy-db/summary", response_model=LegacyDbSummary, openapi_extra=FILE_BODY)
async def summarize_legacy_db(request: Request, _user_id: UserId) -> LegacyDbSummary:
    """以前の SQLite の db ファイル(本文にそのまま)に、誰の日記が何件あるか。db には触れない。"""
    # 本文は async でしか読めない。読んだあとの重い処理は、イベントループを塞がないようスレッドで回す
    return await run_in_threadpool(SummarizeLegacyDb(await request.body()).result)


@app.post("/api/legacy-db/import", response_model=LegacyImported, openapi_extra=FILE_BODY)
async def import_legacy_db(request: Request, source_user_id: str, user_id: UserId) -> LegacyImported:
    """以前の SQLite の db ファイル(本文にそのまま)から、`source_user_id` の日記とコメントを取り込む。"""
    return await run_in_threadpool(_import_legacy_db, user_id, await request.body(), source_user_id)


def _import_legacy_db(user_id: str, sqlite_bytes: bytes, source_user_id: str) -> LegacyImported:
    with user_session(user_id) as s, s.begin():
        return ImportLegacyDb(user_id, sqlite_bytes, source_user_id).execute(s)
