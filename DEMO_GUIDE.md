# Demo Guide & Example Conversations

Use this playbook to run a smooth, compelling live demo of the **WA Working with Children (WWC) Check AI Voice Assistant**—whether you are speaking live with a microphone or typing into the built-in chat box.

---

## 30-Second Pre-Demo Checklist

1. Launch the app using `./run_demo.sh` (Mac/Linux) or `run_demo.bat` (Windows).
2. Open **http://localhost:8000** in Chrome or Edge.
3. Confirm the top-right status of the **Live Voice & Chat Session** card shows:
   **`45 docs · 419 RAG chunks ready`**.
4. *(Tip for quiet rooms or screen sharing without mic)*: You can click any **suggested prompt chip** or type directly into the bottom chat box during an active call—the agent will still speak its answer aloud and stream live citations on the right panel!

---

## 5-Minute Live Demo Flow (Recommended Script)

Click **"Start Voice Call"** and wait for the assistant's greeting. Then walk through these five scenarios in order—each one highlights a distinct capability of the system.

### Scenario 1 — Eligibility Check (Parent Volunteer at Sports Club)
- **What to say / type:**
  > *"Hi, I'm a parent volunteering as an assistant coach for my son's junior football team in Perth. Do I need a Working with Children Check?"*
- **What happens behind the scenes:**
  Calls `check_wwc_eligibility`, matches **Category 12 (Club, association, or movement)** and **Category 4 (Coaching)**, and checks **Factsheet CRW03 (Parent volunteer exemption)**.
- **What to point out to the audience:**
  - The assistant gives a clear, natural spoken summary of the parent volunteer exemption rules (and conditions, such as not holding a Negative Notice).
  - The **Cited in Call** panel on the right automatically populates with clickable official WA.gov.au PDF links (`CRW03`, `ORG03`, `CAT12`).

### Scenario 2 — Nuanced Edge Case Follow-Up (Overnight Camp)
- **What to say / type:**
  > *"What if I also volunteer to supervise their overnight camp next month?"*
- **What happens behind the scenes:**
  Calls `check_wwc_eligibility(includes_overnight_camp=True)` + Qdrant RAG over `CRW03`, `ORG05`, and `ORG09`.
- **What to point out to the audience:**
  - The agent immediately catches the statutory exception: **Category 15 (Overnight camps) has NO parent volunteer exemption**, so a WWC Check **is** required.
  - Notice how the agent remembers context across turns and cites the exact factsheets (`CRW03`, `ORG05`, `ORG09`) without hallucinating.

### Scenario 3 — Step-by-Step Practical Guidance (Online Renewal & MFA)
- **What to say / type:**
  > *"How do I set up multi-factor authentication on my existing WWC account, or renew my card online?"*
- **What happens behind the scenes:**
  Calls `search_wwc_resources` against the 419 indexed Qdrant chunks.
- **What to point out to the audience:**
  - Pulls exact procedural details directly from **Guide APP16** (*Set up multi-factor authentication on an existing account*) and **Infographic APP12** (*Renew a WWC card online*).

### Scenario 4 — Official Form & Factsheet Finder
- **What to say / type:**
  > *"I recently moved house and changed my legal name. Which official forms do I need to update my details?"*
- **What happens behind the scenes:**
  Calls `find_official_resource` against the full 62-document WA.gov.au catalog.
- **What to point out to the audience:**
  - Identifies **Form APP04** (*Update details, Contact details and child-related work*) and **Form APP05** (*Update details, Change of name, sex, gender*) plus **Factsheet APP02**.
  - Click any card in the **Cited in Call** panel to prove it opens the real official WA.gov.au DOCX/PDF directly.

### Scenario 5 — Escalation & Human Handoff
- **What to say / type:**
  > *"I received a Negative Notice and want to speak to a real person at the WWC Screening Unit."*
- **What happens behind the scenes:**
  Calls `escalate_to_wwc_unit`, logs a structured ticket reference (e.g., `WWC-XXXXXX`) into `data/escalations.jsonl`, and pushes an escalation banner to the Web UI.
- **What to point out to the audience:**
  - The assistant stays within safe boundaries (does not give legal advice), reads out the official phone number (**1800 883 979**), hours (**9:30 am – 3:30 pm AWST Mon–Fri**), and **TIS National (131 450)**.
  - An amber **Escalation Reference Logged** card appears automatically in the right-hand panel.

---

## Bonus Demo Feature: Instant RAG & Resource Explorer (No Call Needed)

Even before starting a voice call (or after ending one), you can showcase the underlying knowledge base directly in the right-hand panel:

1. Click the **Instant RAG Search** tab and search:
   - `parent volunteer overnight camp`
   - `authorised referee identification`
   - `one-off national events exemption`
   - `school crossing service`
   Point out the semantic similarity score, exact document code, page number, and clickable PDF link.
2. Click the **All Resources** tab and filter by `CAT`, `ORG`, or `APP` to show the full 62-resource catalog scraped from WA.gov.au.

---

## Extra Example Questions You Can Try Live

| Topic | Example Question | Expected Document Codes |
|---|---|---|
| **Under-18 Volunteers** | *"My 16-year-old daughter wants to volunteer at a local holiday program. Does she need a WWC Check?"* | `CRW05`, `ORG03` |
| **Grandparent Volunteering** | *"Can a grandparent use the parent volunteer exemption at school?"* | `CRW03` |
| **Private Tutoring** | *"I teach private piano lessons to teenagers at home. Do I need a WWC Check?"* | `CAT04`, `CRW01` |
| **Authorised Referees** | *"What is identification by an authorised referee when applying?"* | `APP09` |
| **Alternative Lodgement** | *"Can I lodge a WWC Check application if I live in a remote area without an Australia Post outlet?"* | `APP07` |
| **Consent Rules** | *"What does informed and ongoing consent mean for a WWC Check?"* | `APP01` |
| **National Events** | *"Our interstate sports team is visiting Perth for a one-off national tournament. Are we exempt?"* | `CRW02`, `ORG03` |
| **Sector Rules** | *"What are the WWC Check obligations for a religious organisation or church youth group?"* | `CAT11`, `ORG09` |

---

## Tips for a Smooth Presentation

- **Interruptions work naturally:** Because the agent uses LiveKit's Turn Detector, you can interrupt it mid-sentence just like a real phone call.
- **Use headphones if possible:** Prevents laptop speaker echo from triggering the microphone while the assistant is speaking.
- **LiveKit Agents Playground backup:** If you also want to show the raw LiveKit telemetry (audio waveforms, room participants, latency), open [agents-playground.livekit.io](https://agents-playground.livekit.io) connected to the same LiveKit Cloud project while the worker is running.
