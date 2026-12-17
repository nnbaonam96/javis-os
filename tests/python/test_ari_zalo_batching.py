"""Ari COO waits for one sender's Zalo messages and keeps draft replies separate."""
from _paths import ROOT, SERVER  # noqa: F401
import asyncio
import os
import tempfile
import time
from unittest.mock import patch

os.environ["JAVIS_STATE_DIR"] = tempfile.mkdtemp(prefix="ari-zalo-batch-")

import zalo_personal_channel as channel
from channels.zalo_personal import Transport

CONNECTION = {"id": "test-zalo", "label": "Ari Assistant"}
CONFIG = {"agent": {"slug": "coo-van-hanh"}, "quiet_wait_s": 2, "reply_when": "mention"}


def message(now, msg_id, text, *, sender="u1", thread="g1", chat_type="group", kind="text", **metadata):
    return {"account_id": CONNECTION["id"], "chat_type": chat_type, "message_type": kind, "external_chat_id": thread,
            "external_message_id": msg_id, "sender_type": "customer", "sender_id": sender, "text": text,
            "created_at": now, "metadata": metadata}


async def test():
    now = time.time()
    turns = []

    async def answer(text, meta, _progress):
        turns.append((text, meta))

    async def no_labels(*_):
        return []

    class Bot(Transport):
        def group_typing(self):
            return False

    bot = Bot(CONNECTION["id"], [], answer, cfg_fn=lambda: CONFIG)
    with (patch.dict(channel._BOTS, {CONNECTION["id"]: bot}, clear=True),
          patch.object(channel, "ket_noi_theo_id", return_value=CONNECTION),
          patch.object(channel, "labels_of_chat", no_labels)):
        photo = "https://f21-zpc.zdn.vn/jpg/anh.jpg"
        for event in [
            message(now - 9, "image", "[chat.photo]", kind="image", image_url=photo),
            message(now - 5, "call", "@Ari Assistant xem ảnh này"),
            message(now - 3, "note", "Chỉ đọc mẫu và size"),
            message(now - 2, "other", "@Ari Assistant kiểm tra tồn", sender="u2"),
            message(now - 2, "private1", "Bé xem giúp", thread="u3", sender="u3", chat_type="private"),
            message(now - 1, "private2", "mẫu màu đỏ", thread="u3", sender="u3", chat_type="private"),
        ]:
            channel._giao_cho_bot(CONNECTION, event)
        assert channel.xa_hang_cho(CONNECTION["id"], now + 6) == 0
        assert not turns

        assert channel.xa_hang_cho(CONNECTION["id"], now + 7.5) == 1
        await asyncio.sleep(0)
        text, meta = turns.pop()
        assert text == "@Ari Assistant xem ảnh này\nChỉ đọc mẫu và size", text
        assert meta["image_url"] == photo and meta["message_id"] == "call" and meta["user_id"] == "u1"
        assert meta["mentioned"]

        assert channel.xa_hang_cho(CONNECTION["id"], now + 10) == 2
        await asyncio.sleep(0)
        by_user = {meta["user_id"]: (text, meta) for text, meta in turns}
        assert by_user["u2"][0] == "@Ari Assistant kiểm tra tồn"
        assert by_user["u3"][0] == "Bé xem giúp\nmẫu màu đỏ"

        events = [message(now, "task", "@Ari Assistant xem phiếu"),
                  message(now, "approve", "bé ok", replyTo={"msgId": "draft"}),
                  message(now, "other-task", "@Ari Assistant xem tồn")]
        grouped = channel._merge_ari_group(CONNECTION["id"], events)
        assert [event["external_message_id"] for event in grouped] == ["task", "approve", "other-task"]
        assert grouped[1] == events[1]
        quotes = [message(now, "q1", "@Ari Assistant xem ảnh này", replyTo={"msgId": "bill1"}),
                  message(now, "q2", "@Ari Assistant xem ảnh này", replyTo={"msgId": "bill2"})]
        assert channel._merge_ari_group(CONNECTION["id"], quotes) == quotes

        # Upstream #2372 joins a member's follow-up to the answer being written. The COO must not: an "ok" typed
        # meanwhile would approve a draft nobody has seen. Other agents keep the upstream behavior.
        bot._member_turns[("g1", "u1")] = [{"called": True, "mentioned": True, "reply_to_bot": False}]
        follow_up = message(now, "early-ok", "ok")
        seq = channel.group_turn_seq(CONNECTION["id"], "g1", "u1")
        channel.group_turn_seq(CONNECTION["id"], "g1", "u1")
        assert bot._own_turn_in_flight(follow_up, "g1") is None
        assert not channel.co_tin_moi(CONNECTION["id"], "g1", seq, "u1")
        with patch.dict(CONFIG, {"agent": {"slug": "some-other-agent"}}):
            assert bot._own_turn_in_flight(follow_up, "g1") == {"mentioned": True, "reply_to_bot": False}
            assert channel.co_tin_moi(CONNECTION["id"], "g1", seq, "u1")
        anchored = message(now, "anchor", "xem\n@Ari Assistant", group_anchor_text="xem")
        assert channel.nhan_dien_goi(CONNECTION["id"], anchored, ("Ari Assistant",)) == (False, False)

        assert channel._batch_ready(bot, (CONNECTION["id"], "g1", "u1"), {"first": now - 45, "cuoi": now}, now)
        assert channel._cho_cua(bot, "u3") == 10
        with patch.dict(CONFIG, {"quiet_wait_s": 0}):
            assert not channel._queue_ari_group(bot, CONNECTION["id"], events[0])
            assert channel._cho_cua(bot, "u3") == 0
        with patch.dict(CONFIG, {"agent": {"slug": "some-other-agent"}}):
            assert not channel._queue_ari_group(bot, CONNECTION["id"], events[0])
            assert channel._cho_cua(bot, "u3") == 2


asyncio.run(test())
print("PASS")
