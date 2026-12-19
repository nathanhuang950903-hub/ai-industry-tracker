"""產生「念給我聽」的語音檔（v0.1，2026-12-10）：語音_男.mp3、語音_女.mp3（沒有 ffmpeg 時存成 .wav）。

用法：python make_voice.py --run-dir "<執行資料夾>"
- 朗讀稿只從 報告.md 的重點整理出來（不新增任何資訊），存成 朗讀稿.txt，方便核對。
- 用 Gemini 的語音模型（免費金鑰就能用，不需要搜尋額度）合成，語氣是「沉穩的 AI 助理晨間簡報」。
- 沒有 Gemini 金鑰或合成失敗：只存朗讀稿，網頁會改用瀏覽器內建語音，報告不受影響。
- 之後要再跑 render_html.py，語音才會放進 報告.html。
"""
from __future__ import annotations

import argparse
import base64
import json
import time
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import get_api_key  # noqa: E402
from render_html import industry_name, news_items, plain  # noqa: E402

TTS_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOICES = {"男": os.environ.get("VOICE_MALE", "Charon"), "女": os.environ.get("VOICE_FEMALE", "Kore")}
STYLE = ("Read the following Traditional Chinese (Taiwan Mandarin) script like a warm, confident news anchor briefing a friend: "
         "natural conversational speed (not slow), clear rise and fall in pitch, stress the key numbers, "
         "short natural pauses between points, never flat or robotic. Read only the script: ")
NUMS = "零一二三四五六七八九"


def spoken(s: str) -> str:
    """讓句子適合念：拿掉括號、標註和連結，縮短。"""
    s = plain(s)
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s)
    s = re.sub(r"^[-*\d.\s]+", "", s)
    s = re.sub(r"^(發生什麼事|為什麼對產業重要|可能帶來的改變|推論)[:：]\s*", "", s)
    s = s.replace("…", "").replace("；", "，").strip(" ，。")
    return s


def script_of(run_dir: Path) -> str:
    md = (run_dir / "報告.md").read_text(encoding="utf-8")
    industry = industry_name(run_dir, "")
    items = news_items(md)
    daily = "daily" in run_dir.name
    parts = [f"早安！今天{industry}圈，有{len(items)}件事你一定要知道。" if daily
             else f"這是你的{industry}產業入門報告，一共{len(items)}個重點，我們一個一個來看。"]
    n = min(len(items), 5)
    order = ["第一個", "再來", "接著", "還有", "最後"] if n > 2 else ["第一個", "再來"]
    if n > 1:
        order[n - 1] = "最後"
    for i, (t, b) in enumerate(items[:5]):
        lines = [l for l in b.splitlines() if len(plain(l)) > 10]
        pick = next((l for l in lines if "〔事實〕" in l), lines[0] if lines else "")
        detail = re.split(r"[。；]", spoken(pick))[0]
        if len(detail) > 55:
            cut = detail[:55].rfind("，")
            detail = detail[:cut] if cut > 15 else detail[:55]
        line = f"{order[i]}，{spoken(t)}。"
        has_num = re.search(r"\d[\d,.]*\s*(?![\d,.\s]*[月日年])", re.sub(r"\d+\s*月\s*\d+\s*日|\d{4}\s*年", "", detail))
        if detail and has_num and detail[:8] not in line:
            line += detail + "。"
        parts.append(line)
    parts.append("詳細內容和來源，都在報告裡。不過要提醒你，以上是資訊整理，不構成投資建議。")
    return "\n".join(parts)


def tts(text: str, voice: str, key: str) -> bytes:
    body = {"contents": [{"parts": [{"text": STYLE + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent",
        data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=240) as r:
        d = json.load(r)
    return base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])


def save(pcm: bytes, out_base: Path) -> Path:
    ff = shutil.which("ffmpeg")
    if ff:
        mp3 = out_base.with_suffix(".mp3")
        subprocess.run([ff, "-loglevel", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-",
                        "-codec:a", "libmp3lame", "-q:a", "5", str(mp3)], input=pcm, check=True)
        return mp3
    wav = out_base.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return wav


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    rd = Path(ap.parse_args().run_dir)
    if not (rd / "報告.md").exists():
        print("找不到 報告.md")
        return 1
    text = script_of(rd)
    (rd / "朗讀稿.txt").write_text(text, encoding="utf-8")
    key = get_api_key()
    if not key:
        print("沒有 Gemini 金鑰：只存朗讀稿，網頁改用瀏覽器內建語音。")
        return 0
    ok = 0
    for g, v in VOICES.items():
        try:
            for attempt in range(3):  # 免費額度有每分鐘上限：429 就等 40 秒再試，最多 3 次
                try:
                    pcm = tts(text, v, key)
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 429 or attempt == 2:
                        raise
                    time.sleep(40)
            print(f"語音_{g}：", save(pcm, rd / f"語音_{g}"))
            ok += 1
        except urllib.error.HTTPError as e:
            print(f"語音_{g} 合成失敗（HTTP {e.code}）：網頁會改用瀏覽器內建語音。")
        except Exception as e:  # noqa: BLE001
            print(f"語音_{g} 合成失敗：{str(e)[:120]}")
    return 0 if ok else 2


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
