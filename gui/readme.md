# gui — 日記の画面と API

日記を書いて読むための道具。API(`gui/api`、FastAPI)と画面(`gui/web`、Next.js)の二つ。

- 日記の画面(`/`。初期画面): 今日と同じ月日に近い日記を 6 件ずつ、今年・去年・一昨年の列に詰めて並べる(日記の無い日は飛ばす。
  前後半年より遠くへは探しに行かない)。一度に読み切り、スクロールしても読み足さない。同じ月日の日記には左に線を付け、長い日記は
  「Show more」で開く。似た日記のある日記には、いちばん似たもの(表に出ていない日記から選ぶ)を一行添え、押すとその日の近くを出す。
  スクロールするのは中央の表だけで、書く欄と右の欄は動かない。狭い画面では画面ごとスクロールし、年の列を横に送って読む。
  `/?day=YYYY-MM-DD` で開くとその日の近くを出す(同じ日・ヒートマップ・似た日記・タグから飛ぶ先)。
  似た日記の結果も、中央に同じ表で出す(`/?similar=ID` でその日記に似たもの)。左から新しい年の列にし、列の中は日付の順に並べ、
  日記の無い年・日は詰める。今日の表でないときは、上の「Back to today」で戻る。
  右の欄(狭い画面では下。似た日記の欄だけは表の上)に、次をまとめる
  - Habit: 続ける画面(`/habit`)と同じ、続けて書いている日数・最長・書いた日の数と、直近 20 週の書いた日。日を押すとその日の近くを出す
  - Similar diaries: 打った文章に意味の近い日記を、中央の表に出す。日記のメニューの「Similar diaries」で、その日記に近いものも出せる
  - Tag Search: タグの一覧。押すとタグで探す画面を開く
  日記を押すと「Comment / Similar diaries / Tag… / Edit / Delete」、コメントを押すと「Tag… / Edit / Delete」のメニューが開く
  (日記を消すと付いたコメントも消える。このメニューは同じ日・似た日記の画面の日記でも同じ)。
  「Tag…」は、既にあるタグから選ぶか、打った名前で新しく作って付ける(日記・コメントに一つずつ。「No tag」で外す)。
  下の欄で日記を書く。書くと、似た日記を近い順に 10 件まで選び、書いた日記(左に線を付ける)と一緒に中央の表に出す
  (無い・探せないときは、書いた日記の入った今日の表のまま。画面を開き直すと今日の表に戻る)。
  表の上には、書いた日記と表に並ぶ日記を Claude が見比べて書いたコメントを出す。保存はせず、「×」で閉じるか、次に投稿するか、
  画面を開き直すと消える(下の「AI のコメントの仕組み」)。
  書きかけはその端末に残り、投稿する前に画面を閉じても、次に開いたとき続きから書ける
  (投稿・サインアウト・別の人のログインで消え、7 日たったものも消す。過去の日に書き足す画面 `/past` の欄も同じ)。「Send to future…」は、届ける日を選んで日記を未来へ送る(その日の 0 時まで封をし、届くとその日の日記として並ぶ)
- 盤の画面(`/board`): 同じ月日を年ごとに横に並べ、上下に日、左右に年をどこまでもたどる。
  `/board?day=YYYY-MM-DD` で開くとその日を出す。狭い画面では今年の一週間だけを出す
- タグで探す画面(`/tag-search`): 今あるタグを押して選ぶ(いくつでも。もう一度押すと外す)。選んだタグのどれか(OR)が日記か、
  そのコメントに付いた日記を新しい順に並べる(その日の近くを開くリンク付き)。`/tag-search?tag=ID&tag=ID` で開くとそのタグを選んで出す。
  タグの一覧の右の「Edit」で、一覧がタグを作る・名前を変える・消す表に替わる(「Done」で戻る)。タグごとに付けた日記・コメントの数を出す。
  消したタグが付いていた日記・コメントは消えず、タグ無しに戻る
