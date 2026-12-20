import datetime, json, os, re, sys, time, urllib.request, urllib.error

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OUT_PATH = "daily_content.json"
NOW_IST = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
TODAY_IST = NOW_IST.strftime("%Y-%m-%d")
SLOT = "AM" if NOW_IST.hour < 12 else "PM"
GENERATED_AT = NOW_IST.strftime("%Y-%m-%d %H:%M IST")
DAY_SEED = int(TODAY_IST.replace("-", "")) * 10000 + (0 if SLOT == "AM" else 5000)

SKIP_KEYWORDS = ("tts", "image", "audio", "embedding", "omni", "2.0-flash-exp", "2.5-flash-lite", "2.5-flash", "2.0-flash")

def discover_models():
    preferred = [
        "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-flash-latest",
    ]
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={API_KEY}"
        with urllib.request.urlopen(url, timeout=30) as resp:
            md = json.loads(resp.read().decode("utf-8"))
        all_m = [
            m.get("name", "").replace("models/", "")
            for m in md.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        # Prefer standard text Flash/Flash-Lite models (3.x+ first), avoid omni/retired models
        good = [
            n for n in all_m
            if "flash" in n and not any(x in n for x in SKIP_KEYWORDS)
        ]
        good.sort(reverse=True)
        # Keep preferred models first if available or as fallbacks
        candidates = []
        for m in preferred + good:
            if m not in candidates and not any(x in m for x in ("omni", "tts", "image", "audio", "embedding")):
                candidates.append(m)
        return candidates[:6]
    except Exception as e:
        print(f"Model discovery warning: {e}", file=sys.stderr)
        return preferred

def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except Exception:
                continue
    raise ValueError("Could not parse valid JSON from model response.")

ACTIVE_MODELS = []

def call_gemini(prompt, use_search=False, temp=0.65):
    global ACTIVE_MODELS
    if not ACTIVE_MODELS:
        ACTIVE_MODELS = discover_models()
        print("Discovered active models:", ACTIVE_MODELS)
    last_err = None
    for round_num in range(3):  # up to 3 retry rounds on temporary 429/503 spikes
        saw_transient = False
        for model_name in ACTIVE_MODELS:
            for try_search in ([True, False] if use_search else [False]):
                gen_cfg = {"temperature": temp}
                if not try_search:
                    gen_cfg["responseMimeType"] = "application/json"
                payload = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": gen_cfg,
                }
                if try_search:
                    payload["tools"] = [{"google_search": {}}]
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=150) as resp:
                        body = json.loads(resp.read().decode("utf-8"))
                    parts = body["candidates"][0]["content"].get("parts", [])
                    text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text"))
                    if not text.strip():
                        raise ValueError("Empty text response from model")
                    parsed = extract_json(text)
                    print(f"OK via {model_name} (search={try_search})")
                    return parsed
                except urllib.error.HTTPError as he:
                    err_body = ""
                    try:
                        err_body = he.read().decode("utf-8")[:220].replace("\n", " ")
                    except Exception:
                        pass
                    last_err = f"{model_name} (search={try_search}) HTTP {he.code}: {err_body}"
                    print("Attempt failed:", last_err, file=sys.stderr)
                    if he.code in (429, 503):
                        saw_transient = True
                        if try_search:
                            continue
                        break
                    if he.code in (404, 401, 403):
                        break
                except Exception as ex:
                    last_err = f"{model_name} (search={try_search}): {ex}"
                    print("Attempt failed:", last_err, file=sys.stderr)
        if not saw_transient or round_num == 2:
            break
        wait_s = 18 * (round_num + 1)
        print(f"Temporary 429/503 spike — waiting {wait_s}s before retry round {round_num + 2}/3...")
        time.sleep(wait_s)
    raise RuntimeError(last_err or "All Gemini models failed")

