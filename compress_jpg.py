#!/usr/bin/env python3
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import pyvips

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def compress_image(
    input_path: Path,
    output_path: Path,
    fmt: str = "jpg",
    max_bytes: int = 950_000,
    max_dimension: int | None = 2560,
    min_quality: int = 60,
    max_quality: int | None = None,
    sharp_edges: bool = False,
) -> dict:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    fmt = fmt.lower()
    if max_quality is None:
        max_quality = 85 if fmt == "webp" else 95

    original_bytes = input_path.stat().st_size

    img = pyvips.Image.new_from_file(str(input_path), access="random")
    img = img.autorot()

    if max_dimension and max(img.width, img.height) > max_dimension:
        scale = max_dimension / max(img.width, img.height)
        img = img.resize(scale, kernel="lanczos3")

    # Flatten transparency only for JPEG; WebP preserves alpha channels natively
    if fmt == "jpg" and img.hasalpha():
        img = img.flatten(background=[255, 255, 255])

    img = img.copy_memory()

    def encode(q: int) -> bytes:
        if fmt == "webp":
            return img.webpsave_buffer(
                Q=q,
                effort=4,
                smart_subsample=not sharp_edges,
                keep="icc",
            )
        subsample = "off" if sharp_edges else "on"
        return img.jpegsave_buffer(
            Q=q,
            optimize_coding=True,
            interlace=True,
            subsample_mode=subsample,
            keep="icc",
        )

    best_buf = encode(max_quality)
    best_q = max_quality
    hit_floor = False

    if len(best_buf) > max_bytes:
        low = min_quality
        high = max_quality - 1
        found_buf = None
        found_q = min_quality

        while low <= high:
            mid = (low + high) // 2
            buf = encode(mid)
            if len(buf) <= max_bytes:
                found_buf = buf
                found_q = mid
                low = mid + 1
            else:
                high = mid - 1

        if found_buf is not None:
            best_buf = found_buf
            best_q = found_q
        else:
            best_buf = encode(min_quality)
            best_q = min_quality
            hit_floor = True

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(best_buf)

    return {
        "status": "ok",
        "format": fmt,
        "input": str(input_path),
        "output": str(output_path),
        "dimensions": [img.width, img.height],
        "original_bytes": original_bytes,
        "output_bytes": len(best_buf),
        "quality": best_q,
        "hit_quality_floor": hit_floor,
    }


def _collect_jobs(
    inputs: list[Path],
    output_arg: Path | None,
    recursive: bool,
    ext: str,
) -> list[tuple[Path, Path]]:
    """Resolves single files, multiple files, or directories into (input, output) pairs."""
    jobs: list[tuple[Path, Path]] = []

    for raw_in in inputs:
        resolved = raw_in.expanduser().resolve()
        if resolved.is_file():
            if resolved.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if output_arg:
                if output_arg.is_dir() or len(inputs) > 1 or output_arg.suffix == "":
                    out_file = output_arg.expanduser().resolve() / f"{resolved.stem}_optimized.{ext}"
                else:
                    out_file = output_arg.expanduser().resolve()
                    # Ensure extension matches requested format if user passed -o name.jpg with --webp
                    if out_file.suffix.lower() != f".{ext}":
                        out_file = out_file.with_suffix(f".{ext}")
            else:
                out_file = resolved.with_name(f"{resolved.stem}_optimized.{ext}")
            jobs.append((resolved, out_file))

        elif resolved.is_dir():
            pattern = "**/*" if recursive else "*"
            out_dir = (
                output_arg.expanduser().resolve()
                if output_arg
                else resolved / "optimized"
            )
            for src in sorted(resolved.glob(pattern)):
                if src.is_file() and src.suffix.lower() in SUPPORTED_EXTENSIONS:
                    if out_dir in src.parents:
                        continue
                    rel_parent = src.parent.relative_to(resolved)
                    out_file = out_dir / rel_parent / f"{src.stem}_optimized.{ext}"
                    jobs.append((src, out_file))
        else:
            raise FileNotFoundError(f"Path not found: {raw_in}")

    return jobs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fast CLI compressor exporting JPG by default or WebP with --webp."
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="One or more image files or folders")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output file or directory")
    parser.add_argument("-w", "--webp", action="store_true", help="Export as .webp instead of default .jpg")
    parser.add_argument("-s", "--size-kb", type=int, default=950, help="Target max size in KB (default: 950)")
    parser.add_argument("-d", "--max-dim", type=int, default=2560, help="Max width/height in px (0 = native)")
    parser.add_argument("-r", "--recursive", action="store_true", help="Scan folders recursively")
    parser.add_argument("--sharp-edges", action="store_true", help="Use 4:4:4 chroma subsampling")
    parser.add_argument("--json", action="store_true", help="Print JSON output")

    args = parser.parse_args()
    fmt = "webp" if args.webp else "jpg"
    max_dim = args.max_dim if args.max_dim > 0 else None
    max_bytes = args.size_kb * 1024

    try:
        jobs = _collect_jobs(args.inputs, args.output, args.recursive, ext=fmt)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if not jobs:
        print("No supported images found.", file=sys.stderr)
        sys.exit(1)

    results = []
    if len(jobs) == 1:
        src, dst = jobs[0]
        results.append(
            compress_image(src, dst, fmt=fmt, max_bytes=max_bytes, max_dimension=max_dim, sharp_edges=args.sharp_edges)
        )
    else:
        with ProcessPoolExecutor() as executor:
            futures = {
                executor.submit(
                    compress_image,
                    src,
                    dst,
                    fmt=fmt,
                    max_bytes=max_bytes,
                    max_dimension=max_dim,
                    sharp_edges=args.sharp_edges,
                ): src
                for src, dst in jobs
            }
            for future in as_completed(futures):
                results.append(future.result())

    if args.json:
        print(json.dumps(results[0] if len(results) == 1 else results))
    else:
        for res in results:
            orig_kb = res["original_bytes"] / 1024
            out_kb = res["output_bytes"] / 1024
            print(
                f"Saved {res['output']} [{res['format'].upper()}] "
                f"({orig_kb:.0f} KB -> {out_kb:.0f} KB, Q={res['quality']}, "
                f"{res['dimensions'][0]}x{res['dimensions'][1]})"
            )


if __name__ == "__main__":
    main()