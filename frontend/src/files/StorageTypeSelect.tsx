import {useEffect, useId, useRef, useState, type KeyboardEvent} from "react";

export const storageTypes = [
 {id:"sftp", name:"SFTP (SSH)", group:"Server"},
 {id:"ftp", name:"FTP", group:"Server"},
 {id:"webdav", name:"WebDAV (HTTPS)", group:"Server"},
 {id:"smb", name:"SMB / Windows share", group:"Server"},
 {id:"ftps", name:"FTP with explicit TLS", group:"Server"},
 {id:"gdrive", name:"Google Drive", group:"Cloud"},
 {id:"onedrive", name:"Microsoft OneDrive", group:"Cloud"},
 {id:"mega", name:"MEGA", group:"Cloud"},
 {id:"s3", name:"S3 / S3-compatible", group:"Cloud"},
] as const;

function StorageIcon({id}:{id:string}) {
 const server=<><rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M7 7h.1M7 17h.1M11 7h6M11 17h6"/></>;
 return <span className="storage-type-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
  {id==="gdrive"?<g stroke="none"><path fill="#34A853" d="M9 2h6L6 18H1Z"/><path fill="#FBBC04" d="m15 2 9 16h-6L9 2Z"/><path fill="#4285F4" d="M6 14h16l2 4-3 4H4l-3-4h3Z"/></g>
  :id==="onedrive"?<><path fill="#1685D8" stroke="none" d="M7 10a6 6 0 0 1 11-2 5 5 0 0 1 2 10H6a4 4 0 0 1 1-8Z"/><path fill="#36A4EF" stroke="none" d="M3 15a5 5 0 0 1 9-3 5 5 0 0 1 9 4 4 4 0 0 1-4 3H7a4 4 0 0 1-4-4Z"/></>
  :id==="mega"?<><rect x="2" y="2" width="20" height="20" rx="5" fill="#D9272E" stroke="none"/><path stroke="white" strokeWidth="2.4" d="M6 17V7l6 7 6-7v10"/></>
  :id==="s3"?<><path fill="#5689C7" stroke="none" d="m4 6 8-4 8 4-2 14-6 2-6-2Z"/><path stroke="white" d="m4 6 8 4 8-4m-8 4v12"/></>
  :id==="webdav"?<><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></>
  :id==="smb"?<path d="M3 6h7l2 3h9v11H3Z"/>
  :server}
 </svg></span>;
}

export function StorageTypeSelect({value,onChange}:{value:string;onChange:(value:string)=>void}) {
 const id=useId(), root=useRef<HTMLDivElement>(null), trigger=useRef<HTMLButtonElement>(null), list=useRef<HTMLDivElement>(null);
 const [open,setOpen]=useState(false),[active,setActive]=useState(0);
 const [scrollHints,setScrollHints]=useState({above:false,below:false});
 function updateScrollHints(){const el=list.current;if(!el)return;const above=el.scrollTop>1,below=el.scrollTop+el.clientHeight<el.scrollHeight-6;setScrollHints(prev=>prev.above===above&&prev.below===below?prev:{above,below})}
 const selected=storageTypes.find(s=>s.id===value)||storageTypes[0];
 function show(){setActive(Math.max(0,storageTypes.findIndex(s=>s.id===value)));setOpen(true)}
 function close(focus=false){setOpen(false);if(focus)trigger.current?.focus()}
 function choose(index:number){onChange(storageTypes[index].id);close(true)}
 useEffect(()=>{if(!open)return;const el=list.current;if(!el)return;el.focus();updateScrollHints();const observer=new ResizeObserver(updateScrollHints);observer.observe(el);return()=>observer.disconnect();},[open]);
 useEffect(()=>{
  const menu=list.current, option=document.getElementById(id+"-option-"+active);
  if(!open||!menu||!option)return;
  const bounds=menu.getBoundingClientRect(), item=option.getBoundingClientRect();
  if(active===0)menu.scrollTop=0;
  else if(active===storageTypes.length-1)menu.scrollTop=menu.scrollHeight;
  else if(item.top<bounds.top)menu.scrollTop-=bounds.top-item.top;
  else if(item.bottom>bounds.bottom)menu.scrollTop+=item.bottom-bounds.bottom;
  updateScrollHints();
 },[active,id,open]);
 useEffect(()=>{
  if(!open)return;
  const outside=(e:PointerEvent)=>{if(!root.current?.contains(e.target as Node))setOpen(false)};
  document.addEventListener("pointerdown",outside);
  return()=>document.removeEventListener("pointerdown",outside);
 },[open]);
 function keys(e:KeyboardEvent){
  if(e.key==="Escape"){e.preventDefault();e.stopPropagation();close(true)}
  else if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();setActive(i=>(i+(e.key==="ArrowDown"?1:-1)+storageTypes.length)%storageTypes.length)}
  else if(e.key==="Home"||e.key==="End"){e.preventDefault();setActive(e.key==="Home"?0:storageTypes.length-1)}
  else if(e.key==="Enter"||e.key===" "){e.preventDefault();choose(active)}
  else if(e.key==="Tab")close();
 }
 return <div className="storage-type-select" ref={root} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node))setOpen(false)}}>
  <span id={id+"-label"}>Storage type</span>
  <button ref={trigger} type="button" className="storage-type-trigger" aria-labelledby={id+"-label "+id+"-value"} aria-haspopup="listbox" aria-expanded={open} aria-controls={open?id+"-list":undefined}
   onClick={()=>open?close():show()} onKeyDown={e=>{if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();show()}}}>
   <StorageIcon id={selected.id}/><span id={id+"-value"}>{selected.name}</span><svg className="storage-chevron" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="m6 9 6 6 6-6"/></svg>
  </button>
  {open&&<div className="storage-type-popup">
   <div id={id+"-list"} ref={list} role="listbox" aria-labelledby={id+"-label"} aria-activedescendant={id+"-option-"+active} tabIndex={-1} className="storage-type-menu" onKeyDown={keys} onScroll={updateScrollHints}>
   {storageTypes.map((s,i)=><div key={s.id} id={id+"-option-"+i} role="option" aria-selected={value===s.id} className={active===i?"active":""} onMouseMove={()=>setActive(i)} onClick={()=>choose(i)}>
    <StorageIcon id={s.id}/><span>{s.name}<small>{s.group}</small></span>{value===s.id&&<span className="storage-check" aria-hidden="true"><svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="7.5" stroke="currentColor" strokeWidth="1.5"/><circle cx="10" cy="10" r="3.5" fill="currentColor"/></svg></span>}
   </div>)}
  </div>
  {scrollHints.above&&<span className="storage-scroll-hint storage-scroll-up" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="m4 10 4-4 4 4"/></svg></span>}
  {scrollHints.below&&<span className="storage-scroll-hint storage-scroll-down" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="m4 6 4 4 4-4"/></svg></span>}
  </div>}
 </div>;
}
