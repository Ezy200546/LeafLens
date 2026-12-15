# Demo script (about 8 minutes)

Prepare: backend running, `python scripts/seed_demo.py` done, admin created, phone on the same Wi-Fi.
Demo accounts (password `demo12345`): farmers `rahim@demo.com`, `karim@demo.com`; agronomists `anwar@demo.com`
(Dhaka), `salma@demo.com` (Rajshahi), `hasan@demo.com` (Mymensingh), `nusrat@demo.com` (Khulna).
These are demo accounts, **not** verified people. Say so.

1. **Register as a new agronomist** (attach any PDF). Show that logging in is refused: "awaiting verification".
2. **Log in as admin**, open the application, open the document, approve. Log in as that agronomist.
3. **Log in as `rahim@demo.com`.** Show the dashboard.
4. **Plots:** add "North field", 1.5 ha, tillering. Edit it.
5. **Scan:** take a photo (camera) or pick one (gallery), choose the plot, Analyse.
   - **If the model is trained:** show the disease, confidence bars, treatment and prevention. Open History.
   - **If it is not trained yet:** show the app clearly refusing ("trained model is not installed") and `docs/MODEL.md`. Do not pretend.
6. **Consult:** on the result, "Ask an agronomist", tick "I do not agree", choose one. Show the timeline.
7. **Agronomist app:** the case appears under Cases, Accept, choose a diagnosis, write advice, Send.
8. **Back as the farmer:** pull to refresh; the agronomist's answer and final diagnosis are shown.
9. **Admin:** suspend the agronomist; show that open cases move to the next nearest one.

Questions the teacher may ask, with honest answers:
- *Is the AI real?* Only once the model is trained (see MODEL.md). Until then the app refuses to scan.
- *Is identity verified?* No. Farmers self-declare. Agronomists are checked by an administrator reading the uploaded document.
- *Push notifications?* Not yet. The app refreshes the case page every 15 seconds and on pull-to-refresh.
