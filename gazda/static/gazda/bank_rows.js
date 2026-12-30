"use strict";
for (const list of document.querySelectorAll("[data-bank-list]")) {
  const total = list.querySelector('[name="bank-TOTAL_FORMS"]');
  const template = list.querySelector("[data-empty-bank]");
  const rows = list.querySelector("[data-bank-rows]");
  const add = list.querySelector("[data-add-bank]");
  add.hidden = false;
  add.addEventListener("click", () => {
    const index = Number(total.value);
    const fragment = template.content.cloneNode(true);
    for (const element of fragment.querySelectorAll("[id], [name], [for]")) {
      for (const attr of ["id", "name", "for", "aria-describedby"]) {
        if (element.hasAttribute(attr)) {
          element.setAttribute(attr, element.getAttribute(attr).replaceAll("__prefix__", index));
        }
      }
    }
    const input = fragment.querySelector("input");
    rows.append(fragment);
    total.value = index + 1;
    input.focus();
  });
}
