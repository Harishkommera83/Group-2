# APPSC Group 2 Bilingual App (Telugu ↔ English) — Auto-Updated Daily at 6 AM IST

100 PYQ-style & model questions (`+1.00 / −0.33` APPSC negative marking), timer, question palette, subject-wise summary, and 7-module `0.95×` Audio Briefing — switching instantaneously between **Telugu (తెలుగు)** and **English**.

## Setup Free Hosting + Automatic 6:00 AM IST Updates
1. Create a new public repository on [GitHub](https://github.com/new) (e.g., `appsc-group2-app`).
2. Upload **all files and folders** from this zip (including `.github/workflows/daily_update.yml`, `scripts/update_daily.py`, `data/daily_content.json`, `index.html`, `manifest.json`, `sw.js`, `README.md`).
3. Enable GitHub Pages: **Settings → Pages → Branch: `main` / `/ (root)` → Save**.
4. Add your free Gemini API key for daily 6 AM updates:
   - **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `GEMINI_API_KEY`
   - Value: your Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
5. Test immediately: go to the **Actions** tab → **Daily APPSC Group 2 Update (6 AM IST)** → **Run workflow**. Every morning at **6:00 AM IST (`00:30 UTC`)**, it automatically fetches fresh news, refreshes the bilingual audio briefing and daily MCQs, and updates the live app.

## Install on Phone as an App
- Open your `https://<your-username>.github.io/<repo>/` link in **Chrome (Android)** or **Safari (iPhone)**.
- Tap **Menu (⋮) → Add to Home Screen**.
