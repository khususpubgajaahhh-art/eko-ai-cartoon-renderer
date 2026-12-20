
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

app = FastAPI(
    title="EKO AI CARTOON FACTORY",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "status": "online",
        "engine": "FFmpeg",
        "project": "EKO AI CARTOON FACTORY"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/render")
async def render_video(
    files: list[UploadFile] = File(...),
    duration: float = Form(3.0)
):
    if not files or len(files) > 20:
        raise HTTPException(
            status_code=400,
            detail="Upload 1 sampai 20 gambar."
        )

    if duration < 1 or duration > 30:
        raise HTTPException(
            status_code=400,
            detail="Durasi gambar harus 1-30 detik."
        )

    temp_dir = tempfile.mkdtemp(prefix="eko_")
    work = Path(temp_dir)

    try:
        clips = []

        for index, uploaded in enumerate(files):
            ext = Path(uploaded.filename or "").suffix.lower()

            if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
                raise HTTPException(
                    status_code=400,
                    detail="Format gambar tidak didukung."
                )

            image_path = work / f"image_{index}.png"
            clip_path = work / f"clip_{index}.mp4"

            content = await uploaded.read()

            if not content or len(content) > 15 * 1024 * 1024:
                raise HTTPException(
                    status_code=400,
                    detail="Gambar kosong atau melebihi 15 MB."
                )

            image_path.write_bytes(content)

            command = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", str(image_path),
                "-t", str(duration),
                "-vf",
                "scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,fps=30,format=yuv420p",
                "-an",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-pix_fmt", "yuv420p",
                str(clip_path)
            ]

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                raise RuntimeError(result.stderr[-1500:])

            clips.append(clip_path)

        concat_file = work / "concat.txt"

        concat_file.write_text(
            "".join(
                f"file '{clip.as_posix()}'\n"
                for clip in clips
            )
        )

        output = work / "eko-cartoon.mp4"

        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file),
                "-c", "copy",
                "-movflags", "+faststart",
                str(output)
            ],
            capture_output=True,
            text=True,
            timeout=180
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr[-1500:])

        return FileResponse(
            path=str(output),
            media_type="video/mp4",
            filename="eko-cartoon.mp4",
            background=BackgroundTask(
                lambda: __import__("shutil").rmtree(
                    temp_dir, ignore_errors=True
                )
            )
        )

    except HTTPException:
        __import__("shutil").rmtree(
            temp_dir, ignore_errors=True
        )
        raise

    except Exception as error:
        __import__("shutil").rmtree(
            temp_dir, ignore_errors=True
        )
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
