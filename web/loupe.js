class SplitLoupe {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.leftImg = null;
    this.rightImg = null;
    this.rightLabel = "WebP";
    this.splitRatio = 0.5;
    this.zoom = 1;
    this.panX = 0;
    this.panY = 0;
    this.dragging = false;
    this.lastX = 0;
    this.lastY = 0;

    this._bindEvents();
  }

  _bindEvents() {
    this.canvas.addEventListener("mousedown", (e) => {
      this.dragging = true;
      this.lastX = e.clientX;
      this.lastY = e.clientY;
    });
    window.addEventListener("mouseup", () => (this.dragging = false));
    this.canvas.addEventListener("mousemove", (e) => {
      const rect = this.canvas.getBoundingClientRect();
      if (this.dragging) {
        this.panX += (e.clientX - this.lastX) / this.zoom;
        this.panY += (e.clientY - this.lastY) / this.zoom;
        this.lastX = e.clientX;
        this.lastY = e.clientY;
      } else {
        this.splitRatio = Math.max(0.05, Math.min(0.95, (e.clientX - rect.left) / rect.width));
      }
      this.render();
    });
  }

  async loadPair(leftUrl, rightUrl, rightLabel) {
    this.rightLabel = rightLabel;
    const load = (url) =>
      new Promise((resolve) => {
        const img = new Image();
        img.onload = () => resolve(img);
        img.src = url + "?t=" + Date.now();
      });

    [this.leftImg, this.rightImg] = await Promise.all([load(leftUrl), load(rightUrl)]);
    this.panX = 0;
    this.panY = 0;
    this.render();
  }

  setZoom(zoom) {
    this.zoom = zoom;
    this.render();
  }

  render() {
    const { ctx, canvas, leftImg, rightImg } = this;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!leftImg || !rightImg) return;

    ctx.imageSmoothingEnabled = false;
    const splitX = Math.floor(canvas.width * this.splitRatio);
    const drawX = (canvas.width - leftImg.width * this.zoom) / 2 + this.panX * this.zoom;
    const drawY = (canvas.height - leftImg.height * this.zoom) / 2 + this.panY * this.zoom;
    const drawW = leftImg.width * this.zoom;
    const drawH = leftImg.height * this.zoom;

    // Left: Reference
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, splitX, canvas.height);
    ctx.clip();
    ctx.drawImage(leftImg, drawX, drawY, drawW, drawH);
    ctx.restore();

    // Right: Compressed
    ctx.save();
    ctx.beginPath();
    ctx.rect(splitX, 0, canvas.width - splitX, canvas.height);
    ctx.clip();
    ctx.drawImage(rightImg, drawX, drawY, drawW, drawH);
    ctx.restore();

    // Divider line & HUD badges
    ctx.strokeStyle = "#3b82f6";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(splitX, 0);
    ctx.lineTo(splitX, canvas.height);
    ctx.stroke();

    ctx.fillStyle = "rgba(15,17,21,0.8)";
    ctx.fillRect(12, 12, 110, 26);
    ctx.fillRect(canvas.width - 132, 12, 120, 26);
    ctx.fillStyle = "#fff";
    ctx.font = "12px system-ui";
    ctx.fillText("Original (Ref)", 22, 29);
    ctx.fillText(`${this.rightLabel} (${this.zoom * 100}%)`, canvas.width - 122, 29);
  }
}