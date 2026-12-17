document.addEventListener("DOMContentLoaded", () => {
  const table = document.getElementById("recent-predictions-table");
  if (!table) return;

  const heading = table.closest(".panel")?.querySelector(".panel-heading");
  if (!heading) return;

  const searchInput = document.createElement("input");
  searchInput.type = "search";
  searchInput.placeholder = "Filter recent files...";
  searchInput.className = "dashboard-search";
  searchInput.setAttribute("aria-label", "Filter recent predictions");

  heading.appendChild(searchInput);

  const rows = Array.from(table.querySelectorAll("tbody tr"));
  searchInput.addEventListener("input", () => {
    const q = searchInput.value.trim().toLowerCase();
    rows.forEach((row) => {
      const text = row.textContent.toLowerCase();
      row.hidden = Boolean(q) && !text.includes(q);
    });
  });
});
