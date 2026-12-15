"""キューの先頭にある「投稿予定日を過ぎた未投稿」の1件をInstagramに投稿する。

必要な環境変数:
  IG_ACCESS_TOKEN  統合ログイン（Unified login）で発行したシステムユーザートークン（無期限）
  IG_USER_ID       Instagram のユーザーID（数字）
  IMAGE_BASE_URL   画像を公開URLで配信するベース（例: https://raw.githubusercontent.com/<owner>/<repo>/main/images）
任意:
  NO_STORY=1       フィード投稿のあとにストーリーズへ1枚目を出さない
  DRY_RUN=1        投稿せず内容だけ表示
  IG_API_BASE      APIのURL（既定: https://graph.facebook.com。バージョン指定なしでアプリの既定バージョンを使う）

本人が確認した投稿だけを出すため、キューの各項目は "approved": true のものだけ投稿する。
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = os.environ.get("IG_API_BASE", "https://graph.facebook.com").rstrip("/")
ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "queue" / "posts.json"
JST = dt.timezone(dt.timedelta(hours=9))


class ApiError(Exception):
    pass


def call(method, path, *, fatal=True, **params):
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = f"API error {e.code}: {e.read().decode()}"
        if fatal:
            sys.exit(msg)
        raise ApiError(msg)


def wait_ready(container_id, token, fatal=True):
    for _ in range(30):  # 処理完了を待つ
        st = call("GET", container_id, fields="status_code", access_token=token,
                  fatal=fatal)["status_code"]
        if st == "FINISHED":
            return
        if st == "ERROR":
            break
        time.sleep(5)
    if fatal:
        sys.exit("メディア処理でエラー")
    raise ApiError(f"container {container_id} not ready")


def is_video(name):
    return name.lower().endswith((".mp4", ".mov"))


def video_child(user_id, video_url, token):
    """カルーセル用の動画。処理に失敗したら None を返し、その動画は外して写真だけで投稿する。"""
    try:
        c = call("POST", f"{user_id}/media", media_type="VIDEO", video_url=video_url,
                 is_carousel_item="true", access_token=token, fatal=False)
        wait_ready(c["id"], token, fatal=False)
        return c["id"]
    except (ApiError, KeyError, urllib.error.URLError) as e:
        print("動画を入れられなかったので外して投稿します:", video_url, e)
        return None


def post_story(user_id, image_url, token):
    """フィード投稿と同じ日に、1枚目（写真か動画）をストーリーズにも出す。失敗してもフィード投稿は取り消さない。"""
    try:
        key = "video_url" if is_video(image_url) else "image_url"
        c = call("POST", f"{user_id}/media", media_type="STORIES", access_token=token,
                 fatal=False, **{key: image_url})
        wait_ready(c["id"], token, fatal=False)
        res = call("POST", f"{user_id}/media_publish", creation_id=c["id"],
                   access_token=token, fatal=False)
        print("ストーリーズ投稿完了:", res["id"])
        return res["id"]
    except (ApiError, KeyError, urllib.error.URLError) as e:
        print("ストーリーズは投稿できませんでした（フィード投稿は完了済み）:", e)
        return None


def main():
    token = "".join(os.environ["IG_ACCESS_TOKEN"].split())  # 貼り付け時の改行・空白を除く
    user_id = os.environ["IG_USER_ID"].strip()
    base = os.environ["IMAGE_BASE_URL"].rstrip("/")
    dry = os.environ.get("DRY_RUN") == "1"

    if dry:
        me = call("GET", user_id, fields="username", access_token=token)
        print(f"接続OK: @{me.get('username')}")

    posts = json.loads(QUEUE.read_text(encoding="utf-8"))
    today = dt.datetime.now(JST).date().isoformat()
    item = next((p for p in posts if p.get("approved") is True
                 and not p.get("posted_at") and p["date"] <= today), None)
    if not item:
        print("投稿予定のものはありません")
        return

    images = item["images"]
    caption = item["caption"]
    print(f"投稿: {item['id']} ({len(images)}枚)")
    if dry:
        print(caption)
        return

    if len(images) == 1 and not is_video(images[0]):
        c = call("POST", f"{user_id}/media", image_url=f"{base}/{images[0]}",
                 caption=caption, access_token=token)
    else:  # カルーセル（動画は .mp4 で入れる）
        children = []
        for img in images:
            if is_video(img):
                cid = video_child(user_id, f"{base}/{img}", token)
                if cid:
                    children.append(cid)
            else:
                children.append(call("POST", f"{user_id}/media", image_url=f"{base}/{img}",
                                     is_carousel_item="true", access_token=token)["id"])
        if len(children) == 1:  # 動画が使えず写真1枚だけ残った場合
            c = call("POST", f"{user_id}/media", image_url=f"{base}/{images[0]}",
                     caption=caption, access_token=token)
        else:
            c = call("POST", f"{user_id}/media", media_type="CAROUSEL",
                     children=",".join(children), caption=caption, access_token=token)

    wait_ready(c["id"], token)

    res = call("POST", f"{user_id}/media_publish", creation_id=c["id"], access_token=token)
    item["posted_at"] = dt.datetime.now(JST).isoformat(timespec="minutes")
    item["media_id"] = res["id"]
    QUEUE.write_text(json.dumps(posts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("投稿完了:", res["id"])

    if os.environ.get("NO_STORY") != "1":
        story_id = post_story(user_id, f"{base}/{images[0]}", token)
        if story_id:
            item["story_id"] = story_id
            QUEUE.write_text(json.dumps(posts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
