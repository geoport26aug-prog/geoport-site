#!/usr/bin/env python3
# 型番ページ Phase 2 — 公開ページ自動生成（AI費用ゼロ）
# 公開カタログ(catalog ビュー・publishable key)だけを読む。仕入元の痕跡・ユーロ・価格は一切出さない。
# 生成物: p/<slug>.html（型番ごと）＋ sitemap.xml。在庫から消えた型番の p/*.html は削除。
import os, hashlib, re, json, html, datetime
import urllib.request, urllib.parse, urllib.error

SB_URL = os.environ.get("SB_URL", "https://vprtbkkqqdfidzvfwhzo.supabase.co")
SB_KEY = os.environ.get("SB_KEY", "sb_publishable_qVTKT3ZOy8RL-5k2M94fVw_iOowUGWy")
SITE   = "https://geoport.co.jp"
RELAY  = SB_URL + "/functions/v1/quote-relay"
OUT    = "p"
PAGE   = 1000          # REST取得のページサイズ（PostgRESTの上限1000）
LIST   = "list"        # 一覧（目次）ページの出力先
LIST_PER = 150         # 一覧1ページあたりの型番数
RELATED_N = 12         # 型番ページに出す「関連製品」の数
INDEXNOW_LIST = "indexnow_urls.txt"   # 新しく増えたURLの置き場（Bingへ知らせる分・コミットしない）

# ★2026-09-10 S指示：**社内（Sと、Claudeのブラウザ）のアクセスを計測から外す。**
#   理由＝訪問者数の大半が自分たちだと、集客が伸びているのか分からない（台本 §0-y）。
#   仕組み＝その端末に印（localStorage の gp_noan）を付け、印のある端末では
#           Cloudflareの計測タグを読み込まない／サイト内検索も記録しない。
#     ・除外する：https://geoport.co.jp/?noanalytics=1 を1回開く（端末ごと・1回だけ）
#     ・戻す　　：https://geoport.co.jp/?analytics=1
#   ⚠️localStorageが使えない環境（プライベートモード等）では**普通に計測する**（安全側）。
#   ⚠️curl や機械的な取得は元々JavaScriptを実行しないので、最初から計測に入らない。
#   ★この印は「その端末のそのブラウザ」だけに効く。端末を替えたら付け直すこと。
#   ★同じ印を index.html（トップの検索）と 404.html（見つからない型番）でも見ている。
#     計測に関わる場所を増やすときは、必ずこの印を見ること。
BEACON = ('<!-- Cloudflare Web Analytics（社内アクセスは除外・2026-09-10）-->'
          '<script>(function(){try{'
          'var p=new URLSearchParams(location.search);'
          'if(p.has("noanalytics")){localStorage.setItem("gp_noan","1");}'
          'else if(p.has("analytics")){localStorage.removeItem("gp_noan");}'
          'if(localStorage.getItem("gp_noan"))return;'
          '}catch(e){}'
          'var s=document.createElement("script");s.defer=true;'
          's.src="https://static.cloudflareinsights.com/beacon.min.js";'
          's.setAttribute("data-cf-beacon",\'{"token": "1f55d2e30afe4d8a806863540932191d"}\');'
          'document.head.appendChild(s);})();</script>'
          '<!-- End Cloudflare Web Analytics -->')

