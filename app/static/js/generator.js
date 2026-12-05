"use strict";
const editor = document.getElementById("script");
const counter = document.getElementById("counter");
const updateCounter = () => { counter.textContent = editor.value.length + " / " + editor.maxLength; };
editor.addEventListener("input", updateCounter);
document.getElementById("clear-text").addEventListener("click", () => {
  editor.value = "";
  updateCounter();
  editor.focus();
});
updateCounter();
