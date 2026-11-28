import asyncio
import json
import re
import time
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.schema import AIAssistantLog, CareRecipient
from app.schemas.care import TodayTasksResponse
from app.services import task_service


def _format_local_time(dt: datetime, utc_offset_minutes: int) -> str:
    """Format a UTC datetime in the caregiver's local time (e.g. '8:00 PM')."""
    local_dt = task_service.ensure_utc(dt) + timedelta(minutes=utc_offset_minutes)
    hour = local_dt.hour % 12 or 12
    minute = f"{local_dt.minute:02d}"
    ampm = "AM" if local_dt.hour < 12 else "PM"
    return f"{hour}:{minute} {ampm}"


def build_today_context(
    summary: TodayTasksResponse,
    utc_offset_minutes: int = 0,
    profile_logs: list[AIAssistantLog] | None = None,
) -> str:
    """Build personal tasks and activity/AI logs context for a specific care profile."""
    recipient_label = (
        f"{summary.recipient.name} ({summary.recipient.relationship_label})"
        if summary.recipient
        else "Care Recipient"
    )
    now_local = _format_local_time(summary.generated_at, utc_offset_minutes)

    lines: list[str] = [
        "CONTEXT SCOPE: PERSONAL PROFILE (TASKS & LOGS)",
        f"Care Recipient: {recipient_label}",
        f"Adherence Today: {summary.adherence_percent}% ({summary.counts.done}/{summary.counts.total} done)",
        f"Current Local Time: {now_local}",
    ]
    if summary.recipient and summary.recipient.notes:
        lines.append(f"Care Notes: {summary.recipient.notes}")

    lines.append("")
    lines.append(f"OVERDUE TASKS ({len(summary.overdue)}):")
    if summary.overdue:
        for t in summary.overdue:
            due_str = _format_local_time(t.due_time, utc_offset_minutes)
            note_part = f" — Notes: {t.notes}" if t.notes else ""
            lines.append(f"- [{t.category}] {t.title} (was due at {due_str}){note_part}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append(f"DUE LATER TODAY ({len(summary.due)}):")
    if summary.due:
        for t in summary.due:
            due_str = _format_local_time(t.due_time, utc_offset_minutes)
            note_part = f" — Notes: {t.notes}" if t.notes else ""
            lines.append(f"- [{t.category}] {t.title} (due at {due_str}){note_part}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append(f"COMPLETED TODAY ({len(summary.done)}):")
    if summary.done:
        for t in summary.done:
            who = t.completed_by.name if t.completed_by else "a family member"
            when = (
                _format_local_time(t.completed_at, utc_offset_minutes)
                if t.completed_at
                else "earlier today"
            )
            note_part = f" — Notes: {t.notes}" if t.notes else ""
            lines.append(
                f"- [{t.category}] {t.title} (done by {who} at {when}){note_part}"
            )
    else:
        lines.append("- None")

    lines.append("")
    lines.append("RECENT PROFILE LOGS:")
    if profile_logs:
        for log in profile_logs:
            asked_at = _format_local_time(log.created_at, utc_offset_minutes)
            lines.append(f"- [{asked_at}] Q: {log.question} -> A: {log.answer}")
    else:
        lines.append("- No prior AI logs for this profile today")

    return "\n".join(lines)


def build_home_profiles_context(
    summaries: list[TodayTasksResponse], utc_offset_minutes: int = 0
) -> str:
    """Build profile-level overview context for Home screen queries across all profiles."""
    if not summaries:
        return "CONTEXT SCOPE: HOME SCREEN (CARE PROFILES)\nNo care profiles exist yet."

    now_local = _format_local_time(summaries[0].generated_at, utc_offset_minutes)
    lines: list[str] = [
        "CONTEXT SCOPE: HOME SCREEN (CARE PROFILES)",
        f"Current Local Time: {now_local}",
        f"Total Profiles: {len(summaries)}",
    ]

    for s in summaries:
        if not s.recipient:
            continue
        lines.append("")
        lines.append(
            f"PROFILE: {s.recipient.relationship_label} ({s.recipient.name}) | "
            f"Adherence: {s.adherence_percent}% ({s.counts.done}/{s.counts.total} done, "
            f"{s.counts.overdue} overdue, {s.counts.due} upcoming)"
        )
        if s.recipient.notes:
            lines.append(f"  Care Notes: {s.recipient.notes}")
        if s.overdue:
            overdue_list = ", ".join(
                f"{t.title} (due {_format_local_time(t.due_time, utc_offset_minutes)})"
                for t in s.overdue
            )
            lines.append(f"  Overdue: {overdue_list}")
        if s.due:
            due_list = ", ".join(
                f"{t.title} (due {_format_local_time(t.due_time, utc_offset_minutes)})"
                for t in s.due
            )
            lines.append(f"  Upcoming: {due_list}")
        if s.done:
            done_list = ", ".join(
                f"{t.title} (by {t.completed_by.name if t.completed_by else 'family'})"
                for t in s.done
            )
            lines.append(f"  Completed: {done_list}")

    return "\n".join(lines)


def synthesize_local_answer(
    question: str,
    summary: TodayTasksResponse,
    utc_offset_minutes: int = 0,
) -> str:
    """Generate a scannable bullet-point caregiver answer from today's tasks."""
    q = question.lower().strip()
    label = (
        summary.recipient.relationship_label
        if summary.recipient
        else "Care Recipient"
    )

    def overdue_lines(tasks: list) -> list[str]:
        return [
            f"⚠️ {t.title} — was due {_format_local_time(t.due_time, utc_offset_minutes)}"
            for t in tasks
        ]

    def due_lines(tasks: list) -> list[str]:
        return [
            f"🕒 {t.title} — due {_format_local_time(t.due_time, utc_offset_minutes)}"
            for t in tasks
        ]

    def done_lines(tasks: list) -> list[str]:
        lines: list[str] = []
        for t in tasks:
            who = t.completed_by.name if t.completed_by else "Family"
            when = (
                _format_local_time(t.completed_at, utc_offset_minutes)
                if t.completed_at
                else "today"
            )
            lines.append(f"✅ {t.title} — {who} at {when}")
        return lines

    # Check if asking specifically about medicines/tablets/pills
    if any(w in q for w in ("med", "pill", "tablet", "bp", "dose", "metformin")):
        med_overdue = [t for t in summary.overdue if t.category == "medicine"]
        med_due = [t for t in summary.due if t.category == "medicine"]
        med_done = [t for t in summary.done if t.category == "medicine"]

        if not (med_overdue or med_due or med_done):
            return f"🕒 No medicine tasks scheduled for {label} today."

        blocks: list[str] = [f"**{label}'s Medicines Today**"]
        if med_overdue:
            blocks.append("\n".join(overdue_lines(med_overdue)))
        if med_due:
            blocks.append("\n".join(due_lines(med_due)))
        if med_done:
            blocks.append("\n".join(done_lines(med_done)))
        return "\n\n".join(blocks)

    # Check if asking specifically about overdue items
    if any(w in q for w in ("overdue", "late", "missed", "urgent")):
        if not summary.overdue:
            return f"✅ Nothing is overdue for {label} right now."
        return "\n".join([f"**Overdue for {label}**", *overdue_lines(summary.overdue)])

    # Check if asking specifically about what is pending / left / remaining
    if any(w in q for w in ("pending", "left", "remain", "todo", "to do", "still", "next")):
        if not summary.overdue and not summary.due:
            return f"✅ All {summary.counts.done} tasks for {label} today are complete!"

        blocks = [f"**Still Pending for {label}**"]
        if summary.overdue:
            blocks.append("\n".join(overdue_lines(summary.overdue)))
        if summary.due:
            blocks.append("\n".join(due_lines(summary.due)))
        if summary.done:
            blocks.append(
                "\n".join([f"**Already Completed ({len(summary.done)})**", *done_lines(summary.done)])
            )
        return "\n\n".join(blocks)

    # Check if asking who did what / what is done / completed
    if any(w in q for w in ("who", "done", "completed", "did", "finished", "ravi", "priya", "sarah")):
        if not summary.done:
            return f"🕒 No tasks have been marked done yet today for {label}."
        blocks = ["\n".join([f"**Completed Today for {label}**", *done_lines(summary.done)])]
        remaining = len(summary.overdue) + len(summary.due)
        if remaining > 0:
            blocks.append(f"🕒 {remaining} task(s) still remaining today.")
        return "\n\n".join(blocks)

    # General summary ("summary", "today", "how is mum", "what changed", etc.)
    if summary.counts.total == 0:
        return f"🕒 No tasks are scheduled for {label} today yet."

    blocks = [
        f"**{label}'s Care Update** ({summary.counts.done} done · {summary.counts.overdue} overdue · {summary.counts.due} upcoming)"
    ]
    if summary.overdue:
        blocks.append("\n".join(["**Needs Attention**", *overdue_lines(summary.overdue)]))
    if summary.due:
        blocks.append("\n".join(["**Upcoming Today**", *due_lines(summary.due)]))
    if summary.done:
        blocks.append("\n".join(["**Done Today**", *done_lines(summary.done)]))
    return "\n\n".join(blocks)


async def _stream_gemini_tokens(
    question: str, context: str
) -> AsyncGenerator[str, None]:
    """Stream response tokens from Gemini REST SSE endpoint."""
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:streamGenerateContent?alt=sse&key={settings.gemini_api_key}"
    )
    system_prompt = (
        "You are CareCircle Assistant helping tired family caregivers coordinate "
        "care for an aging parent using ONLY the provided context. "
        "NEVER write a dense paragraph. Always format replies using short bold "
        "section headers and one line per item:\n"
        "- Start completed tasks with '✅ ' (include who did it and when)\n"
        "- Start overdue tasks with '⚠️ '\n"
        "- Start upcoming/pending tasks with '🕒 '\n"
        "Keep every line concise and scannable."
    )
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"Context:\n{context}\n\nQuestion: {question}"}],
            }
        ],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 250},
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        async with client.stream("POST", url, json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                raw = line[6:].strip()
                if not raw or raw == "[DONE]":
                    continue
                data = json.loads(raw)
                candidates = data.get("candidates", [])
                if not candidates:
                    continue
                parts = candidates[0].get("content", {}).get("parts", [])
                for part in parts:
                    text = part.get("text")
                    if text:
                        yield text


async def _stream_openai_compat_tokens(
    url: str, api_key: str, model: str, question: str, context: str
) -> AsyncGenerator[str, None]:
    """Stream response tokens from an OpenAI-compatible SSE endpoint (Groq or OpenAI)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "stream": True,
        "temperature": 0.2,
        "max_tokens": 250,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are CareCircle Assistant helping tired family caregivers. "
                    "Use ONLY the provided context. NEVER write a dense paragraph. "
                    "Format replies with short bold headers and one item per line: "
                    "'✅ ' for completed tasks (with who & when), '⚠️ ' for overdue, "
                    "and '🕒 ' for upcoming tasks."
                ),
            },
            {
                "role": "user",
                "content": f"Context:\n{context}\n\nQuestion: {question}",
            },
        ],
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                raw = line[6:].strip()
                if not raw or raw == "[DONE]":
                    continue
                data = json.loads(raw)
                choices = data.get("choices", [])
                if not choices:
                    continue
                delta = choices[0].get("delta", {})
                token = delta.get("content")
                if token:
                    yield token


def _find_mentioned_summary(
    question: str, summaries: list[TodayTasksResponse]
) -> TodayTasksResponse | None:
    """Return the single care recipient summary mentioned by name or relation in the question."""
    q = question.lower()
    matches: list[TodayTasksResponse] = []
    for s in summaries:
        if not s.recipient:
            continue
        rel = s.recipient.relationship_label.lower()
        name_parts = [p.lower() for p in s.recipient.name.split() if len(p) >= 3]
        tokens = [rel, s.recipient.name.lower(), *name_parts]
        if any(re.search(rf"\b{re.escape(tok)}\b", q) for tok in tokens if tok):
            matches.append(s)
    return matches[0] if len(matches) == 1 else None


def synthesize_multi_recipient_answer(
    question: str,
    summaries: list[TodayTasksResponse],
    utc_offset_minutes: int = 0,
) -> str:
    """Answer a question across all care recipient profiles or focus on a mentioned person."""
    if not summaries:
        return "No care recipient profiles are set up yet."

    if len(summaries) == 1:
        return synthesize_local_answer(question, summaries[0], utc_offset_minutes)

    mentioned = _find_mentioned_summary(question, summaries)
    if mentioned is not None:
        return synthesize_local_answer(question, mentioned, utc_offset_minutes)

    per_person_answers: list[str] = []
    for s in summaries:
        per_person_answers.append(
            synthesize_local_answer(question, s, utc_offset_minutes)
        )
    return "\n\n".join(per_person_answers)


async def _stream_local_synthesizer(
    question: str,
    summaries: list[TodayTasksResponse],
    utc_offset_minutes: int,
) -> AsyncGenerator[str, None]:
    """Stream a locally synthesized answer word-by-word so SSE streaming always works."""
    full_answer = synthesize_multi_recipient_answer(
        question, summaries, utc_offset_minutes
    )
    # Split preserving trailing spaces so chunks reconstruct exact string
    chunks = re.findall(r"\S+\s*", full_answer)
    for chunk in chunks:
        yield chunk
        await asyncio.sleep(0.015)


async def stream_assistant_response(
    db: AsyncSession,
    question: str,
    circle_id: int | None = None,
    recipient_id: int | None = None,
    utc_offset_minutes: int = 0,
) -> AsyncGenerator[str, None]:
    """Yield SSE-formatted chunks answering the question and log the interaction."""
    start = time.perf_counter()

    summaries: list[TodayTasksResponse] = []
    scope = "profile" if recipient_id is not None else "home"

    if recipient_id is not None:
        summary = await task_service.get_today_summary(
            db=db,
            recipient_id=recipient_id,
            utc_offset_minutes=utc_offset_minutes,
        )
        if circle_id is None and summary.recipient is not None:
            circle_id = summary.recipient.circle_id
        summaries.append(summary)
        profile_logs = await list_assistant_logs(
            db=db, limit=5, recipient_id=recipient_id, circle_id=circle_id
        )
        context_sent = build_today_context(
            summary,
            utc_offset_minutes=utc_offset_minutes,
            profile_logs=profile_logs,
        )
    else:
        r_stmt = select(CareRecipient).order_by(CareRecipient.id)
        if circle_id is not None:
            r_stmt = r_stmt.where(CareRecipient.circle_id == circle_id)
        recipients = list((await db.execute(r_stmt)).scalars().all())
        for r in recipients:
            summaries.append(
                await task_service.get_today_summary(
                    db=db,
                    recipient_id=r.id,
                    utc_offset_minutes=utc_offset_minutes,
                )
            )
        context_sent = build_home_profiles_context(
            summaries, utc_offset_minutes=utc_offset_minutes
        )

    model_used = "context-synthesizer"
    collected_tokens: list[str] = []

    async def generate_tokens() -> AsyncGenerator[str, None]:
        nonlocal model_used
        if settings.gemini_api_key.strip():
            try:
                model_used = "gemini-2.5-flash"
                async for tok in _stream_gemini_tokens(question, context_sent):
                    yield tok
                return
            except Exception:
                collected_tokens.clear()
                model_used = "context-synthesizer-fallback"

        if settings.groq_api_key.strip():
            try:
                model_used = "groq-llama-3.1-8b-instant"
                async for tok in _stream_openai_compat_tokens(
                    "https://api.groq.com/openai/v1/chat/completions",
                    settings.groq_api_key.strip(),
                    "llama-3.1-8b-instant",
                    question,
                    context_sent,
                ):
                    yield tok
                return
            except Exception:
                collected_tokens.clear()
                model_used = "context-synthesizer-fallback"

        if settings.openai_api_key.strip():
            try:
                model_used = "gpt-4o-mini"
                async for tok in _stream_openai_compat_tokens(
                    "https://api.openai.com/v1/chat/completions",
                    settings.openai_api_key.strip(),
                    "gpt-4o-mini",
                    question,
                    context_sent,
                ):
                    yield tok
                return
            except Exception:
                collected_tokens.clear()
                model_used = "context-synthesizer-fallback"

        async for tok in _stream_local_synthesizer(
            question, summaries, utc_offset_minutes
        ):
            yield tok

    async for token in generate_tokens():
        collected_tokens.append(token)
        payload = json.dumps({"token": token, "done": False})
        yield f"data: {payload}\n\n"

    full_answer = "".join(collected_tokens).strip()
    latency_ms = max(1, int((time.perf_counter() - start) * 1000))

    log_entry = AIAssistantLog(
        circle_id=circle_id,
        recipient_id=recipient_id,
        scope=scope,
        question=question.strip(),
        context_sent=context_sent,
        answer=full_answer,
        latency_ms=latency_ms,
        model_used=model_used,
    )
    db.add(log_entry)
    await db.commit()
    await db.refresh(log_entry)

    done_payload = json.dumps(
        {
            "token": "",
            "done": True,
            "latency_ms": latency_ms,
            "model_used": model_used,
            "log_id": log_entry.id,
        }
    )
    yield f"data: {done_payload}\n\n"


async def list_assistant_logs(
    db: AsyncSession,
    limit: int = 25,
    recipient_id: int | None = None,
    circle_id: int | None = None,
) -> list[AIAssistantLog]:
    """Return recent AI assistant interaction logs ordered newest first."""
    stmt = select(AIAssistantLog)
    if circle_id is not None:
        stmt = stmt.where(AIAssistantLog.circle_id == circle_id)
    if recipient_id is not None:
        stmt = stmt.where(AIAssistantLog.recipient_id == recipient_id)
    stmt = stmt.order_by(
        AIAssistantLog.created_at.desc(), AIAssistantLog.id.desc()
    ).limit(limit)
    return list((await db.execute(stmt)).scalars().all())
