# SignBridge Live — Bidirectional ASL Accessibility Workstation (IRIS 5 Hackathon)

Built for **The IRIS 5 Hackathon: Build with Sign-Speak**.

## Key Features
- **Verbatim Sign-Speak API v1 Proxy (`server.py`)**: Wires `POST /sign/translations`, `POST /sign/generations`, `POST /audio/transcriptions`, `POST /audio/speech`, `POST /realtime/calls`, and `GET /models` against `https://api.sign-speak.com/v1`.
- **Dynamic IRIS 5 Tier Routing**: Automatically maps latency and clinical precision budgets across `iris.5.glimpse`, `iris.5.glance`, `iris.5.view`, and `iris.5.gaze`.
- **Zero Hardcoded Secrets**: Reads `SIGNSPEAK_API_KEY` exclusively from process environment variables; automatically launches full offline clinic/lecture/kiosk sandbox mode when run without credentials.
- **Export-Ready Captions**: Generates W3C WebVTT and SRT transcripts directly from timed translation segments.

## Quick Start
```bash
# Offline zero-key evaluation mode
python server.py
# Open http://127.0.0.1:8761

# Live Sign-Speak IRIS 5 API mode
export SIGNSPEAK_API_KEY="your_signspeak_key"
python server.py

# Run unit tests
python -m unittest -v test_signbridge.py
```
