"use strict";
(() => {
  const toggle = document.getElementById("theme-toggle");
  const root = document.documentElement;
  function label() { toggle.textContent = root.dataset.bsTheme === "dark" ? "☀ Claro" : "☾ Oscuro"; }
  label();
  toggle.addEventListener("click", () => {
    root.dataset.bsTheme = root.dataset.bsTheme === "dark" ? "light" : "dark";
    try { localStorage.setItem("andercode-theme", root.dataset.bsTheme); } catch (_) {}
    label();
    document.dispatchEvent(new Event("studio-theme"));
  });
  const dialog = document.getElementById("studio-dialog");
  let pending = false;
  window.studioConfirm = message => {
    if (!dialog || !dialog.showModal) return Promise.resolve(window.confirm(message));
    if (pending) return Promise.resolve(false);
    return new Promise(resolve => {
      pending = true;
      document.getElementById("dialog-message").textContent = message;
      dialog.returnValue = "cancel";
      dialog.addEventListener("close", () => { pending = false; resolve(dialog.returnValue === "confirm"); }, {once:true});
      dialog.showModal();
    });
  };
})();
