import asyncio
import io

import docx

from backend.app.services.m365_agent import M365AgentClient
from backend.app.services.text_extractor import extract_text


def test_agent_ignores_greeting_and_joins_multi_message_reply():
    agent = M365AgentClient(secret="x", endpoint="http://dl.test")
    script = [
        ([{"type": "message", "text": "Hi, I'm your bot!", "from": {"id": "bot"}}], "w0"),  # greeting -> baseline
        ([{"type": "message", "text": "question", "from": {"id": "u"}}], "w1"),  # echo of user
        ([{"type": "message", "text": "Part one.", "from": {"id": "bot"}}], "w2"),
        ([{"type": "message", "text": "Part two.", "from": {"id": "bot"}}], "w3"),
        ([], "w3"), ([], "w3"),
    ]
    sent = []

    async def start(): return "c1"
    async def send(cid, text, user_id="user"): sent.append(text)
    async def get(cid, wm=None): return script.pop(0)

    agent.start_conversation, agent.send_activity, agent.get_activities = start, send, get
    text, cid, _ = asyncio.run(agent.ask("question", user_id="u", poll_interval=0, max_wait_seconds=5))
    assert text == "Part one.\n\nPart two." and "greeting" not in text and "bot!" not in text
    assert cid == "c1" and sent == ["question"]


def test_docx_extraction(tmp_path):
    p = tmp_path / "a.docx"
    d = docx.Document()
    d.add_paragraph("Gateway authentication design")
    d.save(p)
    assert "Gateway authentication" in extract_text(p)
