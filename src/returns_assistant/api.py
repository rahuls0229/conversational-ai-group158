"""HTTP API: uvicorn returns_assistant.api:app --app-dir src

POST /chat  {"session_id": "abc", "message": "..."}  ->  {"reply": "...", "state": {...}}
"""
from __future__ import annotations

import uuid
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from . import build_assistant
from .state import DialogueState

app = FastAPI(title="Returns and Refund Assistant", version="0.1.0")
assistant = build_assistant()
sessions: Dict[str, DialogueState] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    state: dict


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    session_id = req.session_id or uuid.uuid4().hex
    state = sessions.setdefault(session_id, assistant.new_state())
    reply = assistant.respond(state, req.message)
    return ChatResponse(session_id=session_id, reply=reply, state=state.to_dict())


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str) -> dict:
    if sessions.pop(session_id, None) is None:
        raise HTTPException(status_code=404, detail="unknown session")
    return {"deleted": session_id}
