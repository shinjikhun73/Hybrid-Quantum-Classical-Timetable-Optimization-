# Quantum Scheduler

Hybrid quantum-classical timetable optimization dashboard (React + Vite).

## Environment setup

Copy the example environment file before running the app:

```powershell
Copy-Item .env.example .env
npm run dev
```

- `VITE_API_BASE_URL` FastAPI base URL (default: `http://localhost:8000`)
- `VITE_USE_MOCK` Set to `true` for demonstration data or `false` for the FastAPI backend
- `FIGMA_PUBLIC_URL` Optional public deployment base URL
- `FIGMA_DEV_SERVER_HOST` Vite development/preview server host (default: `0.0.0.0`)
- `PORT` Vite development/preview server port (default: `8443`)
