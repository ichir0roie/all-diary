#!/usr/bin/env python3
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, time

from sqlalchemy import (DDL, BigInteger, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Time,
                        UniqueConstraint, cast, create_engine, event, func, select)
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, declared_attr, mapped_column, relationship
from sqlalchemy.types import UserDefinedType


class VectorType(UserDefinedType):
    """pgvector の `vector(次元)`。python では float の list で持ち、db とは `[0.1,0.2]` の文字列の形で受け渡す。"""

    # pgvector の python パッケージは numpy を引き込み、API(Lambda)のイメージを太らせるので使わない
    cache_ok = True

    def __init__(self, dimensions: int | None = None):
        self.dimensions = dimensions

    def get_col_spec(self, **kw):
        return "vector" if self.dimensions is None else f"vector({self.dimensions})"

    def bind_expression(self, bindvalue):
        # 文字列のまま渡すと text として扱われ、ベクトルの演算子が見つからない
        return cast(bindvalue, self)

    def bind_processor(self, dialect):
        def process(value):
            return None if value is None else "[" + ",".join(repr(float(x)) for x in value) + "]"
        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            return None if value is None else [float(x) for x in value[1:-1].split(",")]
        return process


# 表を読み取る側(alembic の autogenerate)にも vector の列を型として読ませる
ischema_names["vector"] = VectorType


class Base(DeclarativeBase):

    # sort_order は列の並び順を明示するための番号。同じクラス内では 10 刻みで振る(あとで列を挟みやすい)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, sort_order=0)


class Post(Base):
    """日記とコメント。どちらも、ある人がある時刻に書いた文章を一件ずつ持つ。

    同じ時刻の行を一件に限らない。以前の db には、同じ時刻で中身の違う日記・コメントが入っている(続けて書いた分を取り込んだもの)。
    取り込みは、時刻と本文がどちらも同じ行を同じものとみなす(`data_access_logic/query/import_query.py`)。
    """

    __abstract__ = True

    user_id: Mapped[str] = mapped_column(String, nullable=False, comment="書いた人。Cognito のユーザーの sub", sort_order=10)
    # 時差を持つ時刻(timestamptz)で持つ。時差の無い時刻を受けたら日本時間として読む(`data_access_logic/material.py` の `JstTime`)
    time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, comment="書いた時刻", sort_order=20)
    migration_id: Mapped[int | None] = mapped_column(
        BigInteger, comment="CSV から取り込んだ行の、取り込む前の id。コメントの CSV の diary_id はこれで日記を引く", sort_order=900)
    tag_id: Mapped[int | None] = mapped_column(Integer, comment="付けたタグ。無ければ NULL", sort_order=50)
    text: Mapped[str] = mapped_column(String, nullable=False, sort_order=1000)

    # 付けるときは tag_id を書く。外部キーが user_id も含むので、リレーション越しに書くと user_id まで書き換わる
    @declared_attr
    def tag(cls) -> Mapped[Tag | None]:
        return relationship(lazy="raise", viewonly=True)


class Tag(Base):
    """日記・コメントに一つずつ付けられる札。人ごとに持ち、同じ人の中で名前は重ねない。"""

    __tablename__ = "tag"

    user_id: Mapped[str] = mapped_column(String, nullable=False, comment="作った人。Cognito のユーザーの sub", sort_order=10)
    name: Mapped[str] = mapped_column(String, nullable=False, sort_order=20)

    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_tag_user_id_name"),
                      UniqueConstraint("id", "user_id", name="uq_tag_id_user_id"))


def _own_tag(table: str) -> ForeignKeyConstraint:
    """自分のタグだけを付けられる外部キー。タグを消したら、付いていた日記・コメントはタグ無しに戻す(`user_id` は残す)。"""
    return ForeignKeyConstraint(["tag_id", "user_id"], ["tag.id", "tag.user_id"], name=f"{table}_tag_id_user_id_fkey",
                                ondelete="SET NULL (tag_id)")


class Diary(Post):
    """日記。未来へ送った日記(`written_at` がある行)は、`time`(届く時刻)が来るまで封をしておき、どの入口も読まない
    (`data_access_logic/query/common_query.py` の `delivered`)。"""

    __tablename__ = "diary"

    written_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="未来へ送った日記の、書いた時刻。time は届く時刻。ふだんの日記は NULL", sort_order=40)

    # リレーションは読むときに `selectinload` などで明示して読む。読まずに触ったら、黙って空にせず止める
    comments: Mapped[list[Comment]] = relationship(
        back_populates="diary", lazy="raise", viewonly=True, order_by="(Comment.time, Comment.id)")

    __table_args__ = (Index("ix_diary_user_id_time", "user_id", "time"), Index("ix_diary_tag_id", "tag_id"),
                      UniqueConstraint("id", "user_id", name="uq_diary_id_user_id"), _own_tag("diary"))


