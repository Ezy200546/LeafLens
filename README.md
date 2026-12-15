# LeafLens

Rice leaf disease detection on a phone: photograph a leaf, get a diagnosis and treatment advice, and
consult a **verified agronomist** when the model is unsure or you disagree.

**Mobile app:** React Native + Expo (`mobile/`) · **API:** FastAPI (`backend/`) · **Database:** PostgreSQL (`database/`)

## What works today (honest status)

| Feature | Status |
|---|---|
| Login, farmer registration | Working, tested |
| Agronomist application with document, admin approve / reject / suspend | Working, tested (manual review, not automatic identity checking) |
| Farmer dashboard + tab navigation | Working |
| Plots: create, view, edit, delete | Working, tested |
| Photo from camera or gallery, upload to FastAPI, photo quality check | Working |
| **AI disease detection (MobileNetV2)** | **Code is connected, but the model is NOT trained yet.** Without it the app refuses to scan and says why. See `docs/MODEL.md` |
| Result with confidence, treatment, prevention | Working once a model exists (draft advice, not yet reviewed by an agronomist) |
| History of diagnoses | Working |
| Consult an agronomist (low confidence, request, or disagree), answer returns to the app | Working, tested. Refreshes every 15 s and on pull-to-refresh |

Not built: push notifications, phone/OTP verification, real-time updates, rate limiting, offline mode, model training data.

## 1. Start PostgreSQL (Windows)

Option A, Docker Desktop: `docker compose up -d` (user `leaflens`, database `leaflens`, dev password in `docker-compose.yml`, **local use only**).
Option B, PostgreSQL installed normally: create a database `leaflens` and a user, then use its address below.

## 2. Backend

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend\.env`: set `DATABASE_URL` (matching step 1), `LEAFLENS_SECRET` (long random text), and optionally
`LEAFLENS_ADMIN_EMAIL` + `LEAFLENS_ADMIN_PASSWORD` (min 10 characters; there is no default admin).

```
python scripts\init_db.py            # creates the tables (safe to repeat)
python scripts\seed_demo.py          # optional demo farmers and agronomists (password demo12345)
python scripts\create_admin.py you@example.com    # alternative to the .env admin
uvicorn main:app --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` is required so the phone can reach it. Allow Python through the Windows Firewall when asked.
Check: open `http://<your-laptop-ip>:8000/health` in the phone's browser. Interactive docs: `/docs`.

## 3. Mobile app

Needs Node 22+, and the **Expo Go** app on your phone (same Wi-Fi as the laptop).

```
cd mobile
npm install
npx expo install --fix      # makes package versions match the Expo version
npx expo-doctor
npx expo start
```

Scan the QR code with Expo Go. The app finds the laptop automatically (same address Expo uses, port 8000).
If login shows "Cannot reach the server": copy `mobile\.env.example` to `mobile\.env`, set
`EXPO_PUBLIC_API_URL=http://<laptop-ip>:8000` (find the IP with `ipconfig`), and restart `npx expo start`.
Android emulator: `http://10.0.2.2:8000`.
If Expo Go on your phone is older or newer than the project's SDK, change the `expo` version in `package.json` to match, then run `npx expo install --fix` again.

## 4. Tests

```
# backend: needs a SEPARATE database whose name ends in _test (tests refuse to run otherwise)
cd backend
set TEST_DATABASE_URL=postgresql://leaflens:PASSWORD@localhost:5432/leaflens_test
pytest

# mobile: API client and form validation
cd mobile
npm test
npm run typecheck
```

Each backend test runs in its own temporary schema and never touches your real data.
`mobile/tests/e2e.ts` checks the phone's API client against a running backend (instructions at the top of the file).

## Layout

```
backend/leaflens/   app.py (routes) accounts.py plots.py reports.py classifier.py quality.py knowledge.py db.py
backend/scripts/    init_db, seed_demo, create_admin, train_mobilenetv2
database/           01_users .. 05_reviews .sql
mobile/app/         (auth) (farmer) (agronomist) (admin) plot/ report/ admin/   <- screens (expo-router)
mobile/src/         lib/api.ts (FastAPI client) components/ ...
docs/               MODEL.md  TEAM.md  DEMO.md
```

## Migration notes (from the Next.js skeleton)

Kept: folder layout, `docker-compose.yml`, the five SQL file names (now filled in), FastAPI + PostgreSQL, `/health`, `/me`.
Replaced: the Next.js site and Better Auth (a phone app uses its own login token instead of a website session).
