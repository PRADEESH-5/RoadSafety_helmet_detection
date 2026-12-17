document.addEventListener("DOMContentLoaded", () => {
  const workspace = document.getElementById("live-workspace");
  if (!workspace) return;

  const frameUrl = workspace.getAttribute("data-frame-url");
  const historyBase = workspace.getAttribute("data-history-base") || "/history";

  const startBtn = document.getElementById("live-start");
  const startHeroBtn = document.getElementById("live-start-hero");
  const stopBtn = document.getElementById("live-stop");
  const saveBtn = document.getElementById("live-save");
  const mirrorBtn = document.getElementById("live-mirror");
  const cameraSelect = document.getElementById("live-camera-select");

  const stage = document.getElementById("live-stage");
  const video = document.getElementById("live-video");
  const overlay = document.getElementById("live-overlay");
  const captureCanvas = document.getElementById("live-capture-canvas");
  const placeholder = document.getElementById("live-placeholder");
  const resolutionEl = document.getElementById("live-resolution");

  const statusPill = document.getElementById("live-status");
  const statusText = document.getElementById("live-status-text");
  const alertPill = document.getElementById("live-alert-pill");
  const errorEl = document.getElementById("live-error");
  const savedEl = document.getElementById("live-saved");

  const countHelmet = document.getElementById("count-helmet");
  const countNoHelmet = document.getElementById("count-no-helmet");
  const noHelmetCard = document.getElementById("kpi-no-helmet-card");
  const countLicence = document.getElementById("count-licence");
  const countTotal = document.getElementById("count-total");
  const complianceText = document.getElementById("live-compliance-text");
  const complianceBar = document.getElementById("live-compliance-bar");
  const confEl = document.getElementById("live-confidence");
  const latencyEl = document.getElementById("live-latency");
  const displayFpsEl = document.getElementById("live-display-fps");
  const aiFpsEl = document.getElementById("live-ai-fps");
  const fpsBadge = document.getElementById("live-fps-badge");
  const detectionsList = document.getElementById("live-detections-list");

  const confInput = document.getElementById("live-conf-input");
  const iouInput = document.getElementById("live-iou-input");
  const confVal = document.getElementById("live-conf-value");
  const iouVal = document.getElementById("live-iou-value");
  const presetBtns = Array.from(document.querySelectorAll(".seg-btn[data-imgsz]"));

  const CLASS_COLORS = {
    "With Helmet": "#22c55e",
    "Without Helmet": "#ef4444",
    "licence": "#3b82f6",
  };

  let stream = null;
  let running = false;
  let inFlight = false;
  let pendingSave = false;
  let timerId = null;
  let rafId = null;
  let mirrored = false;
  let selectedImgsz = 256;
  let targetDelayMs = 0;
  let lastDetections = [];
  let lastFrameSize = { width: 0, height: 0 };
  let emaAiFps = 0;
  let renderFrames = 0;
  let renderFpsWindowStart = 0;
  let displayFps = 0;

  const showError = (msg) => {
    if (!msg) {
      errorEl.hidden = true;
      errorEl.textContent = "";
      return;
    }
    errorEl.textContent = msg;
    errorEl.hidden = false;
  };

  const showSaved = (predictionId) => {
    savedEl.innerHTML = "";
    const text = document.createTextNode(`Snapshot saved (#${predictionId}). `);
    const link = document.createElement("a");
    link.href = `${historyBase}/${predictionId}`;
    link.textContent = "View details & export";
    savedEl.append(text, link);
    savedEl.hidden = false;
  };

  const setStatus = (label, modeClass) => {
    statusText.textContent = label;
    statusPill.className = `hud-pill ${modeClass}`;
  };

  const clearOverlay = () => {
    const ctx = overlay.getContext("2d");
    ctx.clearRect(0, 0, overlay.width, overlay.height);
  };

  const drawOverlay = () => {
    if (!running || !video.videoWidth || !video.videoHeight) {
      clearOverlay();
      return;
    }
    const rect = stage.getBoundingClientRect();
    const stageW = Math.max(1, Math.round(rect.width));
    const stageH = Math.max(1, Math.round(rect.height));
    if (overlay.width !== stageW || overlay.height !== stageH) {
      overlay.width = stageW;
      overlay.height = stageH;
    }

    const ctx = overlay.getContext("2d");
    ctx.clearRect(0, 0, stageW, stageH);

    if (!lastDetections.length || !lastFrameSize.width || !lastFrameSize.height) {
      return;
    }

    const scale = Math.min(stageW / video.videoWidth, stageH / video.videoHeight);
    const drawW = video.videoWidth * scale;
    const drawH = video.videoHeight * scale;
    const offsetX = (stageW - drawW) / 2;
    const offsetY = (stageH - drawH) / 2;

    const sx = drawW / lastFrameSize.width;
    const sy = drawH / lastFrameSize.height;

    ctx.font = "600 13px Inter, Segoe UI, sans-serif";
    ctx.textBaseline = "middle";

    lastDetections.forEach((det) => {
      const color = CLASS_COLORS[det.class_name] || "#f59e0b";
      let x1 = offsetX + det.x1 * sx;
      let x2 = offsetX + det.x2 * sx;
      if (mirrored) {
        x1 = offsetX + drawW - det.x2 * sx;
        x2 = offsetX + drawW - det.x1 * sx;
      }
      const y1 = offsetY + det.y1 * sy;
      const y2 = offsetY + det.y2 * sy;
      const boxW = Math.max(4, x2 - x1);
      const boxH = Math.max(4, y2 - y1);

      ctx.fillStyle = `${color}22`;
      ctx.fillRect(x1, y1, boxW, boxH);

      ctx.lineWidth = 2.5;
      ctx.strokeStyle = color;
      ctx.beginPath();
      if (ctx.roundRect) {
        ctx.roundRect(x1, y1, boxW, boxH, 6);
      } else {
        ctx.rect(x1, y1, boxW, boxH);
      }
      ctx.stroke();

      const label = `${det.class_name} ${(det.confidence * 100).toFixed(0)}%`;
      const textW = ctx.measureText(label).width;
      const pillW = textW + 14;
      const pillH = 22;
      const pillX = Math.max(offsetX, Math.min(x1, offsetX + drawW - pillW));
      const pillY = y1 - pillH - 4 >= offsetY ? y1 - pillH - 4 : y1 + 4;

      ctx.fillStyle = color;
      ctx.beginPath();
      if (ctx.roundRect) {
        ctx.roundRect(pillX, pillY, pillW, pillH, 5);
      } else {
        ctx.rect(pillX, pillY, pillW, pillH);
      }
      ctx.fill();

      ctx.fillStyle = "#ffffff";
      ctx.fillText(label, pillX + 7, pillY + pillH / 2 + 0.5);
    });
  };

  const renderLoop = (now) => {
    if (!running) return;
    renderFrames += 1;
    if (!renderFpsWindowStart) {
      renderFpsWindowStart = now;
    } else if (now - renderFpsWindowStart >= 500) {
      displayFps = Math.round((renderFrames * 1000) / (now - renderFpsWindowStart));
      renderFrames = 0;
      renderFpsWindowStart = now;
      displayFpsEl.textContent = `${displayFps} FPS`;
      fpsBadge.textContent = `${displayFps} FPS`;
    }
    drawOverlay();
    rafId = requestAnimationFrame(renderLoop);
  };

  const renderDetectionsList = (detections) => {
    detectionsList.innerHTML = "";
    if (!detections.length) {
      const li = document.createElement("li");
      li.className = "empty";
      li.textContent = "No objects in current frame.";
      detectionsList.appendChild(li);
      return;
    }
    detections.slice(0, 6).forEach((det) => {
      const li = document.createElement("li");
      const badge = document.createElement("span");
      const slug = det.class_name.toLowerCase().replace(/\s+/g, "-");
      badge.className = `badge badge-${slug}`;
      badge.textContent = det.class_name;

      const conf = document.createElement("strong");
      conf.textContent = `${(det.confidence * 100).toFixed(1)}%`;
      li.append(badge, conf);
      detectionsList.appendChild(li);
    });
  };

  const updateTelemetry = (payload, rtt) => {
    const counts = payload.counts || {};
    const helmets = counts["With Helmet"] ?? 0;
    const noHelmets = counts["Without Helmet"] ?? 0;
    const licences = counts["licence"] ?? 0;
    const total = counts["total"] ?? 0;

    countHelmet.textContent = helmets;
    countNoHelmet.textContent = noHelmets;
    countLicence.textContent = licences;
    countTotal.textContent = total;
    noHelmetCard.classList.toggle("kpi-alert", noHelmets > 0);
    alertPill.hidden = noHelmets === 0;

    const riders = helmets + noHelmets;
    if (riders > 0) {
      const pct = Math.round((helmets / riders) * 100);
      complianceText.textContent = `${pct}%`;
      complianceBar.style.width = `${pct}%`;
      complianceBar.className = `bar-fill ${pct >= 70 ? "helmet" : "no-helmet"}`;
    } else {
      complianceText.textContent = "—";
      complianceBar.style.width = "0%";
    }

    confEl.textContent = `${((payload.confidence || 0) * 100).toFixed(1)}%`;

    const serverMs = Math.round((payload.processing_time || 0) * 1000);
    latencyEl.textContent = `${serverMs} ms / ${rtt} ms`;

    const instantAiFps = 1000 / Math.max(1, rtt + targetDelayMs);
    emaAiFps = emaAiFps ? emaAiFps * 0.7 + instantAiFps * 0.3 : instantAiFps;
    aiFpsEl.textContent = `${emaAiFps.toFixed(1)} inf/s`;

    const hudFps = displayFps ? `${displayFps} FPS · ${emaAiFps.toFixed(0)} inf/s` : `${emaAiFps.toFixed(1)} inf/s`;
    if (rtt > 250) {
      targetDelayMs = Math.min(200, Math.round((rtt - 200) * 0.3));
      setStatus(`Live · ${hudFps}`, "hud-warn");
    } else {
      targetDelayMs = 0;
      setStatus(`Live · ${hudFps}`, "hud-live");
    }

    renderDetectionsList(payload.detections || []);
  };

  const stopCamera = () => {
    running = false;
    inFlight = false;
    pendingSave = false;
    lastDetections = [];
    emaAiFps = 0;
    displayFps = 0;
    renderFrames = 0;
    renderFpsWindowStart = 0;
    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    video.srcObject = null;
    video.hidden = true;
    placeholder.hidden = false;
    alertPill.hidden = true;
    clearOverlay();
    startBtn.disabled = false;
    if (startHeroBtn) startHeroBtn.disabled = false;
    stopBtn.disabled = true;
    saveBtn.disabled = true;
    setStatus("Standby", "hud-idle");
    fpsBadge.textContent = "0 FPS";
    displayFpsEl.textContent = "0 FPS";
    aiFpsEl.textContent = "0.0 inf/s";
    latencyEl.textContent = "—";
    resolutionEl.textContent = "";
  };

  const scheduleNext = (delayMs) => {
    if (!running) return;
    if (delayMs <= 0) {
      timerId = setTimeout(sendFrame, 0);
    } else {
      timerId = setTimeout(sendFrame, delayMs);
    }
  };

  const canvasToJpegBlob = (canvas, quality) =>
    new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));

  const sendFrame = async () => {
    if (!running || inFlight) return;
    if (!video.videoWidth || !video.videoHeight) {
      scheduleNext(20);
      return;
    }

    inFlight = true;
    const captureSave = pendingSave;
    pendingSave = false;

    const maxSendWidth = captureSave ? Math.min(video.videoWidth, 960) : Math.min(video.videoWidth, selectedImgsz);
    const scale = maxSendWidth / video.videoWidth;
    const sendW = Math.max(1, Math.round(maxSendWidth));
    const sendH = Math.max(1, Math.round(video.videoHeight * scale));

    captureCanvas.width = sendW;
    captureCanvas.height = sendH;
    const ctx = captureCanvas.getContext("2d");
    ctx.drawImage(video, 0, 0, sendW, sendH);

    const reqStart = performance.now();
    try {
      const blob = await canvasToJpegBlob(captureCanvas, captureSave ? 0.9 : 0.65);
      if (!blob) {
        throw new Error("Frame encoding failed.");
      }
      const params = new URLSearchParams({
        imgsz: String(selectedImgsz),
        confidence: String(Number(confInput.value) || 0.25),
        iou: String(Number(iouInput.value) || 0.45),
        save: captureSave ? "1" : "0",
        include_annotated: captureSave ? "1" : "0",
      });
      const res = await fetch(`${frameUrl}?${params.toString()}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "image/jpeg" },
        body: blob,
      });
      const payload = await res.json();
      const rtt = Math.round(performance.now() - reqStart);

      if (!res.ok || !payload.success) {
        showError(payload.error || "Frame processing failed.");
      } else {
        showError("");
        lastDetections = payload.detections || [];
        lastFrameSize = {
          width: payload.frame_width || sendW,
          height: payload.frame_height || sendH,
        };
        updateTelemetry(payload, rtt);
        if (payload.prediction_id) {
          showSaved(payload.prediction_id);
        }
      }
    } catch (_err) {
      showError("Network error while sending frame.");
    } finally {
      inFlight = false;
      if (running) {
        scheduleNext(targetDelayMs);
      }
    }
  };

  const populateCameras = async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cams = devices.filter((d) => d.kind === "videoinput");
      if (cams.length > 1) {
        const current = cameraSelect.value;
        cameraSelect.innerHTML = "";
        cams.forEach((cam, idx) => {
          const opt = document.createElement("option");
          opt.value = cam.deviceId;
          opt.textContent = cam.label || `Camera ${idx + 1}`;
          cameraSelect.appendChild(opt);
        });
        if (current) cameraSelect.value = current;
        cameraSelect.hidden = false;
      }
    } catch (_err) {
      // Ignore device enumeration errors.
    }
  };

  const startCamera = async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showError("Webcam API is not supported in this browser.");
      return;
    }
    if (running) stopCamera();
    showError("");
    savedEl.hidden = true;
    try {
      const deviceId = cameraSelect.value;
      const baseVideo = {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        frameRate: { ideal: 60, min: 30 },
      };
      const videoConstraint = deviceId
        ? { ...baseVideo, deviceId: { exact: deviceId } }
        : { ...baseVideo, facingMode: "environment" };

      stream = await navigator.mediaDevices.getUserMedia({
        video: videoConstraint,
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
      await populateCameras();

      running = true;
      targetDelayMs = 0;
      renderFrames = 0;
      renderFpsWindowStart = 0;
      video.hidden = false;
      placeholder.hidden = true;
      startBtn.disabled = true;
      if (startHeroBtn) startHeroBtn.disabled = true;
      stopBtn.disabled = false;
      saveBtn.disabled = false;

      const trackSettings = stream.getVideoTracks()[0]?.getSettings?.() || {};
      const camFps = trackSettings.frameRate ? ` · ${Math.round(trackSettings.frameRate)}Hz cam` : "";
      resolutionEl.textContent = `${video.videoWidth}×${video.videoHeight}${camFps}`;
      setStatus("Live", "hud-live");
      rafId = requestAnimationFrame(renderLoop);
      scheduleNext(0);
    } catch (err) {
      showError(`Could not access camera: ${err.message || err}`);
      stopCamera();
    }
  };

  startBtn.addEventListener("click", startCamera);
  if (startHeroBtn) startHeroBtn.addEventListener("click", startCamera);
  stopBtn.addEventListener("click", stopCamera);
  saveBtn.addEventListener("click", () => {
    if (running) {
      pendingSave = true;
      if (!inFlight) {
        if (timerId !== null) clearTimeout(timerId);
        sendFrame();
      }
    }
  });

  mirrorBtn.addEventListener("click", () => {
    mirrored = !mirrored;
    video.classList.toggle("mirrored", mirrored);
    mirrorBtn.setAttribute("aria-pressed", String(mirrored));
    mirrorBtn.classList.toggle("active", mirrored);
    drawOverlay();
  });

  cameraSelect.addEventListener("change", () => {
    if (running) startCamera();
  });

  presetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      presetBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      selectedImgsz = Number(btn.getAttribute("data-imgsz")) || 256;
    });
  });

  confInput.addEventListener("input", () => {
    confVal.textContent = `${Math.round(Number(confInput.value) * 100)}%`;
  });
  iouInput.addEventListener("input", () => {
    iouVal.textContent = `${Math.round(Number(iouInput.value) * 100)}%`;
  });

  window.addEventListener("resize", drawOverlay);
  window.addEventListener("keydown", (event) => {
    if (["INPUT", "SELECT", "TEXTAREA"].includes(event.target?.tagName)) return;
    if (event.code === "Space") {
      event.preventDefault();
      if (running) stopCamera();
      else startCamera();
    } else if ((event.key === "s" || event.key === "S") && running) {
      event.preventDefault();
      saveBtn.click();
    }
  });
  window.addEventListener("beforeunload", stopCamera);
});
