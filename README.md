# ForensicScribe AI

**NCCIA Digital Forensics — Audio Transcription & Speaker Intelligence System**

An internal tool for transcribing investigative audio/video recordings with
automatic speaker separation, in English and Urdu, with forensic-grade
integrity controls (hashing, audit trail, correction/verification workflow,
and professional exports).

---

## What's actually implemented and tested

Everything below has been built as real, working code and exercised by an
automated end-to-end test (`backend/tests/test_smoke_e2e.py`) covering the
full flow except live Whisper/pyannote inference (see limitation below):

- Case management (create, list, search)
- Evidence upload with SHA-256 hashing, safe storage (random internal
  filenames, original made read-only), and re-verification ("Verify Integrity")
- Real FFmpeg-based media inspection and normalized-audio extraction
- Real `faster-whisper` transcription and `pyannote.audio` speaker diarization,
  aligned into a single timestamped, speaker-labeled transcript
- Background processing jobs with real status stages (not a fake progress bar)
- Segment correction with mandatory reason, full revision history, original
  AI text always preserved
- Segment verification and reopen-with-reason (amendment) workflow
- Append-only audit log with a tamper-evident hash chain, plus a
  chain-verification endpoint
- Local authentication (JWT) with 4 roles enforced **server-side**:
  administrator, examiner, reviewer, viewer
- Real exports: TXT, JSON, DOCX, PDF, SRT, VTT — each hashed and logged
- System readiness diagnostics page
- A professional, interactive frontend: dashboard, case management, drag/drop
  upload, processing settings, a transcript workspace with a synced waveform
  player, speaker renaming, inline corrections, search, and an audit trail view

### Known limitation (please read before demoing)

**Live transcription/diarization has not been run inside the environment this
was built in**, because that environment's network cannot reach Hugging Face
(where the Whisper/pyannote models are hosted) — this is a sandboxing
limitation of the build environment, not a flaw in the code. Everything
*around* the AI pipeline (hashing, storage, database, corrections, audit,
exports, the whole frontend) has been actually run and tested. The AI pipeline
code itself follows the documented `faster-whisper` / `pyannote.audio` APIs
correctly, but **you should treat the first real run on your machine as the
real test of that specific piece**, and budget time to debug it if something
about your local environment (CUDA version, model access, etc.) doesn't match.

---

## Architecture

```
┌─────────────┐      ┌──────────────────┐      ┌────────────────────┐
│  Frontend   │◄────►│  FastAPI Backend │◄────►│  SQLite Database   │
│ (HTML/JS)   │ REST │                  │      │                    │
└─────────────┘      │  ┌────────────┐  │      └────────────────────┘
                      │  │  Pipeline  │  │
                      │  │ ffmpeg     │  │      ┌────────────────────┐
                      │  │ whisper    │──┼─────►│  Local file storage│
                      │  │ pyannote   │  │      │  evidence/working/  │
                      │  └────────────┘  │      │  exports            │
                      └──────────────────┘      └────────────────────┘
```

**Processing pipeline:**
upload → SHA-256 hash → ffmpeg normalize → SHA-256 (working copy) →
faster-whisper transcription → pyannote diarization → alignment →
persist segments/speakers → examiner review → verification → export/report

---

## Prerequisites

- Python 3.10+
- Node is *not* required — the frontend is plain HTML/JS (no build step)
- FFmpeg installed and on PATH:
  ```bash
  sudo apt-get install ffmpeg        # Ubuntu/Debian
  # or: brew install ffmpeg          # macOS
  # Windows: https://ffmpeg.org/download.html, add to PATH
  ```
- (Optional but much faster) an NVIDIA GPU with CUDA for Whisper/pyannote

---

## Backend setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Fast install (API/DB/exports only, no AI models yet):
pip install fastapi "uvicorn[standard]" sqlalchemy pydantic pydantic-settings \
            python-multipart "passlib[bcrypt]" "python-jose[cryptography]" \
            python-docx reportlab pytest httpx "bcrypt==4.0.1"

