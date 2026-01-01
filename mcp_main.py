import json
import os
import re
import sqlite3
import urllib.request
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="MCP Web Intelligence", version="1.0")

MCP_DB_PATH = os.environ.get("MCP_DB_PATH") or os.path.join(os.path.dirname(__file__), "mcp_context.sqlite3")
OLLAMA_BASE_URL = (os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

allowed_origins = [
    "http://127.0.0.1:5000",
    "http://localhost:5000",
]
extra_origins = [o.strip() for o in (os.environ.get("MCP_CORS_ORIGINS") or "").split(",") if o.strip()]
allowed_origins.extend(extra_origins)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MCPRequest(BaseModel):
    mcp_version: int = Field(default=1)
    session_id: str
    user_message: str
    action_id: str = Field(default="")
    user_context: dict[str, Any] = Field(default_factory=dict)
    page_context: dict[str, Any] = Field(default_factory=dict)
    interaction_context: dict[str, Any] = Field(default_factory=dict)


def _db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(MCP_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _db_init() -> None:
    with _db_connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mcp_sessions (
              session_id TEXT PRIMARY KEY,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              user_context_json TEXT NOT NULL,
              last_page_json TEXT NOT NULL
            )
            """.strip()
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mcp_messages (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              session_id TEXT NOT NULL,
              created_at TEXT NOT NULL,
              role TEXT NOT NULL,
              content TEXT NOT NULL
            )
            """.strip()
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mcp_messages_session_id ON mcp_messages(session_id, id)")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _json_loads(raw: str) -> Any:
    try:
        return json.loads(raw)
    except Exception:
        return None


def _safe_trim_dict(value: Any, max_keys: int = 60, max_str: int = 220) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    out: dict[str, Any] = {}
    for k in list(value.keys())[:max_keys]:
        if not isinstance(k, str):
            continue
        v = value.get(k)
        if isinstance(v, str):
            out[k] = v.strip()[:max_str]
        elif isinstance(v, (int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, list):
            cleaned: list[Any] = []
            for item in v[:30]:
                if isinstance(item, str):
                    cleaned.append(item.strip()[:max_str])
                elif isinstance(item, (int, float, bool)) or item is None:
                    cleaned.append(item)
            out[k] = cleaned
        elif isinstance(v, dict):
            out[k] = _safe_trim_dict(v, max_keys=30, max_str=max_str)
    return out


def _lang_from_page(page_context: dict[str, Any]) -> str:
    raw = str(page_context.get("lang") or "").strip().lower()
    if raw.startswith("en"):
        return "en"
    return "es"


def _load_session(session_id: str) -> dict[str, Any]:
    _db_init()
    with _db_connect() as conn:
        row = conn.execute("SELECT * FROM mcp_sessions WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return {}
    return {
        "session_id": row["session_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "user_context": _json_loads(row["user_context_json"]) or {},
        "last_page": _json_loads(row["last_page_json"]) or {},
    }


def _upsert_session(session_id: str, user_context: dict[str, Any], last_page: dict[str, Any]) -> None:
    _db_init()
    existing = _load_session(session_id)
    created_at = existing.get("created_at") or _now_iso()
    updated_at = _now_iso()
    with _db_connect() as conn:
        conn.execute(
            """
            INSERT INTO mcp_sessions (session_id, created_at, updated_at, user_context_json, last_page_json)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
              updated_at=excluded.updated_at,
              user_context_json=excluded.user_context_json,
              last_page_json=excluded.last_page_json
            """.strip(),
            (session_id, created_at, updated_at, _json_dumps(user_context), _json_dumps(last_page)),
        )


def _append_message(session_id: str, role: str, content: str) -> None:
    _db_init()
    with _db_connect() as conn:
        conn.execute(
            "INSERT INTO mcp_messages (session_id, created_at, role, content) VALUES (?, ?, ?, ?)",
            (session_id, _now_iso(), role, content),
        )


def _recent_messages(session_id: str, limit: int = 10) -> list[dict[str, str]]:
    _db_init()
    with _db_connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM mcp_messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, int(limit)),
        ).fetchall()
    msgs = [{"role": str(r["role"]), "content": str(r["content"])} for r in reversed(rows)]
    return [m for m in msgs if m.get("role") in ["system", "user", "assistant"] and m.get("content")]


def _infer_intent(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in ["precio", "cuanto cuesta", "comprar", "pagar", "plan", "suscripcion", "suscripción"]):
        return "buy"
    if any(w in t for w in ["como", "cómo", "que es", "qué es", "explica", "guia", "guía", "aprendo", "aprender"]):
        return "learn"
    return "support"


def _infer_experience(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in ["bios", "xmp", "docp", "undervolt", "overclock", "ddu", "frametime", "nvme"]):
        return "advanced"
    if any(w in t for w in ["drivers", "temperatura", "fps", "ram", "ssd", "gpu", "cpu"]):
        return "intermediate"
    return "basic"


def _merge_user_context(existing: dict[str, Any], incoming: dict[str, Any], message: str) -> dict[str, Any]:
    base = _safe_trim_dict(existing)
    inc = _safe_trim_dict(incoming)
    out = {**base, **inc}
    if "intent" not in out or not str(out.get("intent") or "").strip():
        out["intent"] = _infer_intent(message)
    if "experience_level" not in out or not str(out.get("experience_level") or "").strip():
        out["experience_level"] = _infer_experience(message)
    if "user_type" not in out or not str(out.get("user_type") or "").strip():
        out["user_type"] = "returning" if base else "new"
    out["intent"] = str(out.get("intent") or "support")[:24]
    out["experience_level"] = str(out.get("experience_level") or "basic")[:24]
    out["user_type"] = str(out.get("user_type") or "new")[:24]
    return out


def _page_provider(session_id: str, incoming: dict[str, Any]) -> dict[str, Any]:
    session_data = _load_session(session_id)
    last_page = _safe_trim_dict(session_data.get("last_page") or {})
    page = _safe_trim_dict(incoming)
    if "current_page" in page:
        last_page["current_page"] = page.get("current_page")
    if "lang" in page:
        last_page["lang"] = page.get("lang")
    if "time_on_page" in page:
        last_page["time_on_page"] = page.get("time_on_page")
    if "actions" in page and isinstance(page.get("actions"), list):
        last_page["actions"] = page.get("actions")[:30]
    return last_page


def _interaction_provider(session_id: str, incoming: dict[str, Any]) -> dict[str, Any]:
    base = _safe_trim_dict(incoming)
    history = _recent_messages(session_id, limit=8)
    base["history"] = history[-8:]
    return base


def _knowledge_provider(page_context: dict[str, Any]) -> dict[str, Any]:
    lang = _lang_from_page(page_context)
    current_page = str(page_context.get("current_page") or "")
    if current_page.startswith("/registro"):
        return (
            {"page_hint": "The user is registering hardware. Only ask for missing data."}
            if lang == "en"
            else {"page_hint": "El usuario está registrando hardware. Pedir solo datos faltantes."}
        )
    if current_page.startswith("/diagnostico"):
        return (
            {"page_hint": "The user is viewing diagnosis. Explain bottlenecks and priorities."}
            if lang == "en"
            else {"page_hint": "El usuario está viendo diagnóstico. Explicar cuellos y prioridades."}
        )
    if current_page.startswith("/chat"):
        return (
            {"page_hint": "Gaming support chat. Prioritize concrete steps and 1–2 questions."}
            if lang == "en"
            else {"page_hint": "Chat de soporte técnico gamer. Priorizar pasos concretos y 1-2 preguntas."}
        )
    return {"page_hint": "Gaming support. Keep it short and actionable."} if lang == "en" else {"page_hint": "Soporte gamer. Responder breve y accionable."}


def _suggest_actions(user_context: dict[str, Any], page_context: dict[str, Any]) -> list[dict[str, Any]]:
    lang = _lang_from_page(page_context)
    intent = str(user_context.get("intent") or "support")
    current_page = str(page_context.get("current_page") or "")
    actions: list[dict[str, Any]] = []
    if intent == "buy":
        actions.extend(
            [
                {
                    "id": "ask_budget",
                    "label": "I have a budget" if lang == "en" else "Tengo presupuesto",
                    "type": "postback",
                },
                {
                    "id": "ask_country",
                    "label": "Which country are you buying from?" if lang == "en" else "¿En qué país comprás?",
                    "type": "postback",
                },
            ]
        )
    elif intent == "learn":
        actions.extend(
            [
                {
                    "id": "explain_simple",
                    "label": "Explain it simply" if lang == "en" else "Explícamelo simple",
                    "type": "postback",
                },
                {"id": "give_steps", "label": "Give me steps" if lang == "en" else "Dame pasos", "type": "postback"},
            ]
        )
    else:
        actions.extend(
            [
                {"id": "symptom_fps", "label": "FPS drops" if lang == "en" else "Bajones de FPS", "type": "postback"},
                {
                    "id": "symptom_temps",
                    "label": "High temperatures" if lang == "en" else "Temperaturas altas",
                    "type": "postback",
                },
                {
                    "id": "symptom_network",
                    "label": "Ping / network" if lang == "en" else "Ping / red",
                    "type": "postback",
                },
            ]
        )
    if current_page and current_page != "/registro":
        actions.append(
            {
                "id": "go_registro",
                "label": "Register hardware" if lang == "en" else "Registrar hardware",
                "type": "link",
                "href": "http://127.0.0.1:5000/registro",
            }
        )
    return actions[:6]


def _action_to_message(action_id: str, lang: str) -> str | None:
    a = (action_id or "").strip().lower()
    mapping = (
        {
            "symptom_fps": "I have FPS drops and stutters. How do I diagnose it?",
            "symptom_temps": "I have high temperatures. What should I check first?",
            "symptom_network": "I have high ping or network drops. What do I do?",
            "ask_budget": "My budget is:",
            "ask_country": "I'm in:",
            "explain_simple": "Explain it in a simple way.",
            "give_steps": "Give me concrete steps.",
        }
        if lang == "en"
        else {
            "symptom_fps": "Tengo bajones de FPS y tirones. ¿Cómo lo diagnostico?",
            "symptom_temps": "Tengo temperaturas altas. ¿Qué reviso primero?",
            "symptom_network": "Tengo ping alto o cortes de red. ¿Qué hago?",
            "ask_budget": "Mi presupuesto es:",
            "ask_country": "Estoy en el país:",
            "explain_simple": "Explícamelo de forma simple.",
            "give_steps": "Dame pasos concretos.",
        }
    )
    return mapping.get(a)


def _http_post_json(url: str, payload: dict[str, Any], timeout_s: float) -> dict[str, Any] | None:
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def _ollama_chat(messages: list[dict[str, str]]) -> str:
    url = f"{OLLAMA_BASE_URL}/api/chat"
    payload = {"model": OLLAMA_MODEL, "messages": messages, "stream": False, "options": {"temperature": 0.7}}
    data = _http_post_json(url, payload, timeout_s=18.0) or {}
    msg = data.get("message") if isinstance(data.get("message"), dict) else {}
    content = (msg.get("content") or "").strip()
    return content


def _build_messages(ctx: dict[str, Any], user_message: str) -> list[dict[str, str]]:
    lang = _lang_from_page(ctx.get("page_context") or {})
    if lang == "en":
        style = (
            "Respond in English. Keep it short and clear. "
            "Adapt to the user's level (basic/intermediate/advanced). "
            "If buying intent, guide the purchase. If learning intent, explain. "
            "Ask only what's necessary (0–2 questions)."
        )
        safety = "Do not invent data. If info is missing, ask for it."
        system_lead = "You are an AI embedded in a website."
    else:
        style = (
            "Responde en español. Sé breve y clara. "
            "Adapta el nivel al usuario (basic/intermediate/advanced). "
            "Si hay intención de compra, guía. Si está aprendiendo, explica. "
            "Pregunta solo lo necesario (0–2 preguntas)."
        )
        safety = "No inventes datos. Si falta info, pídela."
        system_lead = "Eres una IA integrada en una web."
    system = {
        "role": "system",
        "content": f"{system_lead}\n{style}\n{safety}\n\nMCP_CONTEXT_JSON:\n{json.dumps(ctx, ensure_ascii=False)}",
    }
    history = ctx.get("interaction_context", {}).get("history")
    msgs: list[dict[str, str]] = [system]
    if isinstance(history, list):
        for h in history[-8:]:
            if not isinstance(h, dict):
                continue
            r = h.get("role")
            c = h.get("content")
            if r in ["user", "assistant"] and isinstance(c, str) and c.strip():
                msgs.append({"role": r, "content": c.strip()[:900]})
    msgs.append({"role": "user", "content": (user_message or "").strip()[:1200]})
    return msgs


@app.get("/mcp/health")
def mcp_health():
    return {"ok": True, "model": OLLAMA_MODEL}


@app.post("/mcp/chat")
def mcp_chat(data: MCPRequest):
    session_id = (data.session_id or "").strip()
    user_message = (data.user_message or "").strip()
    action_id = (data.action_id or "").strip()
    incoming_page = _safe_trim_dict(data.page_context or {})
    lang = _lang_from_page(incoming_page)
    if action_id and not user_message:
        user_message = _action_to_message(action_id, lang) or action_id
    if not session_id or not user_message:
        return {
            "reply": "Tell me what you need and I'll help." if lang == "en" else "Dime tu consulta y te ayudo.",
            "mcp": {"version": 1, "context": {}, "actions": []},
        }

    session_data = _load_session(session_id)
    user_ctx = _merge_user_context(session_data.get("user_context") or {}, data.user_context or {}, user_message)
    page_ctx = _page_provider(session_id, incoming_page)
    incoming_interaction = dict(data.interaction_context or {})
    if action_id:
        incoming_interaction["action_id"] = action_id
    interaction_ctx = _interaction_provider(session_id, incoming_interaction)
    knowledge_ctx = _knowledge_provider(page_ctx)

    snapshot = {
        "user_context": user_ctx,
        "page_context": page_ctx,
        "interaction_context": interaction_ctx,
        "knowledge_context": knowledge_ctx,
    }

    _upsert_session(session_id, user_ctx, page_ctx)
    _append_message(session_id, "user", user_message)

    reply = _ollama_chat(_build_messages(snapshot, user_message))
    if not reply:
        reply = (
            "I couldn't connect to Ollama. Start Ollama and try again."
            if lang == "en"
            else "No pude conectarme a Ollama. Inicia Ollama y vuelve a intentar."
        )

    _append_message(session_id, "assistant", reply)

    actions = _suggest_actions(user_ctx, page_ctx)
    return {"reply": reply, "mcp": {"version": 1, "context": snapshot, "actions": actions}}
