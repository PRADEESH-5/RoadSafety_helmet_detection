document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector(".nav-toggle");
  const navLinks = document.querySelector(".nav-links");
  if (toggle && navLinks) {
    toggle.addEventListener("click", () => {
      const isOpen = navLinks.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(isOpen));
    });
  }

  document.querySelectorAll(".flash").forEach((flash) => {
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "flash-close";
    closeBtn.setAttribute("aria-label", "Dismiss message");
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", () => flash.remove());
    flash.appendChild(closeBtn);
  });
});
