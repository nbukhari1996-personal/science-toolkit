// Homepage query box: the maths-editor toggle and the example chips.
(() => {
  const form = document.getElementById("ask-form");
  if (!form) return;
  const input = form.querySelector("input[name=q]");
  const mode = form.querySelector("input[name=mode]");
  const toggle = form.querySelector("[data-math-toggle]");

  const loadScript = (src) => new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = reject;
    document.head.appendChild(script);
  });
  let mathLoaded = null;  // MathLive is large: load it only when the editor is first used
  const loadMath = () => (mathLoaded ??= loadScript(toggle.dataset.mathlive)
    .then(() => loadScript(toggle.dataset.mathInputScript)));

  function setMath(on) {
    mode.value = on ? "math" : "text";
    toggle.setAttribute("aria-pressed", String(on));
    toggle.classList.toggle("active", on);
    if (on) {
      loadMath().then(() => {
        window.mathInput.enhance(input);
        const field = input.nextElementSibling;
        field?.focus();
        field?.executeCommand("selectAll");  // keep what was typed, but typing replaces it
      });
    } else {
      const field = input.nextElementSibling;
      if (field?.tagName === "MATH-FIELD") field.remove();
      input.type = "text";
      delete input.dataset.enhanced;
      input.focus();
    }
  }

  toggle.addEventListener("click", () => setMath(mode.value !== "math"));
  // Example chips (also in the "can't compute that" answer) fill the box as they run.
  document.addEventListener("click", (event) => {
    const chip = event.target.closest("[data-query]");
    if (!chip) return;
    if (mode.value === "math") setMath(false);
    input.value = chip.dataset.query;
  });
  if (mode.value === "math") setMath(true);  // e.g. reloading /?q=...&mode=math
})();
