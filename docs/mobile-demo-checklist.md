# Mobile app demo checklist (Android, Expo Go, laptop hotspot)

## Current mobile layout

Use these steps for the default PACU app. The scripts below also describe older branches.

1. Open **Settings → Developer settings** to test the server connection. For the demo, turn on
   **Show demo presets** each time you restart the app. The demo clock appears after you build a plan.
2. On the welcome screen, choose **Get started** and create a profile, or choose **I already have a profile**.
   To add another runner later, use **Settings → Create your profile**.
3. Complete the three prediction pages. Check the estimated times and tap **Continue to plan setup**.
4. Choose a distance and tap either date to open its calendar. Check your training preferences and
   recovery answers, then tap **Build my training plan**. Review any warnings. Save or skip heat advice.
5. Check **Today** and **Plan**. For the weekly demo use **Log → Week** and **Quick fill**.
   The **Progress** tab shows plan changes after each week. Older scripts call this tab Adapt.


For the 9 Dec 2026 report presentation (D12). Rehearse on 8 Dec; no code changes that day.
Streamlit is the fallback (last section).

**Status when this was written (29 Nov 2026):** the code, the API tests and the type check are done.
Nobody has run the app on a phone yet. The first on-phone run-through, the Expo Go SDK check and the
firewall prompts are still to do. If something below fails on the phone, note it and fix it before
8 Dec, not on 8 Dec.

## Before the day (once)

- [ ] Phone: install **Expo Go** from the Play Store. The app is built on **Expo SDK 58**
      (`mobile/package.json`: `expo ~58.1.0`). Expo Go must support SDK 58. Open Expo Go and check
      its supported SDK version (on its Settings or Home screen).
- [ ] If Expo Go does **not** support SDK 58: recreate the project on the SDK it does support. In a
      scratch folder run `npx create-expo-app@latest pacu-sdk --template default@sdk-<n>` (`<n>` =
      the SDK number Expo Go supports). Copy `mobile/src/` and `mobile/app.json` into it, run
      `npx expo install --fix`, then `npx tsc --noEmit`. Expo Router and React Native versions differ
      between SDKs, so expect some type errors to fix. Tell Naji before doing this; it is a code change.
- [ ] Laptop: `cd mobile && npm install` (once; `node_modules/` is git-ignored).
- [ ] Laptop Python: use the Anaconda Python (`C:\Users\Ahmad Naji\anaconda3\python.exe`). Check that
      `python -m pip show fastapi uvicorn` finds both (`requirements.txt` pins them).

## Setting up on the day (about 10 minutes)

1. **Turn on the laptop hotspot.** Windows Settings, Network & internet, Mobile hotspot, On. Join the
   hotspot from the phone. (University Wi-Fi often blocks device-to-device traffic, which is why the
   hotspot is used.)
2. **Start the server.** From the project root, with the hotspot already on:
   ```bash
   python -m uvicorn api.main:app --host 192.168.137.1 --port 8000
   ```
   `--host 192.168.137.1` binds the server to the hotspot address only, so the phone can reach it and
   the university Wi-Fi cannot. 192.168.137.1 is the Windows Mobile Hotspot's default address for the
   laptop. If uvicorn says it cannot bind that address (the hotspot is off or uses another address; check
   with `ipconfig`), turn the hotspot on first. Fallback if you cannot get that address:
   `--host 0.0.0.0`, which listens on every network, so keep the laptop off the campus Wi-Fi while it runs.
   **Windows will ask to allow Python through the firewall: click Allow yourself.** Allow it on
   **Private networks only: untick Public.** The server has no login and serves runner profiles, so a
   rule for public networks would expose it to the campus Wi-Fi. If the phone cannot connect after
   that, note it for the rehearsal; do not fix it by ticking Public.
3. **Start Expo (Metro).** In a second terminal:
   ```bash
   cd mobile
   npx expo start
   ```
   Windows asks again for Node (Metro, port 8081): allow it on **Private networks only** as well.
   Check the address in the QR block (`exp://...`). If it is not `192.168.137.x`, Metro has picked the
   laptop's campus Wi-Fi address and Expo Go cannot load the bundle. Stop it, then set the address and
   start again. Git Bash:
   ```bash
   REACT_NATIVE_PACKAGER_HOSTNAME=192.168.137.1 npx expo start
   ```
   PowerShell:
   ```powershell
   $env:REACT_NATIVE_PACKAGER_HOSTNAME = "192.168.137.1"; npx expo start
   ```
   Or leave the QR alone and type `exp://192.168.137.1:8081` into Expo Go (*Enter URL manually*).
4. **Open the app.** In Expo Go on the phone, tap *Scan QR code* and scan the QR from the terminal.
   First load takes a while (the JS bundle is built). Expo Go must be on the same hotspot.
