"""
AI helper functions for the helpdesk.

Uses the Anthropic API (Claude) to:
  1. Categorize + prioritize a new ticket
  2. Draft a suggested agent reply based on ticket + thread history
  3. Summarize a long ticket thread
  4. Run the first-line AI support bot that replies to customers automatically

Requires ANTHROPIC_API_KEY to be set in the environment (.env file).

MOCK MODE: set USE_MOCK_AI=true in .env to skip real API calls entirely and
return realistic canned responses instead. Useful for demoing the app or
developing the UI without spending API credits or needing network access.
"""
import os
import json
import random
from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv()

_client = None


def _mock_enabled() -> bool:
    return os.getenv("USE_MOCK_AI", "false").strip().lower() in ("1", "true", "yes")


def get_client() -> Anthropic:
    global _client
    if _client is None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your .env file."
            )
        _client = Anthropic(api_key=api_key)
    return _client


MODEL = "claude-sonnet-5"


def categorize_ticket(title: str, description: str) -> dict:
    """Return {category, priority, reasoning} for a new ticket."""
    if _mock_enabled():
        return _mock_categorize(title, description)

    client = get_client()

    system = (
        "You are a support-ticket triage assistant for a helpdesk system. "
        "Given a ticket's title and description, classify it. "
        "Respond with ONLY a JSON object, no markdown fences, no preamble, "
        'in exactly this shape: {"category": "...", "priority": "...", "reasoning": "..."}. '
        'category must be one of: "Billing", "Technical", "Account", "Feature Request", "General". '
        'priority must be one of: "low", "medium", "high", "urgent". '
        "reasoning should be one short sentence explaining the priority choice."
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system=system,
        messages=[
            {
                "role": "user",
                "content": f"Title: {title}\n\nDescription: {description}",
            }
        ],
    )

    text = "".join(block.text for block in message.content if block.type == "text")
    text = text.strip().strip("`")
    if text.startswith("json"):
        text = text[4:].strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"category": "General", "priority": "medium", "reasoning": "Auto-fallback: could not parse AI response."}

    data.setdefault("category", "General")
    data.setdefault("priority", "medium")
    data.setdefault("reasoning", "")
    return data


def draft_reply(ticket_title: str, ticket_description: str, thread: list[dict]) -> str:
    """
    thread: list of {"sender": "customer"|"agent"|"ai", "message": "..."}
    Returns a drafted reply string for the agent to review/edit.
    """
    if _mock_enabled():
        return _mock_draft_reply(ticket_title, thread)

    client = get_client()

    system = (
        "You are an AI assistant helping a support agent respond to a customer "
        "support ticket. Draft a helpful, professional, concise reply the agent "
        "can review and send. Do not invent facts you don't have (like order "
        "numbers or refund amounts) — if specifics are missing, ask the customer "
        "for them politely. Reply with ONLY the message text, no preamble, no "
        "markdown, no signature block."
    )

    thread_text = "\n".join(f"{t['sender']}: {t['message']}" for t in thread) or "(no replies yet)"

    user_content = (
        f"Ticket title: {ticket_title}\n"
        f"Original description: {ticket_description}\n\n"
        f"Conversation so far:\n{thread_text}\n\n"
        "Draft the next reply from the support agent to the customer."
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=400,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    )
    return "".join(block.text for block in message.content if block.type == "text").strip()


def bot_reply(ticket_title: str, ticket_description: str, thread: list[dict], attempt_number: int) -> dict:
    """
    First-line AI support bot. Used both for the very first automatic reply
    on a new ticket (thread is empty, attempt_number=1) and for follow-up
    turns before a human agent gets involved.

    Returns {"message": str, "resolved": bool, "escalate": bool}:
      - message: what's shown directly to the customer
      - resolved: bot believes the issue is fully handled
      - escalate: bot believes a human needs to take over
    If neither resolved nor escalate is true, the bot keeps the
    conversation going (e.g. it asked a clarifying question).
    """
    if _mock_enabled():
        return _mock_bot_reply(thread, attempt_number)

    client = get_client()

    system = (
        "You are a friendly, competent tier-1 support bot for a helpdesk. "
        "A customer has submitted a ticket. Try your best to actually help "
        "them resolve the issue yourself: ask clarifying questions if you "
        "need more information, or suggest concrete troubleshooting steps. "
        "Do NOT invent specific account details, order numbers, or refund "
        "amounts you don't have — that always requires a human. "
        "\n\n"
        "After drafting your reply, decide:\n"
        '- "resolved": true only if you are confident the issue is fully '
        "addressed and the customer shouldn't need anything further.\n"
        '- "escalate": true if the issue needs account-specific access, a '
        "billing/refund decision, sounds urgent or the customer seems "
        f"frustrated, OR if this is attempt number {attempt_number} and the "
        "issue still is not resolved (bots should not loop forever — "
        "escalate by attempt 3 if unresolved).\n"
        "- If neither applies, leave both false and keep helping.\n\n"
        "Respond with ONLY a JSON object, no markdown fences, no preamble, "
        'in exactly this shape: {"message": "...", "resolved": true/false, '
        '"escalate": true/false}. message should be 2-5 sentences, warm and '
        "conversational, not robotic. If escalating, let the customer know "
        "briefly that a human agent will take over."
    )

    thread_text = "\n".join(f"{t['sender']}: {t['message']}" for t in thread) or "(this is the customer's first message)"

    user_content = (
        f"Ticket title: {ticket_title}\n"
        f"Original description: {ticket_description}\n\n"
        f"Conversation so far:\n{thread_text}\n\n"
        f"This is bot attempt #{attempt_number}. Write your next reply and decision."
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=400,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    )

    text = "".join(block.text for block in message.content if block.type == "text").strip()
    cleaned = text.strip("`")
    if cleaned.startswith("json"):
        cleaned = cleaned[4:].strip()

    try:
        data = json.loads(cleaned)
        data.setdefault("message", text)
        data.setdefault("resolved", False)
        data.setdefault("escalate", False)
    except json.JSONDecodeError:
        data = {"message": text or "I'm having trouble processing this — let me bring in a human agent.",
                "resolved": False, "escalate": True}

    if attempt_number >= 3 and not data["resolved"]:
        data["escalate"] = True

    return data


