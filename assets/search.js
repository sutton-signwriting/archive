"use strict";

{
  const search = document.querySelector(".site-search");
  const input = search.querySelector("input");
  const results = document.getElementById("search-results");
  const status = search.querySelector(".search-status");
  const normalize = text => text.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, " ").trim();
  const entries = archiveSearchIndex.map(page => {
    const fields = [page.title, page.description, ...page.headings, ...page.linkLabels];
    const matches = fields.map(normalize);
    const slug = normalize(page.url.slice(0, -".html".length));
    return { page, fields, matches, slug, text: [...matches, slug, normalize(page.section)].join(" ") };
  });

  function closeResults() {
    results.hidden = true;
    status.textContent = "";
  }

  function resultItem({ page }, snippet) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    const details = document.createElement("span");
    link.href = page.url;
    link.textContent = page.title;
    const section = page.section.split("-")
      .map(word => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
    details.textContent = snippet ? section + " · " + snippet : section;
    link.append(details);
    item.append(link);
    return item;
  }

  function showResults() {
    const query = normalize(input.value);
    results.replaceChildren();
    if (!query) {
      closeResults();
      return;
    }

    const terms = query.split(" ");
    const matches = entries.filter(entry => terms.every(term => entry.text.includes(term)));
    function rank({ matches, slug }) {
      if (matches[0] === query) return 0;
      if (matches[0].includes(query)) return 1;
      if (matches.includes(query) || slug.endsWith(" " + query) || slug === query) return 2;
      return 3;
    }

    matches.sort((left, right) => rank(left) - rank(right));
    for (const entry of matches) {
      const matchedField = entry.matches.findIndex((field, index) => index > 0 && field.includes(query));
      const matchingText = entry.fields[matchedField];
      const snippet = matchingText !== entry.page.title && matchingText
        || entry.page.description || entry.page.headings.find(heading => heading !== entry.page.title);
      results.append(resultItem(entry, snippet));
    }
    if (!matches.length) {
      const item = document.createElement("li");
      item.textContent = "No matching pages.";
      results.append(item);
    }
    results.hidden = false;
    status.textContent = matches.length ? matches.length + " matching pages." : "No matching pages.";
  }

  input.addEventListener("input", showResults);
  input.addEventListener("click", showResults);
  search.addEventListener("keydown", event => {
    if (event.key === "Escape" && !results.hidden) {
      event.preventDefault();
      event.stopPropagation();
      input.focus();
      closeResults();
    }
  });
  search.addEventListener("focusout", event => {
    if (event.relatedTarget && !search.contains(event.relatedTarget)) closeResults();
  });
  document.addEventListener("click", event => {
    if (!search.contains(event.target)) closeResults();
  });
  search.hidden = false;
}
