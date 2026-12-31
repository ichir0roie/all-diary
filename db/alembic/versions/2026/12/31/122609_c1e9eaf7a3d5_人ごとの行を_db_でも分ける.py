"""人ごとの行を db でも分ける

Revision ID: c1e9eaf7a3d5
Revises: d055aee5d9d6
Create Date: 2026-12-31 12:26:09.809677

ほかのマイグレーションと違い、コードを先に出してから当てる。前のコードは誰の行を扱うかを db に伝えないので、先に当てると
どの日記も見えなくなり、書き込みもはじかれる(消えはしない。コードを出せば戻る)。
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c1e9eaf7a3d5'
down_revision: Union[str, Sequence[str], None] = 'd055aee5d9d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 行の守り。ここに写しを置くのは、schema.py を後で直したときにこのマイグレーションの意味が変わらないようにするため
_OWN_ROWS = "user_id = (SELECT nullif(current_setting('diary.user_id', true), ''))"
_POLICIES = (
    ('tag', 'own_rows', _OWN_ROWS),
    ('diary', 'own_rows', _OWN_ROWS),
    ('comment', 'own_rows', _OWN_ROWS),
    ('diary_embedding', 'own_rows', f"diary_id IN (SELECT id FROM diary WHERE {_OWN_ROWS})"),
    ('reminder', 'own_rows', _OWN_ROWS),
    ('reminder', 'all_reminders', "(SELECT current_setting('diary.all_reminders', true)) = 'on'"),
)
_TABLES = ('tag', 'diary', 'comment', 'diary_embedding', 'reminder')


def upgrade() -> None:
    """Upgrade schema."""
    # 持ち主の食い違う行(ほかの人の日記へのコメント・ほかの人のタグ)があれば、外部キーを足すところで止まり、何も変わらない
    op.create_unique_constraint('uq_diary_id_user_id', 'diary', ['id', 'user_id'])
    op.create_unique_constraint('uq_tag_id_user_id', 'tag', ['id', 'user_id'])
    op.drop_constraint('diary_tag_id_fkey', 'diary', type_='foreignkey')
    op.create_foreign_key('diary_tag_id_user_id_fkey', 'diary', 'tag', ['tag_id', 'user_id'], ['id', 'user_id'], ondelete='SET NULL (tag_id)')
    op.drop_constraint('comment_diary_id_fkey', 'comment', type_='foreignkey')
    op.create_foreign_key('comment_diary_id_user_id_fkey', 'comment', 'diary', ['diary_id', 'user_id'], ['id', 'user_id'])
    op.drop_constraint('comment_tag_id_fkey', 'comment', type_='foreignkey')
    op.create_foreign_key('comment_tag_id_user_id_fkey', 'comment', 'tag', ['tag_id', 'user_id'], ['id', 'user_id'], ondelete='SET NULL (tag_id)')

    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    for table, name, rows in _POLICIES:
        op.execute(f"CREATE POLICY {name} ON {table} USING ({rows})")


def downgrade() -> None:
    """Downgrade schema."""
    for table, name, _ in _POLICIES:
        op.execute(f"DROP POLICY {name} ON {table}")
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_constraint('comment_tag_id_user_id_fkey', 'comment', type_='foreignkey')
    op.create_foreign_key('comment_tag_id_fkey', 'comment', 'tag', ['tag_id'], ['id'], ondelete='SET NULL')
    op.drop_constraint('comment_diary_id_user_id_fkey', 'comment', type_='foreignkey')
    op.create_foreign_key('comment_diary_id_fkey', 'comment', 'diary', ['diary_id'], ['id'])
    op.drop_constraint('diary_tag_id_user_id_fkey', 'diary', type_='foreignkey')
    op.create_foreign_key('diary_tag_id_fkey', 'diary', 'tag', ['tag_id'], ['id'], ondelete='SET NULL')
    op.drop_constraint('uq_tag_id_user_id', 'tag', type_='unique')
    op.drop_constraint('uq_diary_id_user_id', 'diary', type_='unique')
