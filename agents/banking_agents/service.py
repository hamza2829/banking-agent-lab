from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .orchestrator import BankingAgentSystem

app = FastAPI(title="Simulated Banking Agent API")
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:4200", "http://127.0.0.1:4200"],
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
)
system = BankingAgentSystem()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "deterministic-mock"}


@app.post("/chat")
def chat(request: ChatRequest):
    try:
        return system.run(request.message)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
