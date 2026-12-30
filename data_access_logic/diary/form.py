from datetime import date

from pydantic import Field

from data_access_logic.material import Form, JstTime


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
