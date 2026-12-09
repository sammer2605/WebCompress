# WebCompress

A fast, `libvips`-powered image optimization toolkit for web developers and graphic designers. Compresses images strictly under **1 MB** (default 950 KB) while preserving **ICC color profiles** (sRGB, Display P3, Adobe RGB).

---

## 1. Overview of Tools

* **Lightweight CLI (`compress_jpg.py`):** Best for fast terminal runs, batch folder processing, and Drupal/CMS backend hooks. Intakes single images, wildcard patterns, or entire directories and exports progressive `.jpg` files by default (or `.webp` when `--webp` is passed) under a target byte ceiling. Uses parallel multi-core processing, automatic EXIF orientation rotation, Lanczos3 downscaling, and optional `--json` output with zero external Python dependencies beyond `pyvips`.
* **Visual Web Studio (`server.py`, `engine/`, `core/`, `web/`):** Best for graphic designers and editors who want visual confirmation before publishing. Runs a local FastAPI web app with drag-and-drop uploads, role-based presets (`presets.json`), simultaneous `.webp` + fallback `.jpg` generation, perceptual fidelity scoring, and an interactive **100% / 200% split-screen comparison loupe**.
* **Dual-Format Batch CLI (`engine/batch.py`):** Processes an entire folder from the terminal and exports **both** `.webp` and `.jpg` files simultaneously alongside a `manifest.json` report using the profiles defined in `presets.json`.

---

## 2. Project Layout

```text
WebCompress/
├── compress_jpg.py         # Lightweight CLI tool (JPG default, optional --webp)
├── server.py               # FastAPI server for the visual Web Studio
├── presets.json            # Role-based presets for Web Studio & batch CLI
├── core/
│   ├── __init__.py
│   └── perceptual.py       # ICC profile auditing & perceptual quality scoring
├── engine/
│   ├── __init__.py
│   ├── pipeline.py         # 5-stage dual-format (WebP + JPEG) compression pipeline
│   └── batch.py            # Parallel batch CLI with manifest.json output
└── web/
    ├── index.html          # Web Studio browser UI layout
    ├── loupe.js            # Interactive 100%/200% split-screen canvas loupe
    └── app.js              # Frontend state & API integration
```

---

## 3. Installation

### Step 1: Install the System `libvips` Library
`pyvips` requires the native `libvips` C library on your machine before installing Python packages.

* **macOS (Homebrew):**
  ```bash
  brew install vips
  ```
* **Ubuntu / Debian:**
  ```bash
  sudo apt update && sudo apt install -y libvips-dev
  ```
* **Windows:** Download the precompiled `vips-dev-w64-all` archive from the official `libvips` GitHub releases and add its `bin/` directory to your system `PATH`.

### Step 2: Create and Activate a Virtual Environment
Navigate to the `WebCompress/` project root and create an isolated virtual environment:

```bash
python3 -m venv .venv
```

Activate the environment:
* **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
* **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```

### Step 3: Install Python Dependencies
With `(.venv)` active:

* **For the Lightweight CLI (`compress_jpg.py`) only:**
  ```bash
  pip install --upgrade pip
  pip install pyvips
  ```
* **For both the CLI and the Visual Web Studio (`server.py`):**
  ```bash
  pip install --upgrade pip
  pip install pyvips fastapi uvicorn python-multipart
  ```

### Step 4: Verify Installation
Confirm Python can locate and load the underlying `libvips` C library:

```bash
python -c "import pyvips; print('libvips version:', pyvips.version(0), pyvips.version(1), pyvips.version(2))"
```

---

## 4. Usage: Lightweight CLI (`compress_jpg.py`)

You can run `compress_jpg.py` directly via `./.venv/bin/python` without activating the virtual environment first.

### Default Behavior
* **Output Format:** Progressive `.jpg` (`4:2:0` chroma subsampling; flattens alpha transparency onto white). Pass `--webp` to export `.webp` with alpha transparency preserved.
* **Target Max Size:** `950 KB` (safely under 1 MB). Images already under 950 KB at `Q=95` (or `Q=85` for WebP) export immediately on the first pass.
* **Dimension Cap:** `2560 px` on the longest edge (downscaled proportionally with Lanczos3; images smaller than or equal to 2560 px keep native pixel dimensions).
* **Quality Floor:** Stops at `Q=60` if an unusually complex image cannot meet the byte budget without severe block artifacts.
* **Output Location:** Saved next to the input file as `<filename>_optimized.jpg` (or inside `<input_dir>/optimized/` when processing a folder) unless `-o` is specified.

### Terminal Flags

| Flag | Long Flag | Default | Description |
| :--- | :--- | :--- | :--- |
| `-o` | `--output` | Adjacent file / `optimized/` | Destination file path (single image) or directory (batch). |
| `-w` | `--webp` | `False` | Export as `.webp` (preserving alpha transparency) instead of `.jpg`. |
| `-s` | `--size-kb` | `950` | Maximum target file size in kilobytes (KB). |
| `-d` | `--max-dim` | `2560` | Max width or height in pixels (`0` = preserve native resolution). |
| `-r` | `--recursive` | `False` | Recursively scan subdirectories when passing a folder. |
| | `--sharp-edges` | `False` | Disable chroma subsampling (`4:4:4`) for crisp UI graphics and typography. |
| | `--json` | `False` | Print machine-readable JSON output for scripts and CMS integrations. |

### Terminal Examples

```bash
# 1. Single image with defaults (< 950 KB, max 2560 px, outputs photo_optimized.jpg)
./.venv/bin/python compress_jpg.py ~/Downloads/photo.jpg

