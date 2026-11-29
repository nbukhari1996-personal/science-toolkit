// Math input: turns each <input data-math-input> into a MathLive editor that posts LaTeX.
// Adds the template toolbar, a custom virtual keyboard (shown automatically on touch
// devices), the live "interpreted as" preview, clickable examples, Enter to run the
// suggested operation, and highlighting of that operation's button.
(() => {
  // A key with a short label that inserts a longer template (`latex` is what the key shows).
  const key = (latex, insert) => ({ latex, insert });
  const fn = (name, label) => key(label || `\\${name}`, `\\${name}\\left(#0\\right)`);
  const nav = ["[left]", "[right]", "[backspace]", "[hide-keyboard]"];
  const keyboardLayouts = [
    {
      label: "123", tooltip: "Numbers",
      rows: [
        ["[7]", "[8]", "[9]", "[/]", "\\frac{#@}{#?}", "[(]", "[)]"],
        ["[4]", "[5]", "[6]", "[*]", "#@^{2}", "#@^{#?}", "\\sqrt{#0}"],
        ["[1]", "[2]", "[3]", "[-]", "[=]", "\\pi", "\\exponentialE"],
        ["[0]", "[.]", "[+]", "x", ...nav.slice(0, 3)],
      ],
    },
    {
      label: "x y", tooltip: "Algebra",
      rows: [
        ["x", "y", "z", "t", "a", "b", "n"],
        ["#@^{2}", "#@^{#?}", "\\sqrt{#0}", "\\sqrt[#?]{#0}", "\\frac{#@}{#?}", "\\left|#0\\right|", "[=]"],
        ["\\left(#0\\right)", "[+]", "[-]", "\\cdot", "\\pi", "\\exponentialE", "\\infty"],
        nav,
      ],
    },
    {
      label: "∫ lim", tooltip: "Calculus and functions",
      rows: [
        [fn("sin"), fn("cos"), fn("tan"), fn("ln"), fn("log"), fn("exp"), "\\sqrt{#0}"],
        [fn("arcsin", "\\sin^{-1}"), fn("arccos", "\\cos^{-1}"), fn("arctan", "\\tan^{-1}"),
         fn("sinh"), fn("cosh"), fn("tanh"), "\\left|#0\\right|"],
        [key("\\int_a^b", "\\int_{#?}^{#?}#0\\,\\mathrm{d}x"), key("\\lim", "\\lim_{x\\to#?}#0"),
         key("\\sum", "\\sum_{n=#?}^{#?}#0"), "\\infty", "\\pi", "\\exponentialE", "#@^{#?}"],
        nav,
      ],
    },
    {
      label: "α β", tooltip: "Greek letters",
      rows: [
        ["\\alpha", "\\beta", "\\gamma", "\\delta", "\\varepsilon", "\\theta", "\\lambda"],
        ["\\mu", "\\rho", "\\sigma", "\\tau", "\\varphi", "\\omega", "\\pi"],
        nav,
      ],
    },
  ];

  // Upgrade risk: this relies on MathLive 0.111.4 internals that aren't documented API —
  // the "▢" box character and the ML__selected class here, and --highlight-text in app.css.
  // If a new version changes them, the styling quietly falls back to MathLive's defaults
  // (black selected boxes, grey prompt highlight); nothing breaks, so check visually.
  // MathLive draws each empty box of a template as a "▢" character with no class of its own.
  // Tag those characters after every render so the editor's stylesheet can draw them as
  // light grey dashed outlines (and blue when selected) instead of a black glyph.
  const PLACEHOLDER = "\u25A2";
  const placeholderStyle = `
    .placeholder-box {
      /* keep the glyph's size, hide the glyph; !important because MathLive's own rules
         (adopted stylesheets, which win ties) colour selected text */
      color: transparent !important;
      outline: 1.5px dashed #adb5bd;     /* Bootstrap gray-500 */
      outline-offset: -0.18em;
      border-radius: 3px;
    }
    .ML__selected.placeholder-box,
    .ML__selected .placeholder-box {
      outline-color: rgba(13, 110, 253, 0.75);
    }`;

  function styleBoxes(field) {
    const root = field.shadowRoot;
    if (!root || root.querySelector("style[data-placeholder-boxes]")) return;
    const style = document.createElement("style");
    style.dataset.placeholderBoxes = "";
    style.textContent = placeholderStyle;
    root.appendChild(style);
    const tag = () => root.querySelectorAll("span").forEach((span) => {
      const box = !span.children.length && span.textContent === PLACEHOLDER;
      span.classList.toggle("placeholder-box", box);
    });
    new MutationObserver(tag).observe(root, { childList: true, subtree: true, characterData: true });
    tag();
  }

  let keyboardReady = false;
  function setUpKeyboard() {
    if (keyboardReady || !window.mathVirtualKeyboard) return;
    window.mathVirtualKeyboard.layouts = keyboardLayouts;
    window.MathfieldElement.soundsDirectory = null;  // no key clicks
    keyboardReady = true;
  }

  function highlightSuggested(form, choice) {
    form.querySelectorAll("[data-choice]").forEach((button) => {
      const on = button.dataset.choice === choice;
      button.classList.toggle("btn-primary", on);
      button.classList.toggle("btn-outline-primary", !on);
    });
  }

  function enhance(input) {
    if (input.dataset.enhanced || !window.MathfieldElement) return;
    input.dataset.enhanced = "true";
    setUpKeyboard();
    const form = input.form;
    const container = input.closest(".math-input");
    const field = new window.MathfieldElement();
    field.setAttribute("placeholder", input.dataset.placeholder || "");
    field.setAttribute("aria-label", container.querySelector("label")?.textContent || "Expression");
    field.value = input.value;
    input.type = "hidden";
    input.after(field);
    styleBoxes(field);

    const changed = () => {
      input.value = field.value;
      document.body.dispatchEvent(new Event("math-change"));
    };
    field.addEventListener("input", changed);
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      const suggested = form.querySelector("[data-choice].btn-primary") || form.querySelector("[data-choice]");
      if (suggested) suggested.click();
      else form.requestSubmit();  // a form without operation buttons, e.g. the homepage
    });

    const toolbar = container.querySelector(".math-toolbar");
    if (toolbar) toolbar.hidden = false;
    toolbar?.querySelectorAll("[data-insert]").forEach((button) => {
      button.addEventListener("click", () => {
        field.focus();
        field.insert(button.dataset.insert, { selectionMode: "placeholder" });
        changed();
      });
    });
    form.querySelectorAll("[data-example]").forEach((button) => {
      button.addEventListener("click", () => {
        field.value = button.dataset.example;
        changed();
      });
    });
    if (field.value) changed();  // preview for a value restored by the browser
  }

  window.mathInput = { enhance };  // for inputs switched to maths later (the homepage toggle)

  htmx.onLoad((element) => {
    element.querySelectorAll?.("input[data-math-input]").forEach(enhance);
    const marker = element.matches?.("[data-suggested]") ? element : element.querySelector?.("[data-suggested]");
    const form = marker?.closest("form");  // null if a newer preview already replaced it
    if (form) highlightSuggested(form, marker.dataset.suggested);
  });
})();