CSS = """/* ★2026-09-11 S報告「スマホで検索窓を押すと画面が乱れる」への対処。
   iOSのSafariは **16px未満の入力欄をタップすると自動で拡大**する。拡大されると画面がずれ、
   検索窓が切れて見える。入力欄は 16px 以上にすること（見た目の好みではなく、動作の問題）。 */
:root{--black:#f5f7fa;--dark:#eef2f7;--panel:#ffffff;--border:#e2e8f0;--accent:#1c5fb0;--accent2:#2b74cf;--text:#1a2634;--muted:#5b6b7d;--green:#15803d;--line:#f1f4f8}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--black);color:var(--text);font-family:'Noto Sans JP',sans-serif;font-size:14px;line-height:1.7;-webkit-font-smoothing:antialiased}
header{background:linear-gradient(180deg,var(--dark),var(--black));border-bottom:1px solid var(--border);position:sticky;top:0;z-index:30}
.bar{max-width:900px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:18px}
.logo{font-family:'Barlow Condensed',sans-serif;font-weight:700;font-size:24px;letter-spacing:2px;display:flex;align-items:center;gap:9px;text-decoration:none;color:inherit}
.logo b{color:var(--accent)}.logo .dot{width:9px;height:9px;background:var(--accent);transform:rotate(45deg)}
.back{margin-left:auto;color:var(--muted);text-decoration:none;font-size:12px;white-space:nowrap}
.back:hover{color:var(--accent)}
/* ヘッダー右端の案内ボタン（アイコン＋枠線）。スマホは幅が足りないので出さない */
.hnav{display:flex;margin-left:auto;gap:9px;align-items:center}
.hnav a{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;text-decoration:none;
  color:#dbe7f5;font-size:12px;border:1px solid rgba(255,255,255,.35);border-radius:18px;
  padding:6px 14px 6px 11px;transition:.15s}
.hnav a:hover{background:rgba(255,255,255,.14);border-color:#7fb0e8;color:#fff}
.hnav svg{fill:none;stroke:currentColor;stroke-width:2}
@media(max-width:640px){.hnav{display:none}}
/* ★ヘッダーの検索窓（2026-09-08 S指示）。送るとトップ（?q=）で検索した状態になる。スマホは幅いっぱい */
.hsearch{display:flex;align-items:center;flex:1;min-width:0;max-width:380px;margin-left:auto;border:1.2px solid rgba(255,255,255,.85);border-radius:20px;background:rgba(255,255,255,.07);padding:0 4px 0 12px}
.hsearch input{flex:1;min-width:0;background:transparent;border:0;color:#fff;font-size:16px;padding:7px 4px;outline:none;font-family:inherit}
.hsearch input::placeholder{color:#b9c6d6}
.hsearch button{background:transparent;border:0;color:#fff;padding:6px;cursor:pointer;display:flex}
.hsearch button svg{fill:none;stroke:currentColor;stroke-width:2.2}
.hsearch + .hnav{margin-left:0}
@media(max-width:640px){.hsearch{max-width:none}}
.wrap{max-width:900px;margin:0 auto;padding:20px}
.crumb{font-size:12px;color:var(--muted);margin-bottom:16px;display:flex;justify-content:space-between;align-items:baseline;gap:14px;flex-wrap:wrap}
.crumb a{color:var(--muted);text-decoration:none}.crumb a:hover{color:var(--accent)}
.top{display:grid;grid-template-columns:380px 1fr;gap:28px;align-items:stretch}
/* 写真の列を伸縮させ、右の仕様表と上端・下端を揃える（デザインの安定感） */
.gal{display:flex;flex-direction:column}
.gal .photo{flex:1 1 auto;aspect-ratio:auto;min-height:360px}
@media(max-width:720px){.top{grid-template-columns:1fr}
  .gal .photo{flex:0 0 auto;aspect-ratio:1/1;min-height:0}}
.photo{border:1px solid var(--border);border-radius:12px;background:#fff;aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;padding:14px;overflow:hidden;position:relative}
.photo img{max-width:100%;max-height:100%;object-fit:contain}
.photo.zoomable img{cursor:zoom-in}
/* 虫眼鏡（マウスのある端末だけ）。写真の上でカーソルに追従して約2.3倍に拡大する */
.inzoom{display:none;position:absolute;inset:0;background-color:#fff;background-repeat:no-repeat;pointer-events:none;z-index:5;border-radius:11px}
.photo.magon img{opacity:0}
/* 写真の枠の中・右下に置く記号ボタン（虫眼鏡 / 全画面） */
.pctl{position:absolute;right:9px;bottom:9px;display:flex;gap:6px;z-index:6}
.pctl button{width:34px;height:34px;display:flex;align-items:center;justify-content:center;background:rgba(255,255,255,.92);border:1px solid var(--border);border-radius:8px;cursor:pointer;padding:0;box-shadow:0 2px 8px rgba(15,47,92,.14);transition:.15s}
.pctl button:hover{background:#fff;border-color:var(--accent)}
.pctl button svg{stroke:var(--text);fill:none;stroke-width:2}
.pctl button:hover svg{stroke:var(--accent)}
.pctl button.on{background:var(--accent);border-color:var(--accent)}
.pctl button.on svg{stroke:#fff}
@media (hover:none){.pctl button.mag{display:none}}
/* 全画面拡大（PC・スマホ共通） */
.lb{position:fixed;inset:0;background:rgba(8,12,18,.93);display:none;z-index:60}
.lb.show{display:block}
/* 画像より枠が小さいときも端が切れないよう、スクロール枠＋margin:auto で中央寄せする */
.lbscroll{position:absolute;inset:0;overflow:auto;display:flex;-webkit-overflow-scrolling:touch}
.lb img{margin:auto;max-width:92vw;max-height:82vh;object-fit:contain;cursor:zoom-in}
.lb img.full{max-width:none;max-height:none;cursor:zoom-out}
.lb .x{position:fixed;top:12px;right:16px;background:none;border:none;color:#fff;font-size:30px;line-height:1;cursor:pointer;z-index:2}
.lb .nav{position:fixed;top:50%;transform:translateY(-50%);background:rgba(255,255,255,.15);border:none;color:#fff;font-size:24px;width:46px;height:62px;border-radius:9px;cursor:pointer;z-index:2}
.lb .nav:hover{background:rgba(255,255,255,.28)}
.lb .prev{left:12px}.lb .next{right:12px}
.lb .cnt{position:fixed;bottom:14px;left:0;right:0;text-align:center;color:#cdd9e8;font-size:12px;z-index:2}
.photo.ph{background:repeating-linear-gradient(45deg,#eef2f6,#eef2f6 10px,#e6ecf3 10px,#e6ecf3 20px);flex-direction:column;color:#aab6c4;gap:8px}
.photo .pn{font-family:'Barlow',sans-serif;font-weight:600;font-size:18px;color:#aab6c4;word-break:break-all;text-align:center;padding:0 14px}
.photo .note{font-size:11px;color:var(--muted)}
.thumbs{display:flex;gap:6px;margin-top:9px}
/* 枚数が多いときは自動で縮んで1段に収まる（6枚=56px / 7枚=約48px） */
.th{flex:0 1 56px;max-width:56px;min-width:30px;height:56px;border:1px solid var(--border);border-radius:8px;background:#fff;padding:3px;cursor:pointer;overflow:hidden;transition:.15s}
.th img{width:100%;height:100%;object-fit:contain;display:block}
.th:hover{border-color:var(--accent)}
.th.on{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.brand{font-size:12px;color:var(--accent);letter-spacing:1.5px;font-weight:700;text-transform:uppercase}
h1{font-family:'Barlow',sans-serif;font-size:30px;font-weight:600;word-break:break-all;margin:6px 0 4px}
.series{color:var(--muted);font-size:13px;margin-bottom:14px}
.badge{display:inline-flex;align-items:center;gap:6px;background:rgba(21,128,61,.15);color:var(--green);border:1px solid rgba(21,128,61,.4);font-size:12px;font-weight:700;padding:5px 11px;border-radius:6px}
.badge.out{background:rgba(91,107,125,.12);color:var(--muted);border-color:rgba(91,107,125,.35)}
.spec{width:100%;border-collapse:collapse;margin:16px 0 0}
.spec th,.spec td{text-align:left;padding:9px 12px;border:1px solid var(--border);font-size:13px;vertical-align:top}
.spec th{background:var(--dark);color:var(--muted);font-weight:500;white-space:nowrap;width:34%}
.wlink{margin-left:14px;color:var(--accent);text-decoration:underline}
/* ★2026-12-16（S承認）：1つの型番に2つの品質区分が載るときの表。
   行は増やさない（増やすと左の写真が伸びる）。品質区分と保証のマスだけ左右に割る。 */
.spec.split th{width:24%}
.spec.split td.c1,.spec.split td.c2{width:38%}
.spec.split td.c2{background:rgba(28,95,176,.045)}
.spec.split .kind{font-weight:700;color:var(--text)}
.spec.split .s{display:block;font-size:11px;color:var(--muted);margin-top:3px;font-weight:400;line-height:1.5}
/* 🔴在庫は区分名の**下**に置く。本物のページは .wrap が900pxで表は452pxしかなく、
   「リファビッシュ品」と在庫を横に並べると右のマスだけ2行に折り返して左右がちぐはぐになる。 */
.kline{display:flex;flex-direction:column;align-items:flex-start;gap:2px}
.stk{font-size:12px;font-weight:700;color:var(--green);white-space:nowrap}
.wnote{margin:8px 0 0;font-size:11.5px}
.wnote .wlink:first-child{margin-left:0}
/* ★2026-12-17（S指示）：リファビッシュ品の説明の右に「J-Certified規格」を置き、
   区分と規格が結びついて見えるようにする。リンクは規格名の部分だけ。
   🔴1行にできるのは画面880px以上のときだけ。表の左右の幅は「38%ずつ」で固定ではなく、
     中身が広ければブラウザが割り振りを変える（左171→160px・右171→186px）。
     ただし画面が狭いと左（新古品）が74pxまで潰れて「未使用の在庫品」が2行になるので、
     879px以下では素直に2行へ戻す。※実測：880pxが境。1280pxでマスの高さ83px＝いまと同じ。 */
.spec.split .s .s-in{margin-left:8px;font-size:11px;white-space:nowrap}
@media(min-width:880px){.spec.split .s.one{white-space:nowrap}}
/* ★2026-12-29（S指示）：保証規定の枠付きボタンを表の下に置くとバランスが悪い。
   保証年数のすぐ右に移す。ただし狭い画面ではマスに入らないので下へ折り返す。
   ※実測（本物のページ 6DD1688-1AA0）：
       1280px … 保証マス 左161/右186px ／「1年保証 保証規定を見る」= 140px → 入る
        375px … 保証マス 左127/右114px ／ 同 140px → 入らない（101pxでもギリギリ）
     境は J-Certified のときに実測した 880px に揃える。
   🔴 専用クラス .wsub にする。.wlink を直接いじると、同じクラスを使っている
      リファビッシュ品の「J-Certified規格」(.s-in) まで縦に折れてしまう。
   🔴 折り返すときは上下に余白を足す。12/17に「小さな文字だと指で狙えない」とご指摘を受けた
      経緯があるため、見た目を直しても押しやすさは落とさない。
      ※実測（画面632px）：余白なし 20px ／ 余白あり 31px（いまの枠付きボタンは34px）。
        表全体の高さは 200px → 201px でほぼ変わらない。
   🔴 横に並ぶとき（1区分のページ・880px以上のパソコン）も .wsub に上下の padding を付ける。
      付けないと文字の高さ 13px しか当たり判定が無く、**1区分のページのほうが押しにくい**
      という逆転が起きる（実測で発見：1区分13px ／ 2区分31px）。 */
.wsub{display:inline-block;padding:5px 0}
.spec.split .wsub{display:block;margin-left:0;margin-top:2px;padding:7px 0 4px;font-size:11.5px;white-space:nowrap}
@media(min-width:880px){.spec.split .wsub{display:inline-block;margin-left:10px;margin-top:0;padding:5px 0}}
/* ★2026-12-17（S指示）：保証規定は小さな文字だと指で狙えない。枠を付けて押しやすくする。
   ⚠️2026-12-29 以降 .btnlink はどこからも使っていない。定義だけ残してあるのは、
     再生成が途中で止まったページが古いHTML（枠付きボタン）のまま残った場合に、
     枠が消えて文字だけになるのを避けるため。2行なので置いておく。 */
.btnlink{display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 14px;border:1px solid var(--accent);border-radius:7px;color:var(--accent);font-size:12.5px;text-decoration:none;background:rgba(28,95,176,.05)}
.btnlink .ar{font-size:15px;line-height:1}
/* 見積フォーム：数量を区分ごとに */
.qsplit{display:flex;gap:11px}
.qbox{flex:1;min-width:0;border:1px solid var(--border);border-radius:9px;padding:10px 11px;background:var(--panel)}
.qbox.r{background:rgba(28,95,176,.045)}
.qbox .qt{font-size:12.5px;font-weight:700;color:var(--text);line-height:1.35}
.qbox .qs{font-size:11px;color:var(--muted);margin:2px 0 8px;line-height:1.5}
.qbox input{width:100%;text-align:right}
/* ⚠️2026-12-29（S指示）で .qhint の文言は削除した。定義だけ残してあるのは、
   再生成が途中で止まったページが古いHTMLのまま残った場合の体裁のため。 */
.qhint{font-size:11px;color:var(--muted);margin-top:6px;line-height:1.6}
@media(max-width:700px){.spec.split th{width:28%}.qsplit{flex-direction:column}}
.cta{display:inline-block;background:var(--accent);color:#ffffff;font-weight:700;font-size:15px;padding:13px 26px;border-radius:9px;text-decoration:none;margin-top:6px;border:none;cursor:pointer;font-family:inherit}
.cta:hover{background:var(--accent2)}
.spec td .cta{margin:2px 0;font-size:14px;padding:11px 20px}
/* ★2026-12-27（S指示・B案）：スマホでは見積ボタンが写真の下に隠れていた。
   【きっかけ】お客様から「購入方法を電話で相談したい」というメールをいただいた。
     実測すると iPhone(375×812) でボタンは**上から1078px**＝写真と7枚のサムネイルを
     通り過ぎて**1.3画面ぶんスクロール**しないと出てこない状態だった。
   【直し方】スマホのときだけ画面の下に貼り付けて、どこを見ていても押せるようにする。
     ・パソコンでは出さない（表の中のボタンで十分見えている）
     ・写真の拡大・見積フォームを開いているあいだは隠す（重ならないように）
       → そのため、この帯は .lb と .overlay の**あとに**置くこと（~ で後ろの兄弟を指すため）
     ・iPhoneの下端のバーに食い込まないよう safe-area ぶんを足す
     ・フッターが帯に隠れないよう、同じ高さの余白（.stickypad）を本文の最後に置く
   【在庫が無い型番には出さない】押す先の見積ボタンがそもそも無いため。 */
.stickycta,.stickypad{display:none}
@media(max-width:760px){
  .stickypad{display:block;height:78px}
  .stickycta{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:40;
    align-items:center;gap:10px;padding:10px 14px calc(10px + env(safe-area-inset-bottom));
    background:var(--panel);border-top:1px solid var(--border);
    box-shadow:0 -4px 16px rgba(26,38,52,.10)}
  .stickycta .badge{flex:none}
  .stickycta .cta{flex:1;margin:0;font-size:15px;padding:13px 10px;white-space:nowrap}
  .lb.show ~ .stickycta,.overlay.show ~ .stickycta{display:none}
}
.overlay{position:fixed;inset:0;background:rgba(3,5,8,.78);display:none;align-items:flex-start;justify-content:center;z-index:50;padding:24px 16px;overflow-y:auto}
.overlay.show{display:flex}
.modal{background:var(--panel);border:1px solid var(--border);border-radius:14px;width:100%;max-width:460px;margin:auto}
.mhead{padding:18px 20px;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:flex-start}
.mhead h3{font-family:'Barlow Condensed',sans-serif;font-size:20px;letter-spacing:1px}
.mhead .x{background:none;border:none;color:var(--muted);font-size:22px;cursor:pointer}
.mhead .sub{font-size:12px;color:var(--accent);margin-top:3px;font-family:'Barlow',sans-serif;word-break:break-all}
.mbody{padding:18px 20px;display:flex;flex-direction:column;gap:13px}
.field label{display:block;font-size:12px;color:var(--muted);margin-bottom:5px}
.field .req{color:#e5736b}
.field input,.field textarea,.field select{width:100%;background:var(--line);border:1px solid var(--border);color:var(--text);padding:10px 12px;border-radius:8px;font-family:inherit;font-size:16px}
.field input:focus,.field textarea:focus,.field select:focus{outline:none;border-color:var(--accent)}
/* プルダウンの見た目を他の入力欄に揃える（OS既定の枠を消して矢印を自前で描く） */
.field select{appearance:none;-webkit-appearance:none;line-height:1.4;cursor:pointer;padding-right:34px;background-image:url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%235b6b7d' stroke-width='1.8' stroke-linecap='round'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 12px center;background-size:12px 8px}
.row2{display:flex;gap:11px}.row2 .field{flex:1}
.mnote{font-size:11px;color:var(--muted);background:var(--line);border-radius:8px;padding:10px 12px;line-height:1.5}
.merr{font-size:12px;color:#e5736b;display:none}
.hp{position:absolute;left:-9999px;top:auto;width:1px;height:1px;overflow:hidden;opacity:0}
.mfoot{padding:0 20px 20px}
.mbtn{width:100%;background:var(--accent);color:#ffffff;font-weight:700;font-size:15px;padding:13px;border:none;border-radius:9px;cursor:pointer;font-family:inherit}
.mbtn:disabled{opacity:.6;cursor:not-allowed}
.sent{text-align:center;padding:30px 20px;color:var(--green);display:none}.sent.show{display:block}
.note2{font-size:12px;color:var(--muted);margin-top:10px;line-height:1.6}
.sec{margin-top:30px}
.sec h2{font-family:'Barlow Condensed',sans-serif;font-size:18px;letter-spacing:1px;color:var(--text);border-left:3px solid var(--accent);padding-left:10px;margin-bottom:10px}
.sec p{color:#33475c;margin-bottom:10px}
.specbox{margin-top:18px;border:1px solid var(--border);border-radius:10px;background:var(--panel);overflow:hidden}
.specbox>summary{list-style:none;cursor:pointer;padding:13px 16px;font-family:'Barlow Condensed',sans-serif;font-size:16px;letter-spacing:1px;color:var(--text);font-weight:600;display:flex;justify-content:space-between;align-items:center}
.specbox>summary::-webkit-details-marker{display:none}
.specbox>summary::after{content:"▾ 開く";color:var(--accent);font-size:12px;letter-spacing:0;font-family:'Noto Sans JP',sans-serif}
.specbox[open]>summary::after{content:"▴ 閉じる"}
.spec2{width:100%;border-collapse:collapse;margin:0}
.spec2 th,.spec2 td{text-align:left;padding:9px 16px;border-top:1px solid var(--border);font-size:13px;vertical-align:top}
.spec2 th{background:var(--dark);color:var(--muted);font-weight:500;white-space:nowrap;width:38%}
.disc{background:rgba(28,95,176,.06);border:1px solid rgba(28,95,176,.25);border-radius:10px;padding:12px 15px;font-size:12px;color:var(--muted);margin-top:26px}
footer{border-top:1px solid var(--border);padding:22px 20px;text-align:center;color:var(--muted);font-size:11px;line-height:1.9;margin-top:40px}
footer a{color:var(--accent);text-decoration:underline}
header{background:#0f2f5c;border-color:#123354}
.logo{color:#ffffff}.logo b{color:#7fb0e8}

.rel{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:9px;margin-top:4px}
.rel a{display:block;background:var(--panel);border:1px solid var(--border);border-radius:9px;padding:10px 13px;text-decoration:none;transition:.15s}
.rel a:hover{border-color:var(--accent);transform:translateY(-1px)}
.rel .a{font-family:'Barlow',sans-serif;font-weight:600;font-size:14px;color:var(--accent);word-break:break-all;display:block}
.rel .b{font-size:11px;color:var(--muted);display:block;margin-top:2px}
.relnote{font-size:12.5px;color:var(--muted);margin:0 0 10px;line-height:1.7}
.relmore{font-size:12px;margin-top:11px}
.relmore a{color:var(--accent)}
.lgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;margin-top:6px}
.lcard{display:block;background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:13px 15px;text-decoration:none;transition:.15s}
.lcard:hover{border-color:var(--accent);transform:translateY(-1px)}
.lcard .a{font-family:'Barlow',sans-serif;font-weight:600;font-size:15px;color:var(--accent);word-break:break-all;display:block}
.lcard .b{font-size:11px;color:var(--muted);display:block;margin-top:3px}
.lcard .n{float:right;font-size:11px;color:var(--muted);font-weight:400}
.pager{display:flex;gap:7px;flex-wrap:wrap;align-items:center;margin-top:24px;font-size:13px}
.pager a,.pager span{display:inline-block;padding:7px 12px;border:1px solid var(--border);border-radius:8px;background:var(--panel);text-decoration:none;color:var(--accent)}
.pager .cur{background:var(--accent);color:#fff;border-color:var(--accent);font-weight:700}
.pager .gap{border:none;background:none;color:var(--muted);padding:7px 2px}
.lead{color:#33475c;margin-bottom:6px}
/* ===== 見積りリスト ★2026-12-29（S承認・試作を見て決定） ===== */
/* ヘッダーだけは濃紺なので薄い文字でよい（.hnav a が color:#dbe7f5） */
.hnav a.qlink{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.5);border-radius:18px;padding:5px 11px}
.hnav a.qlink b{color:#ffffff;font-size:13px}
/* 2つのボタンは縦に並べる（スマホで横に並べると文字が潰れるため） */
.mfoot.two .mbtn+.mbtn{margin-top:9px}
.mbtn.sub{background:transparent;color:var(--accent);border:1.5px solid var(--accent);font-weight:600}
.mbtn.sub:hover{background:rgba(127,176,232,.12)}
#qltoast{position:fixed;left:50%;transform:translateX(-50%);bottom:-80px;z-index:60;
  background:#13243a;border:1px solid var(--border);border-radius:10px;padding:12px 18px;
  color:#e8eef6;font-size:14px;box-shadow:0 6px 24px rgba(0,0,0,.45);transition:bottom .25s;
  display:flex;align-items:center;gap:14px;white-space:nowrap}
#qltoast.show{bottom:var(--qlup,24px)}
#qltoast a{color:var(--accent);font-weight:600}
/* 🔴狭い画面では1行に収まらない。nowrap のままだと左右が画面の外に出る
   （2026-12-29、375px で実測して気づいた） */
@media(max-width:760px){#qltoast{font-size:13px;padding:10px 14px;gap:4px 12px;
  left:12px;right:12px;transform:none;white-space:normal;word-break:keep-all;
  flex-wrap:wrap;justify-content:center;text-align:center}}
/* 🔴スマホでは .hnav が非表示＝ヘッダーの入口が消える。下の帯の中に1行入れる
   （2026-12-29 の試作で375px実測。ここに気づかないとスマホのお客様に入口が無い） */
/* 🔴この帯は白地（.stickycta は var(--panel)＝#ffffff）。濃い文字にすること。
      2026-12-29、ここを薄い色で書いて実機で読めなかった。 */
.qlrow{display:none;flex-basis:100%;background:rgba(28,95,176,.07);
  border:1px solid rgba(28,95,176,.33);border-radius:7px;padding:9px 10px;
  color:var(--accent);font-size:13.5px;font-weight:600;text-decoration:none;text-align:center}
.qlrow b{color:var(--text);font-size:15px;padding:0 2px}
@media(max-width:700px){.stickycta{flex-wrap:wrap}}
/* 見積りリストのページ */
.qltable{width:100%;border-collapse:collapse;margin:14px 0 6px;font-size:14px}
.qltable th{background:var(--panel);color:var(--muted);font-weight:600;font-size:12.5px;
  text-align:left;padding:9px 10px;border-bottom:1px solid var(--border)}
.qltable td{padding:11px 10px;border-bottom:1px solid var(--border);vertical-align:middle}
.qltable td.art{font-family:Barlow,sans-serif;font-weight:600;font-size:15px;white-space:nowrap}
.qltable td.nm{color:var(--muted);font-size:13px;line-height:1.5}
.qltable td.cd{white-space:nowrap}
.qltable td.qt{width:92px}
.qltable td.dl{width:56px;white-space:nowrap}
/* ★2026-12-29：品ごとのご要望の行。色は必ず変数から取る（サイトは白地・直書きすると白に白）。 */
.qltable tr.qlnr td.nt{padding:0 10px 11px;border-bottom:1px solid var(--border)}
.qltable tr.qlnr textarea{width:100%;box-sizing:border-box;font-size:16px;line-height:1.5;
  padding:8px 10px;border:1px solid var(--border);border-radius:7px;background:var(--panel);
  color:var(--text);font-family:inherit;resize:vertical;min-height:58px;overflow:hidden}
.qltable tr.qlnr textarea::placeholder{color:var(--muted);font-size:12.5px}
/* 🔴color を濃い色にすること。白地（var(--panel)＝#ffffff）なので薄いと数字が消える */
.qltable input[type=number]{width:72px;font-size:16px;padding:7px 8px;text-align:center;
  background:#fff;border:1px solid var(--border);border-radius:6px;color:var(--text);font-family:inherit}
.qldel{background:none;border:none;color:var(--muted);cursor:pointer;font-size:13px;
  text-decoration:underline;font-family:inherit;padding:4px;white-space:nowrap}
.qldel:hover{color:#e8795f}
.qlempty{color:var(--muted);padding:26px 0;text-align:center}
.qlab{display:none}
/* 🔴狭い画面では表をやめて縦積みの札にする。型番が18文字あるので横並びは必ず溢れる
   （375pxで実測し、「削除」が画面の外に出た） */
@media(max-width:560px){
  .qltable,.qltable tbody,.qltable tr{display:block;width:100%}
  .qltable tr:first-child{display:none}
  .qltable tr{border-bottom:1px solid var(--border);padding:12px 0}
  .qltable tr::after{content:"";display:block;clear:both}
  .qltable td{display:inline-block;border:none;padding:1px 0}
  .qltable td.art{display:block;font-size:15.5px;white-space:normal}
  .qltable td.nm{display:block;font-size:12.5px;margin-bottom:7px}
  .qltable td.cd{padding-top:7px}
  .qltable td.qt{float:right;margin-left:12px;width:auto}
  .qltable td.dl{float:right;padding-top:8px;width:auto}
  /* 🔴縦積みのときは tr が block になるので、ご要望の行も幅いっぱいに戻す。
     ここを書かないと、上の float に巻き込まれて潰れる。 */
  .qltable tr.qlnr{border-bottom:1px solid var(--border);padding:0 0 12px}
  .qltable tr.qlnr td.nt{display:block;width:100%;padding:0;border:none}
  .qlab{display:inline;color:var(--muted);font-size:12.5px;margin-right:7px}
  .qltable input[type=number]{width:62px;padding:6px 6px}
}"""

def fetch_catalog():
    # description_ja がまだ公開ビューに無い場合(view更新前)は、その列を外して取得する
    # ★2026-12-16：もう一方の品質区分（両方に在庫がある型番）も読む
    cols = "article,brand,family,condition,stock,weight_kg,image_url,description_ja,warranty_years,alt_condition,alt_stock,alt_warranty_years"
    try:
        rows = _fetch(cols)
    except urllib.error.HTTPError as ex:
        if ex.code == 400 and "description_ja" in cols:
            print("note: description_ja 列が catalog に無いため、説明なしで生成します（view更新前）")
            rows = _fetch("article,brand,family,condition,stock,weight_kg,image_url,warranty_years,alt_condition,alt_stock,alt_warranty_years")
        else:
            raise
    _attach_dims(rows)
    return rows

def fetch_gone():
    """在庫が消えた型番（catalog_gone）。ページを残すために読む（2026-09-10 S承認）。
    価格は含まれないビュー。

    ★戻り値：成功したら list（0件なら空リスト）／**取れなかったら None**。
      ⚠️ここで「取れなかった」と「本当に0件」を混ぜてはいけない。
        混ぜると ⑤の削除が「在庫ありに無いページ＝全部いらない」と判断し、
        **積み上げた在庫切れページを1回の通信失敗で全部消してしまう**（Googleの評価ごと失う）。
        写真の掃除と同じ考え方＝**取れなかったときは何も消さない**。"""
    cols = "article,brand,family,condition,image_url,description_ja,warranty_years,gone_at"
    rows, off = [], 0
    try:
        while True:
            url = (SB_URL + "/rest/v1/catalog_gone?select=" + cols +
                   "&order=article&limit=%d&offset=%d" % (PAGE, off))
            req = urllib.request.Request(url, headers={"apikey": SB_KEY})
            with urllib.request.urlopen(req, timeout=60) as r:
                batch = json.load(r)
            rows += batch
            if len(batch) < PAGE:
                break
            off += PAGE
    except Exception as ex:
        print("note: catalog_gone を取れませんでした→在庫切れページは今回いっさい消しません:", str(ex)[:90])
        return None
    _attach_dims(rows)
    return rows

def _attach_dims(rows):
    # 仕様(寸法/HSコード/EAN)は別の公開ビュー product_dims から取得して型番で結合する。
    # ビューが未作成でも落ちないようにする（仕様なしで継続）。
    specs, off = {}, 0
    try:
        while True:
            url = (SB_URL + "/rest/v1/product_dims?select=article,dimensions,commodity_code,ean,image_count"
                   "&order=article&limit=%d&offset=%d&apikey=%s" % (PAGE, off, SB_KEY))
            req = urllib.request.Request(url, headers={"apikey": SB_KEY})
            with urllib.request.urlopen(req, timeout=60) as r:
                batch = json.load(r)
            for d in batch:
                specs[d.get("article")] = d
            if len(batch) < PAGE:
                break
            off += PAGE
        nd = sum(1 for d in specs.values() if d.get("dimensions"))
        print(f"仕様(寸法/HS/EAN): {len(specs)} 件を結合（寸法 {nd} 件）")
    except Exception as ex:
        print("note: product_dims ビュー未取得（仕様なしで継続）:", str(ex)[:100])
    for row in rows:
        d = specs.get(row.get("article")) or {}
        row["dimensions"]     = d.get("dimensions") or ""
        row["commodity_code"] = d.get("commodity_code") or ""
        row["ean"]            = d.get("ean") or ""
        try:
            row["image_count"] = int(d.get("image_count") or 0)
        except (TypeError, ValueError):
            row["image_count"] = 0