class Comment(Post):

    __tablename__ = "comment"

    diary_id: Mapped[int] = mapped_column(Integer, nullable=False, sort_order=30)

    diary: Mapped[Diary] = relationship(back_populates="comments", lazy="raise", viewonly=True)

    __table_args__ = (
        Index("ix_comment_diary_id", "diary_id"), Index("ix_comment_tag_id", "tag_id"), _own_tag("comment"),
        # コメントを付けられるのは自分の日記だけ
        ForeignKeyConstraint(["diary_id", "user_id"], ["diary.id", "diary.user_id"], name="comment_diary_id_user_id_fkey"))


# 埋め込みのモデルに頼む次元。画面のサーバー(gui/web/lib/embedding.ts)が作るベクトルもこの長さにする
EMBEDDING_DIMENSIONS = 1024


class DiaryEmbedding(Base):
    """日記の本文を、意味の近さで比べるために埋め込んだベクトル。日記ごとに一行で、日記を消せば一緒に消える。

    `source_hash` は埋め込んだ本文の sha256。今の本文と食い違うか、モデルが違うか、行が無ければ古いとみなして作り直す
    (どこから本文を書いても、書く側に作り直しを任せずに済む)。ベクトルから本文の中身を推し量れるので、本文と同じに守り、画面へは返さない。
    """

    __tablename__ = "diary_embedding"

    diary_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("diary.id", ondelete="CASCADE"), nullable=False, comment="埋め込んだ日記", sort_order=10)
    model: Mapped[str] = mapped_column(String, nullable=False, comment="埋め込んだモデル", sort_order=20)
    source_hash: Mapped[str] = mapped_column(String, nullable=False, comment="埋め込んだ本文の sha256(16 進)", sort_order=30)
    embedding: Mapped[list[float]] = mapped_column(VectorType(EMBEDDING_DIMENSIONS), nullable=False, sort_order=40)

    __table_args__ = (UniqueConstraint("diary_id", name="uq_diary_embedding_diary_id"),)


class Reminder(Base):
    """今日まだ日記を書いていないときに、端末へ出す知らせ。端末(ブラウザの購読。PushSubscription)ごとに一行。"""

    __tablename__ = "reminder"

    user_id: Mapped[str] = mapped_column(String, nullable=False, comment="知らせを受ける人。Cognito のユーザーの sub", sort_order=10)
    endpoint: Mapped[str] = mapped_column(String, nullable=False, comment="知らせの届け先。端末ごとに違う、プッシュサービスの URL", sort_order=20)
    p256dh: Mapped[str] = mapped_column(String, nullable=False, comment="知らせを暗号にする、端末の公開鍵(base64url)", sort_order=30)
    auth: Mapped[str] = mapped_column(String, nullable=False, comment="同じく、端末と分け合う秘密(base64url)", sort_order=40)
    remind_at: Mapped[time] = mapped_column(Time, nullable=False, comment="知らせる時刻(日本時間)", sort_order=50)
    done_on: Mapped[date | None] = mapped_column(Date, comment="最後に知らせを済ませた日(日本時間)。この日はもう出さない", sort_order=60)

    __table_args__ = (UniqueConstraint("endpoint", name="uq_reminder_endpoint"), Index("ix_reminder_user_id", "user_id"))


# 行の守り(PostgreSQL の行レベルセキュリティ)。入口が `user_id` で絞り忘れても、db がほかの人の行を見せず、書かせない。
# 誰の行を扱うかは、`user_session` がトランザクションごとに下の設定で db に伝える。伝えなければ、どの行も見えない。
# 掛かるのはアプリのロール(diary_app)で、表の持ち主(マイグレーションを流すマスター)と superuser(手元の開発用の db)には掛からない。
# autogenerate はポリシーの違いを見つけないので、表を足す・変えるときはマイグレーションにも手で書く(.claude/docs/schema.md)
USER_ID_SETTING = "diary.user_id"
# 知らせ(reminder)だけは、送る側が全員の分を扱う。日記・コメントにはこの抜け道が無い
ALL_REMINDERS_SETTING = "diary.all_reminders"
# 一度でも設定した接続では、トランザクションが終わると NULL でなく空文字に戻る
_CURRENT_USER_ID = f"(SELECT nullif(current_setting('{USER_ID_SETTING}', true), ''))"
_OWN_ROWS = f"user_id = {_CURRENT_USER_ID}"
ROW_POLICIES: dict[str, dict[str, str]] = {
    "tag": {"own_rows": _OWN_ROWS},
    "diary": {"own_rows": _OWN_ROWS},
    "comment": {"own_rows": _OWN_ROWS},
    "diary_embedding": {"own_rows": f"diary_id IN (SELECT id FROM diary WHERE {_OWN_ROWS})"},
    "reminder": {"own_rows": _OWN_ROWS,
                 "all_reminders": f"(SELECT current_setting('{ALL_REMINDERS_SETTING}', true)) = 'on'"},
}
for _table, _policies in ROW_POLICIES.items():
    for _statement in (f"ALTER TABLE {_table} ENABLE ROW LEVEL SECURITY",
                       *(f"CREATE POLICY {_name} ON {_table} USING ({_rows})" for _name, _rows in _policies.items())):
        event.listen(Base.metadata.tables[_table], "after_create", DDL(_statement))


