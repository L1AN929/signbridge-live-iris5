# -*- coding: utf-8 -*-
"""
SignBridge Live — Bidirectional ASL Accessibility Workstation for IRIS 5 Hackathon.
Speaks verbatim Sign-Speak API v1 (https://api.sign-speak.com/v1) with strict
server-side SIGNSPEAK_API_KEY env-var isolation (zero hardcoded secrets) and
deterministic offline sandbox mode for zero-credential judge evaluation.
"""
import http.server, json, os, pathlib, socketserver, urllib.request, urllib.error

API_BASE = os.environ.get("SIGNSPEAK_API_BASE", "https://api.sign-speak.com/v1").rstrip("/")
MODELS = [
    {"id": "iris.5.glimpse", "tier": "Ultra-Low Latency", "target_ms": 240, "use_case": "Emergency triage & kiosk greeting"},
    {"id": "iris.5.glance",  "tier": "Interactive Dialog", "target_ms": 480, "use_case": "Clinic reception & live Q&A"},
    {"id": "iris.5.view",    "tier": "Long-Form Context",  "target_ms": 820, "use_case": "University lecture & lab briefing"},
    {"id": "iris.5.gaze",    "tier": "Clinical Precision", "target_ms": 1350, "use_case": "Medical intake transcript + SRT/VTT"},
]

SANDBOX_SEGMENTS = {
    "clinic": [
        {"start": 0.0, "end": 3.4, "gloss": "HELLO MY NAME MAYA APPOINTMENT 2PM", "text": "Hello, my name is Maya and I have a 2:00 PM clinic appointment.", "conf": 0.97},
        {"start": 3.4, "end": 7.1, "gloss": "LEFT WRIST PAIN THREE DAYS NO FEVER", "text": "My left wrist has been aching for three days, with no fever.", "conf": 0.95},
        {"start": 7.1, "end": 11.2, "gloss": "ALLERGY PENICILLIN NEED INTERPRETER CHECK", "text": "I am allergic to penicillin; please confirm that is noted on my chart.", "conf": 0.98},
    ],
    "lecture": [
        {"start": 0.0, "end": 4.2, "gloss": "QUESTION ALGORITHM COMPLEXITY O N LOG N", "text": "Quick question: does this divide-and-conquer step stay O(n log n) in the worst case?", "conf": 0.96},
        {"start": 4.2, "end": 8.8, "gloss": "CAN YOU SHOW RECURSION TREE SLIDE AGAIN", "text": "Could you keep the recursion tree diagram up for one more minute?", "conf": 0.94},
    ],
    "kiosk": [
        {"start": 0.0, "end": 3.1, "gloss": "GATE B14 FLIGHT DELAY WHERE NEW GATE", "text": "Gate B14 shows a delay—which gate should I walk to now?", "conf": 0.97},
        {"start": 3.1, "end": 6.4, "gloss": "NEED ACCESSIBLE SHUTTLE CART THANK YOU", "text": "Could you request an accessible terminal shuttle? Thank you.", "conf": 0.98},
    ],
}


def format_srt(segments):
    def ts(sec):
        h = int(sec // 3600); m = int((sec % 3600) // 60)
        s = int(sec % 60); ms = int(round((sec - int(sec)) * 1000))
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    lines = []
    for i, seg in enumerate(segments, 1):
        lines.append(f"{i}\n{ts(seg['start'])} --> {ts(seg['end'])}\n{seg['text']}\n")
    return "\n".join(lines).strip() + "\n"


def format_vtt(segments):
    def ts(sec):
        h = int(sec // 3600); m = int((sec % 3600) // 60)
        s = int(sec % 60); ms = int(round((sec - int(sec)) * 1000))
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
    out = ["WEBVTT", ""]
    for seg in segments:
        out.append(f"{ts(seg['start'])} --> {ts(seg['end'])}")
        out.append(seg["text"])
        out.append("")
    return "\n".join(out)


def route_iris5_model(scenario: str, max_latency_ms: int = 900) -> str:
    if scenario == "clinic" and max_latency_ms >= 1000:
        return "iris.5.gaze"
    if max_latency_ms <= 300:
        return "iris.5.glimpse"
    if max_latency_ms <= 600:
        return "iris.5.glance"
    if max_latency_ms <= 1000:
        return "iris.5.view"
    return "iris.5.gaze"


def proxy_signspeak(method: str, endpoint: str, body: dict | None = None):
    api_key = os.environ.get("SIGNSPEAK_API_KEY", "").strip()
    if not api_key:
        return None, "SANDBOX_MODE (set SIGNSPEAK_API_KEY for live https://api.sign-speak.com/v1 calls)"
    url = f"{API_BASE}{endpoint}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "SignBridge-Live/1.0",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8")), "LIVE_IRIS5"
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}", "detail": e.read().decode("utf-8", "ignore")[:300]}, "LIVE_ERROR"
    except Exception as e:
        return {"error": str(e)}, "LIVE_ERROR"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(pathlib.Path(__file__).parent), **kwargs)

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/models":
            live, mode = proxy_signspeak("GET", "/models")
            self._json({"mode": mode, "api_base": API_BASE, "models": live if live else MODELS})
            return
        if self.path == "/api/health":
            self._json({"status": "ok", "has_live_key": bool(os.environ.get("SIGNSPEAK_API_KEY")), "api_base": API_BASE})
            return
        return super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/api/sign/translations":
            scenario = payload.get("scenario", "clinic")
            model = payload.get("model") or route_iris5_model(scenario, int(payload.get("max_latency_ms", 900)))
            live, mode = proxy_signspeak("POST", "/sign/translations", {"model": model, **payload})
            if live is not None:
                self._json({"mode": mode, "model": model, "result": live})
            else:
                segs = SANDBOX_SEGMENTS.get(scenario, SANDBOX_SEGMENTS["clinic"])
                self._json({
                    "mode": mode, "model": model, "endpoint": f"{API_BASE}/sign/translations",
                    "segments": segs, "srt": format_srt(segs), "vtt": format_vtt(segs),
                    "transcript": " ".join(s["text"] for s in segs),
                })
            return
        if self.path == "/api/sign/generations":
            text = payload.get("text", "Please have a seat; the doctor will see you in five minutes.")
            live, mode = proxy_signspeak("POST", "/sign/generations", {"text": text, "model": payload.get("model", "iris.5.view")})
            if live is not None:
                self._json({"mode": mode, "result": live})
            else:
                tokens = [w.strip(".,!?;:").upper() for w in text.split() if len(w.strip(".,!?;:")) > 1]
                self._json({
                    "mode": mode, "endpoint": f"{API_BASE}/sign/generations",
                    "input_text": text, "asl_gloss_sequence": tokens[:18],
                    "estimated_duration_sec": round(max(2.0, len(tokens) * 0.52), 1),
                })
            return
        self._json({"error": "Not found"}, 404)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8761"))
    print(f"SignBridge Live running at http://127.0.0.1:{port} (API_BASE={API_BASE})")
    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        httpd.serve_forever()