def _fetch(cols):
    rows, off = [], 0
    while True:
        url = (SB_URL + "/rest/v1/catalog?select=" + cols +
               "&order=article&limit=%d&offset=%d&apikey=%s" % (PAGE, off, SB_KEY))
        req = urllib.request.Request(url, headers={"apikey": SB_KEY})
        with urllib.request.urlopen(req, timeout=60) as r:
            batch = json.load(r)
        rows += batch
        if len(batch) < PAGE:
            break
        off += PAGE
    return rows

def slugify(article):
    s = re.sub(r"[^a-z0-9._-]+", "-", (article or "").lower()).strip("-")
    return s or "item"

def e(s):
    return html.escape("" if s is None else str(s), quote=True)

def _clean_field(v):
    # データ上の "None"/"N/A"/空 は「値なし」として扱う
    s = (v or "").strip()
    return "" if s.lower() in ("none", "n/a", "null", "-", "n", "/n", "\\n") else s

def _clean_ean(v):
    # ★2026-09-02：EAN欄に「N」とだけ出ているページが1,064件あった（フィードの欠測値）。
    #   EANは8〜14桁の数字なので、数字を含まない値は「値なし」として出さない。
    s = _clean_field(v)
    return s if any(c.isdigit() for c in s) else ""

# Phase 1 生成物には2種類のノイズがある：
#  (1) 末尾の内部注記「（※…）」…本体の説明は有効。注記だけ外す（約15%）。
#  (2) 丸ごと断り文「申し訳ございませんが…作成できません」…本体が無い（約1%）。→定型文へ。
_NOTE = re.compile(r"[（(]\s*※[^）)]*[）)]")   # 内部注記「（※…）」（位置を問わず）
_REFUSAL = ("申し訳", "作成することができ", "作成できま", "作成できかね",
            "判読することができ", "情報が限られ", "提供いただいた情報では")

_HEDGE_KEYS = ("不明", "限られ", "限定的", "情報がな", "情報が少な", "判読", "推測", "断片")

def _is_hedge(sentence):
    return "控え" in sentence and any(k in sentence for k in _HEDGE_KEYS)

def clean_desc(text):
    t = (text or "").strip()
    t = _NOTE.sub("", t)              # 「（※…）」注記を除去（末尾でも文中でも）
    t = re.sub(r"\s+", " ", t)
    # 末尾の「…不明なため、詳細は控えています。」型の逃げ口上を落とす
    parts = re.split(r"(?<=。)", t)
    while parts:
        last = parts[-1].strip()
        if last == "" or _is_hedge(last):
            parts.pop()
        else:
            break
    t = "".join(parts)
    t = t.replace("、。", "。").replace(" 。", "。").replace(" 、", "、")
    t = re.sub(r"[、\s]+$", "", t).strip()   # 末尾の読点/空白を落とす
    return t

def is_refusal(text):
    return any(m in (text or "") for m in _REFUSAL)

def desc_paras(text):
    text = (text or "").strip()
    if not text:
        return ""
    parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "\n  ".join("<p>%s</p>" % e(p.replace("\n", " ")) for p in parts)

OTHER = "その他"

def gslug(name, fallback="other"):
    s = re.sub(r"[^a-z0-9._-]+", "-", (name or "").lower()).strip("-")
    return s or fallback

def build_index(rows):
    """メーカー → シリーズ → 型番 の目次を組み立てる（表示順とURLのslugをここで確定）。"""
    brands = {}
    for r in rows:
        if not (r.get("article") or ""):
            continue
        b = _clean_field(r.get("brand")) or OTHER
        f = _clean_field(r.get("family")) or OTHER
        brands.setdefault(b, {}).setdefault(f, []).append(r)
    used = set()
    def uniq(base):
        s, n = base, 2
        while s in used:
            s = "%s-%d" % (base, n)
            n += 1
        used.add(s)
        return s
    out = []
    for bname, fams in brands.items():
        bslug = uniq(gslug(bname))
        groups = []
        for fname, items in fams.items():
            items.sort(key=lambda r: (r.get("article") or "").lower())
            groups.append({"brand": bname, "bslug": bslug, "name": fname,
                           "slug": uniq("%s-%s" % (bslug, gslug(fname))),
                           "items": items})
        # 在庫数の多い順。ただし「その他（シリーズ未設定）」は必ず最後
        groups.sort(key=lambda g: (g["name"] == OTHER, -len(g["items"]), g["name"].lower()))
        out.append({"name": bname, "slug": bslug, "groups": groups,
                    "count": sum(len(g["items"]) for g in groups)})
    out.sort(key=lambda b: (-b["count"], b["name"].lower()))
    return out

def gwidth(s):
    """検索結果での見た目の幅（目安）。全角=1・半角=0.5 で数える。
       Googleは字数ではなく幅で切るので、字数で測ると長い型番のときに外す。"""
    return sum(1 if ord(c) > 0x2E80 else 0.5 for c in s)


def fit_title(art, brand, fam, tails, limit=28.0):
    """題名を表示幅に収める。削る順は シリーズ → メーカー → （それでも入らなければ）短い tail。
       ★型番と tail（「在庫あり・2年保証｜GEOPORT」など）は必ず残す＝いちばん伝えたい部分を切らせない。
       tails は長いものから順に試す候補（文字列1つでも可）。
       2026-10-10：実測で `6ES7136-6DB01-0CA0 Siemens Simatic ET200 在庫あり｜GEOPORT` が
       29字になり、末尾の「在庫あり」がGoogleに切られていたため新設。
       ⚠️型番が24文字級（`HMS01.1N-W0110-A-07-NNNN`）だと、メーカー名を削っても長い tail は入らない。
         そのため tail 自体にも短い控えを用意する。"""
    if isinstance(tails, str):
        tails = [tails]
    for tail in tails:
        for parts in ((art, brand, fam), (art, brand), (art,)):
            t = " ".join(x for x in parts if x) + tail
            if gwidth(t) <= limit:
                return t
    return art + tails[-1]


def group_label(g):
    """一覧ページの見出し用ラベル。シリーズ未設定は「その他の型番」と表す。"""
    return f"{g['brand']} {g['name']}" if g["name"] != OTHER else f"{g['brand']}（その他の型番）"

def page_slug(g, i):
    return g["slug"] if i == 0 else "%s-p%d" % (g["slug"], i + 1)

def chunk(items, per=LIST_PER):
    return [items[i:i + per] for i in range(0, len(items), per)] or [[]]

ICON_GUIDE = ('<svg width="14" height="14" viewBox="0 0 24 24"><path d="M9 11l3 3L22 4"/>'
              '<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>')
# ★2026-12-29：見積りリストの目印（かご）
ICON_CART = ('<svg width="14" height="14" viewBox="0 0 24 24"><path d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.6L21 7H6"/><circle cx="10" cy="20" r="1"/><circle cx="18" cy="20" r="1"/></svg>')
ICON_COMPANY = ('<svg width="14" height="14" viewBox="0 0 24 24"><path d="M3 21h18"/>'
                '<path d="M5 21V7l8-4v18"/><path d="M19 21V11l-6-4"/></svg>')

