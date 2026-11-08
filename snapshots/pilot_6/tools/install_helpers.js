(() => {
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const visible = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && !el.disabled;
  };
  const norm = (s) => (s || "").replace(/\s+/g, " ").trim();
  const byText = (tag, text) =>
    [...document.querySelectorAll(tag)].find(
      (el) => visible(el) && norm(el.innerText || el.textContent) === norm(text),
    );
  const contains = (tag, text) =>
    [...document.querySelectorAll(tag)].filter(
      (el) => visible(el) && norm(el.innerText || el.textContent).includes(norm(text)),
    );
  window.__p6 = {
    sleep,
    norm,
    visible,
    byText,
    contains,
    clickText(tag, text) {
      const el = byText(tag, text);
      if (!el) throw new Error(`element not found: ${tag} "${text}"`);
      el.click();
      return true;
    },
    clickFirst(tag, text) {
      const el = contains(tag, text)[0];
      if (!el) throw new Error(`element not found: ${tag} contains "${text}"`);
      el.click();
      return true;
    },
    async waitFor(fn, timeoutMs = 20000, label = "condition") {
      const deadline = Date.now() + timeoutMs;
      while (Date.now() < deadline) {
        try {
          const v = await fn();
          if (v) return v;
        } catch {
          /* keep waiting */
        }
        await sleep(250);
      }
      throw new Error(`timed out waiting for ${label}`);
    },
    buttons() {
      return [...document.querySelectorAll("button")].filter(visible).map((b) => ({
        text: norm(b.innerText || b.textContent),
        cls: b.className,
        disabled: b.disabled,
      }));
    },
  };
  return "helpers-installed";
})()
