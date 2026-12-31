db を読み書きする処理と、それを呼ぶ入口を置く場所。claude と API は、どちらもここの処理を使う。
**claude が db を触る操作の前にこの readme を引く。**

入口は `<領域>/<動詞_対象>.py` に一つずつ置いたクラス。同じ入口を、呼ぶ側が次のように使い分ける。

- claude が CLI から: インスタンス化して `show()` を呼ぶ。結果を JSON で print する
  (CLI 引数のパースはしない。`if __name__ == "__main__"` も置かない)
- 結果を同じ python の中で続けて使う: print せずに返す `run()` を呼ぶ
- API: 自分の開いたセッションで `execute(s)` を呼び、レスポンスのモデルをそのまま使う

    from data_access_logic.diary.list_diaries import ListDiaries
    ListDiaries("<ユーザーの sub>", start_date=date(2026, 9, 1), end_date=date(2026, 9, 30)).show()

db の触り方(入口越し・読み取り)は `.claude/docs/db.md` を見る。ユーザが書いて読む窓口は `gui/`。

## 誰の行か

日記・コメントは人ごとの行。どの入口も最初の引数に `user_id`(Cognito のユーザーの sub)を取り、その人の行だけを読み書きする。
他の人の行は、無い行と同じに扱う(`UnknownRecordError`。API では 404)。API では、画面の route handler が確かめた人を
`x-diary-user` で渡す(`gui/api/user.py`)。

入口が開くセッションは、`user_id` の人の行だけが見えるもの(`db.schema.user_session`)。`execute(s)` に自分でセッションを渡すときも、これで開く
(ほかの開き方では、誤りにならずに 0 件が返る)。

例外は、書いていない日の知らせを送る側(`infra/lambda/reminder`)だけが呼ぶ `ClaimDueReminders` と `ForgetEndpoints`。全員の知らせを扱うので、
API でも `/internal/*` に分けて置き、送る側の合言葉だけを通す。日記の本文は返さない。

## 引数とレスポンス

行の中身を渡す引数は、dict や JSON の文字列ではなく pydantic のモデルで渡す。モデルは領域ごとの
`data_access_logic/<領域>/form.py` にあり、スキーマに無い欄が混ざっていたらそこで止まる(`extra="forbid"`)。

    from data_access_logic.diary.commit_diary import CommitDiary
    from data_access_logic.diary.form import DiaryCreateForm
    CommitDiary("<ユーザーの sub>", DiaryCreateForm(text="今日は…", time="2026-10-01 21:00")).show()

| 入口 | 引数のモデル |
| --- | --- |
| `CommitDiary` | `diary.form.DiaryCreateForm` |
| `UpdateDiary` | `diary.form.DiaryUpdateForm` |
| `SendFutureDiary` | `diary.form.FutureDiaryCreateForm` |
| `SearchDiaries` | `diary.form.DiarySearchForm` |
| `ListDiariesInSpans` | `diary.form.DaySpanForm` のリスト |
| `CommitComment` | `comment.form.CommentCreateForm` |
| `UpdateComment` | `comment.form.CommentUpdateForm` |
| `CommitTag` | `tag.form.TagCreateForm` |
| `UpdateTag` | `tag.form.TagUpdateForm` |
| `SetDiaryTag` / `SetCommentTag` | `tag.form.TagChoiceForm` |
| `SetReminder` | `reminder.form.ReminderForm` |

(モジュールはどれも `data_access_logic.` を頭に付ける)

`run()` は、入口が組んだレスポンスのモデルを `model_dump(mode="json")` した dict(一覧はそのリスト)を返す。
時刻は日本時間の `"2026-10-01T21:00:00+09:00"` の文字列になる。入口に渡す時刻は、時差の無いもの(`"2026-10-01 21:00"`)なら日本時間として読む。
レスポンスのモデルは、行を写したものが `data_access_logic/<領域>/record.py`(`*Record` など)にある。

## 依頼内容 → 呼ぶコード

`data_access_logic.` を頭に付けて import する。