# ── 共通ファイル（CSS・JS）─────────────────────────────────────────
#  ★2026-09-10：同じCSS(12.9KB)とJS(7.0KB)を26,630ページに焼き込んでいたため、公開サイトが810MBに達し
#    GitHub Pages の上限1GBの79%を使っていた。共通ファイルに出して各ページから読む形にする。
#    ・容量 810MB→約293MB（在庫切れページを残す余地ができる）
#    ・2ページ目からはブラウザが覚えているので表示が速い
#    ・版(?v=)は中身のハッシュ。中身が変われば版も変わるので、古いものが残り続けない。
PJS = r"""function $(i){return document.getElementById(i);}
/* ---- 写真の切替・虫眼鏡・全画面拡大 ---- */
var CUR=0;
function showShot(b,i){CUR=i;var m=$("mainshot");if(m&&SHOTS[i])m.src=SHOTS[i];
  var t=document.querySelectorAll(".th");for(var k=0;k<t.length;k++)t[k].classList.remove("on");
  if(b)b.classList.add("on");}
function lbToggle(ev){if(ev)ev.stopPropagation();var im=$("lbimg");if(im)im.classList.toggle("full");lbCount();}
function lbCount(){var im=$("lbimg"),tip="";
  /* 画面いっぱいでも実寸に届かないときだけ「原寸で見る」を案内する（PCでは元々原寸のことが多い） */
  if(im&&im.naturalWidth){
    if(im.classList.contains("full")) tip="画像を押すと全体表示";
    else if(im.naturalWidth>im.getBoundingClientRect().width+2) tip="画像を押すと原寸";
  }
  var head=(SHOTS.length>1?((CUR+1)+" / "+SHOTS.length):"");
  var c=$("lbcnt");if(c)c.textContent=head+((head&&tip)?"　・　":"")+tip;
  var n=document.querySelectorAll(".lb .nav");
  for(var i=0;i<n.length;i++)n[i].style.display=SHOTS.length>1?"block":"none";}
function openLB(){if(!SHOTS.length)return;var im=$("lbimg");if(im){im.classList.remove("full");im.src=SHOTS[CUR];}
  var l=$("lb");if(l)l.classList.add("show");lbCount();}
function closeLB(){var l=$("lb");if(l)l.classList.remove("show");}
function lbBg(ev){if(ev.target&&ev.target.id==="lb")closeLB();}
function stepLB(d){if(SHOTS.length<2)return;CUR=(CUR+d+SHOTS.length)%SHOTS.length;
  var im=$("lbimg");if(im){im.classList.remove("full");im.src=SHOTS[CUR];}
  var m=$("mainshot");if(m)m.src=SHOTS[CUR];
  var t=document.querySelectorAll(".th");
  for(var i=0;i<t.length;i++){if(i===CUR)t[i].classList.add("on");else t[i].classList.remove("on");}
  lbCount();}
document.addEventListener("keydown",function(ev){
  var l=$("lb");if(!l||!l.classList.contains("show"))return;
  if(ev.key==="Escape")closeLB();
  else if(ev.key==="ArrowRight")stepLB(1);
  else if(ev.key==="ArrowLeft")stepLB(-1);});
/* 虫眼鏡：右下のボタンでON/OFF。写真の枠ごと約2.3倍（実サイズ÷表示サイズ）に拡大する */
var MAGON=false;
function hideMag(){var z=$("inzoom"),b=$("photobox");if(z)z.style.display="none";if(b)b.classList.remove("magon");}
function toggleMag(){MAGON=!MAGON;var b=$("magbtn");if(b)b.classList.toggle("on",MAGON);if(!MAGON)hideMag();}
function photoClick(){if(!MAGON)openLB();}
(function(){
  if(!window.matchMedia||!matchMedia("(hover:hover)").matches)return;
  var box=$("photobox"),img=$("mainshot");if(!box||!img)return;
  box.addEventListener("mousemove",function(ev){
    if(!MAGON||!img.naturalWidth)return;
    var r=img.getBoundingClientRect(),br=box.getBoundingClientRect();
    if(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom){hideMag();return;}
    var zx=img.naturalWidth/r.width,zy=img.naturalHeight/r.height;
    var x=ev.clientX-r.left,y=ev.clientY-r.top;
    var z=$("inzoom");z.style.display="block";box.classList.add("magon");
    z.style.backgroundImage='url("'+img.src+'")';
    z.style.backgroundSize=img.naturalWidth+"px "+img.naturalHeight+"px";
    z.style.backgroundPosition=(-(x*zx-br.width/2))+"px "+(-(y*zy-br.height/2))+"px";
  });
  box.addEventListener("mouseleave",hideMag);
})();
function openQuote(){var e=$("m-err");if(e)e.style.display="none";var f=$("mform");if(f)f.style.display="flex";var ft=$("mfoot");if(ft)ft.style.display="block";var s=$("m-sent");if(s)s.classList.remove("show");var b=$("m-sub");if(b){b.disabled=false;b.textContent="この内容でお見積りを依頼する";}setTimeout(qlBtnLabel,0);["f-qty","f-qty2","f-co","f-name","f-mail","f-note","f-pref"].forEach(function(id){var el=$(id);if(el)el.value=(id==="f-qty"?"1":(id==="f-qty2"?"0":""));});fillPrefs();var ov=$("ov");if(ov)ov.classList.add("show");}
function closeQuote(){var ov=$("ov");if(ov)ov.classList.remove("show");}
// お届け先の都道府県（国内送料の計算に使う）
var PREFS=["北海道","青森県","岩手県","宮城県","秋田県","山形県","福島県","茨城県","栃木県","群馬県","埼玉県","千葉県","東京都","神奈川県","新潟県","富山県","石川県","福井県","山梨県","長野県","岐阜県","静岡県","愛知県","三重県","滋賀県","京都府","大阪府","兵庫県","奈良県","和歌山県","鳥取県","島根県","岡山県","広島県","山口県","徳島県","香川県","愛媛県","高知県","福岡県","佐賀県","長崎県","熊本県","大分県","宮崎県","鹿児島県","沖縄県"];
function fillPrefs(){var el=$("f-pref");if(!el||el.options.length>1)return;for(var i=0;i<PREFS.length;i++){var o=document.createElement("option");o.value=PREFS[i];o.textContent=PREFS[i];el.appendChild(o);}}
/* ★2026-12-16：1つの型番に2つの品質区分が載るページができた。
   区分ごとに「数量と区分名」の組を作る。区分が1つのページでは今までと同じ1組。 */
function qtyPairs(){
  var n1=parseInt((($("f-qty")||{}).value||"0"),10)||0;
  var e2=$("f-qty2");
  if(!e2) return n1>0?[[n1,COND]]:[];
  var n2=parseInt((e2.value||"0"),10)||0;
  var out=[];
  if(n1>0) out.push([n1,COND]);
  if(n2>0) out.push([n2,COND2]);
  return out;
}
function submitQuote(){
  var pairs=qtyPairs();
  var qty=pairs.length?String(pairs[0][0]):"";
  var co=($("f-co")||{}).value;co=co?co.trim():"";
  var name=($("f-name")||{}).value;name=name?name.trim():"";
  var mail=($("f-mail")||{}).value;mail=mail?mail.trim():"";
  var note=($("f-note")||{}).value;note=note?note.trim():"";
  var pref=($("f-pref")||{}).value;pref=pref?pref.trim():"";
  var err=$("m-err");
  /* 🔴2026-12-29（S指摘）：**リストに品があるときは、ここで送らない**ので連絡先は要らない。
     欄じたいを隠しているため、必須チェックも外す（隠した欄を必須にすると、
     お客様には理由の分からないエラーが出て、どこを直せばよいか分からなくなる）。
     数量だけは、この画面でしか決められないので必ず見る。 */
  if(qlCount()>0){
    if(!pairs.length){if(err){err.textContent=$("f-qty2")?"どちらかの品質区分に 1 以上をご入力ください。":"数量に 1 以上をご入力ください。";err.style.display="block";}return;}
    if(err)err.style.display="none";
    qlStash();addToList();location.href="../quote-list.html?confirm=1";return;
  }
  if(!co||!name||!mail||!qty||!pref){if(err){err.textContent=($("f-qty2")&&co&&name&&mail&&pref)?"どちらかの品質区分に 1 以上をご入力ください。":"会社名・ご担当者名・メールアドレス・お届け先の都道府県・数量をご入力ください。";err.style.display="block";}return;}
  if(mail.indexOf("@")<0){if(err){err.textContent="メールアドレスの形式をご確認ください。";err.style.display="block";}return;}
  if(err)err.style.display="none";
  var b=$("m-sub");if(b){b.disabled=true;b.textContent="送信しています…";}
  var web=($("f-web")||{}).value||"";  /* 罠の欄（人には見えない・空が正常）*/
  /* ★2026-12-29：両方の区分を**1回で**送る（受付が items[] を受け取れるようになった）。
     区分をまたいでも見積書は1枚になり、国際送料の合算も効く。
     article/qty/condition も一緒に送るのは、受付が古い版のまま動いていたときの保険。 */
  /* ★2026-12-29：1点だけのときも、**その品のご要望としても**送る。
     全体の備考(note)にも同じ文が入るのは、見積の返信文が note を見て一文を足す作りのため。
     品ごとだけにすると、お客様が書いたのに返信で一切触れない見積が出てしまう。
     🔴ここが**リストが空のときの経路**。リストに品があるときは上で確認画面へ抜けている。 */
  var items=pairs.map(function(pr){return {article:ART,qty:String(pr[0]),condition:pr[1],note:note};});
  var payload={items:items,article:ART,qty:String(pairs[0][0]),condition:pairs[0][1],
               company:co,person:name,email:mail,note:note,pref:pref,website:web};
  fetch(RELAY,{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+SB_KEY,"apikey":SB_KEY},body:JSON.stringify(payload)})
    .then(function(r){return r.json();}).then(function(j){if(!j.success)throw new Error(j.error||"送信に失敗しました");})
  .then(function(){
    var f=$("mform");if(f)f.style.display="none";var ft=$("mfoot");if(ft)ft.style.display="none";var s=$("m-sent");if(s)s.classList.add("show");
  }).catch(function(e){if(err){err.textContent="送信に失敗しました。時間をおいて再度お試しください。";err.style.display="block";}if(b){b.disabled=false;b.textContent="この内容でお見積りを依頼する";}});
}
(function(){var ov=$("ov");if(ov)ov.addEventListener("click",function(e){if(e.target.id==="ov")closeQuote();});})();
/* ===== 見積りリスト ★2026-12-29（S承認）=========================
   【なにをするもの】複数の型番をためて、1回でまとめて問い合わせられるようにする。
     受付（quote-relay）が items[] を受け取れるようになったので作れた（同日）。
     まとめると**国際送料が型番をまたいで合算される**＝お客様の単価が下がることがある。
   【どこに置くか】お客様のブラウザの中（localStorage）。S決定。
     当社のサーバーには、最後に「まとめて問い合わせる」を押したときだけ届く。
   🔴**値段は入れない**（サイトに販売価格を出さない約束）。型番・品名・区分・数量だけ。 */
var QLKEY="geoport_quote_list_v1", QLDAYS=30;
/* 🔴2026-12-29（S指摘）：1回の見積りリストに入れられる**品目**の数。個数ではない。
   1つの型番を20個ご希望、は普通にあり得るご要望なので、数量では止めない。
   受付側（quote-relay）の MAX_ITEMS と同じ数にしておくこと。 */
var QLMAXLINES=20;
function qlLoad(){try{var o=JSON.parse(localStorage.getItem(QLKEY)||"null");
  if(!o||!o.items||!o.at||(Date.now()-o.at)>QLDAYS*864e5)return [];
  return o.items;}catch(e){return [];}}
function qlSave(a){try{localStorage.setItem(QLKEY,JSON.stringify({at:Date.now(),items:a}));}catch(e){}}
function qlCount(){var a=qlLoad(),n=0;for(var i=0;i<a.length;i++)n+=parseInt(a[i].qty,10)||0;return n;}
function qlBadge(){var n=qlCount();
  var el=$("qlink");if(el){el.style.display=n>0?"":"none";var b=$("qlnum");if(b)b.textContent=n;}
  /* 🔴スマホはヘッダーの案内（.hnav）が非表示なので、下の帯の中にも入口を出す */
  var r=$("qlrow");if(r){r.style.display=n>0?"block":"none";var b2=$("qlrnum");if(b2)b2.textContent=n;}
  /* 帯が高くなるぶん、本文の下の余白を実測で合わせる（フッターが隠れないように） */
  var bar=document.querySelector(".stickycta"),pad=document.querySelector(".stickypad");
  if(bar&&pad&&getComputedStyle(bar).display!=="none")pad.style.height=bar.offsetHeight+"px";
  qlBtnLabel();}
/* ★2026-12-29 S指摘：リストに品がたまっているのに、別の型番ページで
   「この内容でお見積りを依頼する」を押すと、**その1点だけ送られてリストは置き去り**になっていた。
   お客様の画面は「送信しました」と出るので、全部送ったと読める。
   → リストが空でないときは、押すとこのページの分をリストに足して、
     見積りリストの画面（内容の確認＋最後の送信ボタン）へ進む。 */
function qlBtnLabel(){var b=$("m-sub");if(!b||b.disabled)return;
  /* 🔴2026-12-29（S指摘）：**型番ページのモーダルのボタンだけを塗る。**
     確認画面（quote-list.html）にも同じ id="m-sub" のボタンがあり、そちらは
     押すと実際に送信する。qlBadge() はどのページでも走るので、守りを置かないと
     **送信ボタンの文字が「内容を確認する」に化ける**。
     実際にそうなっていた（公開中の画面で確認）。押せば送信するのに、
     文字は確認するとしか言っておらず、意味が反対になっていた。
     見分けは覆い（#ov）の中にあるかどうか。確認画面に #ov は無い。 */
  var ov=$("ov"); if(!ov||!ov.contains(b))return;
  var n=qlCount();
  /* ★2026-12-29（S指摘）：**押しても送信しない**ので「問い合わせる」と書かない。
     この品をリストに加えて、確認画面へ進むだけ。実際に送るのは確認画面の
     「この内容でお見積りを依頼する」。先日「送ったつもりで1点だけ送られる」事故を
     直したばかりなので、送信と確認は文字でもはっきり分ける。
     （旧：「見積りリストの N 点とまとめて問い合わせる」＝何とまとめるのか文に無く、
       しかも送信しないのに送信する言い方だった） */
  b.textContent=n>0?"この品を加えて内容を確認する":"この内容でお見積りを依頼する";
  /* ★2026-12-29（S指摘）：**リストに品があるときは連絡先を出さない。**
     この場合このボタンは送信せず確認画面へ進むだけなので、ここで書かせても
     確認画面でもう一度書くことになる（＝1回ぶん余計に書かせていた）。
     記入不可（灰色の欄）にすると赤い必須印が残って壊れて見えるので、欄ごと隠す。 */
  /* ★2026-12-29（S指示）：案内文は置かない。欄が消えること自体が分かりやすく、
     文を足すとかえって画面が重くなる。 */
  var c=$("m-contact"), nl=$("m-notelab"), ld=$("m-lead");
  if(c)c.style.display=n>0?"none":"";
  /* 🔴2026-12-29：連絡先欄を隠すと、この案内文の「都道府県をお選びください」が
     **無い欄を指す**ことになる。欄を消したら、その欄を指す文も一緒に直す。 */
  if(ld)ld.textContent=n>0
    ? "在庫状況・お見積り（価格）・納期を、担当より折り返しご連絡いたします。お支払いは銀行振込にて承ります。※法人・事業者様向けのサービスです。"
    : "在庫状況・お見積り（価格）・納期を、担当より折り返しご連絡いたします。お支払いは銀行振込にて承ります。国内送料はお届け先までの実費を別途申し受けますので、都道府県をお選びください。※法人・事業者様向けのサービスです。";
  if(nl)nl.textContent=n>0?"この品へのご要望・備考（任意）":"ご要望・備考（任意）";}
/* 入力済みのお客様情報を次の画面へ引き継ぐ（このタブを閉じるまで。端末には残さない） */
function qlStash(){try{sessionStorage.setItem("geoport_quote_contact",JSON.stringify({
    co:(($("f-co")||{}).value||""), name:(($("f-name")||{}).value||""),
    mail:(($("f-mail")||{}).value||""), pref:(($("f-pref")||{}).value||""),
    note:(($("f-note")||{}).value||"")}));}catch(e){}}
function qlToast(){var t=$("qltoast");if(!t)return;
  /* 🔴下に貼り付く帯の高さは中身で変わる（見積りリストの行が増えると高くなる）ので、
     CSSの決め打ちでは重なる。実測して帯の上に置く。2026-12-29 に重なりを実機で確認。 */
  var bar=document.querySelector(".stickycta");
  var up=(bar&&getComputedStyle(bar).display!=="none")?(bar.offsetHeight+14):24;
  t.style.setProperty("--qlup", up+"px");
  t.classList.add("show");
  clearTimeout(window._qlt);window._qlt=setTimeout(function(){t.classList.remove("show");},4000);}
/* 型番ページの数量欄から、見積りリストへ入れる（数量の読み取りは submitQuote と同じ qtyPairs） */
function addToList(){
  var pairs=(typeof qtyPairs==="function")?qtyPairs():[];
  var nt=(($("f-note")||{}).value||"").trim();
  var err=$("m-err");
  if(!pairs.length){if(err){err.textContent="数量に 1 以上をご入力ください。";err.style.display="block";}return;}
  if(err)err.style.display="none";
  var a=qlLoad();
  for(var i=0;i<pairs.length;i++){
    var q=pairs[i][0], c=pairs[i][1], hit=null;
    for(var j=0;j<a.length;j++)if(a[j].article===ART&&a[j].condition===c)hit=a[j];
    /* ★2026-12-29：**この品へのご要望も一緒に持たせる。**
       これまでは型番・品名・区分・数量の4つだけで、備考はここで捨てられていた。
       エラーも出ないので、お客様は伝えたつもりのまま当社には届かなかった（S指摘）。 */
    if(hit){hit.qty=Math.min((parseInt(hit.qty,10)||0)+q,999);
            if(nt&&hit.note!==nt)hit.note=hit.note?(hit.note+"\n"+nt):nt;}
    else {
      /* 🔴2026-12-29（S指摘）：**品目（型番×区分）の数**で上限を見る。個数ではない。
         すでにリストにある品の数量を増やすのは、いつでも通す。
         受付側も同じ数で止めるが、そこまで行って断られるとお客様は
         書いた内容を失うので、入口で伝える。 */
      if(a.length>=QLMAXLINES){
        if(err){err.textContent="見積りリストは "+QLMAXLINES+" 品目までです。お手数ですが分けてお送りください。（※同じ型番を何個ご希望いただいても 1 品目です）";err.style.display="block";}
        return;
      }
      a.push({article:ART,name:(typeof PNAME!=="undefined"?PNAME:""),condition:c,qty:q,note:nt});
    }
  }
  /* 入力済みのお客様情報も預けておく（確認画面で前もって埋まる）。
     🔴これまで qlStash は「まとめて問い合わせる」でしか呼ばれず、
       1点目で連絡先を書いてから「リストに追加」を押すと、書いた内容が消えていた。 */
  qlStash();
  qlSave(a);qlBadge();closeQuote();qlToast();
}
(function(){if(document.readyState!=="loading")qlBadge();else document.addEventListener("DOMContentLoaded",qlBadge);})();"""
CSS_V = hashlib.md5(CSS.encode()).hexdigest()[:8]
PJS_V = hashlib.md5(PJS.encode()).hexdigest()[:8]

def write_assets():
    """assets/p.css と assets/p.js を書く（中身が同じなら触らない）。"""
    os.makedirs("assets", exist_ok=True)
    n = 0
    for path, body in (("assets/p.css", CSS), ("assets/p.js", PJS)):
        try:
            with open(path, encoding="utf-8") as f:
                if f.read() == body:
                    continue
        except OSError:
            pass
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        n += 1
    return n

def hnav(updir):
    """ヘッダー右端の案内ボタン（サービス案内／会社情報）"""
    search = (f'<form class="hsearch" action="{updir}" method="get" role="search">'
              f'<input type="search" name="q" placeholder="型番で検索" aria-label="型番で検索">'
              f'<button type="submit" aria-label="検索"><svg width="18" height="18" viewBox="0 0 24 24">'
              f'<circle cx="11" cy="11" r="7"></circle><path d="m21 21-4-4"></path></svg></button></form>')
    # ★2026-12-29：見積りリストの入口。中身が空のときは出さない（JSが出し入れする）。
    #   🔴.hnav はスマホでは非表示なので、型番ページでは下の帯の中にも入口を置く（qlrow）。
    return (search + f'<span class="hnav">'
            f'<a class="qlink" id="qlink" href="{updir}quote-list.html" style="display:none">'
            f'{ICON_CART}見積りリスト <b id="qlnum">0</b></a>'
            f'<a href="{updir}guide.html">{ICON_GUIDE}サービス案内</a>'
            f'<a href="{updir}company.html">{ICON_COMPANY}会社情報</a></span>')

def _shell(title, metad, canon, h1, crumb_html, body, jsonld, updir="../"):
    """一覧ページ共通のガワ（型番ページと同じ見た目・同じCSS）。"""
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<title>{e(title)}</title>
<meta name="description" content="{e(metad)}">
<link rel="canonical" href="{e(canon)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="GEOPORT">
<meta property="og:locale" content="ja_JP">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(metad)}">
<meta property="og:url" content="{e(canon)}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">
{json.dumps(jsonld, ensure_ascii=False)}
</script>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@300;400;500;700&family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{updir}assets/p.css?v={CSS_V}"></head><body>
<header><div class="bar">
<a class="logo" href="{updir}"><svg class="gmark" width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#7fb0e8" stroke-width="2.3"><circle cx="18" cy="18" r="13"/><ellipse cx="18" cy="18" rx="5.6" ry="13" stroke-width="1.5"/><line x1="5.2" y1="18" x2="30.8" y2="18" stroke-width="1.5"/><line x1="7.5" y1="11.5" x2="28.5" y2="11.5" stroke-width="1.2"/><line x1="7.5" y1="24.5" x2="28.5" y2="24.5" stroke-width="1.2"/></svg>GEO<b>PORT</b></a>
{hnav(updir)}
</div></header>

<div class="wrap">
<div class="crumb"><span>{crumb_html}</span><a class="back" href="{updir}">← 製品カタログへ戻る</a></div>
<h1 style="font-size:24px;margin-bottom:6px">{e(h1)}</h1>
{body}
</div>

