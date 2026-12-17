# Setup & Startup Guide (Beginner Friendly)

This guide walks you through running the **WA Working with Children Check AI Voice Assistant** on your own computer—no coding experience required.

---

## What You Need Before Starting

1. **A computer** (Mac, Windows, or Linux) with a microphone and speakers (or headphones).
2. **An internet connection** (needed to download official WA.gov.au factsheets and connect to LiveKit Cloud).
3. **Two free tools installed once**:
   - **Git** (to download this project) — [Download Git](https://git-scm.com/downloads)
   - **uv** (automatically installs Python 3.12 and all project libraries for you)

> **Good news:** The demo LiveKit credentials are already included in the `.env` file in this repository, so you do **not** need to sign up for any API keys to try the demo.

---

## Step 1: Install `uv` (One-Time Setup)

Open your **Terminal** (Mac/Linux) or **PowerShell** (Windows) and paste the command for your computer:

- **Mac / Linux:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- **Windows (PowerShell):**
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

Close and reopen Terminal / PowerShell after installation finishes.

---

## Step 2: Download This Project

Run these two commands in Terminal / PowerShell:

```bash
git clone <YOUR_GITHUB_REPO_URL>
cd wa-wwc-voice-agent
```

*(Replace `<YOUR_GITHUB_REPO_URL>` with the URL of this GitHub repository.)*

---

## Step 3: Start the Voice Assistant (One-Command Way)

We included a helper script that automatically installs everything, downloads the official WA Working with Children Check PDFs, builds the local search database, and starts both the voice agent and the website.

- **Mac / Linux:**
  ```bash
  chmod +x run_demo.sh
  ./run_demo.sh
  ```
- **Windows:**
  Double-click **`run_demo.bat`** in File Explorer (or run `.\run_demo.bat` in PowerShell).

The very first run takes about **1–2 minutes** while it downloads the official WA.gov.au factsheets and builds the local search index. Every run after that starts in just a few seconds.

---

## Step 4: Open the Voice Assistant in Your Browser

Once the script says the server is running:

1. Open **Google Chrome**, **Edge**, or **Safari**.
2. Go to: **http://localhost:8000**
3. Click the **"Start Voice Call"** button.
4. When your browser asks for **Microphone permission**, click **Allow**.
5. Wait 1–2 seconds for the assistant to greet you—then start asking questions out loud (or type them in the text box at the bottom)!

---

## Manual Step-by-Step Startup (If You Prefer Running Commands Manually)

If you want to run each step yourself instead of using the helper script:

1. **Install dependencies (first time only):**
   ```bash
   uv sync
   ```
2. **Download the 45 core WA.gov.au WWC Check documents (first time only):**
   ```bash
   uv run python scrape_docs.py
   ```
3. **Build the local Qdrant search database (first time only):**
   ```bash
   uv run python ingest.py
   ```
4. **Open Terminal Window 1 — Start the Voice Agent Worker:**
   ```bash
   uv run python -m voice_agent.main dev
   ```
   Wait until you see `registered worker` in the output.
5. **Open Terminal Window 2 — Start the Web App:**
   ```bash
   uv run python -m web.server
   ```
6. Open **http://localhost:8000** in your browser and click **Start Voice Call**.

---

## How to Stop the App

- In the terminal window(s) where the app is running, press **`Ctrl + C`**.

---

## Troubleshooting

| Problem | Quick Fix |
|---|---|
| **Browser says microphone blocked** | Click the lock/tune icon next to `localhost:8000` in your browser address bar, set **Microphone → Allow**, and refresh the page. You can also type questions in the chat box without a microphone. |
| **Assistant doesn't speak after clicking "Start Voice Call"** | Make sure the voice worker (`voice_agent.main dev`) is running and printed `registered worker`. Also check your computer volume/speakers. |
| **"Address already in use" on port 8000** | Another copy of the web server is already running. Close the other terminal window or change `WEB_PORT=8001` in `.env`. |
| **Want to refresh the WA.gov.au documents later** | Re-run `uv run python scrape_docs.py` followed by `uv run python ingest.py`. |
| **Want to use your own LiveKit account** | Edit `.env` and replace `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` with credentials from [cloud.livekit.io](https://cloud.livekit.io). |
