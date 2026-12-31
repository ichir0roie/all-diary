# テスト

テストをしてと明確に依頼されたら、そのとき要るテストを `tests/` に書いて実行する(`.venv/bin/python -m pytest tests`)。

- テストは手元の PostgreSQL のテスト用の db(`diary_test`。開発用の db と同じサーバー)だけを読み書きする。
  `tests/conftest.py` で `tool.test` を先に読んで固定する。本番の RDS には書き込まない(`tool.test` は、テスト用の db が
  手元のサーバーを指していなければ止まる)。`DIARY_DEV_DATABASE_URL` が無ければ、`tool.test` がその場で `infra_local/postgres.sh` を回して用意する
  (手元は Docker のコンテナ `diary-postgres`、web のセッションは apt で入れた PostgreSQL)
- テスト用の db は本番を写さず、`schema.py` から空の db を作る(日記は人の書いたものなので、手元にも写さない)。
  行はテストごとに `conftest.py` の `book` が、毎回新しい `user_id` で足す。前のテストの行が残っていても混ざらない
- テストの接続は、本番と同じ権限のロール `diary_app` にする(`tool.test.use_app_role`)。行レベルセキュリティが掛かるので、テストで行を足す・読むときは
  `user_session(<その行の人>)` で開く
- `conftest.py` はテストの始めに `tool.test.ensure_test_db` を回す。テスト用の db が無いときだけ作る。
  マイグレーションを足したあとなどで版の食い違いの警告が出たら、Claude が次のどちらかを回してから続ける(VS Code のタスクには無い)

  | コマンド | すること |
  | --- | --- |
  | `.venv/bin/python -m tool.test.recreate_db` | `diary_test` を消し、`schema.py` から空の db を作り直す。ふつうはこちら |
  | `.venv/bin/python -m tool.test.upgrade_db` | 行を残したまま `alembic upgrade head` で上げる。マイグレーションそのものを試すとき |

- 入口のテストは `tests/claude_interface/`(claude と同じく `show()` を呼ぶ)、API のテストは `tests/api/`(TestClient。
  画面の route handler の代わりに `x-diary-user` を付ける)
- 画面(`gui/web`)のうち、ブラウザの無い所で確かめられる `lib/` の処理のテストは `gui/web/tests/`。node に付いてくる道具だけで動かし、
  依存を足さない(`gui/web` で `npm test`。node は 22.18 以上。型を外して動かすので、読む先は `../lib/….ts` と拡張子まで書く)
- alembic のテスト、ダウングレードのテストはやらない