5. **Set the server address.** In the app tap the gear (top right), Settings. The default address is
   `http://192.168.137.1:8000`, which is the Windows Mobile Hotspot gateway (the laptop's own address on
   the hotspot). Tap **Test connection**. You want: "OK: connected to PACU at ...".
   If it fails, find the laptop address: run `ipconfig` and read the IPv4 Address of the hotspot adapter
   (usually named "Local Area Connection\* n", under the hotspot). Type
   `http://<that address>:8000` and Save address.
6. A quick check from the phone browser: open `http://192.168.137.1:8000/health`. It should show
   `{"ok":true,"name":"PACU"}`. If not, the firewall or the address is the problem, not the app.

## Demo script

Heat advice needs the internet (Open-Meteo). With no internet a week can still be submitted: the weather on
its runs is marked unavailable and the advice falls back to effort (RPE). Only setting a home city needs the
internet (503 if the city cannot be looked up). On this demo branch the phone has no heat screens, so runners
made on the phone have no home city; a runner made in Streamlit with a home city has heat on.

Runner files are saved in `app_data/runners/` on the laptop (git-ignored). Use new names each run, or
delete the old files first so the demo starts clean. All numbers come from the server; the phone only
shows and sends. Use the demo clock: each submitted week moves "today" forward by one week.

**Runner 1: normal loop (K1 easing, then U1 step-forward)**

1. Settings, New runner: type a name (for example `Aina`), tap Create. It is selected automatically.
2. **Predict tab.** Fill the 11 inputs (any values inside the "Allowed" ranges shown under each field;
   the personal best is optional), tap *Predict my race times*.
   Look for: a marathon time, the 5K / 10K / half marathon times from it, the typical-error note, and
   a warning if a value is outside the training range. The "Next: open the Setup tab" notice.
3. **Setup tab.** Pick the target distance, check the suggested easy pace, the start date (next Monday)
   and the race date (16 weeks later), the three recovery questions. Tap *Build my plan*.
   Look for: "Plan built: 16 weeks", the capacity band, any warnings.
4. **Plan tab.** Look for: the plan facts, the weeks with their phase and sessions (each day once), the
   paces, and the rule labels.
5. **Week tab.** Look for the current week card and its runs. Use *Quick fill (demo)*:
   - 3 weeks: "Every session as planned", then *Submit this week*.
   - 3 weeks: "Skip one session (not the long run)", then submit.
   - Then "Every session as planned" again, week after week, until Adapt shows **U1**.
   Look for: the demo clock date moving one week per submit.
6. **Adapt tab** (check after each submit): one card per week. After a skip week it shows **K1**
   ("Ease next week (ran under plan)") and a lower next-week level. After enough on-plan weeks with high
   recovery it shows **U1** ("Step forward ..."). The card shows planned vs actual minutes (adherence is
   in minutes, B-12). Pull down to refresh.

**Runner 2: the pain path (R1 pause, resume, plan version 2)**

1. New runner (for example `Budi`), then Predict, Setup, build the plan as above.
2. Week tab: submit 2 normal weeks ("as planned").
3. Submit the next week with the pain switch on, and the next week with pain on again.
   Look for: after the second pain week the Week tab shows the **paused** state (red message), and the
   Adapt tab shows the PAUSE record (**R1**).
4. Tap **I can run again: resume today**. Look for: the Week tab shows a note that a new plan (**version 2**)
   starts today; Plan tab facts show plan version 2; Adapt shows "Plan version 1 (...) was replaced on ...".
   (While paused you can instead submit a rest week.)

Same API, same files: the numbers for the same runner file match Streamlit (open it with the fallback
below to compare).

## Daily-use flow (branch `mobile-daily-use`, D13)

This section applies to branch `mobile-daily-use` only (not merged). The steps above are for the demo
branch `mobile-app` (tabs Predict, Setup, Plan, Week, Adapt). On `mobile-daily-use` the tabs are
Today / Plan / Log / Adapt / Predict, and the Predict and Setup steps are onboarding (the Predict tab only
shows the saved prediction; *Redo prediction* opens the onboarding form). It is type-checked and
API-tested; nobody has run it on a phone yet. Use a new runner name.

1. **First open, onboarding.** Settings, New runner, Create, then open the Today tab. It opens Predict (fill the 11 inputs,
   tap *Predict my race times*), then Set up (*Build my plan*), then Heat. On the Heat step enter a home city
   (for example Kuala Lumpur) and a usual start time and save; do not skip, so steps 2 and 3 show heat
   (needs internet). Look for: each step leads to the
   next, and Heat can be skipped (not in this run). Settings also has *Redo prediction* and *Rebuild plan* (replace warning).