# When ready to actually run transcription/diarization, also install:
pip install faster-whisper torch pyannote.audio
```

Copy the environment template and fill in your Hugging Face token:
```bash
cp .env.example .env
```

### One-time Hugging Face setup (required for speaker diarization)

1. Create a free account: https://huggingface.co/join
2. Accept the terms on **both** of these pages (required, gated models):
   - https://huggingface.co/pyannote/speaker-diarization-3.1
   - https://huggingface.co/pyannote/segmentation-3.0
3. Create an access token: https://huggingface.co/settings/tokens (role: Read)
4. Put it in `.env` as `HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxx`, or export it:
   ```bash
   export HF_TOKEN="hf_xxxxxxxxxxxxxxxxxxxx"
   ```

Without this, the app still works fully — processing will just fall back to
**transcription-only** mode (no speaker separation), and the System Readiness
page will tell you exactly what's missing.

### Run the backend

```bash
cd backend
source venv/bin/activate
export $(cat .env | grep -v '^#' | xargs)   # loads .env into the shell (Linux/macOS)
uvicorn app.main:app --reload --port 8000
```

Visit http://localhost:8000/docs for interactive API documentation.

### Run the tests

```bash
cd backend
source venv/bin/activate
python3 tests/test_smoke_e2e.py
```
This exercises the full API (auth, cases, upload, hashing, corrections,
verification, audit chain, all 6 export formats, role enforcement) without
needing the AI models installed. Expect `ALL SMOKE TESTS PASSED`.

---

## Frontend setup

No build step. Just serve the static files:
```bash
cd frontend
python3 -m http.server 8080
```
Visit http://localhost:8080. If your backend runs on a different host/port,
edit `frontend/config.js`.

First time: click **Register**, create an examiner account, then start
creating cases.

---

## End-to-end test with a real recording

1. Start the backend (with `faster-whisper`, `torch`, and `pyannote.audio`
   installed and `HF_TOKEN` set) and the frontend.
2. Register/login, create a case.
3. Upload a short (1–2 minute) test recording — a two-person conversation in
   Urdu, English, or mixed works well as a first test.
4. On the processing settings screen, leave language as "Auto-detect" and
   speaker count blank (auto-detect), then Start Processing.
5. Watch the real stage progression (extracting → transcribing → diarizing →
   aligning). First run will be slow while models download (~3GB) — subsequent
   runs are fast.
6. In the transcript workspace: play the audio, watch segments highlight in
   sync, click a segment to seek, try renaming a speaker, correct a segment
   (with a reason), verify a segment, check its revision history.
7. Try each export format from the panel on the right.
8. Check the Audit Trail page — you should see every action logged, and the
   chain should show "✓ Chain verified".

---

## Environment variables (`backend/.env`)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLite path (default is fine for local use) |
| `EVIDENCE_STORAGE_DIR` | Where original uploads are stored, read-only |
| `EVIDENCE_WORKING_DIR` | Normalized working-copy audio |
| `EXPORT_DIR` | Generated export files |
| `MAX_UPLOAD_SIZE_MB` | Upload size limit |
| `SECRET_KEY` | JWT signing key — **change before any real/shared use** |
| `HF_TOKEN` | Hugging Face token for pyannote diarization (see setup above) |
| `ALLOWED_ORIGIN` | CORS — comma-separated frontend origins |

---

## Security & privacy notes

- All processing is local; no evidence is sent to any third-party service
  except the one-time Hugging Face model download (not the audio itself —
  only model weights are downloaded, never your recordings).
- Original uploaded files are stored under random internal filenames and made
  read-only at the filesystem level.
- Role permissions (`administrator`/`examiner`/`reviewer`/`viewer`) are
  enforced in the backend, not just hidden in the UI.
- `SECRET_KEY` in `.env.example` is a placeholder — generate a real random
  value before using this beyond your own local testing.
- The audit hash-chain gives tamper-evidence **within this application's
  database**. It is not a legally-binding timestamp or digital signature
  system — say so if you present this to anyone evaluating forensic rigor.

## Forensic limitations (be upfront about these)

- Automated transcription is not claimed to be 100% accurate, especially for
  mixed Urdu-English speech — always have an examiner review before treating
  any transcript as final.
- Diarization answers "who spoke when" within the recording; it is **not**
  biometric speaker identification. A "Person 1"/"Investigator" label is an
  examiner-assigned label, not a verified identity, unless separately confirmed.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg: command not found` | Install ffmpeg and ensure it's on PATH |
| `401 Unauthorized` from Hugging Face | Re-check the token and that you accepted both gated-model terms |
| `password cannot be longer than 72 bytes` error on register | Already fixed in this build by pinning `bcrypt==4.0.1` — reinstall if you see this |
| Processing stuck at "diarizing" for a long time | Normal on CPU for longer recordings; check terminal logs, consider a smaller Whisper model or a GPU machine |
| Frontend shows "Could not load audio for playback" | Check the backend is running and reachable at the URL in `frontend/config.js`, and that you're logged in (token not expired) |

## What could be added next (not in this build)

- Alembic migrations (currently uses `create_all` — fine for a single local
  deployment, but real migrations matter if the schema evolves after data exists)
- A dedicated "list evidence by case" backend endpoint (the frontend currently
  tracks uploaded evidence IDs client-side per case, which works for one
  examiner on one browser but won't show evidence across devices/browsers)
- Docker packaging, if you want one-command deployment across machines
- Word-level (not just segment-level) confidence highlighting in the UI