# 読み書きする db の SQLAlchemy の URL。手元は踏み台越しの RDS(`tool.aws.rds --serve`)、Lambda は VPC の中の RDS、
# テストは手元の PostgreSQL(`tool.test`)を指す。無くても import はできる(繋いだ時点で止まる)
DATABASE_URL = os.environ.get("DIARY_DATABASE_URL") or None
# RDS の IAM データベース認証で繋ぐか(パスワードの代わりに、接続のたびにトークンを作る)
DATABASE_IAM_AUTH = os.environ.get("DIARY_DATABASE_IAM_AUTH") == "1"
# 手元の転送(127.0.0.1)越しに IAM 認証で繋ぐとき、トークンは RDS の本来のエンドポイントに宛てて作る。その在りかの SSM パラメータ
_RDS_ENDPOINT_PARAMETERS = ("/diary/db/endpoint", "/diary/db/port")
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def database_url() -> str:
    if not DATABASE_URL:
        raise RuntimeError("DIARY_DATABASE_URL が無い。手元は `tool.aws.rds --serve` の転送と、"
                           "SessionStart フックか .vscode が渡す DIARY_DATABASE_URL で RDS に繋ぐ(.claude/docs/setup.md)")
    return DATABASE_URL


def make_url_engine(url: str, iam_auth: bool = False):
    if make_url(url).get_backend_name() == "sqlite":
        return create_engine(url, hide_parameters=True)
    # hide_parameters: 渡した値(日記の本文)が、誤りの文言からログに出ないようにする
    # Lambda は凍結をはさんで接続を使い回し、手元の転送は 1 時間で張り直すので、切れた接続を使う前に確かめる
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=300, hide_parameters=True)
    if iam_auth:
        _use_iam_auth_token(engine)
    return engine


def _use_iam_auth_token(engine) -> None:
    # RDS の IAM データベース認証のトークンは 15 分で切れるので、接続を張るたびに作る。
    # 署名は手元で作るので、NAT の無い VPC の中の Lambda からでも外へ出ずに済む
    import boto3

    rds = boto3.client("rds")
    signed_for: dict[tuple[str, int], tuple[str, int]] = {}

    def rds_endpoint(host: str, port: int) -> tuple[str, int]:
        if host not in _LOOPBACK_HOSTS:
            return host, port
        if (host, port) not in signed_for:
            values = boto3.client("ssm").get_parameters(Names=list(_RDS_ENDPOINT_PARAMETERS))["Parameters"]
            found = {value["Name"]: value["Value"] for value in values}
            endpoint, rds_port = (found[name] for name in _RDS_ENDPOINT_PARAMETERS)
            signed_for[(host, port)] = (endpoint, int(rds_port))
        return signed_for[(host, port)]

    @event.listens_for(engine, "do_connect")
    def _set_token(dialect, conn_rec, cargs, cparams):
        host, port = rds_endpoint(cparams["host"], int(cparams.get("port", 5432)))
        cparams["password"] = rds.generate_db_auth_token(
            DBHostname=host, Port=port, DBUsername=cparams["user"], Region=rds.meta.region_name)


def _no_database(*args, **kwargs):
    database_url()


# URL が無ければ、繋いだ時点で database_url() の理由で止まる engine にする
engine = (make_url_engine(DATABASE_URL, iam_auth=DATABASE_IAM_AUTH) if DATABASE_URL
          else create_engine("postgresql+psycopg://", creator=_no_database))


def get_env_session():
    """誰の行を扱うかを伝えないセッション。diary_app で繋いでいれば、どの行も見えない。入口と API は `user_session` を使う。"""
    return Session(engine)


def user_session(user_id: str) -> Session:
    """`user_id` の人の行だけを読み書きできるセッション。"""
    if not user_id:
        raise ValueError("user_id が空")
    return Session(engine, info={USER_ID_SETTING: user_id})


def all_reminders_session() -> Session:
    """全員の知らせ(reminder)を読み書きできるセッション。日記は、`act_as` で人を決めるまで見えない。"""
    return Session(engine, info={ALL_REMINDERS_SETTING: "on"})


def _set_locally(s: Session, name: str, value: str) -> None:
    s.execute(select(func.set_config(name, value, True)))


def act_as(s: Session, user_id: str) -> None:
    """今のトランザクションの残りを、`user_id` の人として進める。"""
    _set_locally(s, USER_ID_SETTING, user_id)


@contextmanager
def all_reminders(s: Session) -> Iterator[None]:
    """この中でだけ、ほかの人の知らせにも触れる。"""
    _set_locally(s, ALL_REMINDERS_SETTING, "on")
    yield
    _set_locally(s, ALL_REMINDERS_SETTING, "")


@event.listens_for(Session, "after_begin")
def _tell_whose_rows(s: Session, _transaction, connection) -> None:
    # トランザクションの中だけの設定にする。接続は使い回すので、残すと次の人の要求が前の人の行を読む
    for name in (USER_ID_SETTING, ALL_REMINDERS_SETTING):
        if name in s.info:
            connection.execute(select(func.set_config(name, s.info[name], True)))
