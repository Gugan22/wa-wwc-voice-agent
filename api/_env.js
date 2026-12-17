// Zero-dependency helper to load LiveKit config from process.env or .env fallback (for demo deploys).
const fs = require("fs");
const path = require("path");

let cachedDotEnv = null;

function parseDotEnv() {
  if (cachedDotEnv !== null) return cachedDotEnv;
  cachedDotEnv = {};
  try {
    const envPath = path.join(process.cwd(), ".env");
    if (fs.existsSync(envPath)) {
      const content = fs.readFileSync(envPath, "utf8");
      for (const rawLine of content.split(/\r?\n/)) {
        const line = rawLine.trim();
        if (!line || line.startsWith("#")) continue;
        const idx = line.indexOf("=");
        if (idx === -1) continue;
        const key = line.slice(0, idx).trim();
        const val = line.slice(idx + 1).trim().replace(/^['"]|['"]$/g, "");
        if (key) cachedDotEnv[key] = val;
      }
    }
  } catch {
    // Ignore missing .env when Vercel env vars are configured
  }
  return cachedDotEnv;
}

function getEnv(key, fallback = "") {
  if (process.env[key]) return process.env[key];
  const dot = parseDotEnv();
  return dot[key] || fallback;
}

function loadJson(relPath) {
  const fullPath = path.join(process.cwd(), relPath);
  return JSON.parse(fs.readFileSync(fullPath, "utf8"));
}

module.exports = { getEnv, loadJson };
