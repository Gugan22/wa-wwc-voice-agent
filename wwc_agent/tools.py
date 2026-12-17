"""LiveKit @function_tool definitions for the WA Working with Children Check Voice Agent."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Awaitable

from livekit.agents import RunContext, function_tool

from config import settings
from wwc_agent.knowledge import (
    WWC_UNIT_CONTACTS,
    find_catalog_entries,
    match_categories,
)
from wwc_agent.rag import format_retrieved_context, retrieve

logger = logging.getLogger("wa-wwc-tools")

EventEmitter = Callable[[dict], Awaitable[None]]


def _dedupe_citations(chunks: list[dict]) -> list[dict]:
    seen: set[str] = set()
    citations: list[dict] = []
    for c in chunks:
        url = c.get("url", "")
        if url in seen:
            continue
        seen.add(url)
        citations.append(
            {
                "code": c.get("doc_code", ""),
                "title": c.get("doc_title", "WA WWC Document"),
                "section": c.get("section", ""),
                "page": c.get("page", 1),
                "url": url,
                "score": c.get("score", 0.0),
            }
        )
    return citations


def build_wwc_tools(emit_event: EventEmitter | None = None) -> list:
    """Create the toolset bound to an optional room event emitter for live UI updates."""

    async def _emit(payload: dict) -> None:
        if emit_event is not None:
            try:
                await emit_event(payload)
            except Exception as exc:
                logger.debug("Event emit skipped: %s", exc)

    @function_tool()
    async def search_wwc_resources(
        context: RunContext,
        query: str,
        doc_code: str = "",
    ) -> str:
        """Search Western Australia Working with Children (WWC) Check factsheets, guides, and forms using semantic RAG.

        Use this tool for any factual question about WA WWC Checks: applying, renewing, MFA setup,
        updating details, consent, authorised referees, categories of child-related work (CAT01-CAT18),
        exemptions (CRW02-CRW04), or sector obligations (sport, education, health, religious, tourism, etc.).

        Args:
            query: Clear search query describing what to look up in the WA WWC resources.
            doc_code: Optional specific document code filter such as APP01, CAT04, CRW03, or ORG05. Leave empty for broad search.
        """
        logger.info("Tool search_wwc_resources(query=%r, doc_code=%r)", query, doc_code)
        chunks = await asyncio.to_thread(
            retrieve,
            query,
            5,
            None,
            doc_code.strip() or None,
        )
        # Fallback to unfiltered search if a specific doc_code had no hits
        if not chunks and doc_code.strip():
            chunks = await asyncio.to_thread(retrieve, query, 5, None, None)

        citations = _dedupe_citations(chunks)
        await _emit(
            {
                "type": "tool_result",
                "tool": "search_wwc_resources",
                "query": query,
                "citations": citations,
            }
        )
        return format_retrieved_context(chunks)

    @function_tool()
    async def check_wwc_eligibility(
        context: RunContext,
        role_description: str,
        is_volunteer: bool = False,
        is_parent_of_child_involved: bool = False,
        includes_overnight_camp: bool = False,
        is_under_18: bool = False,
        is_one_off_national_event: bool = False,
    ) -> str:
        """Evaluate whether a person likely needs a WA Working with Children Check and identify applicable categories or exemptions.

        Use this tool when a caller asks 'Do I need a WWC Check?' or describes their job,
        volunteer role, coaching, school activity, overnight camp, or event participation in WA.

        Args:
            role_description: Plain description of the person's work, duties, or volunteer activity involving children.
            is_volunteer: True if the role is unpaid volunteer work.
            is_parent_of_child_involved: True if the person is a parent volunteering in an activity where their own child is participating.
            includes_overnight_camp: True if the role involves an overnight camp (Category 15 — parent volunteer exemption does not apply).
            is_under_18: True if the person is under 18 years old.
            is_one_off_national_event: True if this is a one-off national event or national tour.
        """
        logger.info("Tool check_wwc_eligibility(role=%r)", role_description)
        matched_cats = match_categories(role_description)

        # Pull grounding snippets from official WA WWC factsheets
        rag_queries = [f"who needs a working with children check {role_description}"]
        if is_parent_of_child_involved and is_volunteer:
            rag_queries.append("parent volunteer exemption overnight camp CRW03")
        if is_one_off_national_event:
            rag_queries.append("one-off national events and national tours exemption CRW02")
        if is_under_18 and is_volunteer:
            rag_queries.append("child volunteer under 18 exemption CRW05")

        retrieved_chunks: list[dict] = []
        for q in rag_queries:
            hits = await asyncio.to_thread(retrieve, q, 3, None, None)
            retrieved_chunks.extend(hits)

        # Deduplicate chunks by text
        unique_chunks: list[dict] = []
        seen_keys: set[tuple] = set()
        for c in retrieved_chunks:
            key = (c.get("doc_code"), c.get("page"), c.get("chunk_index"))
            if key not in seen_keys:
                seen_keys.add(key)
                unique_chunks.append(c)

        assessment_lines = [
            "=== PRELIMINARY WA WWC ELIGIBILITY ASSESSMENT ===",
            f"Role described: {role_description}",
        ]

        if matched_cats:
            cat_summary = ", ".join(
                f"Category {c['number']} ({c['code']}: {c['name']})" for c in matched_cats
            )
            assessment_lines.append(f"Likely child-related work categories: {cat_summary}")
        else:
            assessment_lines.append(
                "No automatic keyword match to a specific category — review the 18 categories in CRW01 "
                "and confirm whether the usual duties involve contact with children."
            )

        exemption_notes: list[str] = []
        if is_under_18 and is_volunteer:
            exemption_notes.append(
                "Child volunteer exemption may apply: volunteers under 18 are generally exempt from "
                "needing a WWC Check (unless subject to a Negative Notice/Interim Negative Notice)."
            )
        if is_volunteer and is_parent_of_child_involved:
            if includes_overnight_camp:
                exemption_notes.append(
                    "IMPORTANT: The parent volunteer exemption (Factsheet CRW03) does NOT apply to "
                    "overnight camps (Category 15) or to anyone with a Negative Notice or Interim Negative Notice."
                )
            else:
                exemption_notes.append(
                    "The parent volunteer exemption (Factsheet CRW03) may apply if you are a parent "
                    "volunteering in connection with an activity your own child ordinarily participates in, "
                    "provided it is NOT an overnight camp, childcare service, or restricted category, "
                    "and you do not hold a Negative Notice or Interim Negative Notice."
                )
        if is_one_off_national_event:
            exemption_notes.append(
                "Check Factsheet CRW02 (One-off national events and national tours) for specific exemption conditions."
            )

        if exemption_notes:
            assessment_lines.append("Exemption considerations:")
            for note in exemption_notes:
                assessment_lines.append(f"- {note}")

        assessment_lines.append(f"Disclaimer: {WWC_UNIT_CONTACTS['disclaimer']}")
        assessment_lines.append("\n=== OFFICIAL WA WWC GROUNDING EXCERPTS ===")
        assessment_lines.append(format_retrieved_context(unique_chunks[:5]))

        citations = _dedupe_citations(unique_chunks[:5])
        await _emit(
            {
                "type": "tool_result",
                "tool": "check_wwc_eligibility",
                "role": role_description,
                "matched_categories": matched_cats,
                "citations": citations,
            }
        )
        return "\n".join(assessment_lines)

    @function_tool()
    async def find_official_resource(
        context: RunContext,
        topic_or_code: str,
    ) -> str:
        """Find official WA Working with Children Check forms, factsheets, guides, or infographics by code or topic.

        Use this tool when the user asks for a specific form (e.g., APP04, APP05), guide (APP06, APP15, APP16),
        infographic (APP08, APP12, CRW01, CRW05), sector factsheet (ORG03-ORG15), or download link.

        Args:
            topic_or_code: Document code (like 'APP04', 'CRW03', 'ORG05') or topic keywords (like 'renew card', 'sport', 'change of name', 'MFA').
        """
        logger.info("Tool find_official_resource(topic_or_code=%r)", topic_or_code)
        matches = find_catalog_entries(topic_or_code, limit=5)

        if not matches:
            return (
                f"No exact document matched '{topic_or_code}'. You can browse all official resources at "
                f"{WWC_UNIT_CONTACTS['resources_url']}."
            )

        await _emit(
            {
                "type": "tool_result",
                "tool": "find_official_resource",
                "query": topic_or_code,
                "citations": [
                    {
                        "code": m.get("code", ""),
                        "title": m["title"],
                        "section": m["section"],
                        "url": m["url"],
                        "file_type": m["file_type"].upper(),
                    }
                    for m in matches
                ],
            }
        )

        lines = [f"Matching official WA WWC Check resources for '{topic_or_code}':"]
        for m in matches:
            code_prefix = f"[{m['code']}] " if m.get("code") else ""
            lines.append(
                f"- {code_prefix}{m['title']} ({m['file_type'].upper()}, Section: {m['section']}) — {m['url']}"
            )
        return "\n".join(lines)

    @function_tool()
    async def escalate_to_wwc_unit(
        context: RunContext,
        reason: str,
        caller_name: str = "",
        contact_info: str = "",
        summary: str = "",
    ) -> str:
        """Log an escalation request and provide official WA WWC Screening Unit contact details for human assistance.

        Use this tool when the caller wants to speak to a human officer, has a complex legal or
        Negative Notice matter, needs to check a real personal application status, or requests a formal inquiry.

        Args:
            reason: Why the caller needs human assistance from the WA WWC Screening Unit.
            caller_name: Optional name of the caller if they shared it.
            contact_info: Optional phone or email if the caller shared it.
            summary: Brief summary of the caller's question so an officer has context.
        """
        ticket_id = f"WWC-{uuid.uuid4().hex[:6].upper()}"
        record = {
            "ticket_id": ticket_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "caller_name": caller_name,
            "contact_info": contact_info,
            "summary": summary or reason,
        }

        esc_path = Path(settings.escalations_path)
        esc_path.parent.mkdir(parents=True, exist_ok=True)
        with esc_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

        await _emit(
            {
                "type": "escalation",
                "ticket": record,
                "contacts": WWC_UNIT_CONTACTS,
            }
        )

        return (
            f"Logged inquiry reference {ticket_id}.\n"
            f"Official WA WWC Screening Unit contact details:\n"
            f"- Phone: {WWC_UNIT_CONTACTS['phone']}\n"
            f"- Email: {WWC_UNIT_CONTACTS['email']}\n"
            f"- Hours: {WWC_UNIT_CONTACTS['hours']}\n"
            f"- Postal: {WWC_UNIT_CONTACTS['postal_address']}\n"
            f"- Translating & Interpreting Service (TIS National): {WWC_UNIT_CONTACTS['tis_national']}\n"
            f"- National Relay Service: TTY/Voice {WWC_UNIT_CONTACTS['national_relay_service']['tty_voice']}, "
            f"Speak & Listen {WWC_UNIT_CONTACTS['national_relay_service']['speak_and_listen']}, "
            f"SMS Relay {WWC_UNIT_CONTACTS['national_relay_service']['sms_relay']}.\n"
            f"Remind the caller clearly that this AI assistant logged a local reference note ({ticket_id}) "
            f"and they should contact the WA WWC Screening Unit directly via phone or email for official action."
        )

    return [
        search_wwc_resources,
        check_wwc_eligibility,
        find_official_resource,
        escalate_to_wwc_unit,
    ]
