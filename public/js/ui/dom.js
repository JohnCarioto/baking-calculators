// Tiny DOM helpers. All user-visible text goes through textContent, never innerHTML.

export function $(id) {
  const node = document.getElementById(id);
  if (!node) throw new Error("Missing element #" + id);
  return node;
}

/** Create an element: el("td", { class: "num", text: "5" }, child, ...). */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key === "dataset") Object.assign(node.dataset, value);
    else if (key === "value") node.value = value;
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children) if (child) node.append(child);
  return node;
}

/** Replace a node's children. */
export function setChildren(node, ...children) {
  node.replaceChildren(...children.flat().filter(Boolean));
}

/** Set a result dial: big number plus a small unit. */
export function setDial(node, number, unit = "") {
  node.replaceChildren(document.createTextNode(String(number)));
  if (unit) node.append(el("small", { text: unit }));
}

/** Show a list of warning strings, one paragraph each (empty list hides the box). */
export function setWarnings(node, messages) {
  node.replaceChildren(...messages.map((m) => el("p", { text: m })));
}

/** Mark exactly one button of a group as pressed. */
export function setPressed(buttons, isPressed) {
  buttons.forEach((b) => b.setAttribute("aria-pressed", isPressed(b) ? "true" : "false"));
}

/** Fill a <select> from [{ value, label }]. */
export function fillSelect(select, options, selected) {
  select.replaceChildren(...options.map((o) => el("option", { value: String(o.value), text: o.label })));
  if (selected !== undefined) select.value = String(selected);
}

/** A table cell that carries its column label for the stacked mobile layout. */
export function cell(label, text, cls = "") {
  return el("td", { class: cls, text, dataset: { l: label } });
}
