# Team split for the mobile architecture

Same five people as the backlog. The roles are kept; each one now owns a slice of the mobile app too.
(These assignments are a suggestion. Agree on them in the group and change what does not fit.)

| Member | Keeps (from before) | Now also owns in the mobile architecture |
|--------|---------------------|------------------------------------------|
| **Adef Mahamat** | Backend lead, API | `backend/leaflens/app.py`, `reports.py`; keep tests green; deploy/run guide |
| **Huzaifa Sani** | Database | `database/*.sql`, `db.py`, `plots.py`, `accounts.py`; PostgreSQL setup for the team; seed and demo data |
| **Oumar Ibrahim** | AI / model | Dataset, `scripts/train_mobilenetv2.py`, `docs/MODEL.md`, `classifier.py`; accuracy report. **This is the critical path.** |
| **Ezy Ibrahima Cherif** | Frontend, farmer side | `mobile/app/(farmer)`, `plot/`, scan screen, result screen (`report/[id].tsx`) |
| **Md. Iftakhar Alam** | Expert / admin side, testing | `mobile/app/(agronomist)`, `(admin)`, `auth` screens; `mobile/tests`, `backend/tests`; demo script |

Rules that keep five people from stepping on each other:

- One folder, one owner. Touch another person's folder only through a pull request or after asking.
- `mobile/src/lib/api.ts` and `types.ts` mirror the backend. Whoever changes a backend response updates them in the same commit.
- Run before every push: `cd backend && pytest` and `cd mobile && npm test && npm run typecheck`.
- Never commit `.env`, passwords, the `data/` folder, or the model file.
