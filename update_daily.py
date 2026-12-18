import datetime, json, os, sys, urllib.request

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OUT_PATH = "daily_content.json"
TODAY_IST = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")

PROMPT = f"""Generate a daily APPSC Group 2 update for {TODAY_IST} in valid JSON ONLY (no markdown fences).
Strict rules:
- Bilingual: provide EVERY item in both Telugu ("te") and English ("en").
- ZERO greetings or filler in audio briefing modules — start sentence 1 directly with exam concepts/facts.
- Multi-subject bundle covering all 7 APPSC Group 2 modules: Current Affairs (India & AP), Indian & AP History, Indian Constitution, India & AP Geography, Economy & AP Reorganisation Act 2014, Indian Society & S&T, Mental Ability shortcut & Exam Traps.
- Provide 10 fresh Current Affairs / Model MCQs (ans is 0-3 index).

Return EXACT JSON schema:
{{
  "updated_date": "{TODAY_IST}",
  "audio_te": [{{"title": "1. ...", "text": "..."}}],
  "audio_en": [{{"title": "1. ...", "text": "..."}}],
  "daily_questions": [
    {{
      "id": 101, "stage": "prelims", "subject": "ca", "type": "CA", "ans": 0,
      "en": {{"q": "...", "options": ["A", "B", "C", "D"], "exp": "..."}},
      "te": {{"q": "...", "options": ["A", "B", "C", "D"], "exp": "..."}}
    }}
  ]
}}"""

def main():
    if not API_KEY:
        print("GEMINI_API_KEY secret not set.")
        return 0
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": PROMPT}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.4}
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
        if text.startswith("```"):
            text = text.strip("`").lstrip("json").strip()
        data = json.loads(text)
        with open(OUT_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"Updated {OUT_PATH} for {data['updated_date']}")
        return 0
    except Exception as exc:
        print(f"Update failed safely: {exc}", file=sys.stderr)
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
