"""Real export generators: TXT, JSON, DOCX, PDF, SRT, VTT."""
import json
import datetime as dt

DISCLAIMER = (
    "This transcript was produced using automated speech transcription and speaker "
    "diarization. These are analytical aids to assist investigation; they are not "
    "claimed to be 100% accurate. Speaker diarization identifies who spoke when within "
    "this recording -- it is not verified real-world identity. Findings require examiner "
    "review and verification before use as evidence."
)


def _fmt_ts_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ts_vtt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def _fmt_ts_plain(seconds: float) -> str:
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def generate_txt(evidence, segments, out_path: str, version_label: str):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"FORENSICSCRIBE AI -- TRANSCRIPT ({version_label.upper()} VERSION)\n")
        f.write(f"Evidence: {evidence.original_filename}\n")
        f.write(f"SHA-256 (original): {evidence.sha256_original}\n")
        f.write(f"Generated: {dt.datetime.utcnow().isoformat()}Z\n")
        f.write("=" * 70 + "\n\n")
        for seg in segments:
            f.write(f"[{_fmt_ts_plain(seg.start_time)} - {_fmt_ts_plain(seg.end_time)}] "
                     f"{seg.speaker.label if seg.speaker else 'Unknown'}: {seg.text}\n\n")
        f.write("-" * 70 + "\n")
        f.write(DISCLAIMER + "\n")
    return out_path


def generate_json(evidence, segments, out_path: str, version_label: str):
    payload = {
        "evidence": {
            "id": evidence.id,
            "original_filename": evidence.original_filename,
            "sha256_original": evidence.sha256_original,
            "sha256_working_copy": evidence.sha256_working_copy,
            "duration_seconds": evidence.duration_seconds,
        },
        "transcript_version": version_label,
        "generated_at": dt.datetime.utcnow().isoformat() + "Z",
        "disclaimer": DISCLAIMER,
        "segments": [
            {
                "start": s.start_time,
                "end": s.end_time,
                "speaker": s.speaker.label if s.speaker else None,
                "text": s.text,
                "language": s.language,
                "confidence": s.confidence,
                "is_corrected": s.is_corrected,
                "is_verified": s.is_verified,
            }
            for s in segments
        ],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return out_path


def generate_srt(segments, out_path: str):
    with open(out_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, start=1):
            speaker = seg.speaker.label if seg.speaker else "Unknown"
            f.write(f"{i}\n")
            f.write(f"{_fmt_ts_srt(seg.start_time)} --> {_fmt_ts_srt(seg.end_time)}\n")
            f.write(f"{speaker}: {seg.text}\n\n")
    return out_path


def generate_vtt(segments, out_path: str):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for seg in segments:
            speaker = seg.speaker.label if seg.speaker else "Unknown"
            f.write(f"{_fmt_ts_vtt(seg.start_time)} --> {_fmt_ts_vtt(seg.end_time)}\n")
            f.write(f"{speaker}: {seg.text}\n\n")
    return out_path


def generate_docx(case, evidence, segments, out_path: str, version_label: str, model_versions: dict):
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    doc.add_heading("ForensicScribe AI -- Transcript Report", level=1)

    doc.add_heading("Case Information", level=2)
    for label, val in [
        ("Case Title", case.title), ("FIR Number", case.fir_number or "N/A"),
        ("Investigating Officer", case.investigating_officer or "N/A"),
        ("Examiner", case.examiner or "N/A"),
    ]:
        doc.add_paragraph(f"{label}: {val}")

    doc.add_heading("Evidence Information", level=2)
    for label, val in [
        ("Original Filename", evidence.original_filename),
        ("SHA-256 (original)", evidence.sha256_original),
        ("SHA-256 (working copy)", evidence.sha256_working_copy or "N/A"),
        ("Duration", f"{evidence.duration_seconds:.1f}s" if evidence.duration_seconds else "N/A"),
        ("Transcript Version", version_label),
    ]:
        doc.add_paragraph(f"{label}: {val}")

    if model_versions:
        doc.add_heading("Processing Details", level=2)
        for k, v in model_versions.items():
            doc.add_paragraph(f"{k}: {v}")

    doc.add_heading("Transcript", level=2)
    for seg in segments:
        p = doc.add_paragraph()
        speaker = seg.speaker.label if seg.speaker else "Unknown"
        run = p.add_run(f"[{_fmt_ts_plain(seg.start_time)}-{_fmt_ts_plain(seg.end_time)}] {speaker}: ")
        run.bold = True
        p.add_run(seg.text)
        if seg.confidence is not None and seg.confidence < 0.5:
            note = p.add_run("  [low confidence]")
            note.italic = True

    doc.add_heading("Disclaimer", level=2)
    d = doc.add_paragraph(DISCLAIMER)
    d.runs[0].font.size = Pt(9)

    doc.add_paragraph(f"\nGenerated: {dt.datetime.utcnow().isoformat()}Z")

    doc.save(out_path)
    return out_path


def generate_pdf(case, evidence, segments, out_path: str, version_label: str, model_versions: dict):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(out_path, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    story = [
        Paragraph("ForensicScribe AI -- Forensic Transcript Report", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"<b>Case:</b> {case.title}", styles["Normal"]),
        Paragraph(f"<b>FIR Number:</b> {case.fir_number or 'N/A'}", styles["Normal"]),
        Paragraph(f"<b>Examiner:</b> {case.examiner or 'N/A'}", styles["Normal"]),
        Paragraph(f"<b>Evidence:</b> {evidence.original_filename}", styles["Normal"]),
        Paragraph(f"<b>SHA-256 (original):</b> {evidence.sha256_original}", styles["Normal"]),
        Paragraph(f"<b>Transcript Version:</b> {version_label}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Transcript", styles["Heading2"]),
    ]
    for seg in segments:
        speaker = seg.speaker.label if seg.speaker else "Unknown"
        text = f"[{_fmt_ts_plain(seg.start_time)}-{_fmt_ts_plain(seg.end_time)}] <b>{speaker}:</b> {seg.text}"
        story.append(Paragraph(text, styles["Normal"]))
        story.append(Spacer(1, 4))

    story.append(Spacer(1, 12))
    story.append(Paragraph("Disclaimer", styles["Heading2"]))
    story.append(Paragraph(DISCLAIMER, styles["Normal"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Generated: {dt.datetime.utcnow().isoformat()}Z", styles["Normal"]))

    doc.build(story)
    return out_path
