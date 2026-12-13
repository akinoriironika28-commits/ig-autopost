# Instagram 自動投稿

月・水・金の19時（日本時間）ごろ、`queue/posts.json` にある「本人確認済み（`"approved": true`）」で投稿日を過ぎたものを、GitHub Actions（GitHub上で決まった時間に処理を動かす仕組み）が1件ずつ投稿します。

## 流れ
1. Googleドライブの「Instagram投稿候補」フォルダに写真を入れる
2. Claudeが写真を選び、4:5に切り抜いて色味をそろえ、キャプション案と一緒に見せる
3. 山本さんがOKしたものだけ `"approved": true` にして `images/` と `queue/posts.json` に入れる（位置情報は消す）
4. 予定日の19時ごろに自動で投稿される

## 初回設定（PCで作業）

### 1. Instagramをプロアカウントにする（完了）

### 2. 投稿用の鍵（アクセストークン）を取る
1. https://developers.facebook.com/apps →「アプリを作成」→ アプリ名 `autopost`、ユースケース「Instagramでメッセージやコンテンツを管理」
2. ビジネスポートフォリオ「Autopost」（個人用。会社のものは使わない）をアプリに接続（完了）
3. 「ユースケース」→「カスタマイズ」→「API setup with Unified login」→「新しい設定を作成」
4. 案内に沿って投稿用のInstagramアカウントを選び、許可する
5. 表示される **アクセストークン**（システムユーザートークン、無期限）と **InstagramアカウントID（数字）** をメモ帳に一時保存
   ※ チャットには貼らない。トークンは一度しか表示されないことがある

### 3. GitHubに置き場（リポジトリ）を作る
1. https://github.com にログイン（アカウントがなければ「Sign up」で作成）
2. 右上「＋」→「New repository」
3. Repository name: `ig-autopost`（任意）／ **Public** を選ぶ（Instagramが画像を取りに来るため。入れるのは投稿予定の写真だけ）
4. 「Create repository」
5. 中身はClaudeが入れる（リポジトリのURLをClaudeに伝える）

### 4. 鍵を金庫（Secrets）に入れる
リポジトリ →「Settings」→ 左の「Secrets and variables」→「Actions」→「New repository secret」で次の2つを登録
- `IG_ACCESS_TOKEN` … 手順2のアクセストークン
- `IG_USER_ID` … 手順2のユーザーID

### 5. テスト（投稿されない）
リポジトリ →「Actions」→「Instagram auto post」→「Run workflow」→ dry_run に `1` →「Run workflow」
（投稿日前だと「投稿予定のものはありません」と出れば正常）

## キューの形式
```json
{"id": "001", "date": "2026-12-21", "images": ["001.jpg"], "caption": "…", "approved": true}
```
- `images` に2枚以上入れるとカルーセル（複数枚）投稿
- `approved` が `true` でないものは投稿されない
- 投稿されると `posted_at` と `media_id` が記録される

## 鍵の期限
統合ログインのシステムユーザートークンは無期限なので、更新作業は不要です。投稿が「トークン無効」で失敗したときだけ、手順2で発行し直して `IG_ACCESS_TOKEN` を上書きします。
