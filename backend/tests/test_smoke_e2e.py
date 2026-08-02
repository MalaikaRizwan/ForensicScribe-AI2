"""
End-to-end smoke test of the real API surface, using SQLite + TestClient.
This deliberately does NOT touch faster-whisper/pyannote (no models here) --
it verifies everything else genuinely works: auth, cases, evidence upload,
hashing, integrity check, manual transcript segment insertion, corrections,
verification, audit chain, and exports.
"""
import os
import sys
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///./test_forensicscribe.db"

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.database import SessionLocal, Base, engine  # noqa: E402
from app import models  # noqa: E402

Base.metadata.create_all(bind=engine)  # ensure tables exist even if startup event doesn't fire
client = TestClient(app)


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_full_flow():
    # 1. Register an examiner user
    r = client.post("/auth/register", json={
        "username": "malaika", "password": "testpass123", "role": "examiner", "full_name": "Malaika"
    })
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    headers = auth_header(token)

    # 2. Login also works
    r = client.post("/auth/login", data={"username": "malaika", "password": "testpass123"})
    assert r.status_code == 200, r.text

    # 3. Create a case
    r = client.post("/cases", json={
        "title": "Test Case - Fraudulent Recruitment",
        "fir_number": "FIR-2026-001",
        "investigating_officer": "Officer X",
        "examiner": "Malaika",
    }, headers=headers)
    assert r.status_code == 200, r.text
    case_id = r.json()["id"]

    # 4. List cases
    r = client.get("/cases", headers=headers)
    assert r.status_code == 200
    assert len(r.json()) >= 1

    # 5. Upload evidence (a tiny fake wav file -- just bytes, no real audio needed
    #    for this test since we're not running ffmpeg/whisper here)
    fake_audio = b"RIFF....WAVEfmt fake audio bytes for hashing test"
    r = client.post(
        f"/evidence/{case_id}/upload",
        files={"file": ("test_call.wav", fake_audio, "audio/wav")},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    evidence_id = r.json()["id"]
    original_hash = r.json()["sha256_original"]
    assert len(original_hash) == 64  # sha256 hex length

    # 6. Streaming endpoint serves the file for playback
    r = client.get(f"/evidence/{evidence_id}/stream", headers=headers)
    assert r.status_code == 200, r.text
    assert len(r.content) > 0

    # 6b. Verify integrity immediately after upload -- should match
    r = client.post(f"/evidence/{evidence_id}/verify-integrity", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["matches"] is True

    # 7. Manually insert transcript segments (simulating what the AI pipeline
    #    would produce) to test correction/verification/export without needing
    #    actual Whisper/pyannote models
    db = SessionLocal()
    speaker = models.Speaker(evidence_id=evidence_id, label="Person 1", raw_label="SPEAKER_00")
    db.add(speaker)
    db.flush()
    seg = models.TranscriptSegment(
        evidence_id=evidence_id, speaker_id=speaker.id,
        start_time=0.0, end_time=3.5,
        text="Aap ne device kis date ko receive ki thi?",
        original_ai_text="Aap ne device kis date ko receive ki thi?",
        language="ur", confidence=0.91, order_index=0,
    )
    db.add(seg)
    db.commit()
    seg_id = seg.id
    speaker_id = speaker.id
    db.close()

    # 8. Get segments via API
    r = client.get(f"/transcript/{evidence_id}/segments", headers=headers)
    assert r.status_code == 200
    assert len(r.json()) == 1

    # 9. Correct the segment
    r = client.patch(f"/transcript/segment/{seg_id}/correct", json={
        "new_text": "Aap ne device kis tareekh ko receive ki thi?",
        "reason": "corrected transcription wording",
    }, headers=headers)
    assert r.status_code == 200, r.text

    # 10. Original AI text must still be retrievable
    r = client.get(f"/transcript/segment/{seg_id}/revisions", headers=headers)
    assert r.status_code == 200
    revisions = r.json()
    assert len(revisions) == 1
    assert revisions[0]["old_text"] == "Aap ne device kis date ko receive ki thi?"

    # 11. Verify the segment
    r = client.post(f"/transcript/segment/{seg_id}/verify", json={
        "certification_note": "confirmed against audio"
    }, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["is_verified"] is True

    # 12. Rename speaker
    r = client.patch(f"/transcript/speaker/{speaker_id}/rename", json={"new_label": "Investigator"},
                      headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["label"] == "Investigator"

    # 13. Audit chain must verify as intact
    r = client.get("/audit/verify-chain", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["valid"] is True
    assert r.json()["checked_entries"] >= 5

    # 14. Exports actually generate real files
    for fmt in ["txt", "json", "srt", "vtt", "docx", "pdf"]:
        r = client.get(f"/export/{evidence_id}/{fmt}", params={"version": "ai"}, headers=headers)
        assert r.status_code == 200, f"{fmt} export failed: {r.text}"
        assert len(r.content) > 0

    # 15. System readiness endpoint responds
    r = client.get("/system/readiness", headers=headers)
    assert r.status_code == 200
    assert "ffmpeg" in r.json()

    # 16. Role enforcement: a viewer cannot write
    client.post("/auth/register", json={"username": "vieweruser", "password": "viewpass1", "role": "viewer"})
    r = client.post("/auth/login", data={"username": "vieweruser", "password": "viewpass1"})
    viewer_token = r.json()["access_token"]
    r = client.post("/cases", json={"title": "Should Fail"}, headers=auth_header(viewer_token))
    assert r.status_code == 403, "viewer should NOT be able to create a case"

    print("\nALL SMOKE TESTS PASSED")


if __name__ == "__main__":
    test_full_flow()
