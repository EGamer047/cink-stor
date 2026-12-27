/** Move the same portal host into the active native dialog without remounting its content. */
export function placeToastHost(host:HTMLElement,doc:Document) {
 // Focus identifies the active modal even when dialogs were mounted out of order.
 let target:Element|null;
 try {
  const dialogs=doc.querySelectorAll("dialog:modal");
  target=doc.activeElement?.closest("dialog:modal")||dialogs[dialogs.length-1]||doc.body;
 } catch {
  const dialogs=doc.querySelectorAll("dialog[open]");
  target=doc.activeElement?.closest("dialog[open]")||dialogs[dialogs.length-1]||doc.body;
 }
 if(host.parentElement!==target)target.appendChild(host);
}

/** Start motion only when a toast is shown or dismissed. */
export function animateToast(element:HTMLElement,leaving:boolean,reducedMotion:boolean) {
 if(!element.animate||reducedMotion)return;
 return element.animate(leaving
  ?[{opacity:1,transform:"translateX(0)"},{opacity:0,transform:"translateX(35px)"}]
  :[{opacity:0,transform:"translateX(35px)"},{opacity:1,transform:"translateX(0)"}],
  {duration:leaving?200:250,easing:leaving?"ease-in":"ease-out",fill:"both"});
}