- 言葉で探す画面(`/search`): 打った言葉を本文かコメントに含む日記を、新しい順に並べる(言葉に印を付ける)。空白で区切ると、すべてを含む
  日記に絞る。From / To で期間を絞れる。言葉が違っても話の近い日記を探すのは似た日記の画面
- 同じ日の画面(`/on-this-day`): 今日と同じ月日の日記を、書き始めた年から今年まで年ごとに縦に並べる。Day で日をずらし、
  Range で前後何日まで含めるかを選ぶ
- 似た日記の画面(`/similar`): 打った文章に似た日記を、日記の画面と同じ表(年ごとの列)に並べる。
  似ているかは、本文を Amazon Bedrock で埋め込んだベクトルの近さで決める(下の「似た日記の仕組み」)
- ヒートマップの画面(`/heatmap`): 書いた日を、年ごとのカレンダーに一色の濃さで並べる。件数と文字数を切り替えられ、日を押すとその日の近くを開く
- 続ける画面(`/habit`): 日記を続けて書いている日数・いちばん長く続いた日数・書いた日の数と、この 6 週間のうち書いた日を並べる
  (日を押すとその日の近くを開く)。今日まだ書いていなくても、昨日まで続いていれば途切れたことにしない。未来へ送った日記は書いた日に、
  書き足した過去の日記はその日記の日に数える。続いている日数はナビの「Habit」の横にも出し、日記を書くと数え直す。
  下の「Reminder」で、今日まだ書いていないときに、選んだ時刻(日本時間、30 分ごと)に端末へ知らせる(Web Push。端末ごとに付ける)。
  iPhone・iPad はホーム画面に入れて開いたときだけ、Brave は設定の「Use Google services for push messaging」を入れたときだけ使える。
  サインアウトした端末には出さない。送る側は `.docs/aws-deploy.md` の「書いていない日の知らせ」で建て、建てるまでは案内だけを出す
- データの画面(`/data`): 取り込みと書き出し。以前の API の SQLite の db ファイルを選ぶと、中の人ごとの件数を出し、選んだ人の日記と
  コメントを自分の行として取り込む。日記・コメントの CSV の取り込みと、取り込み直せる形の CSV の書き出しもここ。
  どの取り込みも、時刻と本文が同じ行が既にあれば足さないので、同じファイルや新しいファイルを取り込み直してよい

## 構成の決め方

列の定義(`db/schema.py`)、値の型(時刻の時差)、確定のときの検証(自分の日記か)はすべて python 側にある。
Next.js から db を直接開くと、その全部を TypeScript にもう一度書くことになり、正が二つになる。そのため API は FastAPI で python 側に置き、
読み書きは `data_access_logic/` の入口(`execute(s)`)を通す。
型は FastAPI の OpenAPI(`gui/api/openapi.json`)から `gui/web/lib/openapi.d.ts` を生成して合わせる。
画面に出す文言(ボタン・見出し・状態表示など、英語)は `gui/web/lib/text.ts` の `T` に集め、ページ・コンポーネントには直書きしない。

誰の日記かは、画面の Next.js のサーバー(`gui/web/lib/apiServer.ts`)が決める。Cognito のトークン(クッキー)を
公開鍵で確かめ、その人の sub を `x-diary-user` に入れて API へ流す。ブラウザから来た同じ名前の見出しは流さない。
ログインを掛けない手元では、`DIARY_LOCAL_USER_ID`(既定 `local`)の人として流す。

## 起動

リポジトリのルートで(環境変数は他の python と同じ。db は `DIARY_DATABASE_URL` の RDS で、踏み台越しの転送を先に張っておく。
`.claude/docs/setup.md`)。API と画面を一緒に起こしてブラウザで開くのは `gui.dev`。
`gui/web/node_modules` が無ければ先に `npm install` を回す。VS Code のタスクは本番の db には繋がず、開発用の db だけを使う(次の「モックの日記で試す」)。

```
.venv/bin/python -m gui.dev              # API :8766 + 画面 :3001 を起こし、http://localhost:3001 を開く。Ctrl+C で両方止める
                                          # 片方が落ちてももう片方は止めず、落ちた方だけ自動で再起動する
.venv/bin/python -m gui.dev --no-browser # 開かない。--api-port / --web-port でポートを変える
.venv/bin/python -m gui.dev --browser-only # API・画面はすでに起きている前提で、ブラウザだけ開く
```

