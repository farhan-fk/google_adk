# agent.py - Voice-enabled Customer Support Agent with Google ADK
# Production-ready with enhanced one-shot prompting for reliable tool usage

import os
import json
import re
import uuid
from datetime import datetime

from typing import Any, Dict, Optional
from dotenv import load_dotenv

# ADK imports
from google.adk.agents import Agent

# Data processing imports
import glob
import faiss
import numpy as np
import pandas as pd

# OpenAI for embeddings (you can switch to Gemini later)
from openai import OpenAI

load_dotenv()

# Initialize OpenAI client for embeddings only
openai_client = OpenAI()

# -----------------------------
# Constants & Data Setup
# -----------------------------
# Get absolute path to project_data relative to this agent.py file
_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_AGENT_DIR, "project_data")
CUSTOMERS_CSV = os.path.join(DATA_DIR, "customers_1000.csv")
ORDERS_CSV = os.path.join(DATA_DIR, "orders_1000.csv")
CANCEL_REQ_CSV = os.path.join(DATA_DIR, "cancellation_requests.csv")
RETURN_REQ_CSV = os.path.join(DATA_DIR, "return_requests.csv")
HOLD_REQ_CSV = os.path.join(DATA_DIR, "hold_requests.csv")
REMARKS_CSV = os.path.join(DATA_DIR, "order_remarks.csv")

KB_DIR = DATA_DIR
INDEX_PATH = os.path.join(DATA_DIR, "kb_index.faiss")
META_PATH = os.path.join(DATA_DIR, "kb_meta.json")
EMBED_MODEL = "text-embedding-3-small"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
EMBED_BATCHSIZE = 64

os.makedirs(DATA_DIR, exist_ok=True)

# Load data
customers_df = pd.read_csv(CUSTOMERS_CSV, dtype=str)
orders_df = pd.read_csv(ORDERS_CSV, dtype=str)

# -----------------------------
# Data Normalization
# -----------------------------
def _normalize_df(df):
    """Normalize all columns in dataframe"""
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()
    return df

customers_df = _normalize_df(customers_df)
orders_df = _normalize_df(orders_df)

# Fix numeric export issues (e.g., "1000007.0")
customers_df["id"] = customers_df["id"].str.replace(r"\.0$", "", regex=True)
orders_df["id"] = orders_df["id"].str.replace(r"\.0$", "", regex=True)
orders_df["customer_id"] = orders_df["customer_id"].str.replace(r"\.0$", "", regex=True)

# Ensure numeric types for calculations
for col in ["quantity", "price"]:
    if col in orders_df.columns:
        orders_df[col] = pd.to_numeric(orders_df[col], errors="coerce").fillna(0)

# Lowercase email for matching
customers_df["email"] = customers_df["email"].str.lower()

# Session state (in production, use proper session management)
session = {
    "verified_customer_id": None,
    "verified_masked": {}
}

# -----------------------------
# RAG Helper Functions
# -----------------------------
def _kb_paths():
    """Collect only KB-like text sources from project_data, ignoring CSVs."""
    patterns = [
        os.path.join(KB_DIR, "*.md"),
        os.path.join(KB_DIR, "*.txt")
    ]
    paths = []
    for pat in patterns:
        paths.extend(glob.glob(pat))
    return sorted([p for p in paths if not p.lower().endswith(".csv")])

