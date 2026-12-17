const { getEnv, loadJson } = require("./_env");

module.exports = function handler(_req, res) {
  let catalog = [];
  let chunks = [];
  try {
    catalog = loadJson("web/static/data/catalog.json");
    chunks = loadJson("web/static/data/chunks.json");
  } catch {
    // Graceful fallback
  }

  res.status(200).json({
    status: "ok",
    runtime: "vercel-serverless",
    rag_ready: chunks.length > 0,
    indexed_chunks: chunks.length,
    catalog_count: catalog.length,
    core_docs_downloaded: catalog.filter((c) => c.downloaded).length,
    livekit_url: getEnv("LIVEKIT_URL"),
    models: {
      llm: getEnv("LLM_MODEL", "openai/gpt-4.1-mini"),
      stt: getEnv("STT_MODEL", "deepgram/nova-3"),
      tts: `${getEnv("TTS_MODEL", "inworld/inworld-tts-2")} (${getEnv("TTS_VOICE", "Ashley")})`,
    },
  });
};
