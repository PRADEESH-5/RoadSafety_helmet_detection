document.addEventListener("DOMContentLoaded", () => {
  const container = document.querySelector("[data-analytics-url]");
  const distContainer = document.getElementById("distribution-bars");
  const actContainer = document.getElementById("activity-bars");
  if (!container || !distContainer || !actContainer) return;

  const url = container.getAttribute("data-analytics-url");
  if (!url) return;

  const barClass = (label) => {
    const key = label.toLowerCase();
    if (key.includes("without")) return "no-helmet";
    if (key.includes("with")) return "helmet";
    return "";
  };

  const renderBars = (target, entries, suffix = "") => {
    target.innerHTML = "";
    if (!entries.length) return;
    const maxVal = Math.max(1, ...entries.map((e) => e.value));
    entries.forEach(({ label, value, tone }) => {
      const row = document.createElement("div");
      row.className = "bar-row";

      const head = document.createElement("div");
      head.className = "bar-row-head";
      const nameSpan = document.createElement("span");
      nameSpan.textContent = label;
      const valSpan = document.createElement("strong");
      valSpan.textContent = `${value}${suffix}`;
      head.append(nameSpan, valSpan);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = `bar-fill ${tone || ""}`.trim();
      fill.style.width = `${Math.round((value / maxVal) * 100)}%`;
      track.appendChild(fill);

      row.append(head, track);
      target.appendChild(row);
    });
  };

  fetch(url, { credentials: "same-origin" })
    .then((res) => (res.ok ? res.json() : null))
    .then((data) => {
      if (!data) return;
      const distEntries = Object.entries(data.distribution || {}).map(([label, value]) => ({
        label,
        value: Number(value) || 0,
        tone: barClass(label),
      }));
      renderBars(distContainer, distEntries);

      const actEntries = (data.activity || []).slice(-10).map((item) => ({
        label: item.date,
        value: Number(item.detections) || 0,
      }));
      renderBars(actContainer, actEntries, " dets");
    })
    .catch(() => {
      // Server-rendered lists remain visible if fetch fails.
    });
});