<footer>GEOPORT株式会社 — FA機器 / 登録番号 T1290001098731<br>
掲載中の在庫品を短納期でお届けします。価格・お見積りはお問い合わせください。<br>
<a href="{updir}list/">メーカー・シリーズ一覧</a> ｜ <a href="{updir}guide.html">サービス案内・保証規定</a> ｜ <a href="{updir}contact/">お問い合わせ</a> ｜ <a href="{updir}company.html">会社情報</a></footer>
{BEACON}
</body></html>
"""

def _crumb_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                for i, (n, u) in enumerate(items)]}

def _pager(pages, cur, base_url_fn):
    """ページ送り。前後2ページ＋先頭/末尾を出す。"""
    if pages <= 1:
        return ""
    out = ['<div class="pager">']
    if cur > 0:
        out.append(f'<a href="{base_url_fn(cur - 1)}" rel="prev">← 前へ</a>')
    shown = sorted(set([0, pages - 1] + list(range(max(0, cur - 2), min(pages, cur + 3)))))
    prev = None
    for i in shown:
        if prev is not None and i - prev > 1:
            out.append('<span class="gap">…</span>')
        out.append(f'<span class="cur">{i + 1}</span>' if i == cur
                   else f'<a href="{base_url_fn(i)}">{i + 1}</a>')
        prev = i
    if cur < pages - 1:
        out.append(f'<a href="{base_url_fn(cur + 1)}" rel="next">次へ →</a>')
    out.append("</div>")
    return "".join(out)

def render_list_top(brands):
    total = sum(b["count"] for b in brands)
    cards = []
    for b in brands:
        tops = "・".join(g["name"] for g in b["groups"][:3] if g["name"] != OTHER)
        cards.append(f'<a class="lcard" href="{b["slug"]}.html"><span class="n">{b["count"]:,} 点</span>'
                     f'<span class="a">{e(b["name"])}</span>'
                     f'<span class="b">{e(tops) if tops else "在庫一覧"}</span></a>')
    body = (f'<p class="lead">在庫としてお出しできる {total:,} 点を、メーカー別・シリーズ別に一覧にしています。'
            f'型番をお探しの場合は、メーカーを選んでお進みください。</p>'
            f'<div class="lgrid">{"".join(cards)}</div>')
    return _shell("メーカー・シリーズ一覧｜在庫のあるFA機器を型番まで一覧｜GEOPORT",
                  f"GEOPORTが取り扱う産業用FA機器 {total:,} 点の在庫を、メーカー別・シリーズ別に一覧できます。"
                  f"Siemens・Schneider Electric・ABB・Fanuc ほか。型番から在庫確認・お見積りをご依頼いただけます。",
                  f"{SITE}/{LIST}/", "メーカー・シリーズ一覧",
                  '<a href="../">製品カタログ</a> ／ メーカー・シリーズ一覧', body,
                  _crumb_ld([("製品カタログ", SITE + "/"), ("メーカー・シリーズ一覧", f"{SITE}/{LIST}/")]))

_BL_RE = re.compile(r"(<!--BRANDLINKS-->)(.*?)(<!--/BRANDLINKS-->)", re.S)
_BS_RE = re.compile(r"(<!--BRANDSERIES-->)(.*?)(<!--/BRANDSERIES-->)", re.S)
_TC_RE = re.compile(r"(<!--TOPCARDS-->)(.*?)(<!--/TOPCARDS-->)", re.S)

# ★トップページに焼き込む在庫の件数（2026-09-02・S判断）
#   トップの一覧は「探す道具」ではなく「これだけの品揃えがある」と伝わればよい飾り。
#   以前は開いた瞬間に全在庫を読み込んでいて、27,321点になった時点で通信28回・8.4MBとなり
#   カードが1枚も出なくなった。上位だけを焼き込めばトップ表示の通信は0回になる。
#   探すお客様のための検索は index.html がサーバー側へ問い合わせる（全在庫が対象）。
TOP_N = 240

def top_cards(rows):
    """焼き込む在庫を選ぶ。並びは「新古品を優先 → 写真の枚数が多い順 → 型番順」（S指示）。
       写真と日本語説明のあるものだけを対象にする（カードの見た目が揃うため）。
       ★新古品だけで TOP_N に届かない日でもトップが寂しくならないよう、
         足りない分はリファビッシュ品で埋める（優先順は保たれる）。"""
    ok = [r for r in rows
          if (r.get("image_url") or "").strip() and (r.get("description_ja") or "").strip()]
    ok.sort(key=lambda r: (-int(r.get("image_count") or 0), r.get("article") or ""))
    pri = [r for r in ok if (r.get("condition") or "") == "新古品"]
    sec = [r for r in ok if (r.get("condition") or "") != "新古品"]
    keep = ("article", "brand", "family", "condition", "stock", "image_url", "description_ja")
    out = []
    for r in (pri + sec)[:TOP_N]:
        d = {k: r.get(k) for k in keep}
        # ★2026-12-16：カードのバッジは2つの品質区分の合計を出す（S指示）。
        #   もう一方の在庫が無い型番では入れない＝焼き込みのJSONを太らせないため。
        a = r.get("alt_stock")
        if isinstance(a, int) and a > 0:
            d["alt_stock"] = a
            d["alt_condition"] = r.get("alt_condition")
        out.append(d)
    return out

def latest_updated():
    """在庫データの最終更新時刻。トップの「データ更新 …」に出す。
       取れなくてもページ生成は止めない（その場合は「接続済み」と出るだけ）。"""
    try:
        url = (SB_URL + "/rest/v1/catalog?select=source_updated_at"
               "&order=source_updated_at.desc.nullslast&limit=1&apikey=" + SB_KEY)
        req = urllib.request.Request(url, headers={"apikey": SB_KEY})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        return (d[0].get("source_updated_at") or "") if d else ""
    except Exception as ex:
        print("note: 最終更新時刻が取れませんでした（表示は「接続済み」になります）:", str(ex)[:80])
        return ""

def update_index(brands, rows):
    """トップページの3か所を、在庫の実態に合わせて自動更新する（目印の間だけ書き換え）。
      ① フッターのメーカーリンク … Googleが辿れる“ふつうのリンク”（JavaScript不要）
      ② シリーズ一覧のデータ    … メーカーボタンに重ねたとき出るポップの中身
      ③ ★トップに並べる在庫     … 上位 TOP_N 点。これでトップ表示の通信が0回になる"""
    try:
        with open("index.html", encoding="utf-8") as f:
            src = f.read()
    except OSError:
        print("note: index.html が読めないためトップページは更新しません")
        return False
    if not _BL_RE.search(src) or not _BS_RE.search(src):
        print("note: index.html に目印(BRANDLINKS/BRANDSERIES)が無いため更新しません")
        return False
    links = "".join(f'<a href="./{LIST}/{b["slug"]}.html">{e(b["name"])}</a>' for b in brands)
    data = {b["name"]: {"slug": b["slug"], "n": b["count"],
                        "s": [[g["name"] if g["name"] != OTHER else "その他の型番",
                               g["slug"], len(g["items"])] for g in b["groups"]]}
            for b in brands}
    payload = ('<script type="application/json" id="brandseries">'
               + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
               + "</script>")
    out = _BL_RE.sub(lambda m: m.group(1) + links + m.group(3), src)
    out = _BS_RE.sub(lambda m: m.group(1) + payload + m.group(3), out)
    if _TC_RE.search(out):
        items = top_cards(rows)
        tc = {"total": len(rows), "updated": latest_updated(), "items": items}
        tcp = ('<script type="application/json" id="topcards">'
               + json.dumps(tc, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
               + "</script>")
        out = _TC_RE.sub(lambda m: m.group(1) + tcp + m.group(3), out)
        nshin = sum(1 for x in items if (x.get("condition") or "") == "新古品")
        print("トップに焼き込み: %d 点（新古品 %d／リファビッシュ品 %d）・全在庫 %d 点"
              % (len(items), nshin, len(items) - nshin, len(rows)))
    else:
        print("note: index.html に目印(TOPCARDS)が無いため、トップの在庫は焼き込みません")
    # 検索窓の上の「N点の在庫から…」の数字も実態に合わせる。
    # （JavaScriptでも上書きしているが、静かに古い数字が残らないようここでも直す）
    out = re.sub(r'(<span id="slead-n">)[^<]*(</span>)',
                 lambda m: m.group(1) + format(len(rows), ",") + m.group(2), out)
    if out == src:
        return False
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(out)
    print("index.html を更新: メーカー %d 社 / シリーズ %d 組"
          % (len(brands), sum(len(b["groups"]) for b in brands)))
    return True

def render_list_brand(b):
    cards = []
    for g in b["groups"]:
        nm = g["name"] if g["name"] != OTHER else "その他の型番"
        cards.append(f'<a class="lcard" href="{g["slug"]}.html"><span class="n">{len(g["items"]):,} 点</span>'
                     f'<span class="a">{e(nm)}</span>'
                     f'<span class="b">{e(b["name"])}</span></a>')
    body = (f'<p class="lead">{e(b["name"])} の在庫 {b["count"]:,} 点を、シリーズ別に一覧にしています。'
            f'新古品（未使用在庫品）と J-Certified規格のリファビッシュ品を扱っており、'
            f'品質区分は各製品ページに表示しています。価格はお見積りにてご提示します。</p>'
            f'<div class="lgrid">{"".join(cards)}</div>')
    return _shell(f'{b["name"]} 在庫一覧（{b["count"]:,}点）生産終了品・旧型も｜GEOPORT',
                  f'{b["name"]} の産業用FA機器 {b["count"]:,} 点、生産終了品・旧型品を含む在庫一覧。シリーズ別に型番を確認できます。'
                  f'初期不良を保証（期間は製品ページに表示）。型番から在庫確認・お見積りをご依頼いただけます。｜GEOPORT',
                  f'{SITE}/{LIST}/{b["slug"]}.html', f'{b["name"]} 在庫一覧',
                  f'<a href="../">製品カタログ</a> ／ <a href="./">メーカー・シリーズ一覧</a> ／ {e(b["name"])}',
                  body,
                  _crumb_ld([("製品カタログ", SITE + "/"), ("メーカー・シリーズ一覧", f"{SITE}/{LIST}/"),
                             (b["name"], f'{SITE}/{LIST}/{b["slug"]}.html')]))

def render_list_group(g, page_i, pages_total, items):
    label = group_label(g)
    n = len(g["items"])
    cards = []
    for r in items:
        fam = _clean_field(r.get("family"))
        sub = f'{g["brand"]}{"　" + fam if fam else ""}'
        cards.append(f'<a class="lcard" href="../{OUT}/{r["_slug"]}.html">'
                     f'<span class="a">{e(r.get("article") or "")}</span>'
                     f'<span class="b">{e(sub)}</span></a>')
    suffix = f'（{page_i + 1}/{pages_total}ページ）' if pages_total > 1 else ""
    pager = _pager(pages_total, page_i, lambda i: f"{page_slug(g, i)}.html")
    body = (f'<p class="lead">{e(label)} の在庫 {n:,} 点の型番一覧です{e(suffix)}。'
            f'型番をクリックすると、仕様・在庫数の確認とお見積りのご依頼ができます。</p>'
            f'<div class="lgrid">{"".join(cards)}</div>{pager}')
    canon = f'{SITE}/{LIST}/{page_slug(g, page_i)}.html'
    title = f'{label} 在庫・型番一覧（{n:,}点）{suffix}｜GEOPORT'
    return _shell(title,
                  f'{label} の在庫 {n:,} 点の型番一覧{suffix}。初期不良を保証（期間は製品ページに表示）。'
                  f'型番から在庫確認・お見積りをご依頼いただけます。生産終了品・旧型品も掲載。｜GEOPORT',
                  canon, f'{label} 型番一覧',
                  f'<a href="../">製品カタログ</a> ／ <a href="./">メーカー・シリーズ一覧</a>'
                  f' ／ <a href="{g["bslug"]}.html">{e(g["brand"])}</a> ／ {e(g["name"] if g["name"] != OTHER else "その他の型番")}',
                  body,
                  _crumb_ld([("製品カタログ", SITE + "/"), ("メーカー・シリーズ一覧", f"{SITE}/{LIST}/"),
                             (g["brand"], f'{SITE}/{LIST}/{g["bslug"]}.html'),
                             (g["name"] if g["name"] != OTHER else "その他の型番", canon)]))

def related_html(g, pos, gone=False):
    """同じシリーズの近い型番（型番順で前後）を最大 RELATED_N 件。"""
    items = g["items"]
    n = len(items)
    if n <= 1:
        return ""
    half = RELATED_N // 2
    start = max(0, pos - half)
    end = min(n, start + RELATED_N + 1)
    start = max(0, end - RELATED_N - 1)
    picked = [(i, it) for i, it in enumerate(items[start:end], start) if i != pos][:RELATED_N]
    cards = []
    for _, r in picked:
        cards.append(f'<a href="{r["_slug"]}.html"><span class="a">{e(r.get("article") or "")}</span>'
                     f'<span class="b">{e(g["brand"])}</span></a>')
    label = group_label(g)
    more = (f'<div class="relmore"><a href="../{LIST}/{g["slug"]}.html">'
            f'{e(label)} の在庫 {n:,} 点をすべて見る →</a></div>')
    _h = "同じシリーズの在庫品" if gone else "同じシリーズの製品"
    return (f'<div class="sec"><h2>{_h}</h2>'
            f'<div class="rel">{"".join(cards)}</div>{more}</div>')

# ★2026-12-28（S発案）：「一緒に使われることが多いもの」欄。
#   【なぜ要るか】related_html は「型番順で前後12件」なので、CPUのページには
#     永遠にCPUしか出ない（実測：X20CP1484 のページ＝12件すべて別のCPU）。
#     2026年12月、本体しか載っていなかったために、お客様がお電話で付属品を
#     足してご依頼くださる形になっていた。サイトが出していれば最初から揃っていた。
#   【なぜこの形か】仕入データの24列に「付属品はこれ」という紐付けは無い。
#     ただし本体と付属品は Family が同じ（X20CP1484 も X20IF1061-1 も "X20 systems"）。
#     そこで「同じFamily・自分と違う接頭辞・説明文に付属品の語」で拾う。
#     実測でB&R／Lenze／SINUMERIKの3系統とも必要な品が候補に出ることを確認済み。
#   ⚠️ Family をまたぐ付属品は拾えない（例：B&RのCFカード 5CFCRD… は Family="SLC"）。
#     そこは人の知識なので、別途ブランドごとに書く必要がある。
ACC_N = 6
ACCESSORY_WORDS = (
    "POWER SUPPLY", "BUS MODULE", "SUBMODULE", "BACKPLANE", "TERMINAL",
    "MEMORY", "CARD", "CABLE", "BATTERY", "FAN", "INTERFACE", "KEYPAD",
    "FILTER", "CONNECTOR", "ADAPTER", "MOUNTING", "RACK", "EPROM", "REPEATER",
)
_PRE_RX = re.compile(r"^([0-9]*[A-Z]+[0-9]*[A-Z]*)")

def art_prefix(a):
    """型番の「種類」を表す頭。X20CP1484→X20CP ／ 6ES5470-4UA11→6ES5470 ／ E82EV551→E82EV"""
    m = _PRE_RX.match((a or "").upper())
    return m.group(1) if m else (a or "")[:6]

def _desc_head(d):
    """説明文の冒頭＝製品の世代。シリーズ名のあとに来る「数字を含む語」までを取る。
      "SIMATIC S7-200, CPU 214"            → "SIMATIC S7-200"
      "SINUMERIK 840DI/DIE (HW) PCU 50: 5" → "SINUMERIK 840DI/DIE"
      "SINUMERIK 3, BASIC VERSION 2 EPROM" → "SINUMERIK 3"   ← 上と一致しない＝別世代
      "SIMATIC S5 IP 241 DIGITAL POSITION" → "SIMATIC S5"
    シリーズ名そのものに数字が入る説明（"X20 BUS MODULE" など）では空になる。
    そのときは世代で絞らない＝B&Rのように世代の別が無い系列では、絞る必要もない。"""
    m = re.match(r"^([A-Z]+[A-Z ]*\s+[A-Z]*[0-9][A-Z0-9/\-]*)", (d or "").upper())
    return m.group(1).strip() if m else ""

# ★世代を表す語。説明文の「どこにあっても」拾う。
#   _desc_head（冒頭の語）だけでは、シリーズ名で始まらない説明を取りこぼす。
#   実測で混ざっていた3件がまさにそれ：
#     "S7-300, Terminal block…"（SIMATIC が無い）
#     "MODULE INTERFACE REMOTE I/O S7400"（語順が違う）
#     "SIROTEC/SINUMERIK 3 EPROM…"（SIROTEC が先頭）
#   ⚠️ この並びは Siemens と Lenze の世代の書き方に合わせたもの。
#      当てはまらないメーカー（B&Rなど）ではタグが空になり、世代では絞らない。
_GEN_RX = re.compile(r"(S[57]\s?-?\s?[0-9]{3,4}|SINUMERIK\s+[0-9]+|8[0-9]{2}[A-Z]*|ET\s?200[A-Z]*)")

def _gen_tags(d):
    """"SIMATIC S7-200, CPU 214" → {"S7200"} ／ "SIROTEC/SINUMERIK 3 …" → {"SINUMERIK3"}"""
    return {re.sub(r"[\s-]", "", m.group(1)) for m in _GEN_RX.finditer((d or "").upper())}

def _family_key(name):
    """Family 名のうち、そのシリーズを指す語。数字を含む語を優先する。
    "Simatic S5"→S5 ／ "X20 systems"→X20 ／ "8200-series"→8200 ／ "SINUMERIK"→SINUMERIK"""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", (name or "").upper()) if w]
    if not words:
        return ""
    for w in words:
        if any(c.isdigit() for c in w):
            return w
    return words[0]

def accessory_html(g, pos, gone=False):
    items = g["items"]
    if len(items) <= 1:
        return ""
    me = items[pos]
    my_pre = art_prefix(me.get("article"))
    picked = []
    for i, r in enumerate(items):
        if i == pos or art_prefix(r.get("article")) == my_pre:
            continue                      # 自分と同じ種類（CPUの隣にCPU）は要らない
        try:
            if int(r.get("stock") or 0) <= 0:
                continue                  # 在庫のないものを薦めない
        except (TypeError, ValueError):
            continue
        d = (r.get("description") or "").upper()
        if not any(w in d for w in ACCESSORY_WORDS):
            continue
        picked.append(r)
    if not picked:
        return ""
    # ★世代ちがいを薦めない。説明文の冒頭（最初のカンマまで）が製品の世代を表す。
    #   「SIMATIC S7-200, CPU 214」と「SIMATIC S7-300, Front connector」は互換性が無く、
    #   Family はどちらも "Simatic S7" なので、ここで見分けないと誤って並ぶ。
    my_head = _desc_head(me.get("description"))
    if my_head:
        # 世代が読み取れたときは、ちがう世代を「出さない」。並べ替えで後ろに回すだけでは、
        # 候補が少ないページで結局並んでしまう。合わない部品を薦めるくらいなら件数を減らす。
        #   例：S7-200 のCPUのページに S7-300 用のコネクタ（互換性が無い）を出さない。
        # ⚠️ ただし「世代が書かれていない品」は弾かない。PROFIBUSのコネクタや、
        #    "SINUMERIK HARD DISK WITH MOUNTING PLATE" のように世代の記載が無いものは
        #    たいてい汎用品で、弾くと正しい候補まで消える（実測：840Di が 6件→0件 になった）。
        picked = [r for r in picked
                  if (not _desc_head(r.get("description"))) or _desc_head(r.get("description")) == my_head]
    # ★世代の語での絞り込み（上の冒頭判定だけでは取りこぼすため、二段構えにする）
    my_tags = _gen_tags(me.get("description"))
    if my_tags:
        picked = [r for r in picked
                  if (not _gen_tags(r.get("description"))) or (_gen_tags(r.get("description")) & my_tags)]
    if not picked:
        return ""
    # ★Family に異物が混ざることへの備え（仕入データの分類の揺れ）。
    #   例：Family="Simatic S5" に 6GK1161「SIMATIC NET, CP1612 PCI CARD」が入っている。
    #   Family 名の中の「数字を含む語」（Simatic S5→S5／X20 systems→X20／8200-series→8200）が
    #   説明文にあるものを先に出す。除外はしない＝説明文の書き方は一定でないため。
    fam_key = _family_key(g.get("name"))
    def _k(r):
        d = (r.get("description") or "").upper()
        same_gen = 0 if (my_head and my_head in d) else 1   # 同じ世代を先に
        same_fam = 0 if (fam_key and fam_key in d) else 1   # 同じシリーズ名を持つものを先に
        try:    st = int(r.get("stock") or 0)
        except (TypeError, ValueError): st = 0
        try:    pj = int(r.get("price_jpy") or 0)
        except (TypeError, ValueError): pj = 0
        return (same_gen, same_fam, -st, pj)                # 次に在庫が多い順、同数なら安い順
    picked.sort(key=_k)
    # ★同じ種類を並べない。接頭辞ごとに1件まで（電源ばかり6件、を防ぐ）
    chosen, seen_pre = [], set()
    for r in picked:
        pre = art_prefix(r.get("article"))
        if pre in seen_pre:
            continue
        seen_pre.add(pre)
        chosen.append(r)
        if len(chosen) >= ACC_N:
            break
    cards = []
    for r in chosen:
        cards.append(f'<a href="{r["_slug"]}.html"><span class="a">{e(r.get("article") or "")}</span>'
                     f'<span class="b">{e(g["brand"])}</span></a>')
    # 文言は軽く。適合の確認は「お見積り時に当社が見る」と一言だけ添える
    #  （自動販売ではなく、見積は人が確認してから出すので、合わないものはそこで弾ける）
    note = ('<p class="relnote">同じシリーズで組み合わせて使われる品です'
            '（適合はお見積り時に確認いたします）。本体とまとめてご注文いただくと、'
            '1点ずつ取り寄せるより割安です。</p>')
    return (f'<div class="sec"><h2>一緒に使われることが多いもの</h2>'
            f'{note}<div class="rel">{"".join(cards)}</div></div>')

_WSUB = '<a class="wlink wsub" href="../guide.html#warranty">保証規定を見る</a>'

def render(row, slug, g=None, pos=0, gone=False):
    art   = row.get("article") or ""
    brand = _clean_field(row.get("brand"))
    fam   = _clean_field(row.get("family"))
    dj    = clean_desc(row.get("description_ja"))   # 末尾注記を外す
    if is_refusal(dj):                              # 丸ごと断り文なら定型文へ
        dj = ""
    stock = row.get("stock")
    # ★2026-12-16（S承認）：もう一方の品質区分。両方に在庫がある型番にだけ入る。
    #   【なぜ要るか】これまでは新古品に在庫があるとリファビッシュ品の行を作っておらず、
    #     保証が2年と長いリファビッシュ品がサイトに出ていなかった。
    #   ⚠️在庫切れページ（gone）には alt の列が無いので、必ず False になるようにする。
    alt_cond  = _clean_field(row.get("alt_condition"))
    alt_stock = row.get("alt_stock")
    alt_wy    = row.get("alt_warranty_years")
    split = (not gone) and bool(alt_cond) and isinstance(alt_stock, int) and alt_stock > 0
    CS = ' colspan="2"' if split else ''      # 横いっぱいに通す行に付ける
    # ★2026-09-10：在庫が消えた型番もページを残す（S承認）。数字の「在庫0」は出さず、文章で伝える。
    #   ★2026-12-16 S指示：2区分あるときのバッジは**合計**（但し書きは付けない）。
    stock_total = (stock + alt_stock) if split and isinstance(stock, int) else stock
    badge_txt = ("現在お取り扱いがありません" if gone
                 else (f"在庫 {stock_total} 点" if isinstance(stock_total, int) and stock_total > 0 else "在庫あり"))
    # 品質区分。リファビッシュ品は「J-Certified規格」そのものを、説明ページ
    # （3工程・ISO・Q&A）へのリンクにする（2026-09-02・S指示）。
    is_ref = "リファビッシュ" in (row.get("condition") or "")
    if is_ref:
        # ★間隔は .wlink の margin-left:14px が付けるので、ここに空白は入れない
        cond_html = ('リファビッシュ品'
                     '<a class="wlink" href="../refurbished.html">J-Certified規格</a>')
    else:
        cond_html = '新古品（未使用在庫品）'
    # ★保証期間は catalog.warranty_years の値をそのまま出す（2026-08-29）。
    #   以前は「新古品=1年／リファ=2年」とここに直接書いていたが、見積書PDF側にも
    #   別に「1年」と書いてあり、**偶然一致しているだけ**の危うい状態だった（S指摘）。
    #   いまは sync.py が決めた値をページも見積書も読む＝出どころが1つ。
    wy = row.get("warranty_years")
    wy = 1 if wy in (None, "") else int(wy)
    # ★2026-12-29（S指示）：2区分のページと文言を揃える（旧：※保証規定をご確認ください）。
    #   1区分の表はマスが広い（パソコン295px）ので、そのまま横に並ぶ。
    warr_html = f'{wy}年保証{_WSUB}'
    # ★2026-12-16（S承認）：2区分あるときの表。行は増やさず、品質区分と保証のマスを左右に割る。
    #   順番は 品質区分 → 保証 → 納期（S指示で納期と保証を入れ替えた）。
    #   🔴「在庫」の行は足さない。足すと左の写真が41px伸びる。在庫は品質区分のマスの中に入れる。
    #   リンク（J-Certified規格・保証規定）は狭いマスだと2行に折り返すので、表の下にまとめる。
    def _kind_cell(cond, st):
        ref = "リファビッシュ" in (cond or "")
        name = "リファビッシュ品" if ref else "新古品"
        # ★2026-12-17（S指示）：リファビッシュ品は説明を短くし、その右に規格のリンクを置く。
        #   リンクは「J-Certified規格」の部分だけ（説明そのものはリンクにしない）。
        #   .one が付いた行だけ、画面880px以上で1行に固定される（CSS側）。
        if ref:
            sub = ('<span class="s one">整備・試験済み'
                   '<a class="wlink s-in" href="../refurbished.html">J-Certified規格</a></span>')
        else:
            sub = '<span class="s">未使用の在庫品</span>'
        return (f'<div class="kline"><span class="kind">{name}</span>'
                f'<span class="stk">在庫 {st} 点</span></div>' + sub)
    warr_note = ""
    split_cls = " split" if split else ""
    # ★2026-12-16（S承認）：ボタンは1つのまま。押したあとの数量欄を区分ごとに分ける。
    #   ⚠️2026-12-29 に見積書は「区分が混ざっても1枚」に変わった（quote-engine）。
    #     それにともない、ここにあった注記（「区分をまたぐ場合は見積書が区分ごとに
    #     分かれます」）はSの指示で削除した。各欄に区分名・保証年数・在庫数が
    #     書いてあるので、注記が無くても意味は通る。
    #   ★2026-12-29：受付が items[] を受け取れるようになったので、**両方の区分を1回で送る**。
    #     依頼は1件・見積書も1枚になる。経緯は GEOPORT_変更履歴.md（非公開）2026-12-29 を参照。
    if split:
        awy_q = 2 if alt_wy in (None, "") else int(alt_wy)
        qty_field = (
            '<div class="field"><label>数量 <span class="req">*</span></label>'
            '<div class="qsplit">'
            '<div class="qbox"><div class="qt">新古品</div>'
            f'<div class="qs">未使用の在庫品／{wy}年保証<br>在庫 <b>{stock}</b> 点</div>'
            f'<input id="f-qty" type="number" value="1" min="0" max="{stock}" inputmode="numeric"></div>'
            '<div class="qbox r"><div class="qt">リファビッシュ品</div>'
            f'<div class="qs">整備・試験済み／{awy_q}年保証<br>在庫 <b>{alt_stock}</b> 点</div>'
            f'<input id="f-qty2" type="number" value="0" min="0" max="{alt_stock}" inputmode="numeric"></div>'
            '</div></div>')
    else:
        qty_field = ('<div class="field"><label>数量 <span class="req">*</span></label>'
                     '<input id="f-qty" type="number" value="1" min="1"></div>')
    if split:
        awy = 2 if alt_wy in (None, "") else int(alt_wy)
        spec_rows = (
            f'<tr><th>品質区分</th><td class="c1">{_kind_cell(row.get("condition"), stock)}</td>'
            f'<td class="c2">{_kind_cell(alt_cond, alt_stock)}</td></tr>'
            f'<tr><th>保証</th>'
            f'<td class="c1">{wy}年保証{_WSUB}</td>'
            f'<td class="c2">{awy}年保証{_WSUB}</td></tr>'
            f'<tr><th>納期</th><td colspan="2">通常 約10〜14日でお届け</td></tr>')
        # ★2026-12-29（S指示）：表の下の枠付きボタン（128×34px）はやめた。
        #   保証年数のすぐ右に置いたので、ここで繰り返す必要がない。
        #   パソコンでは表が34px短くなり、スマホでは折り返して同じ高さに収まる。
        warr_note = ""
    else:
        spec_rows = (f'<tr><th>品質区分</th><td>{cond_html}</td></tr>'
                     f'<tr><th>納期</th><td>通常 約10〜14日でお届け</td></tr>'
                     f'<tr><th>保証</th><td>{warr_html}</td></tr>')
    if gone:
        badge_cls = " out"
        price_row = (f'<tr><th>在庫</th><td{CS}>現在在庫がありません。'
                     '再入荷されましたら、このページに在庫数が表示されます。</td></tr>')
    else:
        badge_cls = ""
        price_row = (f'<tr><th>価格</th><td{CS}><button class="cta" type="button" '
                     # ★2026-09-10 S決定：「この製品の見積を確認する」→「お見積り・お問い合わせ」。
                     #   ・「確認する」だと値段が既に載っているように読める（実際に開くのは依頼フォーム）。
                     #   ・「お問い合わせ」を足す理由＝値段以外（在庫・仕様）を聞きたい客も押せるように。
                     #     押した先のフォームの見出しは「見積・在庫確認」で、備考欄に何でも書ける。
                     #   ・送り仮名はサイト・見積メール・見積書PDFの「お見積り」に揃える（「お見積もり」は使わない）。
                     #   ・幅は実測で 194px（欄389px／スマホの欄220px にも1行で収まる）。
                     #     「お見積り」だけだと96pxで、主役のボタンとして小さすぎた。
                     'onclick="openQuote()">お見積り・お問い合わせ</button></td></tr>')
    # ★2026-12-27（S指示・B案）：スマホで下に貼り付ける帯。表のボタンと**同じ関数**を呼ぶ
    #   （openQuote）＝押した先の動きを二重に書かない。在庫が無い型番には出さない。
    # ★2026-12-29：帯の中に見積りリストの1行を入れる（空のときはJSが隠す）。
    #   🔴ヘッダーの .hnav はスマホで非表示なので、ここが**スマホで唯一の入口**になる。
    qlrow = ('<a class="qlrow" id="qlrow" href="../quote-list.html">'
             '<svg width="13" height="13" viewBox="0 0 24 24" style="vertical-align:-2px;margin-right:5px">'
             '<path d="M3 4h2l2.4 11.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.6L21 7H6"/>'
             '<circle cx="10" cy="20" r="1"/><circle cx="18" cy="20" r="1"/></svg>'
             # ★2026-12-29：押すとリストの画面へ移るだけで送信しない。
             # 送信は確認画面の「この内容でお見積りを依頼する」だけ、と文字でも揃える。
             '見積りリスト <b id="qlrnum">0</b> 点 ・ 内容を確認する →</a>')
    sticky_cta = ('' if gone else
                  '<div class="stickypad"></div>'
                  f'<div class="stickycta">{qlrow}<span class="badge">● {e(badge_txt)}</span>'
                  '<button class="cta" type="button" onclick="openQuote()">'
                  'お見積り・お問い合わせ</button></div>')
    # ★2026-12-29：見積りリストに出す品名。カタログの取得列に短い説明が無いので、
    #   メーカーとシリーズを使う（型番が主役なので、見分けがつけば足りる）。
    pname_json = json.dumps(" ".join(x for x in (brand, fam) if x), ensure_ascii=False)
    sbkey_json = json.dumps(SB_KEY)
    relay_json = json.dumps(RELAY)
    art_json   = json.dumps(art)
    # ★2026-12-16：どちらの品質区分のご依頼かを、受付（quote-relay）へ**日本語のまま**渡す。
    #   区分が1つのページでは COND2 が "" になり、画面の動きは今までと変わらない。
    cond_json  = json.dumps(row.get("condition") or "新古品", ensure_ascii=False)
    cond2_json = json.dumps(alt_cond if split else "", ensure_ascii=False)
    canon = f"{SITE}/{OUT}/{slug}.html"
    # ★題名と説明文（2026-09-07・S承認）：検索結果の見出しに「在庫あり」を、説明文に
    #   「生産終了品・旧型品の在庫も掲載」を入れる。本文の文章は変えない（題名・説明文は
    #   ページ本文には出ない）。日本では既に平均8.4位＝1ページ目なので、押される率を上げる狙い。
    #   ⚠️「探して仕入れます」系の言い方は書かない（2026-08-11 撤去済み・ノンリミット対策）。
    #   ⚠️トップ（index.html）は同じ理由で変えない（S指示）。
    _brand_fam = " ".join(x for x in (brand, fam) if x)
    fam_paren = f"（{fam}）" if fam else (" " if brand else "")   # シリーズ無しでもメーカー名と型番がくっつかないように
    _cond_txt = "リファビッシュ品" if is_ref else "新古品"
    # ★2026-09-10：在庫が消えた型番は「在庫あり」と書かない（事実と違う表示をしない）
    # ★2026-10-10（S承認）：検索結果での見え方を作り直した。狙いは「押される率」を上げること。
    #   実測して分かった3つの問題：
    #     ① 長い型番だと題名が29字になり、末尾の「在庫あり」がGoogleに切られていた
    #     ② 説明文が90〜98字で、表示される約80字を超えて末尾が切れていた
    #     ③ いちばん知りたい「納期」がどこにも書かれていなかった
    #   → 題名は fit_title() で幅に収め、説明文は**納期を先頭**に置く（切られても伝わる）。
    #   ⚠️「お探しします・仕入れます」系は書かない（ノンリミット対策・2026-08-11 撤去済み）。
    #   ⚠️ページ本文は変えない（題名・説明文は本文に出ない）。
    #   ⚠️「在庫なし」は隠さない（2026-09-10 の決め事）。隠す代わりに**同シリーズの在庫**を見せる。
    _sib = len(g["items"]) if g else 0          # 同じシリーズに在庫が何点あるか
    _fam_label = fam or brand or ""
    if gone:
        _st = "在庫なし"
        title = fit_title(art, brand, fam,
                          [" 在庫なし｜同シリーズに在庫｜GEOPORT", " 在庫なし｜GEOPORT"] if _sib
                          else " 在庫なし｜GEOPORT")
        if _sib:
            # ⚠️`{fam}シリーズ` と書くと「1606-seriesシリーズ」のように重なる。「同じ◯◯の在庫」に統一する。
            metad = (f"{art}（{brand}{' ' + fam if fam else ''}）は在庫切れです。"
                     f"同じ{_fam_label}の在庫{_sib:,}点を掲載中。"
                     f"型番をお知らせいただければ最新の在庫状況をご連絡します。")
            ogd = f"{art}（{brand}）は在庫切れです。同じ{_fam_label}の在庫{_sib:,}点を掲載しています。"
        else:
            metad = (f"{art}（{brand}）は現在在庫がありません。"
                     f"型番をお知らせいただければ最新の在庫状況をご連絡します。")
            ogd = f"{art}（{brand}）は現在在庫がありません。"
    else:
        title = fit_title(art, brand, fam, [f" 在庫あり・{wy}年保証｜GEOPORT", " 在庫あり｜GEOPORT"])
        metad = (f"在庫あり・通常10〜14日でお届け。{_cond_txt}、初期不良は納品後{wy}年以内保証。"
                 f"{art}（{brand}{' ' + fam if fam else ''}）の在庫確認・お見積りを承ります。")
        ogd = f"{art}（{brand}）在庫あり・{_cond_txt}・{wy}年保証。通常10〜14日でお届け。"
    ogt = f"{art} {brand}｜GEOPORT" if brand else title
    # 商品(Product)の構造化データは掲載しない：価格(offers)/レビュー/評価が無く
    # Search Consoleで「商品スニペット」不備の警告になるため（見積制で価格非公開）。パンくずのみ残す。
    # パンくず＝製品カタログ／メーカー・シリーズ一覧／メーカー／シリーズ／型番（一覧ページへの内部リンクを兼ねる）
    trail = [("製品カタログ", SITE + "/", "../"),
             ("メーカー・シリーズ一覧", f"{SITE}/{LIST}/", f"../{LIST}/")]
    if g:
        trail.append((g["brand"], f'{SITE}/{LIST}/{g["bslug"]}.html', f'../{LIST}/{g["bslug"]}.html'))
        if g["name"] != OTHER:
            # パンくずは「Siemens ／ Simatic S7」。メーカー名の重複は出さない
            trail.append((g["name"], f'{SITE}/{LIST}/{g["slug"]}.html', f'../{LIST}/{g["slug"]}.html'))
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement":
             [{"@type": "ListItem", "position": i + 1, "name": nm, "item": u}
              for i, (nm, u, _) in enumerate(trail)] +
             [{"@type": "ListItem", "position": len(trail) + 1, "name": art, "item": canon}]}
    crumb_html = " ／ ".join(f'<a href="{href}">{e(nm)}</a>' for nm, _, href in trail) + f" ／ {e(art)}"
    related = related_html(g, pos, gone) if g else ""
    # ★2026-12-28：付属品の欄は「同じシリーズの製品」の直後に続ける
    if g:
        related += accessory_html(g, pos, gone)
    # ★2026-09-02：日本語の説明が無いときは「製品について」の欄ごと出さない（S決定・案A）。
    #   以前は決まり文句を出していたが、Sのご指摘どおり3つとも誤りだった：
    #     ①「在庫状況は…お問い合わせください」… 在庫数は上の仕様表に出している
    #     ② 品質区分の説明になっていて「製品について」の中身になっていない
    #     ③「下のボタンより」… 見積ボタンは上（実測：ボタン17342 / この文 17497。下にボタンは無い）
    #   中身のない決まり文句を数万ページに並べると、検索エンジンから薄いページと見なされる。
    #   事実は真下の「製品仕様」表に出ているので、無理に文章を置かない。
    #   ※日本語説明は gen-desc（毎晩0時）が作る。入荷直後の数十件だけがこの状態になる。
    about = desc_paras(dj)
    about_sec = f'<div class="sec">\n  <h2>製品について</h2>\n  {about}\n</div>' if about else ""
    series_html = f'<div class="series">{e(fam)} シリーズ</div>' if fam else ""
    brand_html  = f'<div class="brand">{e(brand)}</div>' if brand else ""
    brand_trow  = f"<tr><th>メーカー</th><td{CS}>{e(brand)}</td></tr>" if brand else ""
    fam_row     = f"<tr><th>シリーズ</th><td{CS}>{e(fam)}</td></tr>" if fam else ""
    # 製品仕様（説明の下に折りたたみで表示）。フィードにある項目だけを出す（推測しない）。
    dims = _clean_field(row.get("dimensions"))
    hs   = _clean_field(row.get("commodity_code"))
    ean  = _clean_ean(row.get("ean"))
    wt   = row.get("weight_kg")
    try:
        wtxt = (("%g" % float(wt)) + " kg") if wt not in (None, "") and float(wt) > 0 else ""
    except (TypeError, ValueError):
        wtxt = ""
    _srows = [
        f"<tr><th>メーカー</th><td>{e(brand)}</td></tr>" if brand else "",
        f"<tr><th>シリーズ</th><td>{e(fam)}</td></tr>" if fam else "",
        f"<tr><th>型番</th><td>{e(art)}</td></tr>",
        f"<tr><th>外形寸法 (W×D×H)</th><td>{e(dims)}</td></tr>" if dims else "",
        f"<tr><th>質量</th><td>{e(wtxt)}</td></tr>" if wtxt else "",
        f"<tr><th>HSコード</th><td>{e(hs)}</td></tr>" if hs else "",
        f"<tr><th>EAN</th><td>{e(ean)}</td></tr>" if ean else "",
    ]
    spec_extra = ('<details class="specbox" open><summary>製品仕様</summary>'
                  '<table class="spec2">' + "".join(s for s in _srows if s) +
                  '</table></details>')
    # 製品写真（自社ストレージの公開URLのみ。無ければ準備中プレースホルダ）
    # 2枚目以降は x/<slug>_N.jpg。サムネイルを押すと大きい写真が入れ替わる。
    # ★2026-09-02 修正：2枚目以降だけ旧置き場（Supabase Storage）を指したままで、
    #   Supabase側の画像を整理した際に全部404になった（3,995型番・20,575枚）。
    #   写真の実体はR2にある。★1枚目のURL(image_url)から土台を取り出して使うので、
    #   将来また置き場を移しても sync.py の R2_PUBLIC_BASE を直すだけで済む（ここは触らなくてよい）。
    img_url = (row.get("image_url") or "").strip()
    shots_json = "[]"
    if img_url:
        n_img = max(1, int(row.get("image_count") or 1))
        img_base = img_url.rsplit("/", 1)[0]          # 例 https://img.geoport.co.jp
        shots = [img_url] + [f"{img_base}/x/{slug}_{i}.jpg"
                             for i in range(1, n_img)]
        shots_json = json.dumps(shots)
        thumbs = ""
        if len(shots) > 1:
            btns = "".join(
                f'<button type="button" class="th{" on" if i == 0 else ""}" '
                f'onclick="showShot(this,{i})" aria-label="写真{i + 1}">'
                f'<img src="{e(u)}" alt="{e(art)} 写真{i + 1}" loading="lazy"></button>'
                for i, u in enumerate(shots))
            thumbs = f'<div class="thumbs">{btns}</div>'
        photo_html = (f'<div class="gal"><div class="photo zoomable" id="photobox">'
                      f'<img id="mainshot" src="{e(img_url)}" alt="{e(art)} {e(brand)}" '
                      f'onclick="photoClick()">'
                      f'<div class="inzoom" id="inzoom"></div>'
                      f'<div class="pctl">'
                      f'<button type="button" class="mag" id="magbtn" onclick="toggleMag()" '
                      f'title="虫眼鏡（拡大して見る）" aria-label="虫眼鏡">'
                      f'<svg width="17" height="17" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/>'
                      f'<path d="M21 21l-4.3-4.3"/><path d="M11 8v6"/><path d="M8 11h6"/></svg></button>'
                      f'<button type="button" onclick="openLB()" title="全画面で拡大" aria-label="全画面で拡大">'
                      f'<svg width="17" height="17" viewBox="0 0 24 24"><path d="M15 3h6v6"/>'
                      f'<path d="M9 21H3v-6"/><path d="M21 3l-7 7"/><path d="M3 21l7-7"/></svg></button>'
                      f'</div></div>'
                      f'{thumbs}</div>')
    else:
        photo_html = (f'<div class="gal"><div class="photo ph"><span class="pn">{e(art)}</span>'
                      f'<span class="note">製品写真は準備中です</span></div></div>')
    # 全画面拡大の器（写真がある場合だけ）
    lightbox = ("" if not img_url else
                '<div class="lb" id="lb" onclick="lbBg(event)">'
                '<button class="x" type="button" onclick="closeLB()" aria-label="閉じる">&times;</button>'
                '<button class="nav prev" type="button" onclick="stepLB(-1)" aria-label="前の写真">&#8249;</button>'
                '<div class="lbscroll"><img id="lbimg" alt="" onclick="lbToggle(event)" onload="lbCount()"></div>'
                '<button class="nav next" type="button" onclick="stepLB(1)" aria-label="次の写真">&#8250;</button>'
                '<div class="cnt" id="lbcnt"></div></div>')
    # ★2026-09-02：Googleに「これは商品だ」と伝える印（構造化データ）を足す。
    #  ⚠️**あえて offers（価格）を入れていない。** Googleの商品リッチリザルトは
    #    offers に price と priceCurrency を要求する。当社は個別見積で価格を出さないため、
    #    offers を「価格なし」で入れると Search Console に27,000件の無効エラーが並び、
    #    本当の問題が埋もれる。価格を偽って書くこともできない（大原則）。
    #    → 価格を伴わない Product として、名称・メーカー・型番・写真・状態だけを正しく伝える。
    #      リッチリザルトは出ないが、Googleが商品ページだと理解する助けにはなる。
    #    ※将来サイトに価格を出す方針になったら、ここに offers を足せばリッチリザルトの対象になる。
    prod = {"@context": "https://schema.org", "@type": "Product",
            "name": art, "sku": art, "mpn": art, "url": canon,
            "itemCondition": ("https://schema.org/RefurbishedCondition" if is_ref
                              else "https://schema.org/NewCondition")}
    if brand: prod["brand"] = {"@type": "Brand", "name": brand}
    if dj:    prod["description"] = dj[:300]
    if img_url: prod["image"] = shots if len(shots) > 1 else [img_url]
    if fam:   prod["category"] = fam
    jsonld = [crumb, prod]
    # ★SNSやチャットにURLを貼ったとき、写真が出るようにする（無いと味気ない四角だけ）
    og_image = (f'<meta property="og:image" content="{e(img_url)}">\n' if img_url else "")
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<title>{e(title)}</title>
<meta name="description" content="{e(metad)}">
<link rel="canonical" href="{e(canon)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="GEOPORT">
<meta property="og:locale" content="ja_JP">
<meta property="og:title" content="{e(ogt)}">
<meta property="og:description" content="{e(ogd)}">
<meta property="og:url" content="{e(canon)}">
{og_image}<meta name="twitter:card" content="{'summary_large_image' if img_url else 'summary'}">
<script type="application/ld+json">
{json.dumps(jsonld, ensure_ascii=False)}
</script>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@300;400;500;700&family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/p.css?v={CSS_V}"></head><body>
<header><div class="bar">
<a class="logo" href="../"><svg class="gmark" width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#7fb0e8" stroke-width="2.3"><circle cx="18" cy="18" r="13"/><ellipse cx="18" cy="18" rx="5.6" ry="13" stroke-width="1.5"/><line x1="5.2" y1="18" x2="30.8" y2="18" stroke-width="1.5"/><line x1="7.5" y1="11.5" x2="28.5" y2="11.5" stroke-width="1.2"/><line x1="7.5" y1="24.5" x2="28.5" y2="24.5" stroke-width="1.2"/></svg>GEO<b>PORT</b></a>
{hnav("../")}
</div></header>

<div class="wrap">
<div class="crumb"><span>{crumb_html}</span><a class="back" href="../">← 製品カタログへ戻る</a></div>

<div class="top">
  {photo_html}
  <div>
    {brand_html}
    <h1>{e(art)}</h1>
    {series_html}
    <span class="badge{badge_cls}">● {e(badge_txt)}</span>
    <table class="spec{split_cls}">
      <tr><th>型番</th><td{CS}>{e(art)}</td></tr>
      {brand_trow}
      {fam_row}
      {spec_rows}
      {price_row}
    </table>
    {warr_note}
  </div>
</div>

{about_sec}

{spec_extra}

{related}

<div class="disc">※ 当社は各メーカーの正規代理店ではありません。取り扱う製品はメーカー保証の対象外となりますが、当社保証規定に基づき対応いたします。掲載のメーカー名および商標は各権利者に帰属します。詳細は<a href="../guide.html#warranty" style="color:var(--accent)">サービス案内・保証規定</a>をご確認ください。</div>
</div>

<footer>GEOPORT株式会社 — FA機器 / 登録番号 T1290001098731<br>
掲載中の在庫品を短納期でお届けします。価格・お見積りはお問い合わせください。<br>
<a href="../{LIST}/">メーカー・シリーズ一覧</a> ｜ <a href="../guide.html">サービス案内・保証規定</a> ｜ <a href="../contact/">お問い合わせ</a> ｜ <a href="../company.html">会社情報</a></footer>

{lightbox}

<div class="overlay" id="ov"><div class="modal">
<div class="mhead"><div><h3>見積・在庫確認</h3><div class="sub">{e(art)}</div></div><button class="x" type="button" onclick="closeQuote()">&times;</button></div>
<div class="mbody" id="mform">
<div class="mnote" id="m-lead">在庫状況・お見積り（価格）・納期を、担当より折り返しご連絡いたします。お支払いは銀行振込にて承ります。国内送料はお届け先までの実費を別途申し受けますので、都道府県をお選びください。※法人・事業者様向けのサービスです。</div>
{qty_field}
<div id="m-contact"><div class="row2"><div class="field"><label>会社名 <span class="req">*</span></label><input id="f-co" type="text"></div>
<div class="field"><label>ご担当者名 <span class="req">*</span></label><input id="f-name" type="text"></div></div>
<div class="field"><label>メールアドレス <span class="req">*</span></label><input id="f-mail" type="email"></div>
<div class="field"><label>お届け先の都道府県 <span class="req">*</span></label><select id="f-pref"><option value="">選択してください</option></select></div></div>
<div class="field"><label id="m-notelab">ご要望・備考（任意）</label><textarea id="f-note" rows="2"></textarea></div>
<div class="hp" aria-hidden="true"><label for="f-web">Website</label><input id="f-web" type="text" name="website" tabindex="-1" autocomplete="off"></div>
<div class="merr" id="m-err"></div></div>
<div class="mfoot two" id="mfoot"><button class="mbtn sub" type="button" onclick="addToList()">＋ 見積りリストに追加</button><button class="mbtn" id="m-sub" type="button" onclick="submitQuote()">この内容でお見積りを依頼する</button></div>
<div class="sent" id="m-sent"><div style="font-weight:600;color:var(--text)">送信しました</div><div style="color:var(--muted);font-size:13px;margin-top:6px">担当より折り返しご連絡いたします。</div></div>
</div></div>

{sticky_cta}
<div id="qltoast"><span>見積りリストに追加しました</span><a href="../quote-list.html">リストの内容を確認する →</a></div>

<script>
var SB_KEY={sbkey_json};
var RELAY={relay_json};
var ART={art_json};
var PNAME={pname_json};
var COND={cond_json};
var COND2={cond2_json};
var SHOTS={shots_json};
</script>
<script src="../assets/p.js?v={PJS_V}"></script>
{BEACON}
</body></html>
"""

