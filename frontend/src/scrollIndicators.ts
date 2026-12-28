/** Directional cues for vertically scrollable regions. Scrolling remains native. */
export function installScrollIndicators() {
  if (matchMedia("(forced-colors: active)").matches) return () => {};
  const layer = new Map<HTMLElement, HTMLElement>();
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
    if (rescan) regions = Array.from(document.querySelectorAll<HTMLElement>("*")).filter(el => {
      if (el.closest("[data-scroll-indicators], .storage-type-popup") || /^(INPUT|TEXTAREA|SELECT|OPTION|SVG|PATH)$/.test(el.tagName)) return false;
      if (el === root) return true;
      return /^(auto|scroll)$/.test(getComputedStyle(el).overflowY);
    });
    rescan = false;
    const modal = document.querySelector<HTMLDialogElement>("dialog:modal");
    const seen = new Set<HTMLElement>();
    for (const el of regions) {
      if (modal && !modal.contains(el)) continue;
      const isRoot = el === root;
      const height = isRoot ? innerHeight : el.clientHeight;
      const rect = isRoot ? {top:0,left:0,right:innerWidth,bottom:innerHeight} : el.getBoundingClientRect();
      const top = Math.max(0, rect.top), bottom = Math.min(innerHeight, rect.bottom);
      const left = Math.max(0, rect.left), right = Math.min(innerWidth, rect.right);
      if (height < 24 || el.scrollHeight <= height + 2 || bottom-top < 24 || right-left < 24 || !el.getClientRects().length) continue;
      seen.add(el);
      let cues = layer.get(el);
      if (!cues) {
        cues = document.createElement("div");
        cues.dataset.scrollIndicators = "";
        cues.setAttribute("aria-hidden","true");
        cues.innerHTML = '<span class="scroll-cue-up"><svg viewBox="0 0 16 16"><path d="m4 10 4-4 4 4"/></svg></span><span class="scroll-cue-down"><svg viewBox="0 0 16 16"><path d="m4 6 4 4 4-4"/></svg></span>';
        (el.closest("dialog:modal") || document.body).appendChild(cues);
        layer.set(el,cues);
        el.classList.add("has-scroll-cues");
      }
      cues.style.left = left + "px";
      cues.style.top = top + "px";
      cues.style.width = right-left + "px";
      cues.style.height = bottom-top + "px";
      (cues.firstElementChild as HTMLElement).hidden = el.scrollTop <= 1;
      (cues.lastElementChild as HTMLElement).hidden = el.scrollTop+height >= el.scrollHeight-2;
    }
    for (const [el,cues] of layer) if (!seen.has(el)) {
      cues.remove(); el.classList.remove("has-scroll-cues"); layer.delete(el);
    }
  }
  const mutation = new MutationObserver(records => {
    if (records.some(r => !(r.target instanceof Element && r.target.closest("[data-scroll-indicators]")) &&
      (r.type === "attributes" || [...r.addedNodes,...r.removedNodes].some(n => n instanceof Element && !n.hasAttribute("data-scroll-indicators"))))) schedule(true);
  });
  mutation.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:["open","hidden","style"]});
  const onScroll = () => schedule();
  const onResize = () => schedule(true);
  document.addEventListener("scroll",onScroll,true);
  window.addEventListener("resize",onResize);
  schedule(true);
  return () => {
    mutation.disconnect(); cancelAnimationFrame(frame);
    document.removeEventListener("scroll",onScroll,true); window.removeEventListener("resize",onResize);
    for (const [el,cues] of layer) {cues.remove();el.classList.remove("has-scroll-cues")}
  };
}
