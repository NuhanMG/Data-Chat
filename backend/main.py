"""
FastAPI Backend for Chat-with-DB
Wraps QueryAgentEnhanced with REST API endpoints for the React frontend.
"""

import os
import sys
import json
import glob
import sqlite3
import logging
import io
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

import pandas as pd
import requests as http_requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# Add parent directory to path so we can import existing modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from QueryAgent_Ollama_Enhanced import QueryAgentEnhanced
from conversation_manager import ConversationState, parse_datetime
from dataframe_factory import DataFrameFactory, ensure_pandas, get_backend_name

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state  (single-user for now; will be per-session later)
# ---------------------------------------------------------------------------
agent: Optional[QueryAgentEnhanced] = None
conversation_state: Optional[ConversationState] = None
last_query_df: Optional[pd.DataFrame] = None  # cached for export

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONVERSATIONS_DIR = os.path.join(PROJECT_ROOT, "conversations")
DB_SCAN_DIR = PROJECT_ROOT  # Scan for .db files here


# ---------------------------------------------------------------------------
# Pydantic request / response models
# ---------------------------------------------------------------------------
class InitializeRequest(BaseModel):
    db_path: str
    vector_db_path: str = "./chroma_db_768dim"
    model: str = "qwen2.5:7b"


class ChatRequest(BaseModel):
    question: str
    selected_tables: Optional[List[str]] = None


class ExportRequest(BaseModel):
    format: str = "csv"  # csv | excel


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(CONVERSATIONS_DIR, exist_ok=True)
    logger.info("🚀 Chat-with-DB API started")
    yield
    logger.info("👋 Shutting down")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="Chat-with-DB API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
def _ensure_conversations_dir():
    os.makedirs(CONVERSATIONS_DIR, exist_ok=True)


def _serialize_message(msg) -> Dict[str, Any]:
    """Convert a conversation Message object to a JSON-friendly dict."""
    
    # 1. Reconstruct visualization object
    viz_payload = None
    if getattr(msg, "visualization", None):
        viz_payload = {
            "type": msg.visualization,
            "rationale": getattr(msg, "metadata", {}).get("rationale", "")
        }
        
        # Parse figure JSON string back into a JSON object so it doesn't double-encode
        figure_json_str = getattr(msg, "figure_json", None)
        if figure_json_str:
            try:
                viz_payload["figure_json"] = json.loads(figure_json_str)
            except Exception as e:
                logger.warning(f"Failed to parse figure_json in history: {e}")
                viz_payload["figure_json"] = None

    # 2. Reconstruct data table object
    data_payload = None
    snapshot = getattr(msg, "dataframe_snapshot", None)
    if snapshot and isinstance(snapshot, dict):
        data_payload = {
            "columns": snapshot.get("columns", []),
            "rows": snapshot.get("rows", []),  # This will now contain the 500 display rows
            "total_rows": snapshot.get("row_count", 0),
            "backend": "pandas"
        }

    return {
        "role": getattr(msg, "role", "unknown"),
        "content": getattr(msg, "content", ""),
        "timestamp": msg.timestamp.isoformat() if hasattr(msg, "timestamp") else datetime.now().isoformat(),
        "sql_query": getattr(msg, "sql_query", None),
        "visualization": viz_payload,
        "data": data_payload,
        "error": getattr(msg, "metadata", {}).get("error", None)
    }


# ---------------------------------------------------------------------------
# ROUTES: Databases
# ---------------------------------------------------------------------------
@app.get("/api/databases")
async def list_databases():
    """List all .db files found in the project directory."""
    db_files = []
    for pattern in ["*.db", "**/*.db"]:
        for path in glob.glob(os.path.join(DB_SCAN_DIR, pattern), recursive=True):
            rel = os.path.relpath(path, DB_SCAN_DIR)
            size_mb = round(os.path.getsize(path) / (1024 * 1024), 2)
            db_files.append({"name": rel, "path": path, "size_mb": size_mb})
    # Deduplicate by path
    seen = set()
    unique = []
    for d in db_files:
        if d["path"] not in seen:
            seen.add(d["path"])
            unique.append(d)
    return {"databases": unique}


