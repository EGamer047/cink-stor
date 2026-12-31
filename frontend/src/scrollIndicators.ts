/** Directional cues for vertical scroll regions. Native wheel, touch and keyboard scrolling is preserved. */
export function installScrollIndicators() {
  const forcedColors = matchMedia("(forced-colors: active)");
  const layers = new Map<HTMLElement, HTMLElement>();
  const marked = new Set<HTMLElement>();
  let frame = 0;
  let rescan = true;
  let regions: HTMLElement[] = [];

  const schedule = (scan = false) => {
    rescan ||= scan;
    if (!frame) frame = requestAnimationFrame(update);
  };
  function update() {
    frame = 0;
    const root = document.scrollingElement as HTMLElement | null;
    if (rescan) {
      regions = Array.from(document.querySelectorAll<HTMLElement>("*")).filter(el => {
        if (el.closest("[data-scroll-indicators], .storage-type-popup") || /^(INPUT|TEXTAREA|SELECT|OPTION|SVG|PATH)$/.test(el.tagName)) return false;
        return el === root || /^(auto|scroll)$/.test(getComputedStyle(el).overflowY);
      });
      const current = new Set(regions);
      for (const el of marked) {
        if (!current.has(el)) {
          el.classList.remove("has-scroll-cues");
          marked.delete(el);
        }
      }
      resize?.disconnect();
      for (const el of regions) {
        // Mark even if it does not overflow yet. Content may grow after a poll or image load.
        if (!el.classList.contains("has-scroll-cues")) el.classList.add("has-scroll-cues");
        marked.add(el);
        resize?.observe(el);
      }
      if (document.body) resize?.observe(document.body);
      rescan = false;
    }
    const modals = Array.from(document.querySelectorAll<HTMLDialogElement>("dialog:modal"));
    // The focused dialog is the active top-layer surface when dialogs are nested.
    const focusedModal = document.activeElement?.closest<HTMLDialogElement>("dialog:modal");
    const modal = focusedModal || modals.at(-1);
    const seen = new Set<HTMLElement>();
    for (const el of regions) {
      if (modal && !modal.contains(el)) continue;
      const isRoot = el === root;
      const height = isRoot ? innerHeight : el.clientHeight;
      const rect = isRoot ? {top: 0, left: 0, right: innerWidth, bottom: innerHeight} : el.getBoundingClientRect();
      let top = Math.max(0, rect.top), bottom = Math.min(innerHeight, rect.bottom);
      let left = Math.max(0, rect.left), right = Math.min(innerWidth, rect.right);
      if (isRoot) {
        // The document scrolls behind the workspace header and settings tabs.
        // Keep the cue over the workspace content, below those visible controls.
        const main = document.querySelector<HTMLElement>(".cink-react main");
        if (main) {
          const bounds = main.getBoundingClientRect(), style = getComputedStyle(main);
          left = Math.max(left, bounds.left + parseFloat(style.paddingLeft || "0"));
          right = Math.min(right, bounds.right - parseFloat(style.paddingRight || "0"));
          for (const chrome of main.querySelectorAll<HTMLElement>(":scope > .workspace-header, .settings-sticky-nav")) {
            const r = chrome.getBoundingClientRect();
            if (r.width && r.height && r.top < bottom && r.bottom > top)
              top = Math.max(top, r.bottom);
          }
        }
      }
      // A nested scroller can be partially clipped by another scrolling container.
      for (let parent = el.parentElement; parent && parent !== document.documentElement; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        if (/(auto|scroll|hidden|clip)/.test(style.overflowY) || /(auto|scroll|hidden|clip)/.test(style.overflowX)) {
          const bounds = parent.getBoundingClientRect();
          if (style.overflowY !== "visible") { top = Math.max(top, bounds.top); bottom = Math.min(bottom, bounds.bottom); }
          if (style.overflowX !== "visible") { left = Math.max(left, bounds.left); right = Math.min(right, bounds.right); }
        }
        if (parent === modal) break;
      }
      if (!isRoot) {
        // Sticky actions can occupy the bottom of a scrolling form. Their
        // visible area is outside the usable scrollport for the direction cue.
        for (const footer of el.querySelectorAll<HTMLElement>("footer")) {
          if (getComputedStyle(footer).position !== "sticky") continue;
          const r = footer.getBoundingClientRect();
          // Form padding may remain below a sticky footer inside the scrollport.
          if (r.width && r.height && r.top > top && r.top < bottom && r.bottom >= bottom - 32)
            bottom = r.top;
        }
      }
      if (height < 24 || el.scrollHeight <= height + 2 || bottom - top < 24 || right - left < 24 || !el.getClientRects().length) continue;
      seen.add(el);
      let cues = layers.get(el);
      if (!cues) {
        cues = document.createElement("div");
        cues.dataset.scrollIndicators = "";
        cues.setAttribute("aria-hidden", "true");
        cues.innerHTML = '<span class="scroll-cue-up"><svg viewBox="0 0 16 16"><path d="m4 10 4-4 4 4"/></svg></span><span class="scroll-cue-down"><svg viewBox="0 0 16 16"><path d="m4 6 4 4 4-4"/></svg></span>';
        (el.closest("dialog:modal") || document.body).appendChild(cues);
        layers.set(el, cues);
      }
      cues.style.left = left + "px";
      cues.style.top = top + "px";
      cues.style.width = right - left + "px";
      cues.style.height = bottom - top + "px";
      (cues.firstElementChild as HTMLElement).hidden = el.scrollTop <= 1;
      (cues.lastElementChild as HTMLElement).hidden = el.scrollTop + height >= el.scrollHeight - 2;
    }
    for (const [el, cues] of layers) if (!seen.has(el)) {
      cues.remove();
      layers.delete(el);
    }
  }
  if (forcedColors.matches) return () => {};
  const resize = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => schedule()) : undefined;
  const mutation = new MutationObserver(records => {
    if (records.some(r => {
      if (r.target instanceof Element && r.target.closest("[data-scroll-indicators]")) return false;
      if (r.type === "attributes") return true;
      return [...r.addedNodes, ...r.removedNodes].some(n => n instanceof Element && !n.hasAttribute("data-scroll-indicators"));
    })) schedule(true);
  });
  mutation.observe(document.body, {subtree: true, childList: true, attributes: true, attributeFilter: ["open", "hidden", "style"]});
  const onScroll = () => schedule();
  const onResize = () => schedule(true);
  const onLoad = () => schedule(true);
  document.addEventListener("scroll", onScroll, true);
  document.addEventListener("load", onLoad, true);
  document.addEventListener("focusin", onScroll);
  window.addEventListener("resize", onResize);
  schedule(true);
  return () => {
    mutation.disconnect(); resize?.disconnect(); cancelAnimationFrame(frame);
    document.removeEventListener("scroll", onScroll, true);
    document.removeEventListener("load", onLoad, true);
    document.removeEventListener("focusin", onScroll);
    window.removeEventListener("resize", onResize);
    for (const cues of layers.values()) cues.remove();
    for (const el of marked) el.classList.remove("has-scroll-cues");
  };
}