def summarize_thread(ticket_title: str, ticket_description: str, thread: list[dict]) -> str:
    """Return a short 2-4 sentence summary of a ticket + its thread."""
    if _mock_enabled():
        return _mock_summary(ticket_title, thread)

    client = get_client()

    system = (
        "You summarize customer support ticket threads for a busy agent who "
        "hasn't read them yet. Give a tight 2-4 sentence summary covering: "
        "what the issue is, what's been tried/said so far, and what (if "
        "anything) is still needed from the customer or agent. No preamble, "
        "just the summary."
    )

    thread_text = "\n".join(f"{t['sender']}: {t['message']}" for t in thread) or "(no replies yet)"

    user_content = (
        f"Ticket title: {ticket_title}\n"
        f"Original description: {ticket_description}\n\n"
        f"Conversation:\n{thread_text}"
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=250,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    )
    return "".join(block.text for block in message.content if block.type == "text").strip()


# --------------------------------------------------------------------------
# MOCK MODE implementations — no network calls, no API costs.
# Enabled by setting USE_MOCK_AI=true in .env.
# --------------------------------------------------------------------------

_CATEGORY_KEYWORDS = {
    "Billing": ["charge", "charged", "refund", "invoice", "payment", "subscription", "price", "billed"],
    "Account": ["login", "log in", "password", "account", "locked", "reset", "sign in", "signin"],
    "Technical": ["crash", "error", "bug", "not working", "broken", "slow", "freeze", "loading"],
    "Feature Request": ["would love", "feature", "request", "wish", "could you add", "suggestion"],
}


def _mock_categorize(title: str, description: str) -> dict:
    text = f"{title} {description}".lower()
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            priority = "high" if category in ("Billing", "Account") else "medium"
            return {
                "category": category,
                "priority": priority,
                "reasoning": f"[MOCK] Matched keywords associated with {category.lower()} issues.",
            }
    return {
        "category": "General",
        "priority": "medium",
        "reasoning": "[MOCK] No strong keyword match; defaulted to General/medium.",
    }


_BOT_FIRST_REPLIES = [
    "Thanks for reaching out! Could you tell me a bit more — when did this start happening, and does it happen every time or only sometimes?",
    "Sorry you're running into this. A couple of quick things to try first: refreshing the page and clearing your browser cache. Did either of those help?",
    "I appreciate you flagging this. Can you confirm which device/browser you're using? That'll help me narrow down what's going on.",
]

_BOT_FOLLOWUP_REPLIES = [
    "Got it, thanks for confirming. Let me connect you with a human agent who can take a closer look at your account.",
    "I understand this is still happening. Since this needs account-level access, I'm going to bring in a human agent to help from here.",
]


def _mock_bot_reply(thread: list[dict], attempt_number: int) -> dict:
    if attempt_number == 1:
        message = random.choice(_BOT_FIRST_REPLIES)
        return {"message": f"[MOCK] {message}", "resolved": False, "escalate": False}

    message = random.choice(_BOT_FOLLOWUP_REPLIES)
    escalate = attempt_number >= 2
    return {"message": f"[MOCK] {message}", "resolved": False, "escalate": escalate}


def _mock_draft_reply(ticket_title: str, thread: list[dict]) -> str:
    return (
        f"[MOCK] Hi, thanks for your patience regarding \"{ticket_title}\". "
        "I've looked into this on my end. Could you confirm your account email "
        "and the approximate time you last saw this issue? Once I have that "
        "I can dig into the logs and get this sorted for you."
    )


def _mock_summary(ticket_title: str, thread: list[dict]) -> str:
    turns = len(thread)
    return (
        f"[MOCK] Customer reported an issue with \"{ticket_title}\". "
        f"There have been {turns} message(s) exchanged so far, with the AI bot "
        "attempting initial troubleshooting before escalation. No resolution "
        "confirmed yet — needs agent follow-up."
    )