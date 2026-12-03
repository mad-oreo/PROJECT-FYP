# PACU mobile (Expo, Android)

Phone front end for the PACU API (`api/` at the project root). It fetches, shows and sends; it
computes nothing. Routes live in `src/app/`, shared code in `src/`.

```bash
npm install
npx tsc --noEmit        # type check
npx expo start          # then open in Expo Go on the phone
```

Default server address: `http://192.168.137.1:8000` (Windows Mobile Hotspot gateway). Change it in
Settings. Start the server from the project root:
`python -m uvicorn api.main:app --host 192.168.137.1 --port 8000` (hotspot on; `--host 0.0.0.0` is the
fallback, see `docs/mobile-demo-checklist.md`).
