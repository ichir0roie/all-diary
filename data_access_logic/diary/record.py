from datetime import date
from typing import ClassVar

from sqlalchemy.orm import selectinload

from data_access_logic.comment.record import CommentRecord
from data_access_logic.material import JstTime, Material
from data_access_logic.tag.record import TagRecord
from db.schema import Comment, Diary


class DiaryRecord(Material):
    LOAD_OPTIONS: ClassVar[tuple] = (selectinload(Diary.tag), selectinload(Diary.comments).selectinload(Comment.tag))

    id: int
    time: JstTime
    # 未来へ送った日記の、書いた時刻(`time` は届いた時刻)。ふだんの日記は None
    written_at: JstTime | None
    tag: TagRecord | None
    text: str
    comments: list[CommentRecord]


class DeletedDiary(Material):
    id: int
    # 日記と一緒に消したコメントの数
    comments: int


class FutureDiaryRecord(Material):
    """封をした未来の日記。届くまで本文は返さない。"""

    id: int
    # 届く時刻
    time: JstTime
    written_at: JstTime


class OnThisDayYear(Material):
    """ある年の、同じ月日の前後の日記。"""

    year: int
    start_date: date
    end_date: date
    diaries: list[DiaryRecord]


class DiaryNote(Material):
    """日記に添える、別の日記の控え。"""

    id: int
    time: JstTime
    text: str


class NearbyDiary(Material):
    diary: DiaryRecord
    # この日記にいちばん似た、表に出ていない日記。似たものが無ければ None
    similar: DiaryNote | None


class NearbyYear(Material):
    """ある年の `day` に近い日記。"""

    day: date
    diaries: list[NearbyDiary]


class DiarySpan(Material):
    """頼まれた日付の範囲(両端を含む)と、その間の日記。"""

    start_date: date
    end_date: date
    diaries: list[DiaryRecord]


class DayCount(Material):
    """日本時間の暦の日ごとの、日記の件数と文字数。"""

    day: date
    diaries: int
    chars: int


class FoundDiaries(Material):
    # 言葉の当てはまる日記の数。`diaries` は新しい順の頭の何件か
    total: int
    diaries: list[DiaryRecord]


class SimilarDiary(Material):
    # 意味の近さ。1 が同じ向きで、`similar_query.MIN_SCORE` より近いものだけを出す
    score: float
    diary: DiaryRecord


class StaleDiary(Material):
    """埋め込みが無いか、埋め込んだあとに本文かモデルの変わった日記。"""

    diary_id: int
    text: str
    source_hash: str


class StaleDiaries(Material):
    # 埋め込みの古い日記の数。`diaries` は新しい順の頭の何件か
    total: int
    diaries: list[StaleDiary]


class StoredEmbeddings(Material):
    stored: int
