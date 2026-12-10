// Progressive enhancement only: every page works without this file.
(() => {
  "use strict";

  // Photo preview: show the chosen image before it is uploaded.
  const MAX_BYTES = 5 * 1024 * 1024;
  for (const input of document.querySelectorAll("input[type=file][data-preview]")) {
    const figure = document.getElementById(input.dataset.preview);
    const img = figure && figure.querySelector("img");
    const caption = figure && figure.querySelector("figcaption");
    let url = null;
    input.addEventListener("change", () => {
      if (url) URL.revokeObjectURL(url);
      const file = input.files && input.files[0];
      if (!file || !figure || !img) {
        if (figure) figure.hidden = true;
        return;
      }
      url = URL.createObjectURL(file);
      img.src = url;
      const size = (file.size / 1048576).toFixed(1);
      caption.textContent = file.size > MAX_BYTES
        ? `${file.name} · ${size} MB: too large, the limit is 5 MiB`
        : `${file.name} · ${size} MB`;
      figure.classList.toggle("is-too-large", file.size > MAX_BYTES);
      figure.hidden = false;
    });
  }

  // Busy state: a slow upload must not look frozen or be sent twice.
  for (const form of document.querySelectorAll("form[data-busy]")) {
    form.addEventListener("submit", (event) => {
      if (form.dataset.sending) {
        event.preventDefault();
        return;
      }
      form.dataset.sending = "1";
      const button = form.querySelector("[type=submit][data-busy-label]");
      if (button) {
        button.dataset.label = button.textContent;
        button.textContent = button.dataset.busyLabel;
        button.setAttribute("aria-disabled", "true");
        button.classList.add("is-busy");
      }
    });
  }

  // Filters apply as soon as they change. Without this script the filter row's
  // own button does the job, so it is hidden only here. The hint tells screen
  // reader users that changing a filter reloads the results.
  const REFOCUS = "campus-refocus";
  for (const form of document.querySelectorAll("form[data-auto-apply]")) {
    const hint = form.querySelector("#filter-hint");
    const apply = form.querySelector(".filter-apply");
    if (apply) apply.hidden = true;
    const controls = form.querySelectorAll(".filter-row [name]");
    if (hint) for (const control of controls) control.setAttribute("aria-describedby", hint.id);
    form.addEventListener("change", (event) => {
      const control = event.target;
      if (!control.closest(".filter-row")) return;
      try { sessionStorage.setItem(REFOCUS, control.name); } catch { /* storage off */ }
      form.requestSubmit();
    });
    // After the reload, put keyboard focus back on the filter that changed.
    let name = null;
    try {
      name = sessionStorage.getItem(REFOCUS);
      sessionStorage.removeItem(REFOCUS);
    } catch { /* storage off */ }
    const target = name && [...controls].find((c) => c.name === name && (c.type !== "radio" || c.checked));
    if (target) target.focus();
  }

  // Shared-element view transition: the clicked report's photo grows into the
  // detail page photo, which carries the same name in app.css.
  document.addEventListener("click", (event) => {
    const link = event.target.closest && event.target.closest(".tag-link");
    const photo = link && link.closest(".tag")?.querySelector(".tag-photo img");
    if (photo) photo.style.viewTransitionName = "report-photo";
  });

  // Coming back through the history cache: reset names and busy forms.
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    for (const img of document.querySelectorAll(".tag-photo img")) img.style.viewTransitionName = "";
    for (const form of document.querySelectorAll("form[data-sending]")) {
      delete form.dataset.sending;
      const button = form.querySelector(".is-busy");
      if (button) {
        button.textContent = button.dataset.label;
        button.removeAttribute("aria-disabled");
        button.classList.remove("is-busy");
      }
    }
  });
})();
