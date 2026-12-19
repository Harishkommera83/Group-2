import datetime, json, os, sys, time, urllib.request, urllib.error

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OUT_PATH = "daily_content.json"
TODAY_IST = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
DAY_SEED = int(TODAY_IST.replace("-", "")) * 1000

def discover_models():
    candidates = []
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"
        with urllib.request.urlopen(url, timeout=30) as resp:
            md = json.loads(resp.read().decode("utf-8"))
        all_m = [
            m.get("name", "").replace("models/", "")
            for m in md.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        flash = [n for n in all_m if "flash" in n and not any(x in n for x in ("tts", "image", "audio", "embedding"))]
        flash.sort(reverse=True)
        candidates = list(dict.fromkeys(flash[:4] + ["gemini-2.5-flash-lite", "gemini-flash-latest"]))
    except Exception:
        candidates = ["gemini-2.5-flash-lite", "gemini-flash-latest", "gemini-2.0-flash"]
    return candidates

ACTIVE_MODELS = []

def call_gemini(prompt, use_search=False, temp=0.55):
    global ACTIVE_MODELS
    if not ACTIVE_MODELS:
        ACTIVE_MODELS = discover_models()
        print("Discovered active models:", ACTIVE_MODELS)
    last_err = None
    for model_name in ACTIVE_MODELS:
        for try_search in ([True, False] if use_search else [False]):
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temp}
            }
            if try_search:
                payload["tools"] = [{"google_search": {}}]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text.startswith("```"):
                    text = text.strip("`").lstrip("json").strip()
                return json.loads(text)
            except urllib.error.HTTPError as he:
                last_err = f"{model_name} HTTP {he.code}"
                if he.code in (404, 401, 403):
                    break
            except Exception as ex:
                last_err = f"{model_name}: {ex}"
    raise RuntimeError(last_err or "All Gemini models failed")

def fetch_audio_briefing():
    prompt = f"""Generate today's APPSC Group 2 daily audio briefing for {TODAY_IST} in valid JSON ONLY (no markdown).
Rules:
- Bilingual: provide EVERY module in BOTH Telugu ("te") and English ("en").
- ZERO greetings or filler — start sentence 1 directly with exam concepts/facts.
- Include ALL 7 modules mixing TODAY'S LATEST verified India/AP/International news AND deep static concepts (sub-clauses, committees, dates, figures, scheme limits, sections/schedules):
  1. Current Affairs (National, International & AP)
  2. Indian History & AP Social-Cultural History
  3. Indian Constitution & Polity
  4. India & AP Geography
  5. Indian & AP Economy + AP Reorganisation Act 2014
  6. Indian Society & Science-Technology (ISRO, Biotech, AI, Energy)
  7. Mental Ability Shortcut & High-Yield Factual Traps

Return EXACT JSON:
{{
  "audio_te": [{{"title": "1. ...", "text": "..."}}],
  "audio_en": [{{"title": "1. ...", "text": "..."}}]
}}"""
    return call_gemini(prompt, use_search=True, temp=0.4)

BATCHES = [
    ("ca_geo", "12 Current Affairs (India, AP, International, ISRO, RBI MPC, indices, summits, schemes with exact figures) + 13 India & AP Geography (drainage systems, tributaries left vs right, projects, soils, Eastern Ghats passes/peaks, mineral belts, ports, monsoon anomalies)"),
    ("history_ap", "12 Indian History (Indus to 1947: land revenue systems, reform movements, acts, governors-general, committees, treaties) + 13 AP Social & Cultural History (Satavahanas, Ikshvakus, Eastern Chalukyas, Kakatiyas, Reddis, Vijayanagara administrative terms, inscriptions, poets, Rampa Rebellion, Andhra Mahasabha, State Formation)"),
    ("polity_econ", "13 Indian Constitution & Polity (sub-clauses of Articles, Amendments, Writs scope, Constitutional vs Statutory bodies, Schedules, Landmark SC cases, Federalism) + 12 Indian & AP Economy & AP Reorganisation Act 2014 (specific sections/schedules, Polavaram, FY budget/survey metrics, monetary policy tools, committees, poverty/unemployment indicators)"),
    ("soc_st_mental", "8 Indian Society (sociological theories, tribes/PVTGs, caste/class, social legislations with exact years, women/child welfare mechanisms) + 9 Science & Technology (ISRO orbits/payloads/cryogenics, defence missiles, biotech/CRISPR/mRNA, renewable/green hydrogen, AI/cyber) + 8 HARD Mental Ability (multi-step series, seating/blood relations, coding-decoding, compound interest, ratio-mixture, data sufficiency/DI)")
]

def fetch_mcq_batch(batch_idx, focus_desc, start_id):
    prompt = f"""You are a senior APPSC Group 2 paper-setter replicating the TOUGHNESS of the 2024 Prelims & 2025 Mains papers.
Generate EXACTLY 25 MODERATE-TO-HARD, bilingual APPSC Group 2 MCQs for {TODAY_IST} in valid JSON ONLY (no markdown).
Topic mix: {focus_desc}.

MANDATORY DIFFICULTY & FORMAT MIX (NO EASY ONE-LINERS, NO SCHOOL-LEVEL TRIVIA):
- ~35% Multi-Statement questions ("Consider the following statements: (1)... (2)... (3)... Which of the above is/are correct/incorrect?").
- ~20% Match-the-Following or Identify the INCORRECT pair.
- ~10% Chronological ordering questions.
- ~10% Assertion (A) & Reason (R) questions.
- ~25% Granular factual/analytical questions with close, plausible distractors.
- ZERO meta questions about exam pattern, marks, or syllabus structure.
- Vary "ans" evenly across 0, 1, 2, 3.
- Every question MUST have BOTH English ("en") and Telugu ("te") with sharp explanations.
- Sequential integer IDs starting at {start_id}.

Return EXACT JSON array:
[
  {{
    "id": {start_id},
    "stage": "prelims",
    "subject": "polity",
    "type": "PYQ",
    "ans": 2,
    "en": {{"q": "...", "options": ["...", "...", "...", "..."], "exp": "..."}},
    "te": {{"q": "...", "options": ["...", "...", "...", "..."], "exp": "..."}}
  }}
]"""
    return call_gemini(prompt, use_search=(batch_idx == 0), temp=0.55)

def main():
    if not API_KEY:
        print("GEMINI_API_KEY secret not set.")
        return 0
    try:
        audio = fetch_audio_briefing()
        all_qs = []
        for idx, (_, desc) in enumerate(BATCHES):
            print(f"Generating hard batch {idx + 1}/4...")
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
        print(f"SUCCESS: Wrote {len(all_qs)} hard APPSC-level MCQs for {TODAY_IST}.")
        return 0
    except Exception as exc:
        print(f"Update failed safely (existing file kept): {exc}", file=sys.stderr)
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