def fetch_audio_briefing():
    prompt = f"""Generate today's APPSC Group 2 daily audio briefing for {TODAY_IST} ({SLOT} edition, {GENERATED_AT}) in valid JSON ONLY (no markdown).
Rules:
- Bilingual: provide EVERY module in BOTH Telugu ("te") and English ("en").
- ZERO greetings or filler — start sentence 1 directly with exam concepts/facts.
- Include ALL 7 modules mixing TODAY'S LATEST verified India/AP/International news AND deep static concepts (sub-clauses, committees, dates, figures, scheme limits, sections/schedules). Make this {SLOT} edition completely fresh and distinct from previous editions.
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
    return call_gemini(prompt, use_search=True, temp=0.55)

BATCHES = [
    ("ca_geo", "12 Current Affairs (India, AP, International, ISRO, RBI MPC, indices, summits, schemes with exact figures) + 13 India & AP Geography (drainage systems, tributaries left vs right, projects, soils, Eastern Ghats passes/peaks, mineral belts, ports, monsoon anomalies)"),
    ("history_ap", "12 Indian History (Indus to 1947: land revenue systems, reform movements, acts, governors-general, committees, treaties) + 13 AP Social & Cultural History (Satavahanas, Ikshvakus, Eastern Chalukyas, Kakatiyas, Reddis, Vijayanagara administrative terms, inscriptions, poets, Rampa Rebellion, Andhra Mahasabha, State Formation)"),
    ("polity_econ", "13 Indian Constitution & Polity (sub-clauses of Articles, Amendments, Writs scope, Constitutional vs Statutory bodies, Schedules, Landmark SC cases, Federalism) + 12 Indian & AP Economy & AP Reorganisation Act 2014 (specific sections/schedules, Polavaram, FY budget/survey metrics, monetary policy tools, committees, poverty/unemployment indicators)"),
    ("soc_st_mental", "8 Indian Society (sociological theories, tribes/PVTGs, caste/class, social legislations with exact years, women/child welfare mechanisms) + 9 Science & Technology (ISRO orbits/payloads/cryogenics, defence missiles, biotech/CRISPR/mRNA, renewable/green hydrogen, AI/cyber) + 8 HARD Mental Ability (multi-step series, seating/blood relations, compound interest, ratio-mixture, data sufficiency/DI)")
]

def fetch_mcq_batch(batch_idx, focus_desc, start_id):
    prompt = f"""You are a senior APPSC Group 2 paper-setter replicating the TOUGHNESS of the 2024 Prelims & 2025 Mains papers.
Edition: {TODAY_IST} {SLOT} (Seed {start_id}). Generate a BRAND-NEW, completely different set of EXACTLY 25 MODERATE-TO-HARD bilingual APPSC Group 2 MCQs in valid JSON array ONLY (no markdown).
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
    return call_gemini(prompt, use_search=(batch_idx == 0), temp=0.65)

def main():
    if not API_KEY:
        print("ERROR: GEMINI_API_KEY secret is not set in GitHub Actions Secrets.", file=sys.stderr)
        return 1
    try:
        print(f"Starting APPSC Group 2 update for {TODAY_IST} {SLOT} ({GENERATED_AT})...")
        audio = {}
        try:
            res = fetch_audio_briefing()
            if isinstance(res, dict):
                audio = res
        except Exception as ae:
            print(f"Audio briefing warning (continuing with MCQs): {ae}", file=sys.stderr)

        all_qs = []
        for idx, (label, desc) in enumerate(BATCHES):
            print(f"Generating hard batch {idx + 1}/4 ({label})...")
            try:
                batch = fetch_mcq_batch(idx, desc, DAY_SEED + idx * 25 + 1)
                if isinstance(batch, list):
                    for j, q in enumerate(batch):
                        if isinstance(q, dict) and "en" in q and "te" in q:
                            q["id"] = DAY_SEED + idx * 25 + j + 1
                            all_qs.append(q)
            except Exception as be:
                print(f"Batch {idx + 1}/4 warning (keeping previous batches): {be}", file=sys.stderr)
            if idx < len(BATCHES) - 1:
                time.sleep(8)

        if len(all_qs) < 25:
            raise ValueError(f"Only {len(all_qs)} valid questions generated; expected up to 100.")

        data = {
            "updated_date": TODAY_IST,
            "updated_slot": SLOT,
            "generated_at": GENERATED_AT,
            "audio_te": audio.get("audio_te", []),
            "audio_en": audio.get("audio_en", []),
            "daily_questions": all_qs,
        }
        with open(OUT_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"SUCCESS: Wrote {len(all_qs)} hard APPSC-level MCQs & {len(audio.get('audio_te', []))} audio modules for {TODAY_IST} {SLOT}.")
        return 0
    except Exception as exc:
        print(f"FATAL: Update failed: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