ポートは ai-novel-core の GUI(8765 / 3000)と同時に動かせるよう分けてある。ポートが既に使われていれば(前回の起動の残りなど)、
それを聞いている処理を止めてから起こす。`next dev` はビルド先(`gui/web/.next`)ごとに 1 つしか動かせないので、
2 つ目を起こすときは環境変数 `DIARY_WEB_DIST_DIR` でビルド先を分ける(テスト用は `.next-test`)。
画面は `localhost` で開く(`127.0.0.1` だと `next dev` が開発用の読み込みを弾く)。

手元で日記を書く人を Cognito の自分と同じにしたいときは、`DIARY_LOCAL_USER_ID` に自分の sub を渡して起こす。

### モックの日記で試す

画面や API を試すだけなら、本物の日記は要らない。手元の開発用の db(`diary_dev`)に、今の前後 10 年へ散らした作り物の日記とコメントを入れ、
そこに向けて起こす(転送は要らない)。VS Code なら タスク `mock db_reset` のあとに `mock app`(`.vscode/tasks.json`)。

```
.venv/bin/python -m tool.dev.reset_db    # diary_dev を schema.py から作り直し、日記 3000 件とコメントを入れる。--count / --years / --seed / --user
.venv/bin/python -m tool.dev.mock_data   # 作り直さず、diary_dev の版を上げて local の行だけを入れ直す(引数は同じ)
DIARY_DATABASE_URL=$(infra_local/postgres.sh .venv/bin/python) DIARY_DATABASE_IAM_AUTH=0 .venv/bin/python -m gui.dev
```

別々に起こすなら次の二つ。

```
.venv/bin/python -m uvicorn gui.api.app:app --port 8766 --reload --reload-dir data_access_logic --reload-dir db --reload-dir gui/api
(cd gui/web && npm install && DIARY_API_URL=http://127.0.0.1:8766 npm run dev -- --port 3001)
```

`/api/*` は Next.js の route handler が `DIARY_API_URL`(既定 `http://127.0.0.1:8766`)へ流すので、ブラウザから見ると同じオリジンになる。
流し先が Lambda の関数 URL なら、合言葉を SSM の `/diary/api-keys/gui` から読み、`x-diary-api-key` に付けて流す(`DIARY_API_KEY` があればそれを使う)。
API 側は `DIARY_API_KEYS` に呼ぶ側ごとの鍵の SHA-256 を `gui=sha256:…` の形で持ち、合わない要求を 401 にする(`.docs/aws-deploy.md`)。

## API

