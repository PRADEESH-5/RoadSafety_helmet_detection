document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("prediction-form");
  const input = document.getElementById("media-input");
  const preview = document.getElementById("media-preview");
  const submitBtn = document.getElementById("submit-prediction");
  if (!form || !input || !preview) return;

  let activeObjectUrl = null;

  input.addEventListener("change", () => {
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }
    preview.innerHTML = "";
    const file = input.files && input.files[0];
    if (!file) {
      preview.hidden = true;
      return;
    }

    const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
    const meta = document.createElement("div");
    meta.className = "preview-meta";
    meta.textContent = `${file.name} (${sizeMb} MB)`;
    preview.appendChild(meta);

    activeObjectUrl = URL.createObjectURL(file);
    if (file.type.startsWith("image/")) {
      const img = document.createElement("img");
      img.src = activeObjectUrl;
      img.alt = "Selected upload preview";
      preview.appendChild(img);
    } else if (file.type.startsWith("video/")) {
      const video = document.createElement("video");
      video.src = activeObjectUrl;
      video.controls = true;
      preview.appendChild(video);
    }
    preview.hidden = false;
  });

  form.addEventListener("submit", () => {
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Processing media...";
    }
  });
});
