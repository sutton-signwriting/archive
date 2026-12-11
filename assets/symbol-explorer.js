"use strict";

const symbolPopup = document.querySelector(".symbol-popup");
const symbolName = document.getElementById("symbol-name");

for (const region of document.querySelectorAll("button.symbol-region")) {
  region.addEventListener("click", () => {
    symbolName.textContent = region.getAttribute("aria-label");
    region.focus();
    symbolPopup.showModal();
  });
}
