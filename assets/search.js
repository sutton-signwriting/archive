"use strict";

function createArchiveSearch(index) {
  const normalize = text => text.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, " ").trim();
  const entries = index.map(page => {
    const title = normalize(page.title);
    const slug = normalize(page.url.slice(0, -".html".length));
    const fields = [page.description, ...page.headings, ...page.linkLabels]
      .map(text => ({ text, normalized: normalize(text) }))
      .filter(field => field.normalized && field.normalized !== title);
    const text = [title, slug, normalize(page.section), ...fields.map(field => field.normalized)].join(" ");
    return { page, title, slug, fields, text };
  });

  return value => {
    const query = normalize(value);
    if (!query) return null;

    const terms = query.split(" ");
    function rank({ title, slug, fields }) {
      if (title === query) return 0;
      if (title.includes(query)) return 1;
      if (fields.some(field => field.normalized === query) || slug.endsWith(" " + query) || slug === query) return 2;
      return 3;
    }

    return entries.filter(entry => terms.every(term => entry.text.includes(term)))
      .sort((left, right) => rank(left) - rank(right))
      .map(({ page, fields }) => ({
        page,
        snippet: (fields.find(field => field.normalized.includes(query)) || fields[0])?.text
      }));
  };
}

if (typeof document !== "undefined") {
  const search = document.querySelector(".site-search");
  const input = search.querySelector("input");
  const results = document.getElementById("search-results");
  const status = search.querySelector(".search-status");
  const findPages = createArchiveSearch(archiveSearchIndex);

  function closeResults() {
    results.hidden = true;
    status.textContent = "";
  }

  function resultItem({ page, snippet }) {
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
    const matches = findPages(input.value);
    results.replaceChildren();
    if (!matches) {
      closeResults();
      return;
    }

    for (const match of matches) results.append(resultItem(match));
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
