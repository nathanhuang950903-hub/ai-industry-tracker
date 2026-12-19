"""把 報告.md 轉成 HUD 科技風的單一網頁 報告.html（簡易版 v0.1，2026-12-10）。

用法：python render_html.py --run-dir "<執行資料夾>"
- 只讀 報告.md 和 來源證據/ 裡的 Wistock 圖表 JSON，不上網、不改報告內容。
- 標註變成彩色標籤；報告裡出現的日期整理成「事件時間軸」；Wistock 月營收畫成走勢圖；
  「▶ 播放」用瀏覽器內建語音朗讀重點。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

CHIP_CLASS = [
    ("無法查證", "c-unv"),
    ("傳聞", "c-rum"),
    ("預期", "c-rum"),
    ("推論", "c-inf"),
    ("Wistock", "c-wis"),
    ("公司預測", "c-inf"),
    ("事實", "c-fact"),
]


def chip(m: re.Match) -> str:
    label = m.group(1).rstrip("：:")
    cls = next((c for k, c in CHIP_CLASS if k in label), "c-oth")
    return f'<span class="chip {cls}">{html.escape(label)}</span>'


def domain(url: str) -> str:
    d = re.sub(r"^https?://", "", url).split("/")[0]
    return d.removeprefix("www.")


def inline(text: str) -> str:
    urls: list[str] = []

    def keep(m: re.Match) -> str:
        urls.append(m.group(0).rstrip("）),，。"))
        tail = m.group(0)[len(urls[-1]):]
        return f"\x00{len(urls) - 1}\x00{tail}"

    text = re.sub(r"https?://[^\s<>）)，、；。」〉]+", keep, text)
    text = html.escape(text)
    text = re.sub(r"〔([^〕]+)〕", chip, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(
        r"\x00(\d+)\x00",
        lambda m: f'<a href="{html.escape(urls[int(m.group(1))])}" target="_blank" rel="noopener">↗ {html.escape(domain(urls[int(m.group(1))]))}</a>',
        text,
    )
    return text


def md_to_html(md: str) -> str:
    out: list[str] = []
    lines = md.splitlines()
    i = 0
    in_list = None
    section_open = False

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            close_list()
            i += 1
            continue
        if s.startswith("|"):
            close_list()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            if rows:
                t = ['<div class="tbl"><table>']
                t.append("<tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>")
                for r in rows[1:]:
                    t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
                t.append("</table></div>")
                out.append("".join(t))
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", s)
        if m:
            close_list()
            level = len(m.group(1))
            if level == 1:
                i += 1
                continue  # 標題放在頁首
            if level == 2:
                if section_open:
                    out.append("</section>")
                out.append(f'<section class="panel"><h2><span class="tick"></span>{inline(m.group(2))}</h2>')
                section_open = True
            else:
                out.append(f"<h3>{inline(m.group(2))}</h3>")
            i += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", s):
            close_list()
            i += 1
            continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", ln)
        if m:
            kind = "ol" if m.group(2)[0].isdigit() else "ul"
            if in_list != kind:
                close_list()
                out.append(f"<{kind}>")
                in_list = kind
            out.append(f"<li>{inline(m.group(3))}</li>")
            i += 1
            continue
        close_list()
        out.append(f"<p>{inline(s)}</p>")
        i += 1
    close_list()
    if section_open:
        out.append("</section>")
    return "\n".join(out)


def plain(text: str) -> str:
    text = re.sub(r"https?://[^\s，、；。）)」〉]+", "", text)
    text = re.sub(r"〔[^〕]*〕", "", text)
    text = re.sub(r"[#*`|>]", "", text)
    text = re.sub(r"來源[:：][^。\n]*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def headline_cards(md: str) -> list[tuple[str, str]]:
    cards: list[tuple[str, str]] = []
    for m in re.finditer(r"^\*\*\d+\.\s*(.+?)\*\*", md, re.M):
        cards.append((m.group(1).strip(), ""))
    if len(cards) < 3:
        for m in re.finditer(r"^#{2,3}\s+(?:\d+[.、]\s*)?(.+)$", md, re.M):
            t = m.group(1).strip()
            if not any(k in t for k in ("問題", "名詞", "檢測", "免責", "來源", "審查")):
                cards.append((t, ""))
    return cards[:3]


def lead_sentence(md: str) -> str:
    m = re.search(r"(今日一句話重點|一句話)[^\n]*[:：]\s*\**\s*(.+)", md)
    if m and len(plain(m.group(2))) > 8:
        return plain(m.group(2))
    m = re.search(r"#{2,3}[^\n]*一句話[^\n]*\n+\s*[-*]?\s*(.+)", md)
    if m:
        return plain(m.group(1))
    for ln in md.splitlines():
        p = plain(ln)
        if len(p) > 20:
            return p
    return ""


DATE_RE = re.compile(r"(20\d\d)[-/年](\d{1,2})[-/月](\d{1,2})")


def timeline(md: str) -> list[tuple[str, str, bool]]:
    today = date.today()
    seen: dict[str, str] = {}
    for ln in md.splitlines():
        if "讀取日" in ln and len(DATE_RE.findall(ln)) == 1 and "來源" in ln[:12]:
            continue
        for m in DATE_RE.finditer(ln):
            try:
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
            key = d.isoformat()
            if key in seen:
                continue
            ctx = plain(ln)
            ctx = re.sub(r"(讀取日|資料日期|出表日|發布日)[^，。；]*", "", ctx).strip(" ，。；")
            if len(ctx) < 8:
                continue
            seen[key] = ctx[:60] + ("…" if len(ctx) > 60 else "")
    items = sorted(seen.items())
    return [(k, v, date.fromisoformat(k) >= today) for k, v in items][-8:]


def revenue_series(run_dir: Path) -> list[dict]:
    out = []
    for f in sorted((run_dir / "來源證據").glob("wistock_stock_chart_*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for s in d.get("圖表數列", []):
            if s.get("項目") == "月營收":
                pts = list(s.get("數列", {}).items())[-8:]
                yoy = next((x for x in d["圖表數列"] if x.get("項目") == "營收YOY"), None)
                last_yoy = list(yoy["數列"].values())[-1] if yoy and yoy.get("數列") else None
                out.append({"name": d.get("股票", f.stem), "code": f.stem.rsplit("_", 1)[-1], "date": d.get("資料日期", ""),
                            "pts": pts, "unit": s.get("單位", ""), "yoy": last_yoy, "all": s.get("數列", {})})
    return out[:3]


def spark(pts: list[tuple[str, float]]) -> str:
    vals = [float(v) for _, v in pts]
    if len(vals) < 2:
        return ""
    w, h, pad = 260, 70, 6
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    xy = [(pad + i * (w - 2 * pad) / (len(vals) - 1), h - pad - (v - lo) / rng * (h - 2 * pad)) for i, v in enumerate(vals)]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(xy))
    area = path + f" L{xy[-1][0]:.1f},{h} L{xy[0][0]:.1f},{h} Z"
    lx, ly = xy[-1]
    return (
        f'<svg viewBox="0 0 {w} {h}" class="spark"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#3fd8ff" stop-opacity=".35"/><stop offset="1" stop-color="#3fd8ff" stop-opacity="0"/></linearGradient></defs>'
        f'<path d="{area}" fill="url(#g)"/><path d="{path}" class="line"/>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" class="dot"/></svg>'
    )



FONT_LINK = '<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;700&family=Noto+Sans+TC:wght@400;700&display=swap" rel="stylesheet">'

CSS = r"""
:root{--bg:#030b1a;--panel:#071a33;--line:#1d5f8f;--cyan:#4fd8ff;--gold:#E8B000;--text:#dcecf7;--dim:#8fb0c7;--green:#4fe0a0;--orange:#ffb454;--gray:#9aa7b4}
*{box-sizing:border-box}
body{margin:0;background-color:var(--bg);color:var(--text);font:15px/1.75 "Noto Sans TC","Microsoft JhengHei","PingFang TC","Heiti TC",system-ui,sans-serif;
background-image:linear-gradient(rgba(79,216,255,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(79,216,255,.06) 1px,transparent 1px);background-size:36px 36px}
.wrap{max-width:1100px;margin:0 auto;padding:18px 20px 48px}
.hud{font-family:"Chakra Petch","Bahnschrift","Segoe UI",Consolas,sans-serif;letter-spacing:.06em}
.topbar{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;border:1px solid var(--line);padding:8px 14px;color:var(--dim);font-size:13px}
.topbar b{color:var(--cyan)}
.panel{position:relative;background:var(--panel);border:1px solid var(--line);padding:16px 18px;margin-top:16px}
.panel:before,.panel:after{content:"";position:absolute;width:14px;height:14px;border:2px solid var(--cyan)}
.panel:before{left:-2px;top:-2px;border-right:none;border-bottom:none}
.panel:after{right:-2px;bottom:-2px;border-left:none;border-top:none}
.hero{display:grid;grid-template-columns:260px 1fr;gap:24px;align-items:center}
canvas{width:240px;height:240px;display:block;margin:auto}
h1{font-size:30px;line-height:1.35;margin:0 0 6px;color:#fff}
h1 em{font-style:normal;color:var(--gold)}
.sub{color:var(--dim);font-size:15px}
.btns{margin-top:14px;display:flex;gap:10px;flex-wrap:wrap}
button{font:600 15px "Chakra Petch","Noto Sans TC",sans-serif;cursor:pointer;padding:8px 18px;border:1px solid var(--cyan);background:rgba(79,216,255,.12);color:var(--cyan)}
button.play{background:var(--gold);border-color:var(--gold);color:#03101f}
button:hover{filter:brightness(1.15)}
#vmsg{color:var(--orange);font-size:14px;margin-top:6px;min-height:1em}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.card .k{font-size:13px;color:var(--gold)}
.card .n{font-size:30px;font-weight:700;color:var(--cyan);margin:4px 0;font-family:"Chakra Petch",Consolas,sans-serif}
.card .s{font-size:15px}
.two{display:grid;grid-template-columns:1.3fr 1fr;gap:14px}
h2{font-size:17px;margin:0 0 10px;color:#fff}
h2 .hud{color:var(--cyan);font-size:13px;margin-right:8px}
svg.chart{width:100%;height:auto}
.src{font-size:13px;color:var(--dim);margin-top:6px}
.ev{list-style:none;margin:0;padding:0}
.ev li{display:grid;grid-template-columns:96px 1fr;gap:10px;padding:8px 0;border-bottom:1px dashed var(--line)}
.ev .d{color:var(--gold);font-family:"Chakra Petch",Consolas,monospace}
.empty{color:var(--dim);padding:18px 0;text-align:center}
details{border:1px solid var(--line);margin:10px 0;background:rgba(3,11,26,.4)}
summary{cursor:pointer;padding:10px 14px;font-weight:700;color:#fff;list-style:none}
summary:before{content:"▸ ";color:var(--cyan)}details[open] summary:before{content:"▾ "}
details .body{padding:0 16px 12px}
.tip{border-left:3px solid var(--gold);padding:6px 12px;background:rgba(233,178,0,.08);margin-top:10px}
.q{display:flex;justify-content:space-between;align-items:center;gap:12px;border-bottom:1px dashed var(--line);padding:10px 0}
.q button{padding:4px 12px;font-size:13px;white-space:nowrap}
.chip{display:inline-block;font-size:13px;line-height:1.5;padding:0 7px;margin:0 3px;border:1px solid;vertical-align:1px;white-space:nowrap}
.c-fact{color:var(--green);border-color:var(--green)}
.c-inf{color:var(--cyan);border-color:var(--cyan)}
.c-rum{color:var(--orange);border-color:var(--orange)}
.c-unv{color:var(--gray);border-color:var(--gray);border-style:dashed}
.c-wis{color:var(--gold);border-color:var(--gold)}
.c-oth{color:var(--text);border-color:var(--line)}
a{color:var(--dim);font-size:13px;text-decoration:none;border-bottom:1px dotted var(--dim)}a:hover{color:var(--cyan)}
.tbl{overflow-x:auto}table{border-collapse:collapse;width:100%}
th{color:var(--gold);text-align:left;border-bottom:1px solid var(--gold);padding:6px}td{border-bottom:1px solid var(--line);padding:6px;vertical-align:top}
.disc{border:1px solid var(--gold);color:var(--gold);text-align:center;padding:10px;margin-top:16px}
.legend{font-size:13px;color:var(--dim);margin-top:10px}
@media(max-width:760px){.hero,.cards,.two{grid-template-columns:1fr}h1{font-size:24px}}
.vsel{display:inline-flex;margin-left:6px}.vsel .vg{padding:8px 12px;border-color:var(--line);color:var(--dim);background:transparent}.vsel .vg.sel{border-color:var(--cyan);color:var(--cyan);background:rgba(79,216,255,.12)}
#intro{position:fixed;inset:0;z-index:50;background:radial-gradient(circle at 50% 45%,#0a2442 0%,var(--bg) 70%);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;transition:opacity .7s,transform .7s}
#intro canvas{margin:0}#intro.gone{opacity:0;transform:scale(1.08);pointer-events:none}
#intro .ititle{font-size:24px;color:#fff;text-align:center;padding:0 20px}#intro .ititle em{font-style:normal;color:var(--gold)}
button.big{font-size:20px;padding:12px 30px}.skip{font-size:14px}
body.style-a{--bg:#020812;--panel:rgba(8,30,56,.55);--line:rgba(63,216,255,.28);--cyan:#3fd8ff}
body.style-a .panel{backdrop-filter:blur(4px);box-shadow:inset 0 0 30px rgba(63,216,255,.06)}
body.style-a h1{text-shadow:0 0 18px rgba(63,216,255,.55)}
body.style-a .card .n{text-shadow:0 0 12px rgba(63,216,255,.7)}
body.style-a:after{content:"";position:fixed;left:0;right:0;height:120px;top:-120px;pointer-events:none;background:linear-gradient(180deg,transparent,rgba(63,216,255,.07),transparent);animation:scan 6s linear infinite}
@keyframes scan{to{top:100%}}
body.style-a .hero{grid-template-columns:1fr;justify-items:center;text-align:center}
body.style-a .hero .btns{justify-content:center}
"""

JS = r"""
const VOICE_PREF={female:[/HsiaoChen.*Natural/i,/HsiaoYu.*Natural/i,/Xiaoxiao.*Natural/i,/Natural.*(Taiwan|臺灣|台灣).*/i,/Mei-?Jia/i,/Google.*(國語|臺灣|台灣)/i],
male:[/YunJhe.*Natural/i,/Yunxi.*Natural/i,/Yunyang.*Natural/i,/Yunjian.*Natural/i,/Li-?mu/i]};
let gender=localStorage.getItem('voiceGender')||'male';
function zhVoices(){return (window.speechSynthesis?speechSynthesis.getVoices():[]).filter(v=>/^zh/i.test(v.lang))}
function pickVoice(){const vs=zhVoices();for(const re of VOICE_PREF[gender]){const v=vs.find(v=>re.test(v.name));if(v)return v}
 const nat=vs.filter(v=>/Natural|Online/i.test(v.name));return nat[0]||vs.find(v=>/zh[-_]TW/i.test(v.lang))||vs[0]||null}
function setGender(g){gender=g;localStorage.setItem('voiceGender',g);document.querySelectorAll('.vg').forEach(b=>b.classList.toggle('sel',b.dataset.g===g));showVoice()}
function showVoice(){const el=document.getElementById('vname');if(!el)return;if(audioEl()){el.textContent='聲音：AI 語音（'+(gender==='male'?'男聲':'女聲')+'）';return}const v=pickVoice();
 if(!v){el.textContent='找不到中文語音';return}
 const natural=/Natural|Online|Siri|Premium|Enhanced/i.test(v.name);el.textContent='聲音：'+v.name.replace(/Microsoft |Online |\(Natural\)| - .*/g,'').trim()+(natural?'':'（建議用 Edge 開啟，聲音更自然）')}
function audioEl(){return document.getElementById('aud-'+gender)}
function speak(){const m=document.getElementById('vmsg');m.textContent='';const au=audioEl();
 if(au){stopSpeak();document.body.classList.add('speaking');au.currentTime=0;au.onended=()=>document.body.classList.remove('speaking');
  au.play().catch(()=>{document.body.classList.remove('speaking');m.textContent='請再按一次「念給我聽」。'});return}
 const s=window.speechSynthesis;
 if(!s){m.textContent='這個瀏覽器不支援朗讀，請改用 Edge 或 Chrome。';return}
 s.cancel();const parts=document.getElementById('voice-text').textContent.split(/(?<=。)/).filter(x=>x.trim());
 const v=pickVoice();let i=0;document.body.classList.add('speaking');
 const nextPart=()=>{if(i>=parts.length){document.body.classList.remove('speaking');return}
  const u=new SpeechSynthesisUtterance(parts[i++]);if(v){u.voice=v;u.lang=v.lang}else u.lang='zh-TW';
  u.rate=gender==='male'?1.0:1.05;u.pitch=gender==='male'?0.9:1.0;u.onend=nextPart;
  u.onerror=e=>{if(e.error!=='interrupted'&&e.error!=='canceled'){m.textContent='朗讀失敗：請改用 Edge 開啟。'}document.body.classList.remove('speaking')};s.speak(u)};nextPart()}
function stopSpeak(){document.querySelectorAll('audio').forEach(a=>{a.pause()});window.speechSynthesis&&window.speechSynthesis.cancel();document.body.classList.remove('speaking')}
function startBrief(){const o=document.getElementById('intro');if(o){o.classList.add('gone');setTimeout(()=>o.remove(),700)}speak()}
function skipIntro(){const o=document.getElementById('intro');if(o){o.classList.add('gone');setTimeout(()=>o.remove(),700)}}
function copyQ(b){const t=b.parentElement.querySelector('span').textContent;navigator.clipboard.writeText(t).then(()=>{b.textContent='已複製 ✓';setTimeout(()=>b.textContent='複製',1500)},()=>{b.textContent='請手動複製'})}
if(window.speechSynthesis){speechSynthesis.onvoiceschanged=showVoice}
function reactor(c){if(!c)return;const dpr=window.devicePixelRatio||1;const S=+c.dataset.size||240;c.width=S*dpr;c.height=S*dpr;c.style.width=S+'px';c.style.height=S+'px';
 const x=c.getContext('2d');x.scale(dpr,dpr);const N=c.dataset.n,L=c.dataset.label||'今日重點';const R=S/2;let t=0;
 const C1=getComputedStyle(document.body).getPropertyValue('--cyan').trim()||'#4fd8ff',C2=getComputedStyle(document.body).getPropertyValue('--gold').trim()||'#E8B000';
 const rings=[[.90,C1,[[0,1.2],[1.6,2.6],[3.4,5.6]],.25,2],[.78,C2,[[0.3,1.4],[2.2,3.0],[4.0,5.2]],-.4,3],[.67,C1,[[0,6.28]],0,1],[.58,C1,[[0.5,2.4],[3.5,5.0]],.7,4],[.48,C2,[[1,2],[4,4.6]],-.9,2]];
 function draw(){x.clearRect(0,0,S,S);const sp=document.body.classList.contains('speaking')?3:1;
  // 雷達掃描
  x.save();x.translate(R,R);x.rotate(t*1.2*sp);const sw=x.createLinearGradient(0,0,R*.95,0);sw.addColorStop(0,'rgba(79,216,255,.0)');sw.addColorStop(1,'rgba(79,216,255,.28)');
  x.fillStyle=sw;x.beginPath();x.moveTo(0,0);x.arc(0,0,R*.95,-0.35,0);x.closePath();x.fill();x.restore();
  rings.forEach(([r,col,segs,v,w])=>{x.save();x.translate(R,R);x.rotate(t*v*sp);x.strokeStyle=col;x.lineWidth=w;x.shadowColor=col;x.shadowBlur=14;
   segs.forEach(([a,b])=>{x.beginPath();x.arc(0,0,r*R,a,b);x.stroke()});x.restore()});
  for(let i=0;i<72;i++){const a=i/72*6.283+t*.1;const l=i%6?3:8;x.strokeStyle='rgba(79,216,255,.55)';x.lineWidth=1;x.beginPath();
   x.moveTo(R+Math.cos(a)*R*.98,R+Math.sin(a)*R*.98);x.lineTo(R+Math.cos(a)*(R*.98-l),R+Math.sin(a)*(R*.98-l));x.stroke()}
  for(let k=0;k<3;k++){const a=t*(1.5+k*.6)*sp+k*2.1;const rr=R*(.9-k*.21);x.fillStyle=k%2?C2:C1;x.shadowColor=x.fillStyle;x.shadowBlur=10;x.beginPath();x.arc(R+Math.cos(a)*rr,R+Math.sin(a)*rr,2.6,0,6.283);x.fill()}
  x.shadowBlur=0;
  if(sp>1){x.strokeStyle=C2;x.lineWidth=2;for(let i=0;i<24;i++){const a=i/24*6.283;const h=R*.06+Math.abs(Math.sin(t*9+i*1.7))*R*.12;
   x.beginPath();x.moveTo(R+Math.cos(a)*R*.36,R+Math.sin(a)*R*.36);x.lineTo(R+Math.cos(a)*(R*.36+h),R+Math.sin(a)*(R*.36+h));x.stroke()}}
  const g=x.createRadialGradient(R,R,0,R,R,R*.4);g.addColorStop(0,'rgba(79,216,255,'+(sp>1?.55:.35)+')');g.addColorStop(1,'rgba(79,216,255,0)');x.fillStyle=g;x.beginPath();x.arc(R,R,R*.4,0,6.283);x.fill();
  x.fillStyle='#dcecf7';x.textAlign='center';x.font='600 '+Math.round(S*.058)+'px "Noto Sans TC","Microsoft JhengHei",sans-serif';x.fillText(L,R,R-S*.025);
  x.fillStyle=C2;x.font='700 '+Math.round(S*.14)+'px "Chakra Petch",Consolas,sans-serif';x.fillText(N,R,R+S*.125);t+=0.01;requestAnimationFrame(draw)}draw()}
document.querySelectorAll('canvas.reactor').forEach(reactor);setGender(gender);if(location.hash==='#report'){const o=document.getElementById('intro');if(o)o.remove()}
"""

NUM_RE = re.compile(r"(?:新臺幣|新台幣|約)?\s*([\d][\d,]*\.?\d*)\s*(億美元|億元|兆元|萬元|美元|元|%|％|張|奈米|nm|倍|家|億|顆|台|座|項)")


def split_sections(md: str) -> list[tuple[str, str]]:
    parts = re.split(r"^##\s+(.+)$", md, flags=re.M)
    out = [("", parts[0])]
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


# 不是新聞的章節（只看標題開頭，避免「出貨審查」這種新聞標題被誤刪）
NON_NEWS = re.compile(r"^(今日)?(一句話|名詞|自我檢測|檢測|問題|免責|審查|來源清單|接下來的事件)|問 Wistock|Wistock AI 的|必懂名詞|自我檢測題|只看到標題")


def news_items(md: str) -> list[tuple[str, str]]:
    items = []
    ms = list(re.finditer(r"^\*\*\s*(\d+)\.\s*(.+?)\*\*\s*$", md, re.M))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(md)
        body = md[m.end():end]
        body = re.split(r"^\*\*(?!\d)|^#{1,3}\s", body, flags=re.M)[0]
        items.append((m.group(2).strip(), body.strip()))
    if not items:
        h3 = list(re.finditer(r"^###\s+(.+)$", md, re.M))
        for i, m in enumerate(h3):
            end = h3[i + 1].start() if i + 1 < len(h3) else len(md)
            body = re.split(r"^##\s", md[m.end():end], flags=re.M)[0]
            t = re.sub(r"^[\d.、①②③④⑤⑥⑦⑧⑨⑩\s]+", "", m.group(1).strip())
            parent = [h for h in re.finditer(r"^##\s+(.+)$", md[:m.start()], re.M)]
            in_news = bool(parent) and re.search(r"消息|大事|新聞|動態", parent[-1].group(1))
            if in_news and not NON_NEWS.search(t):
                items.append((t, body.strip()))
    if not items:
        for title, body in split_sections(md):
            if title and not NON_NEWS.search(re.sub(r"^\d+[.、]\s*", "", title)):
                items.append((re.sub(r"^\d+[.、]\s*", "", title), body.strip()))
    return items


def card_of(title: str, body: str) -> tuple[str, str, str, str]:
    lines = [l for l in body.splitlines() if len(plain(l)) > 10]
    pick = next((l for l in lines if "〔事實〕" in l), lines[0] if lines else title)
    m = NUM_RE.search(pick)
    num = (m.group(1) + m.group(2)) if m else ""  # 沒有數字就不放大字（不用日期充數）
    first = re.sub(r"^[-*\d.\s]+", "", plain(pick))
    first = re.sub(r"^(發生什麼事|為什麼對產業重要|可能帶來的改變)[:：]\s*", "", first)
    first = re.split(r"(?<=[。；])", first)[0].rstrip("；")  # 只取第一句，不截斷成「…」
    if len(first) > 90:
        cut = first[:90].rfind("，")
        first = first[:cut] + "。" if cut > 30 else first[:90] + "…"
    cm = re.search(r"〔([^〕]+)〕", pick)
    ch = chip(cm) if cm else ""
    return title, num, first, ch


def section_find(md: str, *keys: str) -> str:
    for title, body in split_sections(md):
        if all(k in title for k in keys):
            return body
    m = re.search(r"^\*\*[^\n]*" + re.escape(keys[0]) + r"[^\n]*\*\*[^\n]*\n((?:.+\n?)+)", md, re.M)
    return m.group(1) if m else ""


def questions(md: str) -> list[str]:
    body = section_find(md, "Wistock") or section_find(md, "問題")
    qs = [re.sub(r"^\s*(\d+\.|[-*])\s+", "", l).strip() for l in body.splitlines() if re.match(r"^\s*(\d+\.|[-*])\s+", l)]
    return [plain(q) for q in qs][:3]


def glossary(md: str) -> str:
    m = re.search(r"\*\*今日名詞\*\*[:：]?\s*(.+)", md)
    if m:
        return m.group(1)
    for title, body in split_sections(md):
        if "名詞" in title:
            term = re.split(r"[:：]", title, 1)
            head = f"**{term[1].strip()}**：" if len(term) > 1 and term[1].strip() else ""
            return head + re.sub(r"\s*\n\s*", " ", body.strip())
    return ""


def official_check(run_dir: Path, r: dict) -> tuple[str, bool]:
    """拿 Wistock 月營收和證交所／櫃買 OpenAPI（存在 來源證據/ 裡的那份）比對：相對差距 ≤1% 算一致。
    回傳（最近一個核對成功的月份，最新一個月是否已核對）。"""
    best, latest_ok = "", False
    for f in (run_dir / "來源證據").glob("openapi_*monthly_revenue*.json"):
        try:
            rows = json.loads(f.read_text(encoding="utf-8")).get("rows", [])
        except Exception:
            continue
        for row in rows:
            if str(row.get("公司代號", "")).strip() != r.get("code"):
                continue
            ym = str(row.get("資料年月", ""))
            if len(ym) < 4:
                continue
            y, m = int(ym[:-2]) + 1911, int(ym[-2:])
            key = f"{y}年{m:02d}月"
            try:
                off = float(row.get("營業收入-當月營收", "")) / 100000  # 千元 → 億元
                wis = float(r["all"].get(key))
            except (TypeError, ValueError):
                continue
            if off and abs(wis - off) / abs(off) <= 0.01:
                best = max(best, f"{y}-{m:02d}")
    last = r["pts"][-1][0] if r["pts"] else ""
    mm = re.match(r"(\d{4})年(\d{2})月", last)
    if best and mm and best == f"{mm.group(1)}-{mm.group(2)}":
        latest_ok = True
    return best, latest_ok


def chart_svg(run_dir: Path):
    revs = revenue_series(run_dir)
    if not revs:
        return None
    r = revs[0]
    pts = r["pts"]
    vals = [float(v) for _, v in pts]
    W, H, L, B, T = 560, 230, 52, 30, 14
    lo, hi = min(vals) * 0.95, max(vals) * 1.03
    xs = [L + i * (W - L - 12) / (len(vals) - 1) for i in range(len(vals))]
    ys = [T + (hi - v) / (hi - lo) * (H - T - B) for v in vals]
    grid = "".join(f'<line x1="{L}" x2="{W-12}" y1="{T+k*(H-T-B)/4:.1f}" y2="{T+k*(H-T-B)/4:.1f}" stroke="#1d5f8f" stroke-opacity=".5"/>'
                   f'<text x="{L-6}" y="{T+k*(H-T-B)/4+4:.1f}" fill="#8fb0c7" font-size="11" text-anchor="end">{hi-k*(hi-lo)/4:,.0f}</text>' for k in range(5))
    labs = "".join(f'<text x="{x:.1f}" y="{H-10}" fill="#8fb0c7" font-size="11" text-anchor="middle">{html.escape(k[-3:])}</text>' for x, (k, _) in zip(xs, pts))
    line = " ".join(f"{'M' if i==0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(zip(xs, ys)))
    area = line + f" L{xs[-1]:.1f},{H-B} L{xs[0]:.1f},{H-B} Z"
    svg = (f'<svg class="chart" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Microsoft JhengHei, PingFang TC, Arial, sans-serif"><defs><linearGradient id="ga" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="#4fd8ff" stop-opacity=".45"/><stop offset="1" stop-color="#4fd8ff" stop-opacity="0"/></linearGradient></defs>'
           f'{grid}{labs}<path d="{area}" fill="url(#ga)"/><path d="{line}" fill="none" stroke="#4fd8ff" stroke-width="2.5"/>'
           f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="6" fill="#E8B000"/><text x="{xs[-1]-14:.1f}" y="{ys[-1]-14:.1f}" fill="#E8B000" font-size="13" text-anchor="end" font-weight="700">{vals[-1]:,.1f}</text></svg>')
    title = f'{r["name"]} 月營收（{r["unit"]}）'
    best, latest_ok = official_check(run_dir, r)
    if latest_ok:
        note = f"已與證交所核對（資料年月 {best}）"
    elif best:
        note = f"{best} 以前已與證交所核對；之後的月份證交所尚未公布，Wistock 計算，未經官方核對"
    else:
        note = "Wistock 計算，未經官方核對"
    src = f'<span class="chip c-wis">Wistock 數據</span>來源：Wistock｜資料日期 {html.escape(r["date"])}｜{note}'
    return title, svg, src


def upcoming(md: str):
    today = date.today()
    out = {}
    for ln in md.splitlines():
        if not ("來源" in ln or "http" in ln):
            continue
        for m in DATE_RE.finditer(ln):
            if re.search(r"(讀取日|讀取|資料日期|出表日|發布日|發布|更新日|健檢日期)\s*[:：]?\s*$", ln[max(0, m.start() - 8):m.start()]):
                continue
            try:
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
            if d <= today or d.isoformat() in out:
                continue
            ctx = re.sub(r"(讀取日|資料日期|出表日|發布日)[^，。；]*", "", plain(ln)).strip(" ，。；")
            if len(ctx) >= 8:
                out[d.isoformat()] = ctx[:70] + ("…" if len(ctx) > 70 else "")
    return sorted(out.items())[:6]


def industry_name(run_dir: Path, title: str) -> str:
    for cfg in (run_dir.parent.parent / "產業追蹤設定.md",):
        if cfg.exists():
            m = re.search(r"^-\s*產業[:：]\s*(.+)$", cfg.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1).strip()
    m = re.search(r"([^\s#：:｜（(]+?)產業", title)
    return m.group(1) if m else "這個"


def audio_tags(run_dir: Path) -> str:
    """有 make_voice.py 產生的語音檔就直接嵌進網頁（任何瀏覽器都能播）。"""
    import base64
    out = []
    for g, key in (("男", "male"), ("女", "female")):
        for ext, mime in ((".mp3", "audio/mpeg"), (".wav", "audio/wav")):
            f = run_dir / f"語音_{g}{ext}"
            if f.exists():
                out.append(f'<audio id="aud-{key}" preload="auto" src="data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"></audio>')
                break
    return "".join(out)


def build(run_dir: Path, industry: str = "", style: str = "b") -> Path:
    md = (run_dir / "報告.md").read_text(encoding="utf-8")
    title_m = re.search(r"^#\s+(.+)$", md, re.M)
    title = title_m.group(1).strip() if title_m else "產業情報"
    if not industry:
        industry = industry_name(run_dir, title)
    kind = "每日更新" if "daily" in run_dir.name else "產業入門報告"
    rv = run_dir / "審查紀錄.md"
    done = datetime.fromtimestamp((rv if rv.exists() else run_dir / "報告.md").stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    items = news_items(md)
    n = len(items)
    cards = [card_of(t, b) for t, b in items[:3]]
    card_html = "".join(
        f'<div class="panel card"><div class="k hud">重點 {i+1:02d}</div><div class="s"><b>{inline(t)}</b></div>'
        + (f'<div class="n">{html.escape(num)}</div>' if num else '') + f'<div class="s">{html.escape(s)}</div><div>{ch}</div></div>'
        for i, (t, num, s, ch) in enumerate(cards)
    ) or '<div class="panel card empty">今日無資料</div>'
    ch = chart_svg(run_dir)
    chart_html = (f'<h2><span class="hud">CHART</span>{html.escape(ch[0])}</h2>{ch[1]}<div class="src">{ch[2]}</div>' if ch
                  else '<h2><span class="hud">CHART</span>走勢圖</h2><div class="empty">今日無資料</div>')
    ev = upcoming(md)
    ev_html = ('<ul class="ev">' + "".join(f'<li><span class="d">{d}</span><span>{html.escape(t)}</span></li>' for d, t in ev) + "</ul>"
               if ev else '<div class="empty">今日無資料</div>')
    news_html = "".join(f'<details{" open" if i == 0 else ""}><summary>{inline(t)}</summary><div class="body">{md_to_html(b)}</div></details>'
                        for i, (t, b) in enumerate(items))
    gl = glossary(md)
    if gl:
        news_html += f'<div class="tip"><b>名詞小幫手</b>　{inline(plain(gl) if len(gl) > 400 else gl)}</div>'
    qs = questions(md)
    q_html = "".join(f'<div class="q"><span>{html.escape(q)}</span><button onclick="copyQ(this)">複製</button></div>' for q in qs) or '<div class="empty">今日無資料</div>'
    if kind == "每日更新":
        lead = f"早安。今天{industry}產業有 {n} 件事值得你知道。"
        headline = f"早安。今天<em>{html.escape(industry)}</em>產業有 {n} 件事值得你知道。"
    else:
        lead = f"這是你的{industry}產業入門報告，一共 {n} 個重點。"
        headline = f"你的<em>{html.escape(industry)}</em>產業入門報告：{n} 個重點，10 分鐘讀完。"
    voice = lead + "".join(f"第{i+1}，{plain(t)}。" for i, (t, *_ ) in enumerate(cards)) + "以上是資訊整理，不構成投資建議。"
    style_cls = "style-a" if style == "a" else "style-b"
    doc = f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>{FONT_LINK}<style>{CSS}</style></head>
<body class="{style_cls}"><div id="intro"><canvas class="reactor" data-size="340" data-n="{n}"></canvas>
<div class="ititle">{headline}</div><button class="play big" onclick="startBrief()">▶ 開始今日播報</button><a href="#" onclick="skipIntro();return false" class="skip">直接看報告</a></div>
<div class="wrap">
<div class="topbar hud"><span><b>{html.escape(industry)}</b>｜{kind}</span><span>審查完成 {done}</span></div>
<div class="panel hero"><canvas class="reactor" data-size="240" data-n="{n}" aria-label="今日重點 {n}"></canvas>
<div><h1>{headline}</h1>
<div class="sub">AI 產業情報助理｜搜尋 → 獨立審查 → 白名單把關</div>
<div class="btns"><button class="play" onclick="speak()">▶ 念給我聽</button><button onclick="stopSpeak()">■ 停止</button>
<span class="vsel"><button class="vg" data-g="male" onclick="setGender('male')">男聲</button><button class="vg" data-g="female" onclick="setGender('female')">女聲</button></span></div>
<div id="vname" class="sub"></div><div id="vmsg"></div></div></div>
<div class="cards" style="margin-top:16px">{card_html}</div>
<div class="two"><div class="panel">{chart_html}</div><div class="panel"><h2><span class="hud">EVENTS</span>接下來的事件</h2>{ev_html}</div></div>
<div class="panel"><h2><span class="hud">NEWS</span>{"今日新聞" if kind == "每日更新" else "報告內容"}</h2>{news_html}
<div class="legend">標註：<span class="chip c-fact">事實</span><span class="chip c-inf">推論</span><span class="chip c-rum">市場預期／傳聞</span><span class="chip c-unv">無法查證</span><span class="chip c-wis">Wistock 數據</span>　顏色只方便辨識，判斷依據是文字標註和來源。</div></div>
<div class="panel"><h2><span class="hud">ASK</span>把這 3 題拿去問 Wistock AI</h2>{q_html}</div>
<details class="panel"><summary>完整報告原文</summary><div class="body">{md_to_html(md)}</div></details>
<div class="disc">本內容為資訊整理，不構成投資建議；符合條件不等於推薦。</div>
</div><div id="voice-text" hidden>{html.escape(voice)}</div>{audio_tags(run_dir)}<script>{JS}</script></body></html>"""
    out = run_dir / ("報告.html" if style == "b" else f"報告_風格{style.upper()}.html")
    out.write_text(doc, encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--style", default="b", choices=["a", "b"], help="b＝預設樣式；a＝霓虹 HUD 樣式（輸出 報告_風格A.html）")
    a = ap.parse_args()
    run_dir = Path(a.run_dir)
    if not (run_dir / "報告.md").exists():
        print("找不到 報告.md，請先完成第 3 步。")
        return 1
    print(build(run_dir, style=a.style))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