2. **Today.** Look for: today's run with its main pace in large type, the zone-coloured step bar, the
   week's minutes and days, the five paces, the next runs, race countdown and predicted time. With heat
   on, a one-line heat summary.
3. **Session detail.** Tap today's run. Look for: each step with plan pace and heat-adjusted pace, the heat
   level and WBGT, WBGT by hour with the cooler start time, the level legend, the "advice only" line and
   the Open-Meteo attribution. Turn the **treadmill toggle** on: the heat card shows "Treadmill: no heat advice for this run."
   With no internet the heat part falls back to effort advice (run by RPE) and the rest of the screen
   still works.
4. **Log, Day mode.** Open the Log tab (Day is the default). Enter today's run (minutes, km, RPE, start
   time) and save. Look for: Today shows the run as logged. Save the same session again with other numbers:
   it replaces the first save, it does not add a second run. At the bottom, the *Close week N* card holds
   the Sunday check-in: *Close week N, set week N+1* closes the week with the runs saved so far (a planned
   run not saved counts as missed) and shows the week's record.
5. **Log, Week mode.** (Instead of the Close card.) Switch to Week. Look for: the form is pre-filled with the
   runs already saved, and a note that submitting keeps their start times, treadmill settings and extra runs.
   Fill the rest, answer the three recovery questions (Sunday check-in) and submit. Minutes are counted once.
6. **Settings, Next day.** Tap *Next day* a few times. Look for: the date moves one day each time. On the
   last day of the week, with no check-in sent, *Next day* is refused (**409**): "Send the Sunday check-in
   to close week N first." The date does not change. Send the check-in in Log, then *Next day* works.
   If the next day would make 7 days with no run saved, *Next day* first shows a training-break warning and
   asks *Yes, move to the next day*; after it, Today and Log say PACU rebuilt the plan (R2).
7. **Adapt, Days and Weeks.** Look for: Days shows each session's planned vs run minutes, RPE against the
   target range, pace and saved weather, then the week's record (rule labels only where a rule fired).
   Weeks shows the planned vs run minutes chart and the record cards.
8. **Settings, heat city and usual start time.** Enter a home city and a usual run time, save. Look for:
   heat advice appears on Today and Session detail. Clear the city: heat turns off. Heat needs internet
   (Open-Meteo); a city that cannot be found is refused.

Say if asked: the plan is still decided once per week; daily logging changes only what the engine is
given. Weather is model data for a grid cell and the runner cannot correct it.

## What to look for on every screen

- No red error box and no endless spinner.
- Tab bar with five steps: Predict, Setup, Plan, Week, Adapt (demo branch `mobile-app` only; on
  `mobile-daily-use` the tabs are Today, Plan, Log, Adapt). Gear icon opens Settings.
- Header shows the runner name and the demo-clock date (the date is blank until a plan exists).
- If the server is off: "Can't reach the PACU server at <address>" with Retry and Open settings.
- If an entry is invalid, the message is the engine's own and nothing is saved.

## If something breaks on the day

1. Phone cannot reach the server: Test connection in Settings; check the address with `ipconfig`; check
   the hotspot is still on and the phone is on it; check the firewall rule for Python (port 8000, private
   network). If the server was started with `--host 192.168.137.1` and the hotspot was off at that moment,
   restart it with the hotspot on.
2. Expo Go cannot load the bundle: check the QR address is `192.168.137.x` (setup step 3); check the Node
   firewall rule (port 8081); stop and restart `npx expo start`; shake the phone and Reload.
3. Last resort: use the Streamlit fallback.

## Fallback: Streamlit on the laptop

```bash
python -m streamlit run app/streamlit_app.py
```

It opens in the laptop browser and reads the same runner files in `app_data/runners/`, so a runner
made on the phone can be opened there. It is frozen: no new features (D12). It also shows the Heat
Engine advice, which the phone app does not have in phase 1.

## Known limits (say these if asked)

- No login or accounts, and no authentication on the server: it is for a local network only (the
  hotspot). Do not expose port 8000 to the internet, and allow the firewall rules on private networks only.
- Android only, in Expo Go. iOS is not tested. There is no installable APK in phase 1.
- No heat screens in phase 1 (home city, heat advice). The Heat Engine is in the code and in Streamlit.
- Plain styling in phase 1; the mockup look, the weekly-km chart and rule-trace detail come in phase 2.
- The prediction model is trained on a synthetic marathon-only dataset (D3): a method demonstration,
  not a real-world accuracy claim.
- Out of scope (D10, kept in D12): watch or Strava import, retraining on user data, notifications,
  cloud hosting, offline mode.
- Routes (screens) are in `mobile/src/app/` (`(tabs)/index.tsx` Predict, `setup.tsx`, `plan.tsx`,
  `week.tsx`, `adapt.tsx`, and `settings.tsx`). Server routes are in `api/main.py`.