| メソッド | パス | 中身 |
| --- | --- | --- |
| GET | `/api/diaries?start_date=&end_date=` | 日本時間の日付(両端を含む)の日記を、コメント付きで時刻の順に(`ListDiaries`) |
| GET | `/api/diaries/{id}` | 日記一件(`ReadDiary`) |
| POST | `/api/diaries` | 日記を足す。`{"text", "time"?}`(`CommitDiary`) |
| PATCH | `/api/diaries/{id}` | 日記の本文を書き直す。`{"text"}`(`UpdateDiary`) |
| DELETE | `/api/diaries/{id}` | 日記を付いたコメントごと消す(`DeleteDiary`) |
| GET | `/api/diaries/nearby?day=` | `day` と同じ月日に近い日記を 6 件ずつ、`day` の年から 3 年分、新しい年から。それぞれに、いちばん似た日記を一件添える(`ListNearbyDiaries`) |
| GET | `/api/diaries/tagged?tag_id=…&tag_id=…` | 選んだタグのどれかが日記か、そのコメントに付いた日記を、コメント付きで新しい順に。他の人のタグが混ざれば 404(`ListTaggedDiaries`) |
| POST | `/api/diaries/search` | `{"words", "start_date"?, "end_date"?, "limit"?}` の言葉を本文かコメントに含む日記の数と、新しい順の頭の `limit` 件(既定 50)(`SearchDiaries`) |
| POST | `/api/embeddings/stale` | 埋め込みが無いか古い日記の数と、新しい順の頭の 96 件の本文(`ListStaleEmbeddings`) |
| PUT | `/api/embeddings` | 作ったベクトルを書く。`{"model", "embeddings": [{"diary_id", "source_hash", "embedding"}]}`(`StoreEmbeddings`) |
| POST | `/api/embeddings/search` | `{"model", "embedding", "limit"?}` のベクトルに意味の近い日記(`SearchDiariesByVector`) |
| GET | `/api/diaries/{id}/similar?limit=` | 日記一件に意味の近い日記を、近い順に(既定 20 件)。元の日記は除く(`ListSimilarDiaries`) |
| GET | `/api/on-this-day?day=&around_days=` | `day` と同じ月日の前後の日記を、年ごとに(`ListOnThisDay`) |
| GET | `/api/diary-counts?start_date=&end_date=` | 日ごとの日記の件数と文字数(`CountDiariesByDay`) |
| GET | `/api/habit` | 日記を続けて書いている日数と、書いた日(`ReadHabit`。本文は返さない) |
| POST | `/api/future-diaries` | 日記を未来へ送る。`{"text", "deliver_on"}`(`SendFutureDiary`) |
| GET | `/api/future-diaries` | まだ届いていない日記の、届く時刻と書いた時刻(`ListFutureDiaries`。本文は返さない) |
| PUT | `/api/diaries/{id}/tag` | 日記にタグを付ける。`{"tag_id"}`(null で外す)(`SetDiaryTag`) |
| GET | `/api/diaries/{id}/comments` | 日記一件のコメント(`ListComments`) |
| GET | `/api/comments/{id}` | コメント一件(`ReadComment`) |
| POST | `/api/comments` | コメントを足す。`{"diary_id", "text", "time"?}`(`CommitComment`) |
| PATCH | `/api/comments/{id}` | コメントの本文を書き直す。`{"text"}`(`UpdateComment`) |
| DELETE | `/api/comments/{id}` | コメントを消す(`DeleteComment`) |
| PUT | `/api/comments/{id}/tag` | コメントにタグを付ける。`{"tag_id"}`(null で外す)(`SetCommentTag`) |
| GET | `/api/tags` | タグを名前の順に、付けた日記・コメントの数と(`ListTags`) |
| POST | `/api/tags` | タグを作る。`{"name"}`。同じ名前があれば 400(`CommitTag`) |
| PATCH | `/api/tags/{id}` | タグの名前を変える。`{"name"}`(`UpdateTag`) |
| DELETE | `/api/tags/{id}` | タグを消し、付いていた日記・コメントをタグ無しに戻す(`DeleteTag`) |
| POST | `/api/csv/{diary\|comment}` | CSV を取り込む。`{"text": CSV の中身}`。`{"added", "skipped"}` を返す |
| GET | `/api/csv/{diary\|comment}` | 取り込み直せる形の CSV(`text/csv`、ダウンロード) |
| POST | `/api/legacy-db/summary` | 以前の SQLite の db ファイル(本文にそのまま。`application/octet-stream`)の、人ごとの件数(`SummarizeLegacyDb`) |
| POST | `/api/legacy-db/import?source_user_id=` | 同じファイルから、`source_user_id` の日記とコメントを取り込む(`ImportLegacyDb`) |
| GET | `/api/reminders` | 知らせの公開鍵と、端末ごとの知らせ(`ListReminders`)。公開鍵が無ければ(知らせを建てていなければ)`null` と空の一覧 |
| PUT | `/api/reminders` | 端末(ブラウザの購読)に知らせを付ける・時刻を変える。`{"endpoint", "p256dh", "auth", "remind_at"}`(`SetReminder`) |
| DELETE | `/api/reminders/{id}` | 端末一つの知らせをやめる(`DeleteReminder`) |
| POST | `/internal/reminders/claim` | 今送る知らせを、全員の分まとめて引き取る(`ClaimDueReminders`)。知らせを送る側の合言葉だけが通る |
| POST | `/internal/reminders/forget` | もう無い届け先を消す。`{"endpoints"}`(`ForgetEndpoints`)。同上 |
| GET | `/api/health` | db の種類(`{"dialect": "postgresql"}`) |
| GET | `/api/ping` | 起きているかだけ(`DIARY_API_KEYS` があっても合言葉なしで通す) |

