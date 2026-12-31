from data_access_logic.material import Material


class DeletedUserRows(Material):
    """消した行の数。日記の埋め込みは日記と一緒に消えるので数えない。"""

    diaries: int
    comments: int
    tags: int
    reminders: int
