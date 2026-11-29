// Constants table: copy buttons, the filter box and scrolling to a linked row.
(() => {
  const status = document.querySelector("[data-copy-status]");

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const area = Object.assign(document.createElement("textarea"), { value: text });
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");  // fallback where the clipboard API isn't available
      area.remove();
    }
  }

  document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-copy]");
    if (!button) return;
    await copy(button.dataset.copy);
    const label = button.querySelector(".copy-label");
    label.textContent = "Copied";
    status.textContent = `Copied ${button.dataset.copy}`;
    setTimeout(() => { label.textContent = "Copy"; }, 1500);
  });

  const filter = document.querySelector("[data-constants-filter]");
  const empty = document.querySelector(".constants-empty");
  function applyFilter() {
    const terms = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    document.querySelectorAll(".constants-section").forEach((section) => {
      let visible = 0;
      section.querySelectorAll(".constant-row").forEach((row) => {
        const match = terms.every((term) => row.dataset.search.includes(term));
        row.hidden = !match;
        visible += match;
      });
      section.hidden = visible === 0;
      shown += visible;
    });
    empty.hidden = shown > 0;
  }
  filter.addEventListener("input", applyFilter);
  if (filter.value) applyFilter();

  document.querySelector(".constant-row.is-target")?.scrollIntoView({ block: "center" });
})();
