"""Saving and checking uploaded images (jpeg / png / webp, at most 5 MB)."""

import uuid

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

CHUNK = 64 * 1024


def _image_extension(head: bytes) -> str | None:
    """Detect the real type from the file signature, not from the client's Content-Type."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


async def save_image(upload: UploadFile, subdir: str) -> str:
    """Save under media/<subdir>/ with a random name; returns the path relative to media/."""
    data = bytearray()
    while chunk := await upload.read(CHUNK):
        data.extend(chunk)
        if len(data) > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Файл больше 5 МБ.")
    extension = _image_extension(bytes(data[:16]))
    if extension is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail="Допустимы только изображения JPEG, PNG или WebP."
        )
    relative = f"{subdir}/{uuid.uuid4().hex}.{extension}"
    target = settings.MEDIA_DIR / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(bytes(data))
    return relative


def delete(relative: str | None) -> None:
    if not relative:
        return
    path = (settings.MEDIA_DIR / relative).resolve()
    if settings.MEDIA_DIR.resolve() in path.parents:
        path.unlink(missing_ok=True)