| 依頼内容(言い回しの例) | 呼ぶコード |
| --- | --- |
| 「この期間の日記」「先週の日記を見せて」 | `diary.list_diaries.ListDiaries(user_id, start_date=None, end_date=None)`。日本時間の日付で、両端を含む。コメント付きで時刻の順に返す。省いた端は限らない |
| 「この期間とこの期間の日記」「毎年の今週の日記」 | `diary.list_diaries_in_spans.ListDiariesInSpans(user_id, [DaySpanForm(start_date=…, end_date=…), …])`。範囲(日本時間の日付で両端を含む。100 個まで)ごとに `{"start_date", "end_date", "diaries"}` を頼んだ順に返す。範囲が重なれば、その日記はどちらにも入る。一度の問い合わせで読む |
| 「この日記を見せて」 | `diary.read_diary.ReadDiary(user_id, diary_id)`。コメント付き |
| 「日記を書いて」「日記を足して」 | `diary.commit_diary.CommitDiary(user_id, DiaryCreateForm(text=…, time=None))`。`time` を省けば今の時刻 |
| 「この日記を書き直して」 | `diary.update_diary.UpdateDiary(user_id, diary_id, DiaryUpdateForm(text=…))`。本文だけを変え、時刻は変えない |
| 「この日記を消して」 | `diary.delete_diary.DeleteDiary(user_id, diary_id)`。付いたコメントごと消す。`{"id", "comments": 消したコメントの数}` を返す |
| 「未来の自分へ日記を送って」 | `diary.send_future_diary.SendFutureDiary(user_id, FutureDiaryCreateForm(text=…, deliver_on=date(…)))`。`deliver_on`(明日より後)の日本時間 0 時を `time` に、今を `written_at` に入れる。届くまでは封をし、どの入口も読まない・書き直さない・コメントを足さない(`common_query.delivered` / `own_diary`) |
| 「まだ届いていない日記は?」 | `diary.list_future_diaries.ListFutureDiaries(user_id)`。届く時刻と書いた時刻だけ(本文は返さない) |
| 「今頃の日記を何年分か」「この日に近い日記」 | `diary.list_nearby_diaries.ListNearbyDiaries(user_id, day, years=3, per_year=6)`。`day` と同じ月日に近い日記を、`day` の年から `years` 年分、年ごとに `per_year` 件ずつ、新しい年から `[{"day", "diaries": [{"diary", "similar"}]}]` で返す(年の中は時刻の順)。`similar` は、いちばん似た日記の控え(`{"id", "time", "text"}`)で、ここに並ばない日記から選び、似たものが無ければ null。日記の無い日は飛ばして次に近いものを取り、前後半年より遠くへは探しに行かない |
| 「◯年前の今日の日記」「毎年のこの日」 | `diary.list_on_this_day.ListOnThisDay(user_id, day, around_days=0)`。`day` と同じ月日の前後 `around_days` 日(30 まで)の日記を、書き始めた年から `day` の年まで、新しい年から年ごとに返す。日記の無い年も空で返す。2 月 29 日はうるう年でない年では 2 月 28 日 |
| 「何日続けて書いている?」「最長で何日?」 | `habit.read_habit.ReadHabit(user_id)`。今続いている日数(今日まだ書いていなければ昨日まで)・いちばん長く続いた期間・書いた日の数と、この 6 週間で書いた日。未来へ送った日記は書いた日に、書き足した過去の日記はその日記の日に数える。本文は返さない |
| 「日ごとに何件書いた?」 | `diary.count_diaries_by_day.CountDiariesByDay(user_id, start_date=None, end_date=None)`。日本時間の暦の日ごとの件数と文字数。書いた日だけ。本文は返さない |
| 「◯◯と書いた日記を探して」「去年の夏に△△のことを書いた日記」 | `diary.search_diaries.SearchDiaries(user_id, DiarySearchForm(words=…, start_date=None, end_date=None, limit=50))`。空白で区切った言葉のどれもが、本文かコメントに(打ったとおりに)含まれる日記を、新しい順に返す。期間は日記の日付(日本時間で両端を含む)。`{"total", "diaries"}` を返す |
| 「この日記に似た日記」 | `diary.list_similar_diaries.ListSimilarDiaries(user_id, diary_id, limit=20)`。意味の近い日記を `[{"score", "diary"}]` で近い順に返し、元の日記は除く。言葉が違っても話が近ければ出る。元の日記にまだ埋め込みが無ければ空(画面の日記のページを開くと作られる)。比べ方は `query/similar_query.py`。他の人の日記・まだ届いていない日記は `UnknownRecordError` |
| 「この文章に似た日記」 | `diary.search_diaries_by_vector.SearchDiariesByVector(user_id, VectorSearchForm(model=…, embedding=…, limit=20))`。文章を埋め込んだベクトルを渡す。ベクトルを作るのは画面のサーバー(`gui/web/lib/embedding.ts`)なので、文章から探すなら画面の Similar を使う |
| (画面のサーバー用)埋め込みを作り直す | `diary.list_stale_embeddings.ListStaleEmbeddings(user_id, limit=96)` が、埋め込みが無いか古い日記の本文を新しい順に返し、`diary.store_embeddings.StoreEmbeddings(user_id, EmbeddingsForm(model=…, embeddings=[…]))` が作ったベクトルを書く。本文を書く入口は、埋め込みを気にしなくてよい(本文のハッシュが食い違えば古いとみなす) |
| 「この日記のコメント」 | `comment.list_comments.ListComments(user_id, diary_id)` |
| 「このコメントを見せて」 | `comment.read_comment.ReadComment(user_id, comment_id)` |
| 「このコメントを書き直して」 | `comment.update_comment.UpdateComment(user_id, comment_id, CommentUpdateForm(text=…))`。時刻は変えない |
| 「このコメントを消して」 | `comment.delete_comment.DeleteComment(user_id, comment_id)` |
| 「この日記にコメントして」 | `comment.commit_comment.CommitComment(user_id, CommentCreateForm(diary_id=…, text=…, time=None))`。自分の日記にだけ足せる |
| 「タグの一覧」「どのタグがいくつ付いている?」 | `tag.list_tags.ListTags(user_id)`。タグを名前の順に、付けた日記・コメントの数と返す(`[{"tag": {"id", "name"}, "diaries", "comments"}]`) |
| 「タグを作って」 | `tag.commit_tag.CommitTag(user_id, TagCreateForm(name=…))`。名前の前後の空白は落とす。同じ人が同じ名前のタグを持っていれば `ValueError` |
| 「このタグの名前を変えて」 | `tag.update_tag.UpdateTag(user_id, tag_id, TagUpdateForm(name=…))`。付けた日記・コメントはそのまま |
| 「このタグを消して」 | `tag.delete_tag.DeleteTag(user_id, tag_id)`。付いていた日記・コメントは消さず、タグ無し(`tag_id` が NULL)に戻す。`{"id", "diaries", "comments"}`(タグを外した数)を返す |
| 「このタグの日記」「◯◯か△△のタグが付いた日記を見せて」 | `diary.list_tagged_diaries.ListTaggedDiaries(user_id, tag_ids)`。`tag_ids` のタグのどれか(OR)が、日記か、そのコメントのどれかに付いた日記と、本文にそのタグの名前が含まれる日記を、コメント付きで新しい順に返す。他の人のタグが混ざれば `UnknownRecordError` |
| 「この日記にタグを付けて」「タグを外して」 | `diary.set_diary_tag.SetDiaryTag(user_id, diary_id, TagChoiceForm(tag_id=…))`。日記に付くタグは一つ。`tag_id=None` で外す。自分のタグだけ付けられる。まだ届いていない日記には付けられない |
| 「このコメントにタグを付けて」 | `comment.set_comment_tag.SetCommentTag(user_id, comment_id, TagChoiceForm(tag_id=…))`。決まりは `SetDiaryTag` と同じ |
| 「書いていない日の知らせはどの端末に付いている?」 | `reminder.list_reminders.ListReminders(user_id)`。端末(ブラウザの購読)ごとの届け先と時刻 |
| 「知らせの時刻を変えて」「この端末の知らせをやめて」 | `reminder.set_reminder.SetReminder(user_id, ReminderForm(endpoint=…, p256dh=…, auth=…, remind_at=…))`(届け先が同じなら時刻を変える)、`reminder.delete_reminder.DeleteReminder(user_id, reminder_id)`。新しく付けるのは、ブラウザの許可が要るので画面から |
| (人の依頼では呼ばない)今送る知らせを引き取る・もう無い届け先を消す | `reminder.claim_due_reminders.ClaimDueReminders()`・`reminder.forget_endpoints.ForgetEndpoints(endpoints)`。引き取ると今日の分は済んだことになり、もう届かない |
| 「日記の CSV を取り込んで」「前の db から移して」 | `csv_file.import_diary_csv.ImportDiaryCsv(user_id, csv_text)`。列は `id,text,time`、未来へ送った日記は `written_at` も(以前の CSV の `user_id` の列は読まない)。時刻は `2021-01-02 09:00:00.000000` のような日本時間か、時差付きの ISO 8601。CSV の `id` は `migration_id` に残す。時刻と本文が同じ日記は、CSV の中では先の行を取り、db に既にあれば足さない(取り込み直しても重ならない)。`{"added", "skipped"}` を返す |
| 「コメントの CSV を取り込んで」 | `csv_file.import_comment_csv.ImportCommentCsv(user_id, csv_text)`。列は `id,diary_id,text,time`。`diary_id` は日記の CSV の `id` で、先に取り込んだ日記(`migration_id`)を指す。指す日記が無ければ一件も足さずに止まる |
| 「以前の db ファイルに誰の日記が入っている?」 | `legacy_db.summarize_legacy_db.SummarizeLegacyDb(sqlite_bytes)`。以前の API の SQLite の db ファイル(`open(path, "rb").read()`)の、人(以前の Cognito のユーザーの sub)ごとの日記・コメントの件数と期間。db(RDS)には触れない |
| 「以前の db ファイルから取り込んで」「旧環境の最新を移して」 | `legacy_db.import_legacy_db.ImportLegacyDb(user_id, sqlite_bytes, source_user_id)`。`source_user_id` の日記と、その日記へのコメントを `user_id` の人の行として足す。以前の id は `migration_id` に残す。時刻と本文が同じ日記・コメントが既にあれば足さないので、新しい db ファイルで取り込み直せば増えた分だけが入る。`{"diaries": {"added", "skipped"}, "comments": {…}}` を返す |
| 「日記を CSV に書き出して」 | `csv_file.export_diary_csv.ExportDiaryCsv(user_id)`。`ImportDiaryCsv` で取り込み直せる形(`id,text,time,written_at`。まだ届いていない日記も、封をしたまま書き出す)。`{"text", "rows"}` を返す |
| 「コメントを CSV に書き出して」 | `csv_file.export_comment_csv.ExportCommentCsv(user_id)`。`diary_id` は日記の id(`ExportDiaryCsv` の `id`) |
| 「この人の日記を全部消して」(使うのをやめた人) | `user.delete_user_rows.DeleteUserRows(user_id, expected_diaries=…)`。日記・コメント・タグ・知らせを残らず消す。戻せないので、消す人と件数をユーザに確かめてから呼ぶ。`expected_diaries` が今の日記の数(まだ届いていない日記も数える)と違えば何も消さない。先にログインを止める(`.docs/security.md` の「使う人を足す・やめさせる」) |

## 入口の作り方

- 置き場所は `data_access_logic/<領域>/<動詞_対象>.py`。クラス名は動詞と対象(`CommitDiary`)
- 読むだけなら `entrypoint.SessionEntrypoint`、書くなら `entrypoint.CommitEntrypoint` を継ぎ、`execute(s)` を書く。
  `CommitEntrypoint` の `execute` は入口のトランザクションの中で走るので、中で commit しない。
  `__init__` は `user_id` を最初の引数で受けて `self.user_id` に入れる(基底がこれでセッションを開く)
- 引数の型・レスポンスのモデル・リレーションの読み方は `.claude/docs/data-access.md`
- API から呼ぶなら `gui/api/app.py` にエンドポイントを足し、`.venv/bin/python -m gui.api.dump_openapi` と
  `(cd gui/web && npm run types)` で画面の型を作り直す
- 足したら、上の対応表に行を足し、`tests/claude_interface/` にテストを足す
