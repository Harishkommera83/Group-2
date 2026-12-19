import datetime, json, os, sys, time, urllib.request

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OUT_PATH = "daily_content.json"
TODAY_IST = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
DAY_SEED = int(TODAY_IST.replace("-", "")) * 1000

MODEL_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={API_KEY}"

def call_gemini(prompt, use_search=False, temp=0.5):
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temp}
    }
    if use_search:
        payload["tools"] = [{"google_search": {}}]
    req = urllib.request.Request(
        MODEL_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
    if text.startswith("```"):
        text = text.strip("`").lstrip("json").strip()
    return json.loads(text)

def fetch_audio_briefing():
    prompt = f"""Generate today's APPSC Group 2 daily audio briefing for {TODAY_IST} in valid JSON ONLY (no markdown).
Rules:
- Bilingual: provide EVERY module in BOTH Telugu ("te") and English ("en").
- ZERO greetings or filler — start sentence 1 directly with exam concepts/facts.
- Include ALL 7 modules mixing TODAY'S LATEST verified India/AP/International news AND deep static concepts:
  1. Current Affairs (National, International & AP)
  2. Indian History & AP Social-Cultural History
  3. Indian Constitution & Polity
  4. India & AP Geography
  5. Indian & AP Economy + AP Reorganisation Act 2014
  6. Indian Society & Science-Technology (ISRO, Biotech, AI, Energy)
  7. Mental Ability Shortcut & High-Yield Exam Traps
- Make each module rich, detailed, and exam-focused (suitable for ~20+ min listening).

Return EXACT JSON:
{{
  "audio_te": [{{"title": "1. ...", "text": "..."}}],
  "audio_en": [{{"title": "1. ...", "text": "..."}}]
}}"""
    return call_gemini(prompt, use_search=True, temp=0.4)

BATCHES = [
    ("ca_geo", "12 Current Affairs (India, AP, International, ISRO, RBI/Economy) + 13 India & AP Geography (rivers, projects, soils, Eastern Ghats, ports, minerals)"),
    ("history_ap", "12 Indian History (Ancient, Medieval, Modern) + 13 AP Social & Cultural History (Satavahanas, Ikshvakus, Chalukyas, Kakatiyas, Vijayanagara, Modern Andhra reforms, Rampa Rebellion, State Formation)"),
    ("polity_econ", "13 Indian Constitution & Polity (Articles, Amendments, Writs, Constitutional Bodies, Landmark Cases) + 12 Indian & AP Economy & AP Reorganisation Act 2014 (sections, schedules, Polavaram, schemes, RBI, budget)"),
    ("soc_st_mental", "8 Indian Society (welfare, tribes, caste, women, constitutional safeguards) + 9 Science & Technology (ISRO, defence, biotech, energy, AI) + 8 Mental Ability (series, percentages, ratios, coding, DI)")
]

def fetch_mcq_batch(batch_idx, focus_desc, start_id):
    prompt = f"""Generate EXACTLY 25 fresh, authentic APPSC Group 2 Prelims & Mains bilingual MCQs for {TODAY_IST} in valid JSON ONLY (no markdown).
Topic mix: {focus_desc}.
STRICT RULES:
- ZERO meta questions about exam pattern, marks, or syllabus structure.
- Authentic APPSC Group 2 PYQ/Model level (dates, articles, sections, schemes, dynasties, reasoning).
- Every question MUST have BOTH English ("en") and Telugu ("te") with 4 options and concise explanation.
- "ans" is integer 0, 1, 2, or 3.
- "stage" is one of: "prelims", "mains1", "mains2".
- "subject" is one of: "ca", "history", "aphistory", "polity", "geography", "economy", "society", "st", "mental".
- "type" is one of: "PYQ", "Model", "CA".
- Use sequential integer IDs starting at {start_id}.

Return EXACT JSON array:
[
  {{
    "id": {start_id},
    "stage": "prelims",
    "subject": "ca",
    "type": "CA",
    "ans": 0,
    "en": {{"q": "...", "options": ["A", "B", "C", "D"], "exp": "..."}},
    "te": {{"q": "...", "options": ["A", "B", "C", "D"], "exp": "..."}}
  }}
]"""
    use_search = (batch_idx == 0)
    return call_gemini(prompt, use_search=use_search, temp=0.6)

def main():
    if not API_KEY:
        print("GEMINI_API_KEY secret not set.")
        return 0
    try:
        audio = fetch_audio_briefing()
        all_qs = []
        for idx, (_, desc) in enumerate(BATCHES):
            print(f"Generating batch {idx + 1}/4...")
            batch = fetch_mcq_batch(idx, desc, DAY_SEED + idx * 25 + 1)
            if isinstance(batch, list):
                all_qs.extend(batch)
            time.sleep(2)
        if not all_qs:
            raise ValueError("No questions generated.")
        data = {
            "updated_date": TODAY_IST,
            "audio_te": audio.get("audio_te", []),
            "audio_en": audio.get("audio_en", []),
            "daily_questions": all_qs
        }
        with open(OUT_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"SUCCESS: Wrote {len(all_qs)} fresh bilingual MCQs and {len(data['audio_te'])} audio modules for {TODAY_IST}.")
        return 0
    except Exception as exc:
        print(f"Update failed safely (existing file kept): {exc}", file=sys.stderr)
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
