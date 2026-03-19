from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import httpx, json, os, time, uuid, asyncio
from pathlib import Path

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory session store (TTL 2 saat) ──────────────────────────
SESSIONS: dict[str, dict] = {}
SESSION_TTL = 7200

def cleanup():
    now = time.time()
    expired = [k for k, v in SESSIONS.items() if now - v.get("_ts", 0) > SESSION_TTL]
    for k in expired:
        del SESSIONS[k]

# ── Models ────────────────────────────────────────────────────────
class SessionPayload(BaseModel):
    sid: str
    model_config = {"extra": "allow"}

class AnalyzeRequest(BaseModel):
    code: str
    lang: str = "Python"

# ── Health ────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok", "sessions": len(SESSIONS)}

# ── Session endpoints ─────────────────────────────────────────────
@app.post("/api/session")
async def save_session(request: Request):
    cleanup()
    data = await request.json()
    sid = data.get("sid")
    if not sid:
        raise HTTPException(400, "sid required")
    data["_ts"] = time.time()
    SESSIONS[sid] = data
    return {"ok": True, "sid": sid}

@app.get("/api/session/{sid}")
def get_session(sid: str):
    cleanup()
    if sid not in SESSIONS:
        raise HTTPException(404, "Session not found or expired")
    return SESSIONS[sid]

# ── Claude API proxy (keeps API key server-side) ──────────────────
@app.post("/api/analyze")
async def analyze_code(req: AnalyzeRequest):
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise HTTPException(503, "ANTHROPIC_API_KEY not configured")

    prompt = f"""Sen bir yazılım karbon ayak izi analistisisin. Aşağıdaki {req.lang} kodunu analiz et ve SADECE JSON formatında yanıt ver (markdown yok, açıklama yok):

```
{req.code[:3000]}
```

JSON şeması:
{{
  "co2_grams": <float>,
  "energy_kwh": <float>,
  "duration_s": <float>,
  "cpu_pct": <int 0-100>,
  "ram_pct": <int 0-100>,
  "io_pct": <int 0-100>,
  "trees_daily": <float>,
  "lightbulb_mins": <int>,
  "scooter_meters": <int>,
  "complexity": <"O(1)"|"O(n)"|"O(n log n)"|"O(n²)"|"O(n³+)">,
  "findings": [
    {{"icon": "⚡", "text": "<Türkçe bulgu max 80 karakter>"}},
    {{"icon": "🔄", "text": "<Türkçe bulgu max 80 karakter>"}},
    {{"icon": "💡", "text": "<Türkçe öneri max 80 karakter>"}}
  ],
  "scenario_name": "<max 25 karakter>"
}}

TR elektrik şebekesi: 450 gCO2/kWh. Gerçekçi tahmin yap."""

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1000,
                "messages": [{"role": "user", "content": prompt}],
            },
        )

    if resp.status_code != 200:
        raise HTTPException(502, f"Claude API error: {resp.status_code}")

    raw = resp.json()["content"][0]["text"]
    clean = raw.replace("```json", "").replace("```", "").strip()
    try:
        result = json.loads(clean)
    except Exception:
        raise HTTPException(502, "JSON parse error from Claude")

    return result

# ── Serve HTML (with injected base URL) ───────────────────────────
HTML_PATH = Path(__file__).parent / "green-build.html"

@app.get("/")
@app.get("/green-build.html")
async def serve_html(request: Request):
    if not HTML_PATH.exists():
        raise HTTPException(404, "green-build.html not found")

    base_url = str(request.base_url).rstrip("/")
    content = HTML_PATH.read_text(encoding="utf-8")

    # Inject real base URL so QR codes work correctly
    content = content.replace(
        "const base = location.origin + location.pathname;",
        f"const base = '{base_url}/green-build.html';"
    )
    # Route analyze calls through server proxy
    content = content.replace(
        "https://api.anthropic.com/v1/messages",
        "/api/analyze-proxy"
    )
    return HTMLResponse(content)

# ── Analyze proxy endpoint (called from browser) ──────────────────
# The HTML still calls fetch() but we intercept and re-route via /api/analyze
@app.post("/api/analyze-proxy")
async def analyze_proxy(request: Request):
    """Transparent proxy: browser sends Anthropic-format request, we forward via server key."""
    body = await request.json()
    # Extract user message content
    messages = body.get("messages", [])
    if not messages:
        raise HTTPException(400, "no messages")
    code_content = messages[0].get("content", "")

    # Parse lang and code from the prompt
    lang = "Python"
    for l in ["JavaScript","TypeScript","Java","C++","C#","Go","Rust","SQL"]:
        if l.lower() in code_content.lower():
            lang = l
            break

    # Extract code block
    import re
    match = re.search(r'```\n?(.*?)```', code_content, re.DOTALL)
    code = match.group(1) if match else code_content[:2000]

    return await analyze_code(AnalyzeRequest(code=code, lang=lang))
