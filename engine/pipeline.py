from dataclasses import dataclass
from pathlib import Path
from core.perceptual import compute_perceptual_score, inspect_icc_profile
import json
import pyvips


@dataclass
class CompressionPreset:
    name: str
    max_bytes: int = 950_000          # Target under 1 MB (950 KB safety margin)
    max_dimension: int | None = 2560  # None keeps native resolution
    min_quality: int = 60
    max_quality: int = 95
    sharp_edges: bool = False         # True uses 4:4:4 subsampling for UI/text


@dataclass
class ImageReport:
    source: str
    original_bytes: int
    webp_path: str
    webp_bytes: int
    webp_quality: int
    jpeg_path: str
    jpeg_bytes: int
    jpeg_quality: int
    resized_to: tuple[int, int]
    warning: str | None = None

def load_presets(presets_path: Path = Path("presets.json")) -> dict[str, CompressionPreset]:
    """Loads CompressionPreset objects from presets.json."""
    raw = json.loads(presets_path.read_text(encoding="utf-8"))
    return {
        key: CompressionPreset(
            name=cfg["name"],
            max_bytes=cfg["max_bytes"],
            max_dimension=cfg["max_dimension"],
            min_quality=cfg.get("min_quality", 60),
            max_quality=cfg.get("max_quality", 95),
            sharp_edges=cfg.get("sharp_edges", False),
        )
        for key, cfg in raw.items()
    }


def _prepare_image(source_path: Path, max_dimension: int | None) -> pyvips.Image:
    """Loads image, applies EXIF rotation, and downscales with Lanczos3 if needed."""
    img = pyvips.Image.new_from_file(str(source_path), access="random")
    img = img.autorot()

    if max_dimension and max(img.width, img.height) > max_dimension:
        scale = max_dimension / max(img.width, img.height)
        img = img.resize(scale, kernel="lanczos3")

    return img.copy_memory()


def _encode_webp_buffer(img: pyvips.Image, quality: int, sharp_edges: bool) -> bytes:
    """Encodes image to WebP in memory while preserving ICC profile."""
    # strip=False retains the ICC color profile; libvips drops bulky EXIF by default
    # unless keep="all" is passed. Using keep="icc" isolates color management data.
    return img.webpsave_buffer(
        Q=quality,
        effort=4,
        smart_subsample=not sharp_edges,
        keep="icc",
    )


def _encode_jpeg_buffer(img: pyvips.Image, quality: int, sharp_edges: bool) -> bytes:
    """Encodes progressive JPEG (uses MozJPEG automatically if libvips is linked to it)."""
    # Flatten alpha channel onto white background if source has transparency
    if img.hasalpha():
        img = img.flatten(background=[255, 255, 255])

    subsample = "off" if sharp_edges else "on"  # "off" = 4:4:4, "on" = 4:2:0
    return img.jpegsave_buffer(
        Q=quality,
        optimize_coding=True,
        interlace=True,
        trellis_quant=True,
        overshoot_deringing=True,
        subsample_mode=subsample,
        keep="icc",
    )


def _solve_target_size(
    encode_fn,
    img: pyvips.Image,
    preset: CompressionPreset,
) -> tuple[bytes, int, bool]:
    """
    Binary-searches quality between min_quality and max_quality to find the highest
    quality setting that fits under preset.max_bytes.
    Returns (buffer, chosen_quality, hit_floor_warning).
    """
    # Fast-path check at max_quality
    high_buf = encode_fn(img, preset.max_quality, preset.sharp_edges)
    if len(high_buf) <= preset.max_bytes:
        return high_buf, preset.max_quality, False

    low = preset.min_quality
    high = preset.max_quality - 1
    best_buf = None
    best_q = low

    while low <= high:
        mid = (low + high) // 2
        buf = encode_fn(img, mid, preset.sharp_edges)
        if len(buf) <= preset.max_bytes:
            best_buf = buf
            best_q = mid
            low = mid + 1   # Try higher quality
        else:
            high = mid - 1  # Too large, reduce quality

    if best_buf is None:
        # Even min_quality exceeded max_bytes; emit min_quality and flag warning
        best_buf = encode_fn(img, preset.min_quality, preset.sharp_edges)
        return best_buf, preset.min_quality, True

    return best_buf, best_q, False


def process_single_image(
    source_path: Path,
    output_dir: Path,
    preset: CompressionPreset,
) -> ImageReport:
    """Runs the full pipeline on one image and writes both .webp and .jpg outputs."""
    original_bytes = source_path.stat().st_size
    img = _prepare_image(source_path, preset.max_dimension)

    webp_buf, webp_q, webp_warn = _solve_target_size(_encode_webp_buffer, img, preset)
    jpeg_buf, jpeg_q, jpeg_warn = _solve_target_size(_encode_jpeg_buffer, img, preset)

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = source_path.stem
    webp_out = output_dir / f"{stem}.webp"
    jpeg_out = output_dir / f"{stem}.jpg"

    webp_out.write_bytes(webp_buf)
    jpeg_out.write_bytes(jpeg_buf)

    warning = None
    if webp_warn or jpeg_warn:
        warning = (
            f"Hit quality floor (Q={preset.min_quality}) to meet byte budget; "
            "consider lowering max_dimension for cleaner results."
        )

    return ImageReport(
        source=source_path.name,
        original_bytes=original_bytes,
        webp_path=str(webp_out),
        webp_bytes=len(webp_buf),
        webp_quality=webp_q,
        jpeg_path=str(jpeg_out),
        jpeg_bytes=len(jpeg_buf),
        jpeg_quality=jpeg_q,
        resized_to=(img.width, img.height),
        warning=warning,
    )