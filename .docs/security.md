# 機密情報と守り

日記は書いた人の最も私的な記録で、このリポジトリは公開されている。ここには、どの秘密がどこにあって誰が読めるか、
どの層で何を守っているか、公開する前に手で整える設定、まだ残っている課題をまとめる。
AWS の構成と建て方は [aws-deploy.md](aws-deploy.md)、CI は [ci-cd.md](ci-cd.md)。

## 守るもの

| 守るもの | 重さ | 置き場所 |
| --- | --- | --- |
| 日記・コメントの本文 | 最も重い | RDS(db `diary`)だけ。リポジトリ・ログ・CI には出さない。投稿する前の書きかけだけは、書いている端末のブラウザ(localStorage)に置く。似た日記を探すために、画面のサーバーから Amazon Bedrock へ送る。投稿した日記と、そのとき画面に並ぶ日記・コメントは、AI のコメントを作るために Claude API(Anthropic)へ送る |
| 日記の埋め込み(ベクトル) | 最も重い(本文の中身を推し量れる) | RDS の表 `diary_embedding` だけ。日記を消せば一緒に消える。ブラウザ・ログには出さない |
| ログインの手段 | 重い | Cognito(パスワード)と、ブラウザのクッキー(トークン) |
| AWS への入口 | 重い | 合言葉、RDS のマスターのパスワード、CI のロール |
| 構築の値(アカウント ID・リソースの ID・関数 URL など) | 秘密ではないが足掛かりになる | SSM の `/diary/*`。リポジトリには書かない([aws-deploy.md](aws-deploy.md#構築ごとの設定)) |

## 秘密の置き場所

| 秘密 | 本体の置き場所 | 写しがある所 | 読める者 | 替え方 |
| --- | --- | --- | --- | --- |
| API の合言葉(`gui`) | SSM `/diary/api-keys/gui`(SecureString) | 無し。Lambda の環境変数 `DIARY_API_KEYS`(と CloudFormation の template)には SHA-256 だけを置き、画面のサーバーは実行時に SSM から読んで 5 分だけ持つ | SSM の SecureString を読める人と、Amplify の SSR のコンピュートロール | [aws-deploy.md](aws-deploy.md#守り)の「合言葉を替える」 |
| 知らせを送る側の合言葉(`reminder`) | SSM `/diary/api-keys/reminder`(SecureString) | 無し(Lambda の環境変数には SHA-256 だけ) | SSM の SecureString を読める人と、`DiaryReminder` の実行ロール | SSM の値を `--overwrite` で替え、`npx cdk deploy DiaryApi` |
| Claude API への権限 | 無し(API キーを持たない) | STS の身分証(5 分)と引き換えの短いトークン。画面のサーバーのメモリにだけ置く | Amplify の SSR のコンピュートロール(Claude Console の規則が、このロールの ARN だけを通す)。手元では、開発者の `ant auth login` のログイン | 不要。断つときは Claude Console で規則を止める |
| 知らせの署名の鍵(VAPID) | SSM `/diary/push/vapid`(SecureString) | 無し(公開鍵は秘密ではなく、画面にも渡る) | 同上 | 三つのパラメータを消して `infra/bin/push-keys.ts` を回し直し、`DiaryApi` を deploy する。端末ごとに知らせを付け直す |
| 知らせの届け先(端末ごとの URL と鍵) | RDS の表 `reminder` | 無し(ログにはプッシュサービスのホストだけを出す) | `diary_app` と、送る間の `DiaryReminder` | 画面で知らせをやめるか、サインアウトする |
| RDS のマスターのパスワード | Secrets Manager(RDS の管理。自動で替わる) | 無し(`tool.aws.rds --` がその場で読み、子のプロセスにだけ渡す) | `secretsmanager:GetSecretValue` を持つ人 | RDS が替える |
| `diary_app` の db への鍵 | 無し(パスワードを持たない) | IAM データベース認証のトークン(15 分) | `rds-db:connect` を持つ Lambda の実行ロールと手元の人 | 不要 |
| 使う人のパスワード | Cognito | 無し | 無し | 画面の「パスワードを忘れた」か `aws cognito-idp admin-set-user-password` |
| ログインのトークン | ブラウザのクッキー(スクリプトから読める) | 無し | そのブラウザ(と、そのページで動くスクリプト) | 画面でサインアウト。全端末から追い出すなら `aws cognito-idp admin-user-global-sign-out` |
| GitHub から AWS への権限 | 無し(OIDC で毎回一時的な鍵をもらう) | 無し | `main` への push で動くワークフロー | 不要 |
| CI のロールの ARN・関数 URL | GitHub の Secrets(`AWS_DEPLOY_ROLE_ARN`・`API_BASE_URL`) | 無し(ログでは `***`) | リポジトリの管理者 | Secrets を書き直す |

- 秘密の値はリポジトリ・コミット・ログ・PR・Claude への報告に出さない。`.env*`・`*.csv`・`*.db` は `.gitignore` で弾いている
- 日記の CSV や以前の SQLite のファイルを手元で扱ったら、使い終わったときに消す(`tmp/` は git に入らないが、手元の disk には残る)
- Claude Code on the web のセッションは db に繋がない(`CLAUDE.md`)。その環境の変数や secrets に、AWS の鍵や `DIARY_DATABASE_URL` を置かない

## 層ごとの守り

```
ブラウザ ─①─▶ 画面(Amplify の SSR)─②─▶ API(Lambda の関数 URL)─③─▶ RDS
```

| 層 | 守り | 置き場所 |
| --- | --- | --- |
| ① ブラウザ → 画面 | Cognito にログインするまで中身を出さない。画面からの登録は閉じている | `AuthGate.tsx`・`DiaryAuth` |
| | route handler がクッキーのトークンの署名を Cognito の公開鍵で確かめ、その人の sub を `x-diary-user` に入れる。ブラウザが付けた `x-diary-user` は流さない | `gui/web/lib/apiServer.ts`(`/api/*` の口が全部ここを通る) |
| | ブラウザが別のサイトからと告げる要求(`Sec-Fetch-Site` が `cross-site`・`same-site`)は 403 にする(CSRF 除け) | 同上 |
| | どのページにも、よそへの埋め込みを禁じる・型の推し量りを禁じる・リファラを出さない・HTTPS を強いる見出しを付ける | `next.config.ts` |
| | ユーザープールの変数が欠けていれば、ビルドを止め、route handler も流さない | `amplify.yml`・`apiServer.ts` |
| ② 画面 → API | 関数 URL は `AWS_IAM`。Amplify の SSR のコンピュートロールの署名が無い要求は、Lambda が起きる前に弾かれる | `DiaryApi` |
| | その上で合言葉(`x-diary-api-key`)を、ハッシュにして時間の一定な形で比べる | `gui/api/app.py` |
| | 同時実行を 3 に絞り、呼ぶ側が暴れても費用と db の接続数が膨らまない | `DiaryApi` |
| 知らせを送る側 → API | 全員の知らせを扱う `/internal/*` は、`reminder` の合言葉だけを通す。`reminder` の合言葉では日記の API(`/api/*`)を呼べない | `gui/api/app.py` |
| | 画面のサーバーは `/api/*` へしか流さないので、ログインした人もブラウザからは `/internal/*` に届かない | `apiServer.ts`・`app/api/` |
| 知らせを送る側 → 外 | 送るのは続いている日数だけで、日記の本文は渡さない。中身は端末の鍵で暗号にし、プッシュサービスにも読めない。届け先は、知っているプッシュサービスのホストしか登録できない | `infra/lambda/reminder`・`data_access_logic/reminder/form.py` |
| 画面 → Bedrock | HTTPS と SigV4 の署名で送る。モデルは東京のリージョンで動くものを直に指し、よそのリージョンへ回る推論プロファイルは使わない。コンピュートロールに許すのは、この一つのモデルの `bedrock:InvokeModel` だけ | `gui/web/lib/embedding.ts`・`DiaryApi` |
| | 封をした未来の日記は、届くまで送らない。Bedrock の誤りの応答は、送った文章を含みうるのでログに出さず、番号と種類だけを出す | `list_stale_embeddings.py`・`embedding.ts` |
| 画面 → Claude API | 投稿した日記と、そのとき画面に並ぶ日記・コメント・続けた日数だけを、HTTPS で送る。返ったコメントは画面に出すだけで保存しない。封をした未来の日記は API が返さないので送られない。日本の外で処理され、使うモデル(Claude Opus 5.6)は送った内容を 30 日持つ決まり。誤りの文言と SDK のログは本文を含みうるので出さず、番号・種類・request-id だけを出す | `gui/web/lib/aiComment.ts` |
| ③ API → db | Lambda は NAT の無い VPC の中。外へ出る道が無い | `DiaryData`・`DiaryApi` |
| | db への TLS は、RDS の CA の束で証明書とホスト名を確かめる(`sslmode=verify-full`)。手元からの転送は、踏み台までの SSH の中を通す代わりに確かめない(`require`) | `DiaryApi`・`infra/lambda/Dockerfile` |
| | db のロール `diary_app` は行の読み書きだけ(DDL 無し)。パスワードを持たず IAM 認証で繋ぐ | `infra/sql/diary_app.sql` |
| | 任意の SQL を受ける口は無い。入口は必ず `user_id` で行を絞る | `data_access_logic/` |
| | 絞り忘れても、db がほかの人の行を見せず、書かせない(行レベルセキュリティ)。下の「人ごとに分ける」 | `db/schema.py` の `ROW_POLICIES` |
| | コメントの日記・日記とコメントのタグは、同じ人のものしか指せない(`user_id` を含む外部キー) | `db/schema.py` |
| | RDS は公開せず、バックアップ 7 日・削除保護 | `DiaryData` |
| 端末に残る書きかけ | 投稿・サインアウトで消し、別の人がログインして書く欄を開いたとき、前の人の分を見せずに消す。書いてから 7 日たったものも、次に開いたとき消す。サインアウトせずに離れた共用の端末では、それまで残る(ログインのクッキーと同じ) | `gui/web/lib/draft.ts` |
| 誤りの知らせ | db やドライバの文言・関数 URL は画面に返さず、サーバーのログにだけ出す。ログには本文を出さない(SQLAlchemy は `hide_parameters`、db がはじいた誤りは種類と SQL の形だけを出す) | `gui/api/app.py`・`apiServer.ts` |
| CI | ロールは `main` の push だけが引き受けられ、できるのは ECR への push と関数のコードの差し替えだけ。action は SHA で固定し、Dependabot が上げる | `DiaryCi`・`deploy-api.yml` |

## 人ごとに分ける

どの行も書いた人(`user_id`。Cognito のユーザーの sub)のもので、人どうしで見せ合う仕組みは無い。管理者の画面も無い。
分けるところは三つあり、どれか一つが漏れても、次で止まる。

| 順 | 分けるところ | 止めるもの |
| --- | --- | --- |
| 1 | 画面のサーバーが、クッキーのトークンを確かめた人の sub だけを `x-diary-user` に入れる(`apiServer.ts`) | ほかの人を名乗る要求 |
| 2 | 入口が `user_id` で行を絞る。ほかの人の行は、無い行と同じ 404 にする(`common_query.own_row`) | ほかの人の id を指した要求 |
| 3 | db の行レベルセキュリティが、伝えられた人の行だけを見せ、書かせる(`ROW_POLICIES`) | 入口の絞り忘れ。誰の行を扱うかを伝え忘れたときは、どの行も見えない |

- 誰の行かは、`user_session(user_id)` がトランザクションごとに設定 `diary.user_id` で伝える。接続を使い回しても、次の人の要求には残らない
- 全員の分を扱うのは、知らせを送る側だけ(設定 `diary.all_reminders`)。見えるのは表 `reminder` だけで、日記はその人を名乗り直すまで見えない
- 守るのはコードの誤りから。`diary_app` で任意の SQL を流せる人は設定も変えられるので、SQL を受ける口を作らない決まりは変わらず要る
- 掛かるのは `diary_app` だけ。表の持ち主のマスターには掛からないので、マスターで繋いだ人は全員の日記を読める
- 一人ごとの応答は `Cache-Control: no-store` で返し、途中の CDN にもブラウザにも貯めさせない(`app/api/[...path]/route.ts`)
- AWS の管理者(マスターの秘密・スナップショットを読める人)には、使う人の日記が読める。人を招くときは、そのことを先に伝える

### 使う人を足す・やめさせる

足すのは [aws-deploy.md](aws-deploy.md#画面amplify) の手順 4。db の側の用意は要らない。

やめさせるときは、この順にする(先に行を消すと、ログインしたままの端末からまた書ける):

1. 要るなら、本人が画面の「Data」で日記とコメントを CSV に書き出す
2. ログインを止める。止めても、配ったアクセストークンは最長 1 時間は通る

   ```
   aws cognito-idp admin-disable-user --user-pool-id <ユーザープールの ID> --username <メールアドレス>
   aws cognito-idp admin-user-global-sign-out --user-pool-id <ユーザープールの ID> --username <メールアドレス>
   ```

3. 1 時間待ってから、行を消す。`DeleteUserRows(user_id, expected_diaries=<今の日記の数>)`(`data_access_logic/readme.md`)。戻せないので、
   sub は `aws cognito-idp admin-get-user` で、件数は `.claude/docs/db.md` の読み取りの例で確かめてから流す。自動バックアップには最長 7 日残る
4. `aws cognito-idp admin-delete-user` で Cognito からも消す

## 公開する前に手で整えること

コードでは持てない、アカウントやリポジトリの設定。

GitHub(リポジトリの Settings):

- [ ] `main` を保護する(ルールセットで、PR を通す・force push と削除を禁じる)。`main` への push はそのまま本番の Lambda と Amplify に出て、
  CI のロールも `main` を信じるので、`main` に入るものが本番になる
- [ ] Code security で、Secret scanning・Push protection・Dependabot alerts・Private vulnerability reporting を有効にする
- [ ] Actions → General で、外部の人のフォークからの PR のワークフローは承認を要るようにし、`GITHUB_TOKEN` の既定の権限を読み取りだけにする

AWS:

- [ ] ルートユーザーに MFA を掛け、日々の作業はルートでしない
- [ ] AWS Budgets で月の上限の知らせを置く(関数 URL を叩かれても署名が無ければ料金は出ないが、念のため)
- [ ] Amplify の PR のプレビューは切ったままにする(公開リポジトリのフォークのコードが、コンピュートロールの権限で動くことになる)
- [ ] 使い回す RDS がストレージを暗号化しているか確かめる(`aws rds describe-db-instances --query 'DBInstances[].StorageEncrypted'`。
  暗号化していなければ `cdk synth` も知らせる)
- [ ] 合言葉は `openssl rand -hex 32` で作り、人に見せたり、どこかに貼ったりしたら替える
- [ ] Bedrock のモデルの呼び出しのログ(model invocation logging)は切ったままにする。入れると、送った日記の本文が CloudWatch Logs や S3 に残る

コミットの前:

- [ ] `.claude/docs/aws.md` の「公開リポジトリ」の grep で、構築の値が紛れていないか見る

## 残っている課題

重いものから。どれも構成や使い勝手を変えるので、まだ入れていない。

1. **二段階認証が無い。** パスワードが漏れれば日記を全部読まれる。Cognito の Lite でも TOTP(認証アプリ)は使える。
   `mfa: REQUIRED` はユーザープールを作るときにしか選べないので、今のプールでは `OPTIONAL` と `mfaSecondFactor: { otp: true, sms: false }` にし、
   画面に TOTP を登録する所(aws-amplify の `setUpTOTP`・`verifyTOTPSetup`・`updateMFAPreference`)を足す
2. **トークンがスクリプトから読めるクッキーにあり、更新のトークンが 90 日もつ。** 画面に XSS があれば、その間使える鍵を持ち出される。
   nonce を使った `script-src` の Content-Security-Policy を足す(Next.js の proxy で nonce を振る)。
   今の見出しは埋め込みなどを禁じるだけで、スクリプトの出所は絞っていない
3. **CDK が作る RDS のストレージが暗号化されていない。** `storageEncrypted` を足すとインスタンスの作り直しになる(削除保護で deploy が止まる)。
   スナップショットを取り、暗号化して写し、そこから建て直して付け替える。使い回す RDS は上のチェックリストで確かめる
4. **気付く仕組みが無い。** Lambda の 4xx・5xx の増え方、Cognito のログインの失敗、CloudTrail の root の使用に、CloudWatch のアラームを付ける
5. **同じブラウザの別のタブで人が替わると、前の人の画面のまま次の人として書ける。** ログインのクッキーはタブで共有するが、開いたままのタブは
   人が替わったことを知らない。書いたものは、クッキーの人(次の人)の日記になる。画面が思っている人をサーバーに送り、クッキーの人と違えば断る形にする
6. **一人ごとの量の上限が無い。** 誰か一人が、同時実行(3)・db の容量・外のモデルの料金を使い切れる。招いた人だけが使ううちは受け入れる
7. **日記の id が全員で通しの連番。** 中身は見えないが、自分の id の飛び方から、ほかの人が書いた件数が推し量れる
