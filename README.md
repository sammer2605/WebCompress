# WebCompress — High-Fidelity Web Image Optimizer

A fast, `libvips`-powered image optimization toolkit designed for web developers and graphic designers. It compresses high-resolution photographs and UI graphics strictly below **1 MB** (default 950 KB) while preserving **ICC color profiles** (sRGB, Display P3, Adobe RGB) and visual fidelity via perceptual binary search.

---

## Overview of Tools

This repository includes two distinct interfaces built on the same native C (`libvips`) imaging core:

### 1. Lightweight CLI Tool (`compress_jpg.py`)
* **Best for:** Automated build pipelines, Drupal/CMS backend hooks, and fast terminal batch processing.
* **What it does:** Intakes single images, wildcard patterns, or entire directories and exports progressive `.jpg` files by default (or `.webp` when `--webp` is passed) under a target byte ceiling.
* **Key traits:** Zero external Python dependencies beyond `pyvips`, parallel multi-core processing via `ProcessPoolExecutor`, automatic EXIF orientation rotation, Lanczos3 downscaling, and optional `--json` output for programmatic integration.

### 2. Full Web Studio & Dual-Export Pipeline (`server.py`, `engine/`, `core/`, `web/`)
* **Best for:** Graphic designers and content editors who want visual confirmation before publishing.
* **What it does:** Runs a local FastAPI web app with a drag-and-drop interface, role-based presets (`presets.json`), simultaneous `.webp` + fallback `.jpg` generation, perceptual fidelity scoring, and an interactive **100% / 200% split-screen comparison loupe**.

---

## Project Structure

```text
WebCompress/
├── compress_jpg.py         # Lightweight CLI tool (JPG default, optional --webp)
├── server.py               # FastAPI server for the visual Web Studio
├── presets.json            # Role-based compression presets for the Web Studio & batch CLI
├── core/
│   ├── __init__.py
│   └── perceptual.py       # ICC profile auditing & perceptual quality scoring
├── engine/
│   ├── __init__.py
│   ├── pipeline.py         # 5-stage dual-format (WebP + JPEG) compression pipeline
│   └── batch.py            # Parallel batch CLI with manifest.json reporting
└── web/
    ├── index.html          # Browser UI layout
    ├── loupe.js            # Interactive 100%/200% split-screen canvas loupe
    └── app.js              # Frontend state & API integration