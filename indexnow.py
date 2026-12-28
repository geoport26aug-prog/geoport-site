#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新しく増えたページを Bing（IndexNow）に知らせる。

gen_pages.py が書いた indexnow_urls.txt を読んで送るだけ。
★必ず push のあと（公開に反映されたあと）に走らせること。
  反映前のURLを送ると、Bingが見に来たときにまだ古い中身で、知らせた意味がなくなる。

⚠️ KEY は秘密ではない。IndexNow は「同じ文字列をサイトに置いて本人確認する」仕組みで、
   https://geoport.co.jp/<KEY>.txt として誰でも読める前提の値。隠す必要はない。
   （2026-12-28 新設）
"""
import json
import sys
import time
import urllib.request

HOST     = "geoport.co.jp"
KEY      = "9324f13bf296ccdca5ab84ef6a98a08e"
ENDPOINT = "https://api.indexnow.org/indexnow"
LIST     = "indexnow_urls.txt"
MAX      = 10000   # IndexNow の1回あたりの上限
WAIT     = 90      # GitHub Pages に反映されるのを待つ秒数


def main():
    try:
        with open(LIST, encoding="utf-8") as f:
            urls = [x.strip() for x in f if x.strip()]
    except OSError:
        print("note: %s が無いので何もしません" % LIST)
        return 0
    if not urls:
        print("新しいページはありません（送りません）")
        return 0
    if len(urls) > MAX:
        print("note: %d 件あるので先頭 %d 件だけ送ります" % (len(urls), MAX))
        urls = urls[:MAX]

    print("公開の反映を %d 秒待ちます" % WAIT)
    time.sleep(WAIT)

    body = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": "https://%s/%s.txt" % (HOST, KEY),
        "urlList": urls,
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=body,
        headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print("Bingへ %d 件を知らせました（HTTP %d）" % (len(urls), r.status))
            print("1件目: %s" % urls[0])
    except Exception as e:
        # ★ここで落ちてもページの公開は済んでいる。ワークフロー全体は落とさない
        #   （yml 側で continue-on-error: true）。ただしステップには×が付く。
        print("🔴 Bingへ知らせられませんでした: %s" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
