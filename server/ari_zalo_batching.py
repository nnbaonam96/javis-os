"""Personal Zalo message batching for the Ari operations bot."""
from __future__ import annotations

import re

WAIT_SECONDS = 10
MAX_WAIT_SECONDS = 45

# Leave short draft decisions attached to their original message and reply target.
_DECISION = re.compile(
    r"(?:(?:bé|em|coo|trợ lý|ari assistant)\s+)?"
    r"(?:ok(?:ay)?|oke|đồng ý|duyệt|chốt|làm đi|chạy đi|tạo liền|👍)"
    r"(?:[ ,]+(?:đi|luôn|rồi|nha|nhé|ạ|bé|em|coo|trợ lý|ari assistant|👍))*[!.…]*",
    re.IGNORECASE,
)


def enabled(config: dict) -> bool:
    return (config.get("agent") or {}).get("slug") == "coo-van-hanh"


def quiet_wait(config: dict, wait: float, explicit: bool = False) -> float:
    if not enabled(config) or explicit or wait == 0:
        return wait
    return max(wait, WAIT_SECONDS)


def group_sender(event: dict) -> str:
    if event.get("chat_type") != "group" or event.get("message_type") not in ("text", "image"):
        return ""
    if (event.get("metadata") or {}).get("member_join"):
        return ""
    return str(event.get("sender_id") or "")


def split_group_turns(events: list) -> list:
    """Keep confirmations and replies to different messages in separate turns."""
    turns = []
    pending = []
    reply = None
    for event in events:
        target = (event.get("metadata") or {}).get("replyTo")
        decision = event.get("message_type") == "text" and _DECISION.fullmatch(str(event.get("text") or "").strip())
        if pending and (decision or (reply and target and reply != target)):
            turns.append(pending)
            pending = []
            reply = None
        if decision:
            turns.append([event])
        else:
            pending.append(event)
            reply = target or reply
    if pending:
        turns.append(pending)
    return turns


def merge_group(events: list, is_addressed, merge) -> dict:
    if len(events) == 1:
        return events[0]
    # Keep the actual tag/reply and its message ID, even if the final line is just a clarification.
    # An ordinary quote (for instance on a bill) takes precedence over an unaddressed follow-up.
    anchor = next((event for event in reversed(events) if is_addressed(event)), None)
    if anchor is None:
        anchor = next((event for event in reversed(events) if (event.get("metadata") or {}).get("replyTo")), events[-1])
    merged = merge(events, anchor=anchor)
    metadata = dict(merged["metadata"], group_anchor_text=anchor.get("text") or "")
    return dict(merged, metadata=metadata, created_at=events[-1].get("created_at"))
