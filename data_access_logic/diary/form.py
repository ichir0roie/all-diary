from datetime import date
from typing import Annotated

from pydantic import Field

from data_access_logic.material import Form, JstTime
from db.schema import EMBEDDING_DIMENSIONS

Vector = Annotated[list[Annotated[float, Field(allow_inf_nan=False)]],
                   Field(min_length=EMBEDDING_DIMENSIONS, max_length=EMBEDDING_DIMENSIONS)]


class DiaryCreateForm(Form):
    text: str = Field(min_length=1)
    # 省けば書き込んだ時刻。今より後は選べない
    time: JstTime | None = None


class DiaryUpdateForm(Form):
    text: str = Field(min_length=1)


class DaySpanForm(Form):
    """日本時間の日付の範囲。両端を含む。"""

    start_date: date
    end_date: date


class DiarySearchForm(Form):
    # 探す言葉。空白(全角も)で区切ると、すべてを含む日記に絞る
    words: str = Field(min_length=1)
    # 日本時間の日付で、両端を含む。省いた端は限らない
    start_date: date | None = None
    end_date: date | None = None
    limit: int = Field(default=50, ge=1)


class FutureDiaryCreateForm(Form):
    text: str = Field(min_length=1)
    # 届ける日(日本時間)。その日の 0 時に届く。明日より前は選べない
    deliver_on: date


class VectorSearchForm(Form):
    model: str
    embedding: Vector
    # 埋め込んだ文章の文字数。短い文章どうしは、中身が違っても近く出るので、長さで比べ方を変える
    letters: int = Field(ge=1)
    limit: int = Field(default=20, ge=1, le=100)


class EmbeddingForm(Form):
    diary_id: int
    # `ListStaleEmbeddings` が本文と一緒に返した値。作っているあいだに本文が変わっていれば、次にまた古いとみなされる
    source_hash: str
    embedding: Vector


class EmbeddingsForm(Form):
    model: str
    embeddings: list[EmbeddingForm] = Field(max_length=200)
