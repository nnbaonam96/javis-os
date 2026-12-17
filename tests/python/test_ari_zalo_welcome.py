"""A new personal Zalo approval greets the right DM once, using the real inbox store."""
from _paths import ROOT, SERVER  # noqa: F401
import asyncio
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import ari_zalo_welcome as welcome
import conversations


class WelcomeTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        state = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))  # Windows keeps the SQLite file open
        self.enterContext(patch.object(conversations, "DB_PATH", Path(state) / "conversations.db"))
        self.previous = {
            "id": "coo", "enabled": True, "name": "Ari COO", "audience": "chon",
            "agent": {"slug": "coo-van-hanh"}, "people": ["10"],
            "accounts": ["zalo-1", "zalo-2", "telegram-1"],
        }
        self.current = {**self.previous, "people": ["10", "11", "12", "13", "14", "15", "16"],
                        "blocked": ["14"]}
        self.enterContext(patch.object(welcome.chatbot_store, "get_bot", return_value=self.current))
        self.enterContext(patch.object(
            welcome.channel_accounts, "get_account",
            side_effect=lambda account: {"channel": welcome.CHANNEL if account.startswith("zalo") else "telegram"},
        ))
        self.send = self.enterContext(patch.object(welcome.channels, "gui", new_callable=AsyncMock))
        self.send.return_value = (True, "")
        self.enterContext(patch.object(welcome.zalo_personal_channel, "ghi_da_gui"))
        self.conversations = {}
        for target, chat, kind in [
            ("zalo-1", "10", "private"), ("zalo-1", "11", "private"), ("zalo-2", "12", "private"),
            ("zalo-1", "13", "group"), ("zalo-1", "14", "private"), ("telegram-1", "16", "private"),
        ]:
            self.conversations[chat] = conversations.ghi_su_kien({
                "channel": welcome.channel_accounts.get_account(target)["channel"], "account_id": target,
                "bot_id": "coo", "external_chat_id": chat, "chat_type": kind,
                "sender_type": "customer", "text": "Em ơi",
            })["conversation_id"]

    async def test_only_new_dms_once_even_with_concurrent_saves(self):
        await asyncio.gather(welcome.send_new_approvals(self.previous), welcome.send_new_approvals(self.previous))
        self.assertEqual(
            {(call.args[1]["id"], call.args[2], call.args[4]) for call in self.send.await_args_list},
            {("zalo-1", "11", "private"), ("zalo-2", "12", "private")},
        )
        self.assertEqual(self.send.await_count, 2)
        for chat in ("11", "12"):
            message = conversations.tin_nhan(self.conversations[chat])[-1]
            self.assertEqual(message["sender_type"], "ai")
            self.assertEqual(message["metadata"]["zalo_delivery"]["state"], "accepted")

    async def test_failed_send_does_not_claim_delivery(self):
        self.send.return_value = (False, "Zalo connection offline")
        await welcome.send_new_approvals(self.previous, chat_ids=["11"], account_id="zalo-1")
        message = conversations.tin_nhan(self.conversations["11"])[-1]
        self.assertEqual(message["metadata"]["zalo_delivery"]["state"], "failed")
        self.assertEqual(message["metadata"]["zalo_delivery"]["error"], "Zalo connection offline")

    async def test_owner_takes_over_and_other_roles_are_skipped(self):
        conversations.dat_che_do(self.conversations["11"], "human")
        await welcome.send_new_approvals(self.previous, chat_ids=["11"], account_id="zalo-1")
        self.current["agent"] = {"slug": "another-agent"}
        await welcome.send_new_approvals(self.previous)
        self.send.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