# 2. Export as WebP instead of JPEG (outputs photo_optimized.webp)
./.venv/bin/python compress_jpg.py ~/Downloads/photo.jpg --webp

# 3. Custom size target (450 KB) and explicit output path
./.venv/bin/python compress_jpg.py ~/Downloads/hero.jpg -o ./dist/hero-banner.jpg -s 450

# 4. Keep full native resolution (-d 0) while enforcing the 1 MB ceiling
./.venv/bin/python compress_jpg.py ~/Downloads/highres.jpg -d 0

# 5. UI graphic or screenshot with 4:4:4 sharp edges
./.venv/bin/python compress_jpg.py ~/Downloads/diagram.png -o ./dist/diagram.jpg --sharp-edges

# 6. Batch convert an entire folder to WebP in parallel
./.venv/bin/python compress_jpg.py ~/Downloads/event_photos -o ./web_assets -w

# 7. Batch process specific files using shell wildcards
./.venv/bin/python compress_jpg.py ~/Downloads/convocation-*.jpg -o ./web_assets

# 8. Recursive folder batch with JSON output (for Drupal / PHP Process integration)
./.venv/bin/python compress_jpg.py /tmp/uploads -o /var/www/html/sites/default/files -r --json
```

---

## 5. Usage: Visual Web Studio (`server.py`)

### Starting the Server
From the `WebCompress/` directory with `(.venv)` active:

```bash
uvicorn server:app --reload
```

Open **`http://127.0.0.1:8000`** in your browser.

### Studio Workflow
1. **Upload:** Drag and drop any `.jpg`, `.png`, `.tif`, or `.webp` file into the sidebar dropzone.
2. **Configure Preset:** Choose a profile from `presets.json` (**Web Hero / Editorial**, **Card / Gallery Asset**, or **UI / Typography / Logo**) or manually adjust the target KB ceiling, maximum dimension, and `4:4:4` sharp-edges toggle.
3. **Inspect Quality:** Move your cursor across the canvas to wipe between the lossless reference (left) and compressed output (right). Switch between **WebP** and **JPEG** views or toggle **100%** and **200%** zoom (click and drag to pan).
4. **Export:** Download the primary `.webp`, the fallback `.jpg`, or both.

### Stopping the Server
* **From the active terminal:** Press **`Control + C`**.
* **If backgrounded or stuck on port 8000 (macOS/Linux):**
  ```bash
  pkill -f uvicorn
  ```

---

## 6. Usage: Dual-Format Batch CLI (`engine/batch.py`)

Generates **both** `.webp` and `.jpg` files for every image in a folder alongside a `manifest.json` report using the preset profiles in `presets.json` (`hero`, `card`, or `ui`):

```bash
# Process a folder using the "hero" preset
./.venv/bin/python engine/batch.py ./raw_exports -o ./dist_images --preset hero

# Process a folder recursively using the "ui" preset and a 300 KB cap
./.venv/bin/python engine/batch.py ./ui_icons -o ./dist_images --preset ui --max-kb 300 -r
```

---

## 7. Drupal / PHP Backend Integration Example

Invoke `compress_jpg.py` from a Drupal event subscriber or `hook_ENTITY_TYPE_presave()` using Symfony's `Process` component:

```php
use Symfony\Component\Process\Process;

\$process = new Process([
  '/path/to/WebCompress/.venv/bin/python',
  '/path/to/WebCompress/compress_jpg.py',
  \$sourceFilePath,
  '-o', \$destinationFilePath,
  '-s', '950',
  '--json',
]);
\$process->run();

if (\$process->isSuccessful()) {
  $metrics = json_decode($process->getOutput(), TRUE);
  // Available keys: status, format, input, output, dimensions, original_bytes, output_bytes, quality, hit_quality_floor
}
```