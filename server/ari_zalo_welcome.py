"""Send COO's welcome when an owner grants access to an existing Zalo DM."""
from __future__ import annotations

import logging

import channel_accounts
import channels
import chatbot_store
import conversations
import zalo_personal_channel
from channels.zalo_personal import send_uncertain

CHANNEL = "zalo_personal"
WELCOME = (
    "Em là COO · Vận hành của Call Me Ari. Anh/chị có thể nhắn em để tra tồn theo kho, "
    "tra đơn, xem phiếu kho, soạn chuyển kho, đề xuất chi hoặc tạo việc trên Ari-Work.\n"
    "Anh/chị thử nhắn “Bé ơi, Ribbon Midi Dress size M còn ở kho nào?” "
    "hoặc gửi mã đơn cần tra cho em nhé."
)
logger = logging.getLogger(__name__)


async def send_new_approvals(previous: dict | None, *, chat_ids=None, account_id: str = "") -> None:
    """Use the persisted access change and the account that received the user's message."""
    if not previous:
        return
    bot = chatbot_store.get_bot(previous["id"])
    if not bot or not bot.get("enabled") or (bot.get("agent") or {}).get("slug") != "coo-van-hanh":
        return
    if chat_ids is None and bot.get("audience") != "chon":
        return
    candidates = (bot.get("people") or []) if chat_ids is None else chat_ids
    for target in chatbot_store.account_ids_of(bot):
        if account_id and target != account_id:
            continue
        if (channel_accounts.get_account(target) or {}).get("channel") != CHANNEL:
            continue
        for chat_id in candidates:
            if chatbot_store.chat_allowed(previous, "private", chat_id, target):
                continue
            try:
                await _send_one(bot["id"], target, chat_id)
            except Exception:
                logger.exception("Could not process Ari Zalo approval welcome")


async def _send_one(bot_id: str, account_id: str, chat_id: str) -> None:
    # Read again after earlier sends in a batch: access or channel assignment may have changed.
    bot = chatbot_store.get_bot(bot_id)
    if (not bot or not bot.get("enabled") or (bot.get("agent") or {}).get("slug") != "coo-van-hanh"
            or account_id not in chatbot_store.account_ids_of(bot)
            or not chatbot_store.chat_allowed(bot, "private", chat_id, account_id)):
        return

    conv_id = conversations.conversation_id_of(CHANNEL, account_id, chat_id)
    conv = conversations.chi_tiet(conv_id) if conv_id else None
    if (not conv or conv.get("chat_type") != "private" or not conv.get("customer_id")
            or conv.get("mode", "ai") != "ai" or (conv.get("metadata") or {}).get("blocked")):
        return

    # Reserve a single inbox row before sending. The inbox deduplicates by external
    # message ID in the same conversation, including concurrent approvals.
    receipt = conversations.ghi_su_kien({
        "channel": CHANNEL, "account_id": account_id,
        "bot_id": bot_id, "external_chat_id": chat_id, "chat_type": "private",
        "sender_type": "ai", "sender_name": bot.get("name") or "", "message_type": "text",
        "external_message_id": f"javis:ari-approval-welcome:{bot_id}", "text": WELCOME,
        "metadata": {"zalo_delivery": {"state": "sending"}},
    })
    if not receipt.get("ok") or receipt.get("trung"):
        return

    zalo_personal_channel.ghi_da_gui(account_id, chat_id, WELCOME)
    accepted, error = await channels.gui(CHANNEL, {"id": account_id}, chat_id, WELCOME, "private")
    state = "accepted" if accepted else "unknown" if send_uncertain(error) else "failed"
    conversations.set_zalo_delivery(receipt["message_id"], state, error)