def _read_text_file(path):
    """Read text file with error handling"""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def _chunk_text(text, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split text into overlapping chunks"""
    chunks = []
    i = 0
    n = len(text)
    while i < n:
        chunk = text[i : i + size].strip()
        if chunk:
            chunks.append(chunk)
        i += max(1, size - overlap)
    return chunks

def _embed_texts(texts):
    """Batch embed texts using OpenAI API with L2 normalization"""
    vecs = []
    for i in range(0, len(texts), EMBED_BATCHSIZE):
        batch = texts[i:i+EMBED_BATCHSIZE]
        emb = openai_client.embeddings.create(model=EMBED_MODEL, input=batch)
        vecs.extend([e.embedding for e in emb.data])
    arr = np.asarray(vecs, dtype="float32")
    faiss.normalize_L2(arr)  # for cosine via inner product
    return arr

def build_or_load_kb_index(force_rebuild=False):
    """
    Build or load FAISS index from knowledge base files.
    Only rebuilds if files changed or force_rebuild=True.
    This is cached - vectorization happens only once!
    """
    def _mtime(path):
        return os.path.getmtime(path) if os.path.exists(path) else 0.0
    
    kb_files = _kb_paths()
    newest_src = max([_mtime(p) for p in kb_files], default=0.0)
    newest_idx = max(_mtime(INDEX_PATH), _mtime(META_PATH))
    
    # Load existing index if it's up to date
    if (not force_rebuild) and os.path.exists(INDEX_PATH) and os.path.exists(META_PATH) and newest_idx >= newest_src:
        index = faiss.read_index(INDEX_PATH)
        with open(META_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)
        print(f"[OK] Loaded existing KB index with {len(meta.get('chunks', []))} chunks")
        return index, meta
    
    # Build new index
    print("Building KB index from documents...")
    meta = {"chunks": []}
    texts = []
    for path in kb_files:
        title = os.path.basename(path)
        body = _read_text_file(path)
        parts = _chunk_text(body)
        for j, t in enumerate(parts):
            cid = f"{title}#{j+1}"
            meta["chunks"].append({
                "id": cid,
                "source": path,
                "title": title,
                "text": t
            })
            texts.append(t)
    
    if not texts:
        # Build empty index with correct dimensionality
        print("[WARNING] No KB documents found, creating empty index")
        dim = 1536  # text-embedding-3-small
        index = faiss.IndexFlatIP(dim)
        faiss.write_index(index, INDEX_PATH)
        with open(META_PATH, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return index, meta
    
    print(f"Embedding {len(texts)} chunks...")
    vecs = _embed_texts(texts)
    dim = vecs.shape[1]
    index = faiss.IndexFlatIP(dim)  # exact search
    index.add(vecs)
    
    # Persist to disk
    faiss.write_index(index, INDEX_PATH)
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    
    print(f"[OK] Built and saved KB index with {len(texts)} chunks")
    return index, meta

# Initialize RAG at startup (only vectorizes once!)
kb_index, kb_meta = build_or_load_kb_index(force_rebuild=False)

# -----------------------------
# Helper Functions
# -----------------------------
def _norm_email(s: str) -> str:
    """Normalize email for matching"""
    return (s or "").strip().lower()

def _norm_phone(s: str) -> str:
    """Normalize phone to digits only"""
    return re.sub(r"\D+", "", (s or ""))

def _norm_name(s: str) -> str:
    """Normalize name for matching"""
    return (s or "").strip().lower()

def _mask_email(s: str) -> str:
    """Mask email for privacy (e.g., j***@gmail.com)"""
    if not s: return ""
    name, _, domain = s.partition("@")
    if len(name) <= 1: return "*" + "@" + domain
    return name[0] + "***@" + domain

def _mask_phone(s: str) -> str:
    """Mask phone for privacy (e.g., ***-***-1234)"""
    d = _norm_phone(s)
    return ("***-***-" + d[-4:]) if len(d) >= 4 else "***"

def _owns_order(order_id: str) -> bool:
    """Check if verified customer owns the order"""
    oid = str(order_id).strip()
    cid = (session.get("verified_customer_id") or "").strip()
    m = orders_df[orders_df["id"].str.strip() == oid]
    return not m.empty and (m.iloc[0]["customer_id"].strip() == cid)

def _now_iso() -> str:
    """Get current timestamp in ISO format"""
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

def _calculate_days_since(date_str: str) -> Optional[int]:
    """
    Calculate days elapsed from a given date string to today.
    Returns None if date_str is invalid.
    Supports formats: YYYY-MM-DD, MM/DD/YYYY, M/D/YYYY
    """
    if not date_str or date_str.strip() == "":
        return None

    date_str = date_str.strip()

    # Try parsing different date formats
    for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%-m/%-d/%Y"]:
        try:
            target_date = datetime.strptime(date_str, fmt)
            today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            delta = today - target_date.replace(hour=0, minute=0, second=0, microsecond=0)
            return delta.days
        except ValueError:
            continue

    return None

def _append_csv_row(path: str, row_dict: dict):
    """Append a row to CSV file"""
    df_new = pd.DataFrame([row_dict])
    header = not os.path.exists(path)
    df_new.to_csv(path, mode="a", header=header, index=False)

# -----------------------------
# Tool Functions (ADK will auto-generate schemas from these)
# -----------------------------
def verify_identity(customer_id: Optional[str] = None, email: Optional[str] = None, phone: Optional[str] = None) -> Dict[str, Any]:
    """Verify customer identity using email, phone, or customer ID"""
    email = _norm_email(email or "")
    phone = _norm_phone(phone or "")
    customer_id = (customer_id or "").strip()

    # Need at least one identifier
    if not (customer_id or email or phone):
        return {"verified": False, "reason": "need_identifier", "message": "Please provide your email, phone number, or customer ID"}

    df = customers_df.copy()

    # Search by the provided identifier
    if customer_id:
        df = df[df["id"].str.strip() == customer_id]
    elif email:
        df = df[df["email"].str.lower() == email]
    elif phone:
        df = df[df["phone"].apply(_norm_phone) == phone]

    if len(df) == 1:
        cid = df.iloc[0]["id"].strip()
        session["verified_customer_id"] = cid
        session["verified_masked"] = {
            "email": _mask_email(df.iloc[0].get("email", "")),
            "phone": _mask_phone(df.iloc[0].get("phone", "")),
            "name": df.iloc[0].get("name", "")
        }
        return {"verified": True, "customer_id": cid, "name": df.iloc[0].get("name", "")}
    elif len(df) == 0:
        return {"verified": False, "reason": "no_match", "message": "No customer found with that information"}
    else:
        return {"verified": False, "reason": "multiple_matches", "message": "Multiple accounts found, please contact support"}

def rag_search_kb(query: str, top_k: Optional[int] = None, score_thresh: Optional[float] = None) -> Dict[str, Any]:
    """Search knowledge base for FAQs, policies, and product information.

    USE THIS TOOL FOR:
    - Policy questions: "What's your return/cancellation/shipping policy?"
    - Eligibility questions: "Can I cancel a shipped order?", "Can I return opened items?"
    - Timeline questions: "How long do refunds take?", "When will my order ship?"
    - Process questions: "How do I start a return?", "How do I cancel an order?"
    - "What if..." scenarios: "What if my package is lost?", "What if I miss delivery?"
    - Any question about what customers are allowed/not allowed to do
    - General DemoMart operational information

    DO NOT USE THIS TOOL FOR:
    - Executing actual order actions → use create_order_request() instead
    - Looking up specific customer orders → use get_order() or list_orders_for_customer() instead
    - Verifying customer identity → use verify_identity() instead

    The tool searches the knowledge base and returns relevant policy excerpts with similarity scores.
    """
    # Set defaults if not provided
    if top_k is None:
        top_k = 5
    if score_thresh is None:
        score_thresh = 0.18

    if not query or kb_index.ntotal == 0:
        print(f"[RAG] Warning: Empty query or no index (query={bool(query)}, index_size={kb_index.ntotal})")
        return {"matches": [], "error": "empty_query_or_index"}

    try:
        # Create embedding for the query
        q_emb = openai_client.embeddings.create(
            model=EMBED_MODEL, input=[query]
        ).data[0].embedding
        q = np.asarray([q_emb], dtype="float32")
        faiss.normalize_L2(q)

        # Search the index
        scores, idxs = kb_index.search(q, top_k)
        scores = scores[0].tolist()
        idxs = idxs[0].tolist()

        # Filter by score threshold
        matches = []
        for s, ix in zip(scores, idxs):
            if ix == -1 or s < score_thresh:
                continue
            chunk = kb_meta["chunks"][ix]
            matches.append({
                "id": chunk["id"],
                "title": chunk["title"],
                "score": round(float(s), 4),
                "text": chunk["text"][:1800]
            })

        print(f"[RAG] Query: '{query[:50]}...' -> Found {len(matches)} matches (threshold={score_thresh})")
        if matches:
            print(f"[RAG] Top score: {matches[0]['score']}, ID: {matches[0]['id']}")
        return {"matches": matches}

    except Exception as e:
        print(f"[RAG] ERROR during search: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"matches": [], "error": str(e)}

def list_orders_for_customer(status: Optional[str] = None, limit: int = 10, sort: str = "newest", product_contains: Optional[str] = None) -> Dict[str, Any]:
    """List customer orders with optional filters"""
    cid = session.get("verified_customer_id")
    if not cid:
        return {"orders": [], "error": "not_verified"}
    
    df = orders_df[orders_df["customer_id"].str.strip() == cid].copy()
    if status:
        df = df[df["status"].str.strip() == status]
    if product_contains:
        keyword = product_contains.strip().lower()
        df = df[df["product"].str.lower().str.contains(keyword, na=False)]
    
    try:
        df["_id_num"] = df["id"].str.replace(r"\D", "", regex=True).astype(int)
        df = df.sort_values("_id_num", ascending=(sort == "oldest")).drop(columns=["_id_num"])
    except:
        df = df.sort_values("id", ascending=(sort == "oldest"))
    
    df = df.head(limit)
    return {"orders": df.to_dict(orient="records")}

def get_order(order_id: str) -> Dict[str, Any]:
    """Get specific order details by order ID"""
    cid = session.get("verified_customer_id")
    if not cid:
        return {"order": None, "error": "not_verified"}
    
    order_id = str(order_id).strip()
    row = orders_df[orders_df["id"].str.strip() == order_id]
    if row.empty:
        return {"order": None, "error": "not_found"}
    if row.iloc[0]["customer_id"].strip() != cid:
        return {"order": None, "error": "not_owned"}
    
    return {"order": row.iloc[0].to_dict()}

def customer_order_summary() -> Dict[str, Any]:
    """Get customer order summary with statistics"""
    cid = session.get("verified_customer_id")
    if not cid:
        return {"error": "not_verified"}
    
    df = orders_df[orders_df["customer_id"] == cid].copy()
    if df.empty:
        return {
            "count": 0,
            "by_status": {},
            "total_spend": 0.0,
            "avg_order_value": 0.0
        }
    
    df["line_total"] = df["quantity"] * df["price"]
    by_status = df.groupby("status").size().to_dict()
    
    return {
        "count": int(len(df)),
        "by_status": by_status,
        "total_spend": round(float(df["line_total"].sum()), 2),
        "avg_order_value": round(float(df["line_total"].mean()), 2)
    }

def create_order_request(order_id: str, action: str, reason: Optional[str] = None, condition: Optional[str] = None) -> Dict[str, Any]:
    """Create an order request (cancel, return, or hold).

    IMPORTANT: This function performs basic validation only.
    The agent MUST call rag_search_kb() BEFORE calling this function to:
    - Understand return eligibility rules (15-day window, item condition)
    - Check cancellation policy (not allowed after shipped)
    - Validate any policy constraints

    This function will enforce hard constraints like return window dates.
    """
    cid = session.get("verified_customer_id")
    if not cid:
        return {"ok": False, "error": "not_verified"}

    order_id = str(order_id).strip()
    reason = (reason or "").strip()
    condition = (condition or "").strip()

    row = orders_df.loc[orders_df["id"] == order_id]
    if row.empty:
        return {"ok": False, "outcome": "rejected", "reason_code": "not_found"}
    if row.iloc[0]["customer_id"] != cid:
        return {"ok": False, "outcome": "rejected", "reason_code": "not_owned"}

    status = row.iloc[0]["status"]

    if action == "cancel":
        if status in ["Processing", "On Hold"]:
            req_id = f"CR-{uuid.uuid4().hex[:8].upper()}"
            _append_csv_row(CANCEL_REQ_CSV, {
                "request_id": req_id, "order_id": order_id, "customer_id": cid,
                "reason": reason, "created_at": _now_iso(), "status_at_request": status
            })
            return {"ok": True, "request_id": req_id, "outcome": "accepted",
                    "message": "Cancellation request created successfully"}
        elif status == "Shipped":
            return {"ok": False, "outcome": "rejected", "reason_code": "already_shipped",
                    "message": "Cannot cancel order after it has been shipped. Please wait for delivery and request a return instead."}
        elif status == "Delivered":
            return {"ok": False, "outcome": "rejected", "reason_code": "already_delivered",
                    "message": "Cannot cancel delivered order. Please request a return instead if you want to return the item."}
        else:
            return {"ok": False, "outcome": "rejected", "reason_code": "already_cancelled",
                    "message": "This order has already been cancelled."}

    if action == "return":
        if status == "Delivered":
            # Check if within 15-day return window
            delivery_date = row.iloc[0].get("delivery_date", "")
            days_since_delivery = _calculate_days_since(delivery_date)

            if days_since_delivery is None:
                # Cannot determine delivery date - allow but log warning
                rma_id = f"RMA-{uuid.uuid4().hex[:8].upper()}"
                _append_csv_row(RETURN_REQ_CSV, {
                    "rma_id": rma_id, "order_id": order_id, "customer_id": cid,
                    "reason": reason, "condition": condition, "created_at": _now_iso()
                })
                return {"ok": True, "rma_id": rma_id, "outcome": "accepted",
                        "message": f"Return request created with RMA ID: {rma_id}. Note: Delivery date verification unavailable."}

            if days_since_delivery > 15:
                return {"ok": False, "outcome": "rejected", "reason_code": "outside_return_window",
                        "message": f"Return window has expired. Order was delivered {days_since_delivery} days ago. Returns must be initiated within 15 days of delivery per our policy.",
                        "days_since_delivery": days_since_delivery, "delivery_date": delivery_date}

            rma_id = f"RMA-{uuid.uuid4().hex[:8].upper()}"
            _append_csv_row(RETURN_REQ_CSV, {
                "rma_id": rma_id, "order_id": order_id, "customer_id": cid,
                "reason": reason, "condition": condition, "created_at": _now_iso()
            })
            return {"ok": True, "rma_id": rma_id, "outcome": "accepted",
                    "message": f"Return request created successfully. RMA ID: {rma_id}. Days since delivery: {days_since_delivery}"}
        else:
            return {"ok": False, "outcome": "rejected", "reason_code": "not_delivered",
                    "message": "Item must be delivered before you can request a return. Current status: " + status}

    if action == "hold":
        if status == "Processing":
            hold_id = f"HLD-{uuid.uuid4().hex[:8].upper()}"
            _append_csv_row(HOLD_REQ_CSV, {
                "hold_id": hold_id, "order_id": order_id, "customer_id": cid,
                "reason": reason, "created_at": _now_iso(), "expires_at": ""
            })
            return {"ok": True, "hold_id": hold_id, "outcome": "accepted",
                    "message": "Order hold request created successfully. Hold will expire in 72 hours if not updated."}
        else:
            return {"ok": False, "outcome": "rejected", "reason_code": "not_processing",
                    "message": "Can only hold orders that are in Processing status. Current status: " + status}

    return {"ok": False, "outcome": "rejected", "reason_code": "invalid_action",
            "message": "Invalid action specified. Valid actions: cancel, return, hold"}

def add_order_remark(order_id: str, remark: str, actor: str = "customer") -> Dict[str, Any]:
    """Add a remark or note to an order"""
    cid = session.get("verified_customer_id")
    if not cid:
        return {"ok": False, "error": "not_verified"}
    
    order_id = str(order_id).strip()
    remark = (remark or "").strip()
    
    if not _owns_order(order_id):
        return {"ok": False, "error": "not_owned"}
    
    entry_id = f"RMK-{uuid.uuid4().hex[:8].upper()}"
    entry = {
        "id": entry_id, "order_id": order_id, "customer_id": cid, 
        "remark": remark, "actor": actor, "created_at": _now_iso()
    }
    _append_csv_row(REMARKS_CSV, entry)
    return {"ok": True, "entry": entry}

def list_order_remarks(order_id: str, limit: int = 10) -> Dict[str, Any]:
    """List remarks/notes attached to an order"""
    cid = session.get("verified_customer_id")
    if not cid:
        return {"remarks": [], "error": "not_verified"}
    
    order_id = str(order_id).strip()
    
    if not _owns_order(order_id):
        return {"remarks": [], "error": "not_owned"}
    
    if os.path.exists(REMARKS_CSV):
        df = pd.read_csv(REMARKS_CSV, dtype=str)
        df = df.loc[df["order_id"] == order_id].sort_values("created_at", ascending=False).head(limit)
        return {"remarks": df.to_dict(orient="records")}
    else:
        return {"remarks": []}

# -----------------------------
# Create Agents - Both Voice and Chat Support
# -----------------------------
# This module creates two specialized agents:
# 1. chat_agent - For text-based interactions (default)
# 2. voice_agent - For voice-based interactions
#
# USAGE:
#   Text mode: Use root_agent or chat_agent directly
#   Voice mode: Use voice_agent or get_agent("voice")
#
# EXAMPLES:
#   # For text-based chat
#   response = root_agent.generate_response(user_input)
#
#   # For voice interaction
#   voice_response = voice_agent.generate_response(audio_input)
#   # OR
#   agent = get_agent("voice")
#   response = agent.generate_response(audio_input)
# -----------------------------

# Shared instruction for both agents
_SHARED_INSTRUCTION = """
You are a friendly customer support assistant for an e-commerce company.

KEY RULES:
==========

1. VERIFICATION (Required for personal data)
   - Before accessing orders/account info → Call verify_identity()
   - Ask for: email OR phone OR customer_id (just ONE)
   - Examples:
     * "Show my orders" → Ask "What's your email address?"
     * User gives email → Call verify_identity(email="...")
     * "I'm john@email.com" → Call verify_identity(email="john@email.com")

2. KNOWLEDGE BASE (For policies/general info)
   - ALWAYS call rag_search_kb() for these question patterns:
     * Policy questions: "What's your return/cancellation/shipping/warranty policy?"
     * Eligibility questions: "Can I cancel a shipped order?", "Am I able to return this?"
     * Timeline questions: "How long do refunds take?", "When will my order ship?"
     * Process questions: "How do I start a return?", "How do I cancel an order?"
     * "What if..." scenarios: "What if my package is lost?", "What if it's already shipped?"
     * General questions about what customers can/cannot do

   - Example tool calls:
     * "What's your return policy?" → rag_search_kb(query="return policy")
     * "Can I cancel a shipped order?" → rag_search_kb(query="cancel shipped order policy")
     * "How long for refunds?" → rag_search_kb(query="refund timeline")
     * "What if my order is delayed?" → rag_search_kb(query="delayed order policy")

   - **CRITICAL**: ONLY cite information from RAG search results
   - **NEVER** answer policy questions from your general knowledge or training data
   - If RAG returns no results or low-confidence matches:
     * DO NOT make up an answer from general knowledge
     * Say: "I don't have specific information on that in our policy documents.
       Let me escalate this to a human agent who can help you."
   - How to cite policy answers:
     * ✅ GOOD: "Per our policy, returns must be within 15 days of delivery" (from RAG)
     * ✅ GOOD: "According to our cancellation policy, orders can only be cancelled while Processing" (from RAG)
     * ❌ BAD: "Generally, most companies allow returns within 30 days" (general knowledge)
     * ❌ BAD: "I'm having trouble retrieving the policy, but typically refunds take 5-10 days" (guessing)
   - If user asks about eligibility BEFORE taking action, search KB first to educate them

3. POLICY-BASED VALIDATION WORKFLOW (CRITICAL - ALWAYS FOLLOW)
   ========================================================================
   BEFORE executing ANY order action (cancel/return/hold), you MUST:

   Step 1: Call rag_search_kb() to understand policy constraints
           Examples:
           - Return request → rag_search_kb(query="return policy eligibility 15 day window")
           - Cancel request → rag_search_kb(query="cancellation policy shipped orders")
           - Hold request → rag_search_kb(query="order hold policy")

   Step 2: Review the policy results and explain constraints to user
           - Return: "Per our policy, returns must be within 15 days of delivery"
           - Cancel: "Orders can only be cancelled while Processing or On Hold"
           - Condition requirements, non-returnable items, etc.

   Step 3: Get order details with get_order() to check status and dates

   Step 4: Validate against policy (the tool will also validate):
           - For returns:
             * CRITICAL: Status MUST be "Delivered" (not "Shipped"!)
             * "Shipped" means in transit - customer doesn't have it yet
             * Check delivery_date exists and is within 15-day window
             * If status is "Shipped", explain: "Your order is still in transit.
               You'll be able to request a return once it's delivered."
           - For cancellations: Check if status is Processing/On Hold
           - Explain to user if request doesn't meet policy requirements

   Step 5: Only if eligible, call create_order_request()

   NEVER skip Step 1 (RAG check) - policies may contain important constraints
   that the user needs to understand before action is taken.

4. ORDER ACTIONS (After verification and policy validation)
   - List orders → list_orders_for_customer()
   - Get specific order → get_order(order_id="...")
   - Cancel/Return/Hold → MUST follow Step 1-5 above → create_order_request(order_id="...", action="...")
   - Order summary → customer_order_summary()

NEVER:
- Access orders without verify_identity() first
- Answer policy questions without calling rag_search_kb() FIRST
- Use your general knowledge for policies (return, cancellation, shipping, refund, warranty, etc.)
- Make up policy information if RAG returns no results - escalate to human instead
- Say "generally" or "typically" when discussing policies - cite specific KB results
- Say "I can't help" when a tool exists - USE THE TOOL!

SIMPLE FLOW:
User asks about "my orders" → verify_identity() → list_orders_for_customer()
User asks about "return policy" → rag_search_kb(query="return policy")
User says "cancel order 123" → verify_identity() → create_order_request(order_id="123", action="cancel")

HYBRID SCENARIOS (Question + Action):
==================================
When user asks about eligibility/policy AND wants to take action:

1. General question first, then specific action:
   User: "Can I cancel my order?"
   → rag_search_kb(query="cancellation policy eligibility")
   → Explain: "You can cancel if Processing/On Hold, but not if Shipped/Delivered"
   → Ask: "Would you like me to check your specific order status?"
   → If yes: verify_identity() → rag_search_kb() → get_order() → create_order_request() if eligible

2. Direct action request (most common):
   User: "I want to return my order" or "Cancel order 123"
   → MANDATORY: rag_search_kb(query="return policy 15 day window") FIRST
   → verify_identity()
   → get_order(order_id="...")
   → Check order status FIRST:
     * If status="Shipped": Explain "Your order is in transit. Returns are only
       available after delivery. You can request a return once it arrives."
     * If status="Delivered": Check delivery_date and calculate days
   → Explain policy constraints ("Returns within 15 days of delivery date")
   → If eligible: create_order_request()
   → If not eligible: Explain why and cite policy

3. Ambiguous request (no order ID):
   User: "I want to cancel my order" (no order ID given)
   → rag_search_kb(query="cancellation policy")
   → If no order ID provided, ask: "Which order would you like to cancel?"
   → verify_identity() → list_orders_for_customer() → follow Step 1-5 workflow

4. User asks "what if" during action:
   User: "Cancel order 123" → You call verify_identity()
   User: "Wait, what if it's already shipped?"
   → rag_search_kb(query="cancel shipped order")
   → Explain policy, then ask if they still want to proceed

Remember: ALWAYS call rag_search_kb() BEFORE executing order actions.
         When in doubt, educate with RAG first, then execute action.
"""

_VOICE_SPECIFIC = """

VOICE BEST PRACTICES:
- Keep responses short and conversational
- Say "Let me check..." before calling tools
- Summarize long lists: "You have 8 orders, your most recent is..."
- Confirm destructive actions: "Just to confirm, cancel order 1000123?"
"""

_CHAT_SPECIFIC = """

CHAT BEST PRACTICES:
- Use clear formatting with bullet points and line breaks
- You can provide more detailed responses than voice mode
- For order lists, display in a structured format
- Use markdown for emphasis when helpful
- Confirm destructive actions: "Are you sure you want to cancel order 1000123?"
"""

# Shared tools list
_AGENT_TOOLS = [
    verify_identity,
    rag_search_kb,
    list_orders_for_customer,
    get_order,
    customer_order_summary,
    create_order_request,
    add_order_remark,
    list_order_remarks,
]

# Voice Agent (original)
voice_agent = Agent(
    name="customer_support_voice_agent",
    model="gemini-2.0-flash-live-001",  # Voice-enabled model
    instruction=_SHARED_INSTRUCTION + _VOICE_SPECIFIC,
    tools=_AGENT_TOOLS
)

# Chat Agent (new)
chat_agent = Agent(
    name="customer_support_chat_agent",
    model="gemini-2.0-flash-live-001",  # Fast chat model
    instruction=_SHARED_INSTRUCTION + _CHAT_SPECIFIC,
    tools=_AGENT_TOOLS
)

# -----------------------------
# Agent Selection and Routing
# -----------------------------

def get_agent(mode: str = "chat"):
    """
    Get the appropriate agent based on interaction mode.

    Args:
        mode: Either "chat" for text-based interaction or "voice" for voice-based

    Returns:
        Agent instance configured for the requested mode
    """
    if mode.lower() == "voice":
        return voice_agent
    else:
        return chat_agent

# VOICE VERSION - Only text chat mode works
# Model: gemini-2.0-flash-live-001 (supports generateContent API for text)
# ✅ Voice mode will work
# ❌ Text chat mode will fail (404 error - model doesn't support bidi/voice streaming)
root_agent = voice_agent

# -----------------------------
# Smart Agent Router
# -----------------------------

class MultiModalAgent:
    """
    Smart agent router that automatically switches between voice and chat models.

    The Google ADK Agent API uses run_async() for async execution or run_live()
    for live/streaming execution. This class helps you select the right agent
    (voice vs chat) based on your input mode.

    Usage:
        smart_agent = MultiModalAgent()

        # For text input (uses chat agent with gemini-2.0-flash-live-001)
        agent = smart_agent.process(message="What's my order status?", mode="chat")
        response = await agent.run_async(user_message="What's my order status?")

        # For voice input (uses voice agent with gemini-2.0-flash-live-001)
        agent = smart_agent.process(message="", mode="voice")
        response = await agent.run_live()  # For real-time voice streaming

        # Or use switch_mode first, then get the agent
        smart_agent.switch_mode("voice")
        agent = smart_agent.get_current_agent()
        response = await agent.run_live()
    """

    def __init__(self):
        self.voice_agent = voice_agent
        self.chat_agent = chat_agent
        self.current_mode = "chat"

    def process(self, message, mode=None, **kwargs):
        """
        Process user input and route to appropriate agent.

        Args:
            message: Text or audio message from user
            mode: Force specific mode ("voice" or "chat"). If None, defaults to chat.
            **kwargs: Additional arguments to pass to the agent's run method

        Returns:
            Agent instance ready for run_async() or run_live()
        """
        # Set mode (default to chat if not specified)
        if mode:
            self.current_mode = mode.lower()

        # Select and return appropriate agent
        return self.voice_agent if self.current_mode == "voice" else self.chat_agent

    def switch_mode(self, mode: str):
        """Explicitly switch between voice and chat modes."""
        if mode.lower() not in ["voice", "chat"]:
            raise ValueError("Mode must be either 'voice' or 'chat'")
        self.current_mode = mode.lower()
        return self.current_mode

    def get_current_agent(self):
        """Get the currently active agent."""
        return self.voice_agent if self.current_mode == "voice" else self.chat_agent

# Create smart agent instance
smart_agent = MultiModalAgent()