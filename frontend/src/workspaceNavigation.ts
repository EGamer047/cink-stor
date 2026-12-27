let shortcutNavigationActive=false;
import {pages} from "./routes";
import {prefetchWorkspacePage} from "./routeChunks";

// Intercept normal workspace links while preserving new-tab and external behavior.
export function installWorkspaceNavigation() {
 let hoverTimer:number|undefined;
 let hoverLink:HTMLAnchorElement|null=null;
 const clearHover=()=>{window.clearTimeout(hoverTimer);hoverTimer=undefined;hoverLink=null};
 const navigationLink=(target:EventTarget|null)=>target instanceof Element
  ?target.closest<HTMLAnchorElement>("nav[aria-label='Workspace'] a[href]"):null;
 const click=(event:MouseEvent)=>{
  if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  const link=(event.target as Element|null)?.closest<HTMLAnchorElement>("a[href]");
  if(!link||link.hasAttribute("download")||(link.target&&link.target!=="_self"))return;
  const url=new URL(link.href,location.href);
  const match=/^\/ui\/([^/]+)\/?$/.exec(url.pathname);
  if(url.origin!==location.origin||!match||!pages.includes(match[1] as typeof pages[number]))return;
  // Same-page links may carry query parameters consumed on mount.
  if(url.pathname===location.pathname)return;
  event.preventDefault();
  history.pushState(null,"",url.pathname+url.search+url.hash);
  window.dispatchEvent(new Event("cink-workspace-navigate"));
  window.scrollTo(0,0);
 };
 const warm=(event:Event)=>{
  const link=navigationLink(event.target);
  if(link)prefetchWorkspacePage(new URL(link.href).pathname.split("/")[2]);
 };
 const enter=(event:Event)=>{
  const link=navigationLink(event.target);
  if(!link||link===hoverLink)return;
  clearHover();hoverLink=link;
  hoverTimer=window.setTimeout(()=>{prefetchWorkspacePage(new URL(link.href).pathname.split("/")[2])},150);
 };
 const leave=(event:PointerEvent)=>{
  if(hoverLink&&navigationLink(event.relatedTarget)!==hoverLink)clearHover();
 };
 document.addEventListener("click",click);
 document.addEventListener("pointerover",enter);
 document.addEventListener("pointerout",leave);
 document.addEventListener("focusin",warm);
 return()=>{
  clearHover();
  document.removeEventListener("click",click);
  document.removeEventListener("pointerover",enter);
  document.removeEventListener("pointerout",leave);
  document.removeEventListener("focusin",warm);
 };
}
export function finishShortcutNavigation() {
 if(!shortcutNavigationActive)return;
 shortcutNavigationActive=false;
 window.dispatchEvent(new CustomEvent("cink-shortcut-navigation-state",{detail:false}));
}

// Keep the workspace mounted during shortcut navigation so held keys survive route changes.
export function navigateWorkspace(href:string) {
 const url=new URL(href,location.origin);
 if(url.origin!==location.origin||!url.pathname.startsWith("/ui/")){
  location.assign(href);return;
 }
 shortcutNavigationActive=true;
 window.dispatchEvent(new CustomEvent("cink-shortcut-navigation-state",{detail:true}));
 history.pushState(null,"",url.pathname+url.search+url.hash);
 window.dispatchEvent(new Event("cink-workspace-navigate"));
 window.scrollTo(0,0);
}