@app.get("/api/databases/{db_name:path}/tables")
async def list_tables(db_name: str):
    """List tables and row counts for a given database."""
    db_path = os.path.join(DB_SCAN_DIR, db_name)
    if not os.path.exists(db_path):
        raise HTTPException(404, f"Database not found: {db_name}")
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        tables_raw = cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()

        tables = []
        for (tbl,) in tables_raw:
            row_count = cursor.execute(f"SELECT COUNT(*) FROM \"{tbl}\"").fetchone()[0]
            # Get column info
            cols_raw = cursor.execute(f'PRAGMA table_info("{tbl}")').fetchall()
            columns = [{"name": c[1], "type": c[2] or "TEXT"} for c in cols_raw]
            tables.append({
                "name": tbl,
                "row_count": row_count,
                "columns": columns,
            })
        conn.close()
        return {"tables": tables}
    except Exception as e:
        raise HTTPException(500, str(e))


# ---------------------------------------------------------------------------
# ROUTES: Models (Ollama)
# ---------------------------------------------------------------------------
@app.get("/api/models")
async def list_models():
    """Query Ollama for available models."""
    try:
        resp = http_requests.get("http://localhost:11434/api/tags", timeout=5)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        return {
            "models": [
                {"name": m["name"], "size": m.get("size", 0)}
                for m in models
            ]
        }
    except Exception:
        # Fallback list if Ollama is not running
        return {
            "models": [
                {"name": "qwen2.5:7b", "size": 0},
                {"name": "qwen2.5:14b", "size": 0},
                {"name": "llama3.2:3b", "size": 0},
                {"name": "gemma3:4b", "size": 0},
                {"name": "qwen3:8b", "size": 0},
                {"name": "deepseek-r1:8b", "size": 0},
            ]
        }


# ---------------------------------------------------------------------------
# ROUTES: Agent initialization
# ---------------------------------------------------------------------------
@app.post("/api/agent/initialize")
async def initialize_agent(req: InitializeRequest):
    """Initialize QueryAgentEnhanced with the given settings."""
    global agent, conversation_state

    db_path = req.db_path
    # Resolve relative paths against project root
    if not os.path.isabs(db_path):
        db_path = os.path.join(PROJECT_ROOT, db_path)

    vec_path = req.vector_db_path
    if not os.path.isabs(vec_path):
        vec_path = os.path.join(PROJECT_ROOT, vec_path)

    if not os.path.exists(db_path):
        raise HTTPException(404, f"Database not found: {db_path}")

    try:
        conversation_state = ConversationState()
        agent = QueryAgentEnhanced(
            source_db_path=db_path,
            vector_db_path=vec_path,
            llm_model=req.model,
            conversation_state=conversation_state,
        )
        return {"status": "ok", "message": f"Agent ready ({req.model})"}
    except Exception as e:
        logger.error(f"Agent init failed: {e}", exc_info=True)
        raise HTTPException(500, str(e))


