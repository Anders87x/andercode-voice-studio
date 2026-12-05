"use strict";
(() => {
  let theme = "dark";
  try { const saved = localStorage.getItem("andercode-theme"); if (saved === "light" || saved === "dark") theme = saved; } catch (_) {}
  document.documentElement.dataset.bsTheme = theme;
})();