次の三つは API ではなく画面のサーバーの口。初めの二つは Bedrock を呼んでから上の `/api/embeddings*` に渡し、三つ目は上の口で日記を読んで Claude API に渡す。

| メソッド | パス | すること |
| --- | --- | --- |
| POST | `/api/embeddings/refresh` | 埋め込みの無い・古い日記を一回分(96 件まで)作り直す。`{"refreshed", "remaining"}`。画面が残りの無くなるまで呼ぶ |
| POST | `/api/diaries/similar` | `{"text"}` に意味の近い日記 |
| POST | `/api/diaries/{id}/ai-comment` | 投稿した日記への、Claude のコメント `{"text"}`。何も保存しない。作れなければ 502 |

`/api/ping`・`/api/health`・`/internal/*` 以外は `x-diary-user` が要る(無ければ 401)。他の人の日記・コメント・タグと、まだ届いていない未来の日記は 404。

型を変えたら OpenAPI と TS の型を作り直す。

```
.venv/bin/python -m gui.api.dump_openapi
(cd gui/web && npm run types)
```

## 型と lint とテスト

```
(cd gui/web && npm run typecheck && npm run lint && npm test)
```

## 似た日記の仕組み

- 本文を Amazon Bedrock の `cohere.embed-v4:0`(東京)で 1024 次元のベクトルにし、表 `diary_embedding`(pgvector)に持つ。日記を消せば一緒に消える
- 作るのは画面のサーバー(`lib/embedding.ts`)。API の Lambda は外へ出られない VPC の中にいて、そこから Bedrock を呼ぶには NAT か
  エンドポイントの月額が掛かる。画面のサーバーは VPC の外なので、呼んだ分だけで済む
- 日記の画面を開いたときと、日記を書いたあとに、足りない分だけを作る。初めて開いたときは全部の日記を作る
- 埋め込む文章の前には「今日の日記。」を置く。比べるときは、その人の日記の平均を、短い日記と長い日記で分けて引く
  (`data_access_logic/query/similar_query.py`)。どちらも、「会社」のような短い日記が、中身ではなく短さで「ねむい」などに寄るのを防ぐ
- 作り方を変えたら `EMBEDDING_MODEL` の番号を上げる。次に日記の画面を開いたとき、全部の日記を作り直す
- 手元の `gui.dev` でも、AWS CLI の既定のプロファイルに `bedrock:InvokeModel` があれば動く。無ければ似た日記が出ないだけで、日記は書ける

## AI のコメントの仕組み

- 日記の画面(`/`)の下の欄から投稿するたびに動く。過去の日に書き足す画面(`/past`)や、未来へ送ったときは動かない
- 似た日記を選び終えてから、画面のサーバー(`lib/aiComment.ts`)が Claude API(`claude-opus-5-6`)に次を送る。
  API の Lambda から呼ばないのは、似た日記と同じく外へ出られないため
  - 投稿した日記
  - 表に並ぶほかの日記とそのコメント: 似た日記 10 件まで。無ければ今日の表に並ぶ、今日に近い三年分の日記
  - 続けて書いている日数・最長・書いた日の数
- コメントは画面に出すだけで、db にもブラウザにも残さない
- コメントの書き方(長さ・口調・してはいけないこと)は `lib/aiComment.ts` の `SYSTEM`
- Claude API の鍵は置かない(`lib/claude.ts`)。手元の `gui.dev` は `ant auth login` のログイン(か環境変数 `ANTHROPIC_API_KEY`)を使い、
  AWS では画面のサーバーのロールで名乗る(用意のしかたは `.docs/aws-deploy.md`)。どちらも無ければ、コメントの所に断りが出るだけで、日記は書ける
