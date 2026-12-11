"use strict";

const nav = document.querySelector(".site-nav");
const toggle = nav.querySelector(".nav-toggle");
const menu = document.getElementById("site-menu");
const desktop = window.matchMedia("(min-width: 48rem)");
let openSection = null;

function disclose(button, panel, expanded) {
  button.setAttribute("aria-expanded", String(expanded));
  panel.hidden = !expanded;
}

function closeSection(restoreFocus = false) {
  if (openSection) {
    const { button, panel } = openSection;
    disclose(button, panel, false);
    openSection = null;
    if (restoreFocus) button.focus();
  }
}

function updateLayout() {
  const focusWasInside = menu.contains(document.activeElement);
  const toggleHadFocus = document.activeElement === toggle;
  closeSection(desktop.matches);
  toggle.hidden = desktop.matches;
  disclose(toggle, menu, desktop.matches);
  if (!desktop.matches && focusWasInside) toggle.focus();
  if (desktop.matches && toggleHadFocus) menu.querySelector("button").focus();
}

for (const button of menu.querySelectorAll("button[aria-controls]")) {
  const panel = document.getElementById(button.getAttribute("aria-controls"));
  disclose(button, panel, false);
  button.hidden = false;
  button.addEventListener("click", () => {
    const expand = openSection?.button !== button;
    closeSection();
    if (expand) {
      disclose(button, panel, true);
      openSection = { button, panel };
    }
  });
}

toggle.addEventListener("click", () => {
  closeSection();
  disclose(toggle, menu, menu.hidden);
});

nav.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  if (openSection) {
    closeSection(true);
  } else if (!desktop.matches && !menu.hidden) {
    disclose(toggle, menu, false);
    toggle.focus();
  } else {
    return;
  }
  event.preventDefault();
});

document.addEventListener("click", event => {
  if (!nav.contains(event.target)) {
    closeSection();
    if (!desktop.matches) disclose(toggle, menu, false);
  }
});

desktop.addEventListener("change", updateLayout);
updateLayout();
