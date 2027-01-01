# PACU mobile (Expo, Android)

Phone front end for the PACU API (`api/` at the project root). It fetches, shows and sends; it
computes nothing. Routes live in `src/app/`, shared code in `src/`.

```bash
npm install
npx tsc --noEmit        # type check
npx expo start          # then open in Expo Go on the phone
```

## Heat advice

Choose a Malaysian city during onboarding or in **Settings → Heat advice**. You can also
type a city name. PACU uses one home city per runner and shows run times in Malaysia time.
Pull down on Today or a session to request the latest hourly estimates from Open-Meteo.
PACU calculates WBGT for the planned run time from modelled weather data.
For demo dates outside the forecast API window, the heat card shows the historical replay date.

## Server

Default server address: `http://192.168.137.1:8000` (Windows Mobile Hotspot gateway). Change it in
**Settings → Developer settings**. Start the server from the project root with
`python -m uvicorn api.main:app --host 192.168.137.1 --port 8000` (hotspot on; `--host 0.0.0.0` is the
fallback, see `docs/mobile-demo-checklist.md`).
