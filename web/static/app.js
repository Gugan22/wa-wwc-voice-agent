/* Browser LiveKit WebRTC client + Live Citations + Instant RAG Explorer */

(() => {
  const connectBtn = document.getElementById("connect-btn");
  const disconnectBtn = document.getElementById("disconnect-btn");
  const muteBtn = document.getElementById("mute-btn");
  const statusBadge = document.getElementById("connection-status");
  const statusLabel = document.getElementById("connection-label");
  const voiceOrb = document.getElementById("voice-orb");
  const voiceStatusText = document.getElementById("voice-status-text");
  const indexMeta = document.getElementById("index-meta");
  const catalogMeta = document.getElementById("catalog-meta");
  const transcriptBox = document.getElementById("transcript-box");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const chatSendBtn = document.getElementById("chat-send-btn");
  const citationsList = document.getElementById("citations-list");
  const escalationSlot = document.getElementById("escalation-slot");
  const ragSearchForm = document.getElementById("rag-search-form");
  const ragSearchInput = document.getElementById("rag-search-input");
  const ragResults = document.getElementById("rag-results");
  const catalogFilter = document.getElementById("catalog-filter");
  const catalogList = document.getElementById("catalog-list");
  const audioContainer = document.getElementById("audio-container");

  let room = null;
  let micMuted = false;
  let allCatalogResources = [];
  let hasMessages = false;

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str == null ? "" : String(str);
    return div.innerHTML;
  }

  function setStatus(state, label) {
    statusBadge.classList.remove("connected", "error");
    if (state === "connected") statusBadge.classList.add("connected");
    if (state === "error") statusBadge.classList.add("error");
    statusLabel.textContent = label;
  }

  function setOrbState(mode, heading) {
    voiceOrb.classList.remove("listening", "speaking");
    if (mode === "listening") voiceOrb.classList.add("listening");
    if (mode === "speaking") voiceOrb.classList.add("speaking");
    if (heading) voiceStatusText.textContent = heading;
  }

  function appendMessage(role, text) {
    if (!hasMessages) {
      transcriptBox.innerHTML = "";
      hasMessages = true;
    }
    const el = document.createElement("div");
    el.className = `msg ${role}`;
    const roleLabel =
      role === "user" ? "You" : role === "assistant" ? "WA WWC Assistant" : "Session";
    el.innerHTML = `<span class="msg-role">${roleLabel}</span>${escapeHtml(text)}`;
    transcriptBox.appendChild(el);
    transcriptBox.scrollTop = transcriptBox.scrollHeight;
  }

  function renderCitations(citations, subtitle) {
    if (!citations || citations.length === 0) return;
    citationsList.innerHTML = "";
    if (subtitle) {
      const heading = document.createElement("p");
      heading.className = "panel-meta";
      heading.style.margin = "0 0 0.25rem";
      heading.textContent = subtitle;
      citationsList.appendChild(heading);
    }

    citations.forEach((doc) => {
      const card = document.createElement("article");
      card.className = "doc-card";
      const code = doc.code ? `<span class="doc-code">${escapeHtml(doc.code)}</span>` : "";
      const rightMeta = doc.score
        ? `<span class="doc-score">Match ${(doc.score * 100).toFixed(0)}%</span>`
        : doc.file_type
        ? `<span class="doc-score">${escapeHtml(doc.file_type)}</span>`
        : "";
      const pageSuffix = doc.page ? ` · Page ${doc.page}` : "";
      card.innerHTML = `
        <div class="doc-card-top">${code}${rightMeta}</div>
        <h3 class="doc-title">
          <a href="${escapeHtml(doc.url)}" target="_blank" rel="noopener noreferrer">
            ${escapeHtml(doc.title)} ↗
          </a>
        </h3>
        <p class="doc-section">${escapeHtml(doc.section || "WA WWC Resource")}${pageSuffix}</p>
      `;
      citationsList.appendChild(card);
    });

    activateTab("citations-pane");
  }

  function renderEscalation(ticket, contacts) {
    escalationSlot.innerHTML = `
      <div class="escalation-banner">
        <strong>Escalation Reference Logged: ${escapeHtml(ticket.ticket_id)}</strong><br />
        Reason: ${escapeHtml(ticket.reason)}<br />
        Call the WA WWC Screening Unit on <strong>${escapeHtml(contacts.phone)}</strong>
        (${escapeHtml(contacts.hours)}) or email
        <a href="mailto:${escapeHtml(contacts.email)}">${escapeHtml(contacts.email)}</a>.
      </div>
    `;
    activateTab("citations-pane");
  }

  function activateTab(paneId) {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const active = btn.dataset.tab === paneId;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-pane").forEach((pane) => {
      pane.classList.toggle("active", pane.id === paneId);
    });
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.tab));
  });

  async function loadInitialMetadata() {
    try {
      const [healthRes, catalogRes] = await Promise.all([
        fetch("/api/health"),
        fetch("/api/catalog"),
      ]);
      if (healthRes.ok) {
        const h = await healthRes.json();
        indexMeta.textContent = h.rag_ready
          ? `${h.core_docs_downloaded} docs · ${h.indexed_chunks} RAG chunks ready`
          : "RAG index not built yet";
      }
      if (catalogRes.ok) {
        const c = await catalogRes.json();
        allCatalogResources = c.resources || [];
        catalogMeta.textContent = `${c.count} WA WWC resources`;
        renderCatalog(allCatalogResources);
      }
    } catch (err) {
      indexMeta.textContent = "Backend unreachable";
      console.error(err);
    }
  }

  function renderCatalog(items) {
    if (!items.length) {
      catalogList.innerHTML = `<p class="empty-state">No matching WA WWC resources found.</p>`;
      return;
    }
    catalogList.innerHTML = items
      .map((item) => {
        const code = item.code ? `<span class="doc-code">${escapeHtml(item.code)}</span>` : "";
        const indexedTag = item.downloaded ? "Indexed in RAG" : "Catalog link";
        return `
          <article class="doc-card">
            <div class="doc-card-top">
              ${code}
              <span class="doc-score">${escapeHtml((item.file_type || "").toUpperCase())} · ${indexedTag}</span>
            </div>
            <h3 class="doc-title">
              <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(item.title)} ↗
              </a>
            </h3>
            <p class="doc-section">${escapeHtml(item.section)}</p>
          </article>
        `;
      })
      .join("");
  }

  catalogFilter.addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    if (!q) {
      renderCatalog(allCatalogResources);
      return;
    }
    const filtered = allCatalogResources.filter(
      (item) =>
        (item.code || "").toLowerCase().includes(q) ||
        (item.title || "").toLowerCase().includes(q) ||
        (item.section || "").toLowerCase().includes(q)
    );
    renderCatalog(filtered);
  });

  async function runRagSearch(query) {
    ragSearchInput.value = query;
    activateTab("search-pane");
    ragResults.innerHTML = `<p class="empty-state">Searching Qdrant index…</p>`;
    try {
      const res = await fetch(`/api/search?q=${encodeURIComponent(query)}&top_k=5`);
      if (!res.ok) throw new Error(`Search failed (${res.status})`);
      const data = await res.json();
      if (!data.results.length) {
        ragResults.innerHTML = `<p class="empty-state">No matching passages found.</p>`;
        return;
      }
      ragResults.innerHTML = data.results
        .map(
          (r) => `
          <article class="doc-card">
            <div class="doc-card-top">
              ${r.code ? `<span class="doc-code">${escapeHtml(r.code)}</span>` : ""}
              <span class="doc-score">Score ${(r.score * 100).toFixed(0)}% · p.${r.page}</span>
            </div>
            <h3 class="doc-title">
              <a href="${escapeHtml(r.url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHtml(r.title)} ↗
              </a>
            </h3>
            <p class="doc-section">${escapeHtml(r.section)}</p>
            <p class="doc-excerpt">${escapeHtml(r.excerpt)}</p>
          </article>
        `
        )
        .join("");
    } catch (err) {
      ragResults.innerHTML = `<p class="empty-state">Error running search: ${escapeHtml(err.message)}</p>`;
    }
  }

  ragSearchForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = ragSearchInput.value.trim();
    if (q) runRagSearch(q);
  });

  async function startCall() {
    if (!window.LivekitClient) {
      setStatus("error", "LiveKit SDK failed to load");
      appendMessage("system", "LiveKit client library could not be loaded from CDN.");
      return;
    }

    connectBtn.disabled = true;
    setStatus("connecting", "Connecting to LiveKit…");
    setOrbState("idle", "Requesting room token and joining LiveKit Cloud…");

    try {
      const tokenResp = await fetch("/api/token", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ participant_name: "WA WWC Caller" }),
      });
      if (!tokenResp.ok) {
        throw new Error(`Token request failed (${tokenResp.status})`);
      }
      const { url, token, room: roomName } = await tokenResp.json();

      const { Room, RoomEvent, Track } = window.LivekitClient;
      room = new Room({
        adaptiveStream: true,
        dynacast: true,
      });

      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === Track.Kind.Audio) {
          const audioEl = track.attach();
          audioEl.autoplay = true;
          audioContainer.appendChild(audioEl);
          setOrbState("listening", "Connected — Listening for your question");
        }
      });

      room.on(RoomEvent.TrackUnsubscribed, (track) => {
        track.detach().forEach((el) => el.remove());
      });

      room.on(RoomEvent.ActiveSpeakersChanged, (speakers) => {
        const agentSpeaking = speakers.some(
          (p) => room && p.identity !== room.localParticipant.identity
        );
        if (agentSpeaking) {
          setOrbState("speaking", "Assistant is speaking…");
        } else if (room) {
          setOrbState("listening", micMuted ? "Microphone muted (text chat active)" : "Listening — Go ahead and ask a question");
        }
      });

      room.on(RoomEvent.DataReceived, (payload, _participant, _kind, topic) => {
        if (topic !== "wwc_events") return;
        try {
          const msg = JSON.parse(new TextDecoder().decode(payload));
          if (msg.type === "transcript" && msg.text) {
            appendMessage(msg.role === "user" ? "user" : "assistant", msg.text);
          } else if (msg.type === "tool_result" && msg.citations) {
            renderCitations(
              msg.citations,
              `Tool: ${msg.tool}${msg.query ? ` ("${msg.query}")` : ""}`
            );
          } else if (msg.type === "escalation" && msg.ticket) {
            renderEscalation(msg.ticket, msg.contacts);
          }
        } catch (err) {
          console.debug("Could not parse room event", err);
        }
      });

      room.on(RoomEvent.Disconnected, () => {
        cleanupSession("Call ended. Press 'Start Voice Call' to reconnect.");
      });

      await room.connect(url, token);

      // Enable microphone (gracefully allow text-only mode if browser has no mic permission)
      try {
        await room.localParticipant.setMicrophoneEnabled(true);
        micMuted = false;
      } catch (micErr) {
        micMuted = true;
        appendMessage(
          "system",
          "Microphone permission unavailable — connected in text + speaker mode. You can type questions below."
        );
      }

      setStatus("connected", `Connected · ${roomName}`);
      setOrbState("listening", "Connected — Waiting for assistant greeting…");
      connectBtn.hidden = true;
      disconnectBtn.hidden = false;
      muteBtn.disabled = false;
      muteBtn.textContent = micMuted ? "Unmute Mic" : "Mute Mic";
      muteBtn.classList.toggle("muted", micMuted);
      chatInput.disabled = false;
      chatInput.placeholder = "Type a question to send to the live voice agent…";
      chatSendBtn.disabled = false;

      appendMessage("system", `Joined LiveKit room ${roomName}. Make sure the Python voice worker is running.`);
    } catch (err) {
      console.error(err);
      setStatus("error", "Connection failed");
      setOrbState("idle", "Could not connect to LiveKit Cloud");
      appendMessage("system", `Connection error: ${err.message}`);
      connectBtn.disabled = false;
    }
  }

  function cleanupSession(message) {
    audioContainer.innerHTML = "";
    room = null;
    micMuted = false;
    setStatus("idle", "Ready to connect");
    setOrbState("idle", message || 'Press "Start Voice Call" to speak with the WA WWC Assistant');
    connectBtn.hidden = false;
    connectBtn.disabled = false;
    disconnectBtn.hidden = true;
    muteBtn.disabled = true;
    muteBtn.textContent = "Mute Mic";
    muteBtn.classList.remove("muted");
    chatInput.disabled = true;
    chatInput.placeholder = "Connect first to send text messages to the live agent…";
    chatSendBtn.disabled = true;
  }

  async function endCall() {
    if (room) {
      await room.disconnect();
    }
    cleanupSession();
  }

  async function toggleMute() {
    if (!room) return;
    micMuted = !micMuted;
    try {
      await room.localParticipant.setMicrophoneEnabled(!micMuted);
      muteBtn.textContent = micMuted ? "Unmute Mic" : "Mute Mic";
      muteBtn.classList.toggle("muted", micMuted);
      setOrbState(
        "listening",
        micMuted ? "Microphone muted (text chat active)" : "Listening — Go ahead and ask a question"
      );
    } catch (err) {
      appendMessage("system", `Microphone toggle failed: ${err.message}`);
    }
  }

  async function sendTextToAgent(text) {
    if (!room || !text.trim()) return;
    const clean = text.trim();
    appendMessage("user", clean);
    try {
      await room.localParticipant.sendText(clean, { topic: "lk.chat" });
    } catch (err) {
      appendMessage("system", `Failed to send text to agent: ${err.message}`);
    }
  }

  connectBtn.addEventListener("click", startCall);
  disconnectBtn.addEventListener("click", endCall);
  muteBtn.addEventListener("click", toggleMute);

  chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = chatInput.value.trim();
    if (!text) return;
    chatInput.value = "";
    await sendTextToAgent(text);
  });

  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", async () => {
      const prompt = chip.dataset.prompt;
      if (!prompt) return;
      if (room) {
        await sendTextToAgent(prompt);
      } else {
        await runRagSearch(prompt);
      }
    });
  });

  loadInitialMetadata();
})();
