// Zero-dependency LiveKit HS256 JWT token generator for Vercel Serverless Functions.
const crypto = require("crypto");
const { getEnv } = require("./_env");

function base64url(input) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(input, "utf8");
  return buf.toString("base64").replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_");
}

function signLiveKitJwt({ apiKey, apiSecret, identity, name, roomName, ttlSeconds = 3600 }) {
  const now = Math.floor(Date.now() / 1000);
  const header = { alg: "HS256", typ: "JWT" };
  const payload = {
    iss: apiKey,
    sub: identity,
    name,
    nbf: now,
    exp: now + ttlSeconds,
    jti: identity,
    video: {
      roomJoin: true,
      room: roomName,
      canPublish: true,
      canSubscribe: true,
      canPublishData: true,
    },
  };

  const encodedHeader = base64url(JSON.stringify(header));
  const encodedPayload = base64url(JSON.stringify(payload));
  const signingInput = `${encodedHeader}.${encodedPayload}`;
  const signature = crypto
    .createHmac("sha256", apiSecret)
    .update(signingInput)
    .digest();

  return `${signingInput}.${base64url(signature)}`;
}

module.exports = function handler(req, res) {
  if (req.method !== "POST") {
    res.status(405).json({ detail: "Method not allowed" });
    return;
  }

  const livekitUrl = getEnv("LIVEKIT_URL");
  const apiKey = getEnv("LIVEKIT_API_KEY");
  const apiSecret = getEnv("LIVEKIT_API_SECRET");

  if (!livekitUrl || !apiKey || !apiSecret) {
    res.status(500).json({
      detail: "Missing LIVEKIT_URL, LIVEKIT_API_KEY, or LIVEKIT_API_SECRET environment variables.",
    });
    return;
  }

  const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
  const participantName = String(body.participant_name || "WA Caller").trim().slice(0, 60) || "WA Caller";
  const roomName =
    String(body.room_name || "").trim() ||
    `wa-wwc-${crypto.randomBytes(4).toString("hex")}`;
  const identity = `caller-${crypto.randomBytes(3).toString("hex")}`;

  const token = signLiveKitJwt({
    apiKey,
    apiSecret,
    identity,
    name: participantName,
    roomName,
  });

  res.status(200).json({
    url: livekitUrl,
    token,
    room: roomName,
    identity,
  });
};
