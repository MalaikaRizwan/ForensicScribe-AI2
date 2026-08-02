"""
Real AI processing pipeline: FFmpeg normalization -> faster-whisper transcription
-> pyannote.audio diarization -> alignment.

Heavy AI dependencies (faster-whisper, pyannote.audio, torch) are imported lazily
inside functions, not at module load time. This lets the rest of the backend
(API, database, auth, exports) run and be tested even on a machine where those
large packages/models aren't installed yet -- the pipeline endpoints will simply
report a clear error telling the examiner what to install/configure.
"""
import os
import subprocess
import shutil
from datetime import timedelta


class PipelineDependencyError(RuntimeError):
    """Raised when a required AI dependency or model/token is missing."""


def check_ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def probe_media(path: str) -> dict:
    """Use ffprobe to extract real media metadata (duration, sample rate, channels, codec)."""
    if not check_ffmpeg_available():
        raise PipelineDependencyError("ffmpeg/ffprobe not found on PATH. Install ffmpeg first.")
    cmd = [
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_name,codec_type,sample_rate,channels",
        "-of", "json", path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise PipelineDependencyError(f"ffprobe failed to read media file: {result.stderr[:400]}")
    import json as _json
    data = _json.loads(result.stdout)
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    audio_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    return {
        "duration_seconds": duration,
        "audio_codec": audio_stream.get("codec_name"),
        "sample_rate": int(audio_stream["sample_rate"]) if audio_stream.get("sample_rate") else None,
        "channels": audio_stream.get("channels"),
    }


def extract_normalized_audio(input_path: str, output_path: str) -> None:
    """Extract mono 16kHz WAV -- the format both whisper and pyannote expect."""
    if not check_ffmpeg_available():
        raise PipelineDependencyError("ffmpeg not found on PATH. Install ffmpeg first.")
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-ac", "1", "-ar", "16000", "-vn",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if result.returncode != 0:
        raise PipelineDependencyError(f"ffmpeg extraction failed: {result.stderr[-800:]}")


def run_transcription(audio_path: str, model_size: str, language: str, device: str, compute_type: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise PipelineDependencyError(
            "faster-whisper is not installed. Run: pip install faster-whisper"
        ) from e

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    lang_arg = None if language == "auto" else language
    segments_gen, info = model.transcribe(
        audio_path, language=lang_arg, word_timestamps=True, vad_filter=True, beam_size=5,
    )
    segments = []
    for seg in segments_gen:
        avg_confidence = None
        if getattr(seg, "avg_logprob", None) is not None:
            # Rough, monotonic confidence heuristic derived from avg_logprob.
            # This is a heuristic, not a calibrated probability -- label it as such in the UI.
            avg_confidence = max(0.0, min(1.0, 1.0 + (seg.avg_logprob / 5.0)))
        segments.append({
            "start": seg.start,
            "end": seg.end,
            "text": seg.text.strip(),
            "confidence": avg_confidence,
        })
    return segments, {"detected_language": info.language, "language_probability": info.language_probability}


def run_diarization(audio_path: str, hf_token: str, num_speakers: int = None, min_speakers: int = None,
                     max_speakers: int = None):
    if not hf_token:
        raise PipelineDependencyError(
            "No HuggingFace token configured (HF_TOKEN). Diarization requires a token with access "
            "to pyannote/speaker-diarization-3.1 and pyannote/segmentation-3.0. "
            "See README 'One-time setup'. Transcription-only processing can still be used without this."
        )
    try:
        from pyannote.audio import Pipeline
    except ImportError as e:
        raise PipelineDependencyError(
            "pyannote.audio is not installed. Run: pip install pyannote.audio"
        ) from e

    pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token)

    try:
        import torch
        if torch.cuda.is_available():
            pipeline.to(torch.device("cuda"))
    except ImportError:
        pass

    kwargs = {}
    if num_speakers:
        kwargs["num_speakers"] = num_speakers
    else:
        if min_speakers:
            kwargs["min_speakers"] = min_speakers
        if max_speakers:
            kwargs["max_speakers"] = max_speakers

    diarization = pipeline(audio_path, **kwargs)
    segments = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        segments.append({"start": turn.start, "end": turn.end, "speaker": speaker})
    return segments


def align(diar_segments: list, whisper_segments: list) -> list:
    """Assign each transcript segment to the diarization speaker with maximum time overlap.
    If diar_segments is empty (diarization unavailable), everything is assigned to a single
    'Speaker (unseparated)' bucket and this must be clearly labeled by the caller."""

    def overlap(a0, a1, b0, b1):
        return max(0.0, min(a1, b1) - max(a0, b0))

    merged = []
    for w in whisper_segments:
        best_speaker, best_overlap = None, 0.0
        for d in diar_segments:
            ov = overlap(w["start"], w["end"], d["start"], d["end"])
            if ov > best_overlap:
                best_overlap, best_speaker = ov, d["speaker"]
        merged.append({**w, "speaker_raw": best_speaker or "UNSEPARATED"})

    # Map raw labels -> "Person N" in order of first appearance.
    speaker_map, next_id = {}, 1
    for seg in merged:
        raw = seg["speaker_raw"]
        if raw not in speaker_map:
            speaker_map[raw] = f"Person {next_id}"
            next_id += 1
        seg["speaker_label"] = speaker_map[raw]
    return merged


def fmt_timestamp(seconds: float) -> str:
    td = timedelta(seconds=round(seconds))
    total = int(td.total_seconds())
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
