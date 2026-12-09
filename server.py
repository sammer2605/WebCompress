from pathlib import Path
import shutil
import tempfile
import uuid
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.perceptual import compute_perceptual_score, inspect_icc_profile
from engine.pipeline import (
    CompressionPreset,
    _encode_jpeg_buffer,
    _encode_webp_buffer,
    _prepare_image,
    _solve_target_size,
    load_presets,
)

app = FastAPI(title="Image Optimizer Studio")

WORKSPACE_DIR = Path(tempfile.gettempdir()) / "img_optimizer_sessions"
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/files", StaticFiles(directory=str(WORKSPACE_DIR)), name="files")


@app.get("/api/presets")
def get_presets():
    raw = load_presets(Path("presets.json"))
    return {
        k: {
            "name": v.name,
            "max_bytes": v.max_bytes,
            "max_dimension": v.max_dimension,
            "sharp_edges": v.sharp_edges,
        }
        for k, v in raw.items()
    }


@app.post("/api/compress")
async def compress_image(
    file: UploadFile = File(...),
    preset_key: str = Form("hero"),
    max_kb: int = Form(950),
    max_dim: int = Form(2560),
    sharp_edges: bool = Form(False),
):
    presets = load_presets(Path("presets.json"))
    base = presets.get(preset_key, presets["hero"])

    preset = CompressionPreset(
        name=base.name,
        max_bytes=max_kb * 1024,
        max_dimension=max_dim if max_dim > 0 else None,
        min_quality=base.min_quality,
        max_quality=base.max_quality,
        sharp_edges=sharp_edges,
    )

    session_id = uuid.uuid4().hex[:12]
    session_dir = WORKSPACE_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    safe_name = Path(file.filename or "upload.jpg").name
    src_path = session_dir / f"orig_{safe_name}"
    with src_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    original_bytes = src_path.stat().st_size
    ref_img = _prepare_image(src_path, preset.max_dimension)
    icc_status = inspect_icc_profile(ref_img)

    # Save a lossless PNG preview of the resized reference for pixel-exact loupe comparison
    ref_preview_path = session_dir / "reference_preview.png"
    ref_img.pngsave(str(ref_preview_path))

    webp_buf, webp_q, webp_warn = _solve_target_size(_encode_webp_buffer, ref_img, preset)
    jpeg_buf, jpeg_q, jpeg_warn = _solve_target_size(_encode_jpeg_buffer, ref_img, preset)

    webp_score = compute_perceptual_score(ref_img, webp_buf)
    jpeg_score = compute_perceptual_score(ref_img, jpeg_buf)

    stem = Path(safe_name).stem
    webp_out = session_dir / f"{stem}.webp"
    jpeg_out = session_dir / f"{stem}.jpg"
    webp_out.write_bytes(webp_buf)
    jpeg_out.write_bytes(jpeg_buf)

    return JSONResponse({
        "session_id": session_id,
        "filename": safe_name,
        "dimensions": [ref_img.width, ref_img.height],
        "icc_profile": icc_status,
        "original_bytes": original_bytes,
        "reference_url": f"/files/{session_id}/reference_preview.png",
        "webp": {
            "url": f"/files/{session_id}/{stem}.webp",
            "filename": f"{stem}.webp",
            "bytes": len(webp_buf),
            "quality": webp_q,
            "perceptual_score": webp_score,
        },
        "jpeg": {
            "url": f"/files/{session_id}/{stem}.jpg",
            "filename": f"{stem}.jpg",
            "bytes": len(jpeg_buf),
            "quality": jpeg_q,
            "perceptual_score": jpeg_score,
        },
        "warning": (
            f"Hit quality floor (Q={preset.min_quality}); consider lowering max dimension."
            if (webp_warn or jpeg_warn)
            else None
        ),
    })


@app.get("/")
def serve_index():
    return FileResponse("web/index.html")


app.mount("/web", StaticFiles(directory="web"), name="web")