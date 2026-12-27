let shortcutNavigationActive=false;
import {pages} from "./routes";
import {prefetchWorkspacePage} from "./routeChunks";

// Intercept normal workspace links while preserving new-tab and external behavior.
export function installWorkspaceNavigation() {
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
  const link=(event.target as Element|null)?.closest<HTMLAnchorElement>("nav[aria-label='Workspace'] a[href]");
  if(link)prefetchWorkspacePage(new URL(link.href).pathname.split("/")[2]);
 };
 document.addEventListener("click",click);
 document.addEventListener("pointerover",warm);
 document.addEventListener("focusin",warm);
 return()=>{
  document.removeEventListener("click",click);
  document.removeEventListener("pointerover",warm);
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