# ---------------------------------------------------------------------------
# ROUTES: Chat
# ---------------------------------------------------------------------------
@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Process a user question and return the answer."""
    global agent, last_query_df

    if not agent:
        raise HTTPException(400, "Agent not initialized. Call /api/agent/initialize first.")

    if not req.question.strip():
        raise HTTPException(400, "Question cannot be empty")

    try:
        result = agent.answer_question_with_context(
            req.question,
            selected_tables=req.selected_tables,
        )

        # --- Serialize response for JSON ---
        response: Dict[str, Any] = {
            "success": result.get("success", False),
            "answer": result.get("answer", ""),
            "sql_query": result.get("sql_query"),
            "intent": result.get("intent"),
            "error": result.get("error"),
        }

        # DataFrame → records + metadata
        df = result.get("data")
        if df is not None and not DataFrameFactory.empty_check(df):
            df_display = ensure_pandas(df, max_rows=500)
            last_query_df = ensure_pandas(df)  # full copy for export
            response["data"] = {
                "columns": list(df_display.columns),
                "rows": json.loads(df_display.to_json(orient="records", date_format="iso")),
                "total_rows": DataFrameFactory.get_length(df),
                "backend": get_backend_name(df),
            }
        else:
            last_query_df = None
            response["data"] = None

        # Plotly figure → JSON object (client renders)
        viz = result.get("visualization")
        if viz and viz.get("chart"):
            try:
                fig = viz["chart"]
                # Send as proper JSON object, not a string-within-a-string
                figure_data = json.loads(fig.to_json())
                response["visualization"] = {
                    "figure_json": figure_data,
                    "type": viz.get("type"),
                    "rationale": viz.get("rationale"),
                }
                logger.info(f"✅ Visualization serialized: type={viz.get('type')}, "
                           f"traces={len(figure_data.get('data', []))}")
            except Exception as ve:
                logger.error(f"Viz serialization error: {ve}", exc_info=True)
                response["visualization"] = None
        else:
            if viz is None:
                logger.info("ℹ️ No visualization generated for this query")
            response["visualization"] = None

        # Save conversation
        _save_current_conversation()

        return response

    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(500, str(e))


# ---------------------------------------------------------------------------
# ROUTES: Conversations
# ---------------------------------------------------------------------------
@app.get("/api/conversations")
async def list_conversations():
    """List saved conversation files."""
    _ensure_conversations_dir()
    files = [f for f in os.listdir(CONVERSATIONS_DIR) if f.endswith(".json")]
    files.sort(key=lambda x: os.path.getmtime(os.path.join(CONVERSATIONS_DIR, x)), reverse=True)

    conversations = []
    for f in files:
        try:
            with open(os.path.join(CONVERSATIONS_DIR, f)) as fh:
                data = json.load(fh)
            title = "New Conversation"
            for msg in data.get("messages", []):
                if msg["role"] == "user":
                    content = msg["content"]
                    title = (content[:40] + "...") if len(content) > 40 else content
                    break
            ts = data.get("start_time", datetime.now().isoformat())
            conversations.append({
                "id": f.replace(".json", ""),
                "filename": f,
                "title": title,
                "timestamp": ts,
                "message_count": data.get("message_count", 0),
            })
        except Exception:
            continue
    return {"conversations": conversations}


@app.get("/api/conversations/{conv_id}")
async def get_conversation(conv_id: str):
    """Load a specific conversation."""
    global conversation_state, agent
    filepath = os.path.join(CONVERSATIONS_DIR, f"{conv_id}.json")
    if not os.path.exists(filepath):
        raise HTTPException(404, "Conversation not found")
    try:
        with open(filepath) as f:
            data = json.load(f)

        conversation_state = ConversationState()
        conversation_state.import_conversation(data)
        if agent:
            agent.conversation_state = conversation_state

        # Return messages
        messages = [_serialize_message(m) for m in conversation_state.messages]
        return {"id": conv_id, "messages": messages}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.delete("/api/conversations/{conv_id}")
async def delete_conversation(conv_id: str):
    """Delete a conversation."""
    global conversation_state, agent
    filepath = os.path.join(CONVERSATIONS_DIR, f"{conv_id}.json")
    if os.path.exists(filepath):
        os.remove(filepath)
    # Reset state
    conversation_state = ConversationState()
    if agent:
        agent.conversation_state = conversation_state
    return {"status": "deleted"}


@app.post("/api/conversations/new")
async def new_conversation():
    """Start a new conversation."""
    global conversation_state, agent
    conversation_state = ConversationState()
    if agent:
        agent.conversation_state = conversation_state
    return {"id": conversation_state.conversation_id, "status": "created"}


# ---------------------------------------------------------------------------
# ROUTES: Export
# ---------------------------------------------------------------------------
@app.get("/api/export/{fmt}")
async def export_data(fmt: str):
    """Export last query result as CSV or Excel."""
    global last_query_df
    if last_query_df is None or last_query_df.empty:
        raise HTTPException(400, "No data to export")

    buf = io.BytesIO()
    if fmt == "csv":
        last_query_df.to_csv(buf, index=False)
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=query_result.csv"},
        )
    elif fmt in ("excel", "xlsx"):
        last_query_df.to_excel(buf, index=False, engine="openpyxl")
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=query_result.xlsx"},
        )
    else:
        raise HTTPException(400, f"Unsupported format: {fmt}. Use 'csv' or 'excel'.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _save_current_conversation():
    """Persist current conversation to disk."""
    global conversation_state
    if conversation_state and conversation_state.messages:
        _ensure_conversations_dir()
        data = conversation_state.export_conversation()
        filename = f"{conversation_state.conversation_id}.json"
        with open(os.path.join(CONVERSATIONS_DIR, filename), "w") as f:
            json.dump(data, f, indent=2)
