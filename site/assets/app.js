(() => {
  "use strict";

  const one = (selector, root = document) => root.querySelector(selector);
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  let records = [];

  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const button = one("#theme-toggle");
    if (button) button.setAttribute("aria-label", "Switch to " + (theme === "dark" ? "light" : "dark") + " theme");
    try { localStorage.setItem("pur-theme", theme); } catch (_) {}
  }

  function initTheme() {
    let saved = "";
    try { saved = localStorage.getItem("pur-theme") || ""; } catch (_) {}
    setTheme(saved === "light" || saved === "dark" ? saved : "dark");
    const button = one("#theme-toggle");
    if (button) button.addEventListener("click", () => {
      setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
  }

  async function loadIndex() {
    const response = await fetch("./data/index.json", {cache: "no-store"});
    if (!response.ok) throw new Error("Index request returned HTTP " + response.status);
    const index = await response.json();
    if (index.schema_version !== 1 || !Array.isArray(index.packages)) {
      throw new Error("Unsupported or malformed package index");
    }
    records = index.packages.filter(item =>
      item && typeof item.name === "string" &&
      typeof item.version === "string" &&
      item.status === "active" &&
      Array.isArray(item.architectures)
    );
    return index;
  }

  function packageLink(record) {
    const link = make("a", "package-row");
    link.href = "package.html?name=" + encodeURIComponent(record.name);
    const primary = make("div", "package-primary");
    primary.append(make("span", "package-name", record.name));
    primary.append(make("span", "package-description", record.description || "No description provided."));
    const detail = make("div", "package-secondary");
    detail.append(make("span", "package-version", "v" + record.version));
    detail.append(make("span", "package-category", record.category || "other"));
    detail.append(make("span", "package-arch", record.architectures.join(", ")));
    link.append(primary, detail, make("span", "row-arrow", "↗"));
    return link;
  }

  function renderHome() {
    const status = one("#home-status");
    const recent = one("#recent-packages");
    const categories = one("#home-categories");
    if (status) status.textContent = records.length
      ? records.length + " approved recipe" + (records.length === 1 ? "" : "s") + " in the generated index."
      : "No approved community packages yet. The repository is ready for its first reviewed recipe.";
    if (recent) {
      recent.replaceChildren();
      const sorted = [...records].sort((a, b) => String(b.approved_at || "").localeCompare(String(a.approved_at || ""))).slice(0, 4);
      if (!sorted.length) recent.append(make("p", "empty-state", "No approved recipes have been published. New submissions remain hidden until maintainer review."));
      else sorted.forEach(item => recent.append(packageLink(item)));
    }
    if (categories) {
      categories.replaceChildren();
      const counts = new Map();
      records.forEach(item => counts.set(item.category || "other", (counts.get(item.category || "other") || 0) + 1));
      if (!counts.size) categories.append(make("p", "empty-state", "Category links will appear when the first package is approved."));
      [...counts.entries()].sort((a, b) => a[0].localeCompare(b[0])).forEach(([name, count]) => {
        const link = make("a", "category-link");
        link.href = "packages.html?category=" + encodeURIComponent(name);
        link.append(make("span", "category-name", name), make("span", "category-count", String(count).padStart(2, "0")));
        categories.append(link);
      });
    }
    const form = one("#home-search");
    if (form) form.addEventListener("submit", event => {
      event.preventDefault();
      const query = one("#home-query").value.trim();
      window.location.href = "packages.html" + (query ? "?q=" + encodeURIComponent(query) : "");
    });
  }

  function renderExplorer() {
    const search = one("#package-query");
    const category = one("#category-filter");
    const architecture = one("#architecture-filter");
    const sort = one("#sort-filter");
    const results = one("#package-results");
    const count = one("#results-count");
    const pageLabel = one("#page-label");
    const previous = one("#previous-page");
    const next = one("#next-page");
    if (!results) return;

    [...new Set(records.map(item => item.category || "other"))].sort().forEach(name => {
      const option = make("option", "", name);
      option.value = name;
      category.append(option);
    });
    const params = new URLSearchParams(window.location.search);
    if (params.get("q")) search.value = params.get("q");
    if (params.get("category")) category.value = params.get("category");
    let page = 1;
    const pageSize = 10;

    function update() {
      const query = search.value.trim().toLowerCase();
      const selectedCategory = category.value;
      const selectedArchitecture = architecture.value;
      let filtered = records.filter(item => {
        const haystack = [item.name, item.description, item.maintainer, item.license, item.category].join(" ").toLowerCase();
        return (!query || haystack.includes(query)) &&
          (!selectedCategory || item.category === selectedCategory) &&
          (!selectedArchitecture || item.architectures.includes(selectedArchitecture));
      });
      if (sort.value === "name") filtered.sort((a, b) => a.name.localeCompare(b.name));
      else if (sort.value === "version") filtered.sort((a, b) => b.version.localeCompare(a.version, undefined, {numeric: true}));
      else filtered.sort((a, b) => String(b.approved_at || "").localeCompare(String(a.approved_at || "")));
      const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
      page = Math.min(page, pages);
      results.replaceChildren();
      const visible = filtered.slice((page - 1) * pageSize, page * pageSize);
      if (!visible.length) {
        results.append(make("p", "empty-state", records.length
          ? "No packages match these filters."
          : "The approved package index is empty. Submitted recipes are not shown until a maintainer approves them."));
      } else {
        visible.forEach(item => results.append(packageLink(item)));
      }
      count.textContent = filtered.length + " approved package" + (filtered.length === 1 ? "" : "s");
      pageLabel.textContent = "Page " + page + " of " + pages;
      previous.disabled = page <= 1;
      next.disabled = page >= pages;
    }
    [search, category, architecture, sort].forEach(control => control.addEventListener("input", () => { page = 1; update(); }));
    previous.addEventListener("click", () => { page = Math.max(1, page - 1); update(); });
    next.addEventListener("click", () => { page += 1; update(); });
    update();
  }

  function detailLine(parent, label, value) {
    const row = make("div", "detail-line");
    row.append(make("dt", "", label), make("dd", "", value));
    parent.append(row);
  }

  function renderDetail() {
    const root = one("#package-detail");
    const name = new URLSearchParams(window.location.search).get("name");
    const record = records.find(item => item.name === name);
    if (!record) {
      root.replaceChildren(make("div", "page-kicker", "PACKAGE NOT FOUND"));
      root.append(make("h1", "page-title", "No published recipe."));
      root.append(make("p", "page-lede", "This package is not in the approved index. It may not exist, may be awaiting review, or may have been deprecated."));
      const back = make("a", "text-link", "Return to package explorer ↗");
      back.href = "packages.html";
      root.append(back);
      return;
    }
    document.title = record.name + " — PUR";
    root.replaceChildren();
    const kicker = make("div", "page-kicker");
    const back = make("a", "", "← ALL PACKAGES");
    back.href = "packages.html";
    kicker.append(back, make("span", "", "APPROVED RECIPE"));
    root.append(kicker);
    const title = make("h1", "page-title", record.name);
    const version = make("span", "detail-version", "v" + record.version);
    title.append(version);
    root.append(title, make("p", "page-lede", record.description || "No description provided."));
    const status = make("div", "detail-status");
    status.append(make("span", "status-dot"), make("span", "", "ACTIVE · MAINTAINER APPROVED"));
    root.append(status);

    const mainGrid = make("div", "detail-grid");
    const overview = make("section", "detail-section");
    overview.append(make("p", "eyebrow", "PACKAGE INFORMATION"), make("h2", "", "Overview"));
    const dl = make("dl", "detail-list");
    detailLine(dl, "Version", record.version);
    detailLine(dl, "Maintainer", record.maintainer || "Not specified");
    detailLine(dl, "License", record.license || "Not specified");
    detailLine(dl, "Category", record.category || "other");
    detailLine(dl, "Architecture", (record.architectures || []).join(", "));
    detailLine(dl, "Approved by", record.approved_by || "Maintainer");
    detailLine(dl, "Approved on", record.approved_at || "Not recorded");
    overview.append(dl);
    const links = make("section", "detail-section");
    links.append(make("p", "eyebrow", "UPSTREAM & SOURCE"), make("h2", "", "References"));
    if (record.homepage) {
      const home = make("a", "reference-link", "Upstream homepage ↗");
      home.href = record.homepage;
      home.target = "_blank";
      home.rel = "noopener noreferrer";
      links.append(home);
    }
    const recipe = make("a", "reference-link", "View reviewed recipe ↗");
    recipe.href = "https://github.com/irahax/Percent-User-Repo/tree/main/packages/" + encodeURIComponent(record.name);
    recipe.target = "_blank";
    recipe.rel = "noopener noreferrer";
    links.append(recipe);
    if (record.source && record.source.url) {
      const source = make("a", "reference-link", "Source archive ↗");
      source.href = record.source.url;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      links.append(source);
      detailLine(dl, "Source SHA-256", record.source.sha256 || "Not recorded");
    }
    mainGrid.append(overview, links);
    root.append(mainGrid);

    const deps = record.dependencies || {};
    const dependencySection = make("section", "detail-section dependency-section");
    dependencySection.append(make("p", "eyebrow", "DEPENDENCIES"), make("h2", "", "Declared requirements"));
    const depGrid = make("div", "dependency-grid");
    [["Runtime", deps.runtime], ["Optional", deps.optional], ["Build", deps.build], ["PUR", deps.pur]].forEach(([label, values]) => {
      const group = make("div", "dependency-group");
      group.append(make("h3", "", label));
      const list = make("p", "dependency-values", Array.isArray(values) && values.length ? values.join(" · ") : "None declared");
      group.append(list);
      depGrid.append(group);
    });
    dependencySection.append(depGrid);
    root.append(dependencySection);
    const caution = make("p", "warning-copy", "PUR is a source recipe index, not a binary repository. Review the build output before installing it with native package tools.");
    root.append(caution);
  }

  async function start() {
    initTheme();
    const page = document.body.dataset.page;
    try {
      await loadIndex();
    } catch (error) {
      const status = one("#home-status") || one("#results-count");
      if (status) status.textContent = "Package index unavailable: " + error.message + ". Build the site data before publishing.";
      const root = one("#package-detail");
      if (root) root.replaceChildren(make("p", "empty-state", "Package index unavailable. Please try again later."));
      return;
    }
    if (page === "home") renderHome();
    if (page === "packages") renderExplorer();
    if (page === "package") renderDetail();
  }

  document.addEventListener("DOMContentLoaded", start);
})();