_LOC_RE = re.compile(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>")

def read_old_lastmod():
    """前回のsitemapから URL→最終更新日 を読む。中身が変わっていないページは日付を据え置く。"""
    try:
        with open("sitemap.xml", encoding="utf-8") as f:
            return dict(_LOC_RE.findall(f.read()))
    except (OSError, ValueError):
        return {}

class Writer:
    """内容が変わったファイルだけ書き出し、sitemapのlastmodも実際に変わった日にする。"""
    def __init__(self, today, old):
        self.today, self.old = today, old
        self.urls, self.changed, self.same = [], 0, 0
        self.new_urls = []        # ★前回のsitemapに無かったURL＝Bingへ知らせる分

    def put(self, path, content, url, changefreq, priority, in_sitemap=True):
        try:
            with open(path, encoding="utf-8") as f:
                prev = f.read()
        except OSError:
            prev = None
        if prev == content:
            lastmod = self.old.get(url) or self.today
            self.same += 1
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            lastmod = self.today
            self.changed += 1
        # ★在庫切れページはサイトマップに載せない（Googleの巡回はいま買える品へ回す）。
        #   ページ自体は残す＝索引に残ったURLが404にならない（2026-09-10 S承認）
        if in_sitemap:
            self.urls.append((url, lastmod, changefreq, priority))
            # ★IndexNow（2026-12-28）：前回のsitemapに無かったURLだけを拾う。
            #   🔴「中身が変わった」で拾ってはいけない。1つの型番が増減すると、同じシリーズの
            #     全ページの「同じシリーズの製品」欄と「在庫 N 点」が書き換わるため
            #     （related_html / render_list_group）。隣人が全員書き直される構造。
            #     実測：2026-12-25＝変わったファイル 7,410件／本当に新しいURL **46件**
            #           2026-12-27＝変わったファイル   404件／本当に新しいURL  **1件**
            #     ⚠️サイトに価格は出していないので、為替では1文字も変わらない（S指摘 2026-12-28）。
            #   在庫切れ→在庫ありに戻ったページも old に無いので、ここで自動的に拾える。
            #   逆に在庫切れになったページは sitemap から外れる＝送らない（それでよい）。
            if url not in self.old:
                self.new_urls.append(url)

    def write_sitemap(self):
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for url, lm, cf, pr in sorted(self.urls):   # URL順に固定（毎回の差分を最小に）
            out.append(f'  <url><loc>{url}</loc><lastmod>{lm}</lastmod>'
                       f'<changefreq>{cf}</changefreq><priority>{pr}</priority></url>')
        out.append('</urlset>')
        body = "\n".join(out) + "\n"
        try:
            with open("sitemap.xml", encoding="utf-8") as f:
                if f.read() == body:
                    return False
        except OSError:
            pass
        with open("sitemap.xml", "w", encoding="utf-8") as f:
            f.write(body)
        return True

def build_quote_list(relay_json, sbkey_json):
    """見積りリストのページ（/quote-list.html）★2026-12-29 S承認。
       中身はお客様のブラウザ（localStorage）にあり、このページはそれを並べて見せるだけ。
       🔴値段は扱わない（サイトに販売価格を出さない約束）。型番・品名・区分・数量のみ。
       検索には載せない（noindex・sitemapにも入れない）＝お客様ごとの一時的な画面のため。"""
    # 🔴ご要望欄の案内文に「ご希望の納期」と書かないこと（S指摘 2026-12-29）。
    #   日数はこちらで確定できないので、聞くこと自体が約束に読まれる。
    #   バージョンのご指定は、ご注文前に確認してお伝えする流れが実際にあるので残してよい。
    #   経緯は GEOPORT_変更履歴.md（非公開）2026-12-29 を参照。
    # ⚠️この手の覚え書きは**HTMLコメントで書かない**。公開ページの中にそのまま出る。
    body = """<div id="qlconfirm" style="display:none;background:#fff8e6;border:1px solid #e8c56a;border-radius:9px;padding:12px 14px;margin:12px 0 4px">
  <b style="color:#8a6300">まだ送信していません。</b><span style="color:#5b4a1f"> 下記の内容をご確認のうえ、いちばん下の「この内容でお見積りを依頼する」を押してください。</span>
</div>
<p class="lead" id="qllead" style="margin-bottom:4px">気になる製品をまとめて1回でお問い合わせいただけます。お見積書も1枚にまとめてお送りします。</p>

<div id="qlbody"></div>

<div id="qlform" style="display:none">
  <h2 style="font-size:17px;margin:26px 0 2px">お客様の情報</h2>
  <div class="mbody" style="padding:0">
    <div class="field"><label>会社名 <span class="req">*</span></label><input id="f-co" type="text" autocomplete="organization"></div>
    <div class="field"><label>ご担当者名 <span class="req">*</span></label><input id="f-name" type="text" autocomplete="name"></div>
    <div class="field"><label>メールアドレス <span class="req">*</span></label><input id="f-mail" type="email" autocomplete="email"></div>
    <div class="field"><label>お届け先の都道府県 <span class="req">*</span></label><select id="f-pref"><option value="">選択してください</option></select></div>
    <div class="field"><label>全体へのご要望・備考（任意）</label><textarea id="f-note" rows="3" placeholder="バージョンのご指定、ご不明な点などがございましたらご記入ください。"></textarea></div>
    <div class="hp" aria-hidden="true"><label for="f-web">Website</label><input id="f-web" type="text" name="website" tabindex="-1" autocomplete="off"></div>
    <div class="merr" id="m-err" style="display:none"></div>
  </div>
  <div class="mfoot" style="padding:0 0 30px"><button class="mbtn" id="m-sub" type="button" onclick="sendList()">この内容でお見積りを依頼する</button></div>
</div>

<div id="qlsent" style="display:none;padding:22px 0 40px">
  <h2 style="font-size:17px;margin:0 0 6px">送信しました</h2>
  <p class="lead">お問い合わせをお受けしました。担当よりお見積りをお送りいたします。<br>
  内容によっては、在庫や仕様の確認のためお時間をいただく場合がございます。</p>
  <p style="margin-top:14px"><a class="cta" href="./">製品カタログへ戻る</a></p>
</div>

<script>var SHOTS=[];var RELAY=__RELAY__;var SB_KEY=__SBKEY__;</script>
<script src="./assets/p.js?v=__PJSV__"></script>
<script>
function qlRender(){
  var a=qlLoad(), b=$("qlbody");
  if(!a.length){b.innerHTML='<div class="qlempty">見積りリストはまだ空です。<br>製品ページの「お見積り・お問い合わせ」から「＋ 見積りリストに追加」を押すと、ここにたまります。</div>';
    $("qlform").style.display="none";return;}
  var h='<table class="qltable"><tr><th>型番</th><th class="nm">品名</th><th>品質区分</th><th>数量</th><th></th></tr>';
  for(var i=0;i<a.length;i++){
    h+='<tr><td class="art">'+a[i].article+'</td>'+
       '<td class="nm">'+(a[i].name||"")+'</td>'+
       '<td class="cd">'+a[i].condition+'</td>'+
       '<td class="qt"><span class="qlab">数量</span><input type="number" min="1" max="999" inputmode="numeric" value="'+a[i].qty+'" onchange="qlQty('+i+',this.value)"></td>'+
       '<td class="dl"><button class="qldel" type="button" onclick="qlDel('+i+')">削除</button></td></tr>'+
       /* ★2026-12-29（S指摘）：**その品へのご要望**。これまでリストに欄が無く、
          型番ページで書いた備考は「リストに追加」の時点で捨てられていた。
          ここに出しておけば、追加したあとでも書ける・直せる。
          🔴お客様が打った文字なので、必ず escape して入れる。 */
       '<tr class="qlnr"><td class="nt" colspan="5"><textarea rows="1" placeholder="この品へのご要望（任意）：バージョンのご指定、ご不明な点など" '+
       'oninput="qlNote('+i+',this.value,this)">'+qlEsc(a[i].note||"")+'</textarea></td></tr>';
  }
  h+='</table>';
  b.innerHTML=h; qlFitAll(); $("qlform").style.display="block"; fillPrefs(); qlRestore();
}
/* 型番ページの吹き出しで入力済みなら、そのまま入れておく（二度手間を避ける）。
   引き継ぎはこのタブを閉じるまで（sessionStorage）。使ったら消す。 */
function qlRestore(){
  if(location.search.indexOf("confirm=1")>=0){var c=$("qlconfirm");if(c)c.style.display="block";}
  var v=null;try{v=JSON.parse(sessionStorage.getItem("geoport_quote_contact")||"null");}catch(e){}
  if(!v)return;
  try{sessionStorage.removeItem("geoport_quote_contact");}catch(e){}
  var put=function(id,val){var el=$(id);if(el&&val&&!el.value)el.value=val;};
  put("f-co",v.co);put("f-name",v.name);put("f-mail",v.mail);put("f-pref",v.pref);put("f-note",v.note);
}
function qlEsc(t){return String(t).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}
/* 🔴ここで qlRender() を呼ばないこと。打つたびに描き直すと、1文字ごとに入力欄から
   カーソルが飛んで、お客様は文章を書けない。保存するだけにする。 */
/* 🔴2026-12-29：中身に合わせて高さを変える。固定の高さだと、スマホ（375px）で
   2行目から下が切れて読めない（実機で確認）。打ちながら伸びるようにする。 */
function qlFit(el){if(!el)return;el.style.height="auto";el.style.height=(el.scrollHeight+2)+"px";}
function qlFitAll(){var t=document.querySelectorAll(".qltable tr.qlnr textarea");
  for(var i=0;i<t.length;i++)qlFit(t[i]);}
function qlNote(i,v,el){var a=qlLoad();if(!a[i])return;a[i].note=String(v).slice(0,500);qlSave(a);qlFit(el);}
function qlQty(i,v){var a=qlLoad();var n=parseInt(v,10)||0;if(n<1)n=1;if(n>999)n=999;a[i].qty=n;qlSave(a);qlBadge();qlRender();}
function qlDel(i){var a=qlLoad();a.splice(i,1);qlSave(a);qlBadge();qlRender();}
function sendList(){
  var a=qlLoad(), err=$("m-err");
  var co=($("f-co")||{}).value;co=co?co.trim():"";
  var nm=($("f-name")||{}).value;nm=nm?nm.trim():"";
  var ml=($("f-mail")||{}).value;ml=ml?ml.trim():"";
  var nt=($("f-note")||{}).value;nt=nt?nt.trim():"";
  var pf=($("f-pref")||{}).value;pf=pf?pf.trim():"";
  if(!a.length){return;}
  if(!co||!nm||!ml||!pf){err.textContent="会社名・ご担当者名・メールアドレス・お届け先の都道府県は必須です。";err.style.display="block";return;}
  if(ml.indexOf("@")<0){err.textContent="メールアドレスの形式をご確認ください。";err.style.display="block";return;}
  err.style.display="none";
  var b=$("m-sub");b.disabled=true;b.textContent="送信しています…";
  var items=a.map(function(x){return {article:x.article,qty:String(x.qty),condition:x.condition,note:(x.note||"")};});
  var payload={items:items,company:co,person:nm,email:ml,note:nt,pref:pf,
               website:(($("f-web")||{}).value||"")};
  fetch(RELAY,{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+SB_KEY,"apikey":SB_KEY},body:JSON.stringify(payload)})
   .then(function(r){return r.json();}).then(function(j){if(!j.success)throw new Error(j.error||"送信に失敗しました");})
   .then(function(){qlSave([]);qlBadge();$("qlbody").innerHTML="";$("qlform").style.display="none";$("qllead").style.display="none";var cc=$("qlconfirm");if(cc)cc.style.display="none";$("qlsent").style.display="block";window.scrollTo(0,0);})
   .catch(function(e){err.textContent="送信に失敗しました。時間をおいて再度お試しください。";err.style.display="block";b.disabled=false;b.textContent="この内容でお見積りを依頼する";});
}
qlRender();
</script>"""
    body = (body.replace("__RELAY__", relay_json).replace("__SBKEY__", sbkey_json)
                .replace("__PJSV__", PJS_V))
    html = _shell(
        title="見積りリスト｜GEOPORT",
        metad="気になる製品をまとめて1回でお見積りをご依頼いただけます。",
        canon=f"{SITE}/quote-list.html",
        h1="見積りリスト",
        crumb_html="見積りリスト",
        body=body,
        jsonld={"@context": "https://schema.org", "@type": "WebPage", "name": "見積りリスト"},
        updir="./")
    # 検索には載せない（お客様ごとの一時的な画面）
    html = html.replace('<meta name="description"', '<meta name="robots" content="noindex">\n<meta name="description"', 1)
    return html

def main():
    today = os.environ.get("LASTMOD") or datetime.date.today().isoformat()
    rows = fetch_catalog()
    print("catalog rows: %d" % len(rows))
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(LIST, exist_ok=True)

    # ① 型番ごとのURL(slug)を先に確定させる（一覧・関連製品からリンクするため）
    seen, live = {}, []
    for row in rows:
        art = row.get("article") or ""
        if not art:
            continue
        slug = slugify(art)
        if slug in seen:
            n = 2
            while f"{slug}-{n}" in seen:
                n += 1
            slug = f"{slug}-{n}"
        seen[slug] = art
        row["_slug"] = slug
        live.append(row)

    # ② メーカー→シリーズ の目次を組み立てる
    brands = build_index(live)
    ngroups = sum(len(b["groups"]) for b in brands)
    print("目次: メーカー %d 社 / シリーズ %d 組" % (len(brands), ngroups))

    # トップページ（メーカーリンク・シリーズ一覧・トップに並べる在庫）を実態に合わせる
    idx_changed = update_index(brands, live)

    w = Writer(today, read_old_lastmod())
    # 固定ページ（会社情報・サービス案内・お問い合わせ）はこの生成の対象外なので日付を据え置く
    for loc, cf, pr in [("/", "daily", "1.0"), ("/company.html", "monthly", "0.5"),
                        ("/guide.html", "monthly", "0.5"), ("/contact/", "monthly", "0.5")]:
        lm = today if (loc == "/" and idx_changed) else (w.old.get(SITE + loc) or today)
        w.urls.append((SITE + loc, lm, cf, pr))

    # ③ 型番ページ（パンくず＋同じシリーズの関連製品つき）
    no_desc = 0
    for b in brands:
        for g in b["groups"]:
            for pos, row in enumerate(g["items"]):
                _dj = clean_desc(row.get("description_ja"))
                if not _dj or is_refusal(_dj):
                    no_desc += 1
                slug = row["_slug"]
                w.put(os.path.join(OUT, slug + ".html"), render(row, slug, g, pos),
                      f"{SITE}/{OUT}/{slug}.html", "weekly", "0.6")

    # ③-b ★在庫が消えた型番のページを残す（2026-09-10 S承認）
    #   ・削除するとGoogleの索引に残ったURLが404になり、型番で探して来た人を取りこぼす
    #   ・24%は数週間で在庫が戻る。消して作り直すとGoogleの評価が積み上がらない
    #   ・サイトマップには載せない（巡回はいま買える品へ回す）。ページは索引に残す
    #   ・「同じシリーズの在庫品」は、いま在庫のある行から引く（無い品は薦めない）
    live_slugs = set(r["_slug"] for r in live)
    gone_rows = fetch_gone()
    # ★None＝取れなかった。このときは在庫切れページを1枚も消さない（⑤の削除を見送る）。
    gone_ok = gone_rows is not None
    gone_slugs = []
    if gone_rows:
        bykey = {}
        for b in brands:
            for g in b["groups"]:
                bykey[(g["brand"], g["name"])] = g
        for row in gone_rows:
            row["_slug"] = gslug(row.get("article") or "")
            if row["_slug"] in live_slugs:      # 同じ型番が在庫ありで作られていれば触らない
                continue
            gone_slugs.append(row["_slug"])
            gkey = (_clean_field(row.get("brand")) or OTHER, _clean_field(row.get("family")) or OTHER)
            g = bykey.get(gkey)
            w.put(os.path.join(OUT, row["_slug"] + ".html"),
                  render(row, row["_slug"], g, 0, gone=True),
                  f"{SITE}/{OUT}/{row['_slug']}.html", "monthly", "0.3", in_sitemap=False)
        print("在庫切れの型番ページ: %d 件（残す・サイトマップには載せない）" % len(gone_slugs))

    # ★2026-12-29：見積りリストのページ（S承認）。サイトマップには載せない（noindex）。
    w.put("quote-list.html",
          build_quote_list(json.dumps(RELAY), json.dumps(SB_KEY)),
          f"{SITE}/quote-list.html", "monthly", "0.3", in_sitemap=False)

    # ④ 一覧（目次）ページ
    w.put(os.path.join(LIST, "index.html"), render_list_top(brands),
          f"{SITE}/{LIST}/", "weekly", "0.8")
    list_files = ["index.html"]
    for b in brands:
        fn = b["slug"] + ".html"
        list_files.append(fn)
        w.put(os.path.join(LIST, fn), render_list_brand(b),
              f"{SITE}/{LIST}/{fn}", "weekly", "0.7")
        for g in b["groups"]:
            pages = chunk(g["items"])
            for i, items in enumerate(pages):
                fn = page_slug(g, i) + ".html"
                list_files.append(fn)
                w.put(os.path.join(LIST, fn), render_list_group(g, i, len(pages), items),
                      f"{SITE}/{LIST}/{fn}", "weekly", "0.6")

    # ⑤ 使わなくなったページを削除
    #   ★2026-09-10：型番ページ（p/）は、**在庫切れの一覧が取れたときだけ**掃除する。
    #     取れなかった日に掃除すると、在庫切れページが「いらないもの」に見えて全部消える。
    #     一覧ページ（list/）は在庫ありだけで作るので、この影響を受けない（従来どおり掃除する）。
    removed = 0
    jobs = [(LIST, set(list_files))]
    if gone_ok:
        jobs.insert(0, (OUT, set(r["_slug"] + ".html" for r in live)
                             | set(x + ".html" for x in gone_slugs)))
    else:
        print("note: 在庫切れの一覧が取れなかったため、型番ページ(p/)の掃除は見送りました")
    for d, keep in jobs:
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if fn.endswith(".html") and fn not in keep:
                os.remove(os.path.join(d, fn))
                removed += 1

    na = write_assets()
    sm = w.write_sitemap()
    print("型番ページ %d 件 / 一覧ページ %d 件" % (len(live), len(list_files)))
    print("更新: %d / 変更なし(据え置き): %d / 削除: %d / 共通ファイル: %d / sitemap: %s"
          % (w.changed, w.same, removed, na, "更新" if sm else "変更なし"))
    print("no description_ja(fallback used): %d" % no_desc)

    # ★IndexNow（2026-12-28）：新しく増えたURLを書き出すだけ。送るのはワークフロー側。
    #   ここで送ってはいけない＝まだ push しておらず、公開に反映されていない。
    #   0件でも空で上書きする（前回の分が残って二重送信になるのを防ぐ）。
    with open(INDEXNOW_LIST, "w", encoding="utf-8") as f:
        f.write("\n".join(w.new_urls))
    print("Bingへ知らせる新しいURL: %d 件" % len(w.new_urls))

if __name__ == "__main__":
    main()
