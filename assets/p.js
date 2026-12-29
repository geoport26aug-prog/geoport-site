function $(i){return document.getElementById(i);}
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
(function(){if(document.readyState!=="loading")qlBadge();else document.addEventListener("DOMContentLoaded",qlBadge);})();