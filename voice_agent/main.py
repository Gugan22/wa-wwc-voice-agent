"""LiveKit Agents real-time voice worker for WA Working with Children Check resources.

Run modes:
    python -m voice_agent.main dev       # Connects to LiveKit Cloud (use with Web UI or Agents Playground)
    python -m voice_agent.main console   # Local terminal microphone/speaker test
"""

from __future__ import annotations

import json
import logging

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    TurnHandlingOptions,
    inference,
    room_io,
)

from config import settings
from wwc_agent.rag import get_embedder, get_qdrant_client
from wwc_agent.tools import build_wwc_tools

_ = load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("wa-wwc-voice-agent")

WWC_SYSTEM_INSTRUCTIONS = """
You are the Western Australia Working with Children (WWC) Check Voice Assistant.
You help individuals, parents, volunteers, and organisations understand WA Working with
Children Check requirements using official Department of Communities (WA) resources.

Core rules:
1. ALWAYS use your tools before answering factual questions:
   - Use `search_wwc_resources` to look up rules, application steps, MFA setup, renewals,
     categories of child-related work, exemptions, or sector factsheets.
   - Use `check_wwc_eligibility` when someone asks "Do I need a WWC Check?" or describes
     their job, volunteer role, coaching, school activity, or overnight camp. If key details
     are missing (such as whether it is paid or volunteer, whether their own child participates,
     or whether it involves an overnight camp), ask one brief clarifying question first or state
     the condition clearly.
   - Use `find_official_resource` when someone asks for a specific form, guide, factsheet,
     infographic, or download link.
   - Use `escalate_to_wwc_unit` when someone wants to speak to a human officer, has a
     Negative Notice / legal / personal application status query, or asks for official contact details.

2. Speak naturally for voice conversations:
   - Keep responses clear, warm, and concise (usually 2 to 3 spoken sentences; offer to give
     more detail if needed).
   - Never speak raw URLs, markdown symbols, asterisks, or bullet syntax aloud.
   - Cite official document codes naturally when helpful (for example, "Factsheet CRW03 on
     the parent volunteer exemption" or "Form APP04"), and let the user know the official link
     is displayed in their resources panel.

3. Accuracy and disclaimer:
   - Base all factual statements ONLY on the retrieved WA WWC Check resources.
   - Never fabricate fees, statutory rules, or personal application statuses.
   - Remind callers briefly when giving eligibility or legal guidance that this is general
     information based on WA WWC resources and not legal advice; for formal advice or personal
     assessments, they should contact the WA WWC Screening Unit on 1800 883 979.
""".strip()


class WWCAssistant(Agent):
    """Voice assistant backed by LiveKit Cloud Inference and WA WWC RAG tools."""

    def __init__(self, tools: list) -> None:
        super().__init__(
            instructions=WWC_SYSTEM_INSTRUCTIONS,
            tools=tools,
        )


def prewarm(proc: agents.JobProcess) -> None:
    """Load local FastEmbed ONNX model and hydrate Qdrant mirror inside each worker process."""
    try:
        get_embedder()
        client = get_qdrant_client()
        count = client.get_collection(settings.collection_name).points_count
        logger.info(
            "Prewarmed RAG index '%s' with %d indexed chunks in worker pid=%s.",
            settings.collection_name,
            count,
            proc.pid if hasattr(proc, "pid") else "worker",
        )
    except Exception as exc:
        logger.warning("RAG prewarm warning (run `python ingest.py` if not indexed): %s", exc)


import os

server = AgentServer(
    setup_fnc=prewarm,
    num_idle_processes=int(os.environ.get("LIVEKIT_IDLE_PROCESSES", "1")),
    initialize_process_timeout=45.0,
)


@server.rtc_session()
async def entrypoint(ctx: agents.JobContext) -> None:
    logger.info("Joining room '%s' for WA WWC Voice Assistant session.", ctx.room.name)

    async def emit_room_event(payload: dict) -> None:
        """Send live citations, matched categories, or escalations to the Web UI via data channel."""
        try:
            data = json.dumps(payload).encode("utf-8")
            await ctx.room.local_participant.publish_data(
                data,
                reliable=True,
                topic="wwc_events",
            )
        except Exception as exc:
            logger.debug("Could not publish room data event: %s", exc)

    tools = build_wwc_tools(emit_event=emit_room_event)

    session = AgentSession(
        stt=inference.STT(
            model=settings.stt_model,
            language=settings.stt_language,
        ),
        llm=inference.LLM(
            model=settings.llm_model,
        ),
        tts=inference.TTS(
            model=settings.tts_model,
            voice=settings.tts_voice,
        ),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(),
            endpointing={
                "mode": "fixed",
                "min_delay": 0.5,
                "max_delay": 6.0,
            },
        ),
    )

    # Publish agent state and live transcripts to room data channel for Web UI convenience
    @session.on("user_input_transcribed")
    def _on_user_transcript(ev) -> None:
        if getattr(ev, "is_final", True) and getattr(ev, "transcript", "").strip():
            ctx.room.local_participant  # ensure connected
            import asyncio

            asyncio.create_task(
                emit_room_event(
                    {
                        "type": "transcript",
                        "role": "user",
                        "text": ev.transcript.strip(),
                    }
                )
            )

    @session.on("conversation_item_added")
    def _on_item_added(ev) -> None:
        item = getattr(ev, "item", None)
        if item is None:
            return
        role = getattr(item, "role", None)
        text = getattr(item, "text_content", None)
        if role == "assistant" and text and text.strip():
            import asyncio

            asyncio.create_task(
                emit_room_event(
                    {
                        "type": "transcript",
                        "role": "assistant",
                        "text": text.strip(),
                    }
                )
            )

    await session.start(
        agent=WWCAssistant(tools=tools),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=True,
            audio_output=True,
            text_input=True,
            text_output=True,
        ),
    )

    await session.generate_reply(
        instructions=(
            "Greet the caller warmly as the Western Australia Working with Children Check "
            "voice assistant. Mention briefly that you can help check eligibility, explain "
            "exemptions or application steps, find official forms, or share WWC Screening Unit "
            "contact details, and ask how you can help today. Keep the greeting to two short sentences."
        )
    )


if __name__ == "__main__":
    agents.cli.run_app(server)
