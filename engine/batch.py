import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import json
from pathlib import Path
import time

from pipeline import CompressionPreset, ImageReport, process_single_image

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}

PRESETS: dict[str, CompressionPreset] = {
    "hero": CompressionPreset(
        name="Web Hero / Editorial",
        max_bytes=950_000,
        max_dimension=2560,
        sharp_edges=False,
    ),
    "card": CompressionPreset(
        name="Card / Landscape",
        max_bytes=400_000,
        max_dimension=1400,
        sharp_edges=False,
    ),
    "portrait": CompressionPreset(
        name="Portrait / Square",
        max_bytes=400_000,
        max_dimension=1400,
        sharp_edges=False,
    ),
    "ui": CompressionPreset(
        name="UI / Typography / Logo",
        max_bytes=500_000,
        max_dimension=None,
        sharp_edges=True,
    ),
}


def collect_images(input_path: Path, recursive: bool) -> list[Path]:
    """Collects supported image files from a file path or directory."""
    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() in SUPPORTED_EXTENSIONS else []

    pattern = "**/*" if recursive else "*"
    return sorted(
        p for p in input_path.glob(pattern)
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def run_batch(
    input_path: Path,
    output_dir: Path,
    preset: CompressionPreset,
    workers: int | None = None,
    recursive: bool = False,
) -> list[ImageReport]:
    """Processes all discovered images in parallel across CPU cores."""
    files = collect_images(input_path, recursive=recursive)
    if not files:
        print(f"No supported images found in {input_path}")
        return []

    reports: list[ImageReport] = []
    start_time = time.perf_counter()

    with ProcessPoolExecutor(max_workers=workers) as executor:
        future_map = {
            executor.submit(process_single_image, file_path, output_dir, preset): file_path
            for file_path in files
        }

        for future in as_completed(future_map):
            src = future_map[future]
            try:
                report = future.result()
                reports.append(report)
                orig_kb = report.original_bytes / 1024
                webp_kb = report.webp_bytes / 1024
                jpeg_kb = report.jpeg_bytes / 1024
                saved_pct = (1 - (report.webp_bytes / report.original_bytes)) * 100

                status = (
                    f"[OK] {report.source}: {orig_kb:.0f} KB -> "
                    f"WebP {webp_kb:.0f} KB (Q={report.webp_quality}, -{saved_pct:.1f}%) | "
                    f"JPEG {jpeg_kb:.0f} KB (Q={report.jpeg_quality})"
                )
                print(status)
                if report.warning:
                    print(f"     ! WARNING: {report.warning}")
            except Exception as exc:
                print(f"[ERR] {src.name}: {exc}")

    elapsed = time.perf_counter() - start_time
    reports.sort(key=lambda r: r.source)

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps([asdict(r) for r in reports], indent=2),
        encoding="utf-8",
    )

    print(f"\nProcessed {len(reports)} images in {elapsed:.2f}s. Manifest saved to {manifest_path}")
    return reports


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch compress and convert images to WebP + fallback JPEG under 1 MB."
    )
    parser.add_argument("input", type=Path, help="Input image file or directory")
    parser.add_argument("-o", "--output", type=Path, default=Path("./dist_images"), help="Output directory")
    parser.add_argument("-p", "--preset", choices=PRESETS.keys(), default="hero", help="Compression preset")
    parser.add_argument("--max-kb", type=int, help="Override target max file size in KB")
    parser.add_argument("--max-dim", type=int, help="Override max width/height in pixels")
    parser.add_argument("-r", "--recursive", action="store_true", help="Scan subdirectories")
    parser.add_argument("-w", "--workers", type=int, default=None, help="Worker process count")

    args = parser.parse_args()
    preset = PRESETS[args.preset]

    if args.max_kb:
        preset.max_bytes = args.max_kb * 1024
    if args.max_dim:
        preset.max_dimension = args.max_dim

    run_batch(
        input_path=args.input,
        output_dir=args.output,
        preset=preset,
        workers=args.workers,
        recursive=args.recursive,
    )


if __name__ == "__main__":
    main()