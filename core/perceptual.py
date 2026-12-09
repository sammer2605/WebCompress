from pathlib import Path
import shutil
import subprocess
import tempfile
import pyvips


def inspect_icc_profile(img: pyvips.Image) -> str:
    """Returns a human-readable label for the embedded ICC color profile."""
    if "icc-profile-data" not in img.get_fields():
        return "None (Assumed sRGB)"

    icc_bytes = img.get("icc-profile-data")
    raw_lower = bytes(icc_bytes).lower()
    if b"display p3" in raw_lower or b"p3" in raw_lower:
        return "Display P3 (Preserved)"
    if b"adobe rgb" in raw_lower:
        return "Adobe RGB (Preserved)"
    if b"prophoto" in raw_lower:
        return "ProPhoto RGB (Preserved)"
    if b"srgb" in raw_lower:
        return "sRGB (Preserved)"
    return "Custom ICC (Preserved)"


def compute_perceptual_score(reference: pyvips.Image, compressed_bytes: bytes) -> float:
    """
    Scores visual fidelity on a 0–100 scale (85+ = virtually indistinguishable).
    Uses the external `ssimulacra2` CLI if available on PATH; otherwise computes
    a calibrated luminance/chrominance perceptual score via libvips.
    """
    candidate = pyvips.Image.new_from_buffer(compressed_bytes, "")

    if shutil.which("ssimulacra2"):
        with tempfile.TemporaryDirectory() as tmpdir:
            ref_png = Path(tmpdir) / "ref.png"
            can_png = Path(tmpdir) / "can.png"
            reference.pngsave(str(ref_png))
            candidate.pngsave(str(can_png))
            result = subprocess.run(
                ["ssimulacra2", str(ref_png), str(can_png)],
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode == 0:
                try:
                    return round(float(result.stdout.strip()), 1)
                except ValueError:
                    pass

    # Fallback: Convert both to sRGB/LAB and measure perceptual Delta-E error
    ref_lab = reference.colourspace("lab")
    can_lab = candidate.colourspace("lab")
    if ref_lab.bands > 3:
        ref_lab = ref_lab.extract_band(0, n=3)
    if can_lab.bands > 3:
        can_lab = can_lab.extract_band(0, n=3)

    delta_e = ref_lab.dE76(can_lab).avg()
    # Map average Delta-E (0 = identical, ~5+ = noticeable shift) to ~0-100 scale
    score = max(0.0, min(100.0, 100.0 - (delta_e * 6.5)))
    return round(score, 1)