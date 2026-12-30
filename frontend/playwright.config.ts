import { defineConfig } from "@playwright/test";
import path from "node:path";

const backend = path.resolve(__dirname, "../backend");
const python = path.join(backend, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const database = `e2e-${Date.now()}.db`;

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 60_000,
  // Uses an installed browser; set PW_CHANNEL=chromium after `npx playwright install` elsewhere.
  use: { baseURL: "http://127.0.0.1:3100", channel: process.env.PW_CHANNEL || "msedge" },
  webServer: [
    {
      command: `"${python}" -m alembic upgrade head && "${python}" -m app.seed && "${python}" -m uvicorn app.main:app --port 8100`,
      cwd: backend,
      env: { FINEDGE_ENV: "test", FINEDGE_TEST_MAIL_DIR: path.resolve(__dirname, "test-results/mail"), FINEDGE_DATABASE_URL: `sqlite:///./${database}` },
      url: "http://127.0.0.1:8100/health",
      timeout: 120_000,
    },
    {
      command: "npx next build && npx next start -p 3100",
      env: { BACKEND_URL: "http://127.0.0.1:8100" },
      url: "http://127.0.0.1:3100/login",
      timeout: 240_000,
    },
  ],
});
