import os
import shutil
import subprocess
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from backend.database import get_db
from backend.models import User, Recording, SOSRecord
from backend.schemas.recording import RecordingResponse, RecordingUploadResponse
from backend.dependencies import get_optional_current_user, get_current_user, rate_limiter
from backend.config import settings

router = APIRouter(prefix="/recordings", tags=["Audio Recordings"])

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".ogg", ".wav", ".mp3", ".m4a"}
MAX_CONVERSION_SIZE = 25 * 1024 * 1024

def transcode_audio_to_mp3(audio_bytes: bytes) -> bytes:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MP3 conversion requires FFmpeg. Install FFmpeg and add it to PATH, then restart the backend."
        )

    try:
        result = subprocess.run(
            [
                ffmpeg_path,
                "-hide_banner",
                "-loglevel", "error",
                "-i", "pipe:0",
                "-map", "0:a:0",
                "-vn",
                "-ar", "44100",
                "-codec:a", "libmp3lame",
                "-b:a", "128k",
                "-f", "mp3",
                "pipe:1"
            ],
            input=audio_bytes,
            capture_output=True,
            check=False,
            timeout=60
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Audio conversion timed out. Try recording a shorter clip."
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="FFmpeg could not be started. Verify that it is installed and available on PATH."
        ) from exc

    if result.returncode != 0 or not result.stdout:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The browser recording could not be decoded for MP3 conversion."
        )
    return result.stdout

@router.post("/convert", dependencies=[Depends(rate_limiter(10, 60))])
async def convert_recording_to_mp3(file: UploadFile = File(...)):
    extension = os.path.splitext(file.filename or "")[1].lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload a supported audio recording to convert it to MP3."
        )

    audio_bytes = await file.read(MAX_CONVERSION_SIZE + 1)
    await file.close()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded recording is empty."
        )
    if len(audio_bytes) > MAX_CONVERSION_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Recordings must be 25 MB or smaller to convert to MP3."
        )

    mp3_bytes = await run_in_threadpool(transcode_audio_to_mp3, audio_bytes)
    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'attachment; filename="KavachX_Evidence.mp3"',
            "Cache-Control": "no-store"
        }
    )

@router.post("", response_model=RecordingUploadResponse)
async def upload_recording(
    file: UploadFile = File(...),
    duration: float = Form(0.0),
    sos_id: Optional[int] = Form(None),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload an emergency audio clip recorded via MediaRecorder:
    - If authenticated: permanently saved to disk and recorded in PostgreSQL.
    - If guest: saved as temporary file with direct playback link; not linked to any user.
    """
    is_guest = current_user is None
    
    # Ensure upload directory exists
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Sanitize file extension
    orig_ext = os.path.splitext(file.filename or "")[1].lower()
    if orig_ext not in ALLOWED_AUDIO_EXTENSIONS:
        mime_extensions = {
            "audio/mp4": ".m4a",
            "audio/ogg": ".ogg",
            "audio/wav": ".wav",
            "audio/mpeg": ".mp3",
            "audio/webm": ".webm"
        }
        mime_type = (file.content_type or "").split(";")[0].lower()
        orig_ext = mime_extensions.get(mime_type, ".webm")

    # Generate unique secure file name
    prefix = "guest" if is_guest else f"user_{current_user.id}"
    unique_name = f"{prefix}_{uuid.uuid4().hex[:12]}{orig_ext}"
    dest_path = os.path.join(settings.UPLOAD_DIR, unique_name)

    content = await file.read()
    file_size = len(content)

    with open(dest_path, "wb") as f:
        f.write(content)

    rec_response = None

    if not is_guest:
        # Validate sos_id ownership if provided
        if sos_id:
            sos_owner = db.query(SOSRecord).filter(SOSRecord.id == sos_id, SOSRecord.user_id == current_user.id).first()
            if not sos_owner:
                sos_id = None

        rec = Recording(
            user_id=current_user.id,
            sos_id=sos_id,
            file_path=dest_path,
            file_name=unique_name,
            mime_type=file.content_type or "audio/webm",
            duration=duration,
            file_size=file_size,
            session_id=settings.APP_SESSION_ID if settings.DEMO_MODE else None
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)

        rec_response = RecordingResponse(
            id=rec.id,
            user_id=rec.user_id,
            sos_id=rec.sos_id,
            file_name=rec.file_name,
            duration=rec.duration,
            file_size=rec.file_size,
            mime_type=rec.mime_type,
            audio_url=f"/api/recordings/{rec.id}/file",
            created_at=rec.created_at
        )

    return {
        "message": "Audio recording uploaded successfully.",
        "recording": rec_response,
        "is_guest": is_guest
    }

@router.get("", response_model=List[RecordingResponse])
def get_user_recordings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all audio recordings saved by current authenticated user."""
    recs = (
        db.query(Recording)
        .filter(Recording.user_id == current_user.id)
        .order_by(Recording.created_at.desc())
        .all()
    )
    results = []
    for r in recs:
        results.append(RecordingResponse(
            id=r.id,
            user_id=r.user_id,
            sos_id=r.sos_id,
            file_name=r.file_name,
            duration=r.duration,
            file_size=r.file_size,
            mime_type=r.mime_type,
            audio_url=f"/api/recordings/{r.id}/file",
            created_at=r.created_at
        ))
    return results

@router.get("/{recording_id}/file")
def stream_recording_file(
    recording_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Stream authorized audio recording (only accessible by recording owner or admin)."""
    rec = db.query(Recording).filter(Recording.id == recording_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio recording not found.")

    # Authorization check
    if current_user.role != "admin" and rec.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this audio recording.")

    if not os.path.exists(rec.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file missing from server storage.")

    return FileResponse(
        path=rec.file_path,
        media_type=rec.mime_type or "audio/webm",
        filename=rec.file_name or f"recording_{rec.id}.webm"
    )

@router.delete("/{recording_id}")
def delete_recording(
    recording_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an audio recording (only recording owner or admin)."""
    rec = db.query(Recording).filter(Recording.id == recording_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found.")

    if current_user.role != "admin" and rec.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    # Delete file from disk if present
    if os.path.exists(rec.file_path):
        try:
            os.remove(rec.file_path)
        except Exception:
            pass

    db.delete(rec)
    db.commit()
    return {"message": "Audio recording deleted successfully.", "id": recording_id}
