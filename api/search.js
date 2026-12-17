const { loadJson } = require("./_env");

const STOPWORDS = new Set([
  "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
  "have", "has", "does", "what", "when", "where", "who", "how", "can", "you",
  "your", "about", "into", "need", "needs", "check", "wwc",
]);

module.exports = function handler(req, res) {
  const q = String((req.query && req.query.q) || "").trim();
  const topK = Math.min(Math.max(parseInt((req.query && req.query.top_k) || "5", 10) || 5, 1), 10);

  if (q.length < 2) {
    res.status(400).json({ detail: "Query 'q' must be at least 2 characters." });
    return;
  }

  const chunks = loadJson("web/static/data/chunks.json");
  const qLower = q.toLowerCase();
  const rawTokens = qLower.split(/[^a-z0-9]+/).filter((t) => t.length > 1);
  const tokens = rawTokens.filter((t) => !STOPWORDS.has(t));
  const activeTokens = tokens.length ? tokens : rawTokens;

  const scored = [];
  for (const chunk of chunks) {
    const code = (chunk.code || "").toLowerCase();
    const title = (chunk.title || "").toLowerCase();
    const section = (chunk.section || "").toLowerCase();
    const excerpt = (chunk.excerpt || "").toLowerCase();

    let rawScore = 0;
    if (excerpt.includes(qLower)) rawScore += 8;
    if (title.includes(qLower)) rawScore += 10;

    let matchedTerms = 0;
    for (const tok of activeTokens) {
      let termHit = false;
      if (code && code === tok) {
        rawScore += 12;
        termHit = true;
      }
      if (title.includes(tok)) {
        rawScore += 4;
        termHit = true;
      }
      if (section.includes(tok)) {
        rawScore += 2;
        termHit = true;
      }
      if (excerpt.includes(tok)) {
        rawScore += 2.5;
        termHit = true;
      }
      if (termHit) matchedTerms += 1;
    }

    if (rawScore > 0) {
      const coverage = activeTokens.length ? matchedTerms / activeTokens.length : 1;
      const normalized = Math.min(0.98, Number(((rawScore / (rawScore + 10)) * (0.55 + 0.45 * coverage)).toFixed(4)));
      scored.push({ ...chunk, score: normalized, _raw: rawScore });
    }
  }

  scored.sort((a, b) => b._raw - a._raw);
  const results = scored.slice(0, topK).map(({ _raw, ...rest }) => rest);

  res.status(200).json({ query: q, results });
};
