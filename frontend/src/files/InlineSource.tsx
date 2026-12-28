import { validateForm } from "../formValidation";
import "./sourceReact.css";
import { useEffect, useRef, useState } from "react";
import { sourceRequest as apiRequest } from "./sourceRequest";
import { Modal } from "../Modal";
import { notify } from "../notifications";
import { defaultPort, sourcePath } from "./sourceFields";
import { prepareSource } from "./sourceSecurity";
import { StorageTypeSelect } from "./StorageTypeSelect";
import { apiRequest as request } from "../api";

type Source=Record<string,unknown>;
const cloudTypes=new Set(["gdrive","onedrive","mega","s3"]);

const hints:Record<string,string>={ftp:"This connection sends credentials and files without encryption.",sftp:"Test the connection to review and approve the SSH server fingerprint.",ftps:"Use explicit FTPS (AUTH TLS).",smb:"SMB encryption is required. For a domain account, enter DOMAIN\\username.",webdav:"Use the HTTPS server hostname and enter the WebDAV folder path separately."};
export function SourceModal({source,onClose,onSaved}:{source?:Source;onClose:()=>void;onSaved:(id:string)=>void}){
 const [form,setForm]=useState({name:String(source?.name||""),protocol:String(source?.protocol||"sftp"),host:String(source?.host||""),port:String(source?.port||""),username:String(source?.username||""),password:"",share:source?.protocol==="smb"?String(source.path||"").split("/").filter(Boolean)[0]||"":"",path:source?.protocol==="smb"?"/"+String(source.path||"").split("/").filter(Boolean).slice(1).join("/"):String(source?.path||"/"),verify_tls:source?.verify_tls===undefined?true:Boolean(source.verify_tls)});
 const [error,setError]=useState(""),[status,setStatus]=useState(""),[busy,setBusy]=useState(false),[browse,setBrowse]=useState(false);
 const [shareLink,setShareLink]=useState("");
 const formRef=useRef<HTMLFormElement>(null); const [showPassword,setShowPassword]=useState(false),[sshReview,setSshReview]=useState(""); const reviewResult=useRef<((answer:boolean)=>void)|null>(null);
 const change=(k:keyof typeof form,v:string|boolean)=>{setForm(f=>({...f,[k]:v,...(k==="protocol"?{port:""}:{})}));setStatus("");setError("")};
 const field=(key:"name"|"host"|"username"|"password"|"path"|"share",label:string,required=true)=><label>{label}<input value={form[key]} type={key==="password"&&!showPassword?"password":"text"} placeholder={key==="name"?"Home server":key==="host"?"files.example.com":key==="share"?"Media":undefined} autoComplete={key==="password"?"new-password":key==="username"?"username":"off"} required={required} onChange={e=>change(key,e.target.value)}/></label>;
 const cloud=cloudTypes.has(form.protocol);
 async function resolveShare(){
  setError("");setStatus("");setBusy(true);
  try{
   const config=JSON.parse(form.password);
   const ids=await request<Record<string,string>>("cloud/resolve-share","POST",{protocol:form.protocol,link:shareLink,config:form.password});
   change("password",JSON.stringify({...config,resource_key:undefined,...ids}));setShareLink("");setStatus("Shared folder resolved. Test the connection before saving.");
  }catch(e){setError((e as Error).message||"Enter valid cloud configuration JSON first.")}finally{setBusy(false)}
 }
 const port=form.port||String(defaultPort(form.protocol,form.host));
 function payload(){
  const {share,...fields}=form;

  const data={...fields,...(cloud?{host:"cloud.invalid",username:"rclone",verify_tls:true}:{}),path:sourcePath(form.protocol,share,form.path),port:cloud?443:Number(port)};
  if(source?.id&&!data.password)delete (data as Partial<typeof data>).password;
  return data;
 }
 async function perform(kind:"save"|"test"|"browse"){
  if(!formRef.current||!validateForm(formRef.current))return;
  setBusy(true);setError("");setStatus(kind==="test"?"Testing…":"");
  try{
   const data=await prepareSource(payload(),message=>new Promise<boolean>(resolve=>{reviewResult.current=resolve;setSshReview(message)}));
   if(kind==="save"){
    const result=await apiRequest<{id:string}>("connections"+(source?.id?"/"+source.id:""),source?.id?"PUT":"POST",data);
    onSaved(result.id);onClose();
   }else if(kind==="test"){
    const result=await apiRequest<{file_read:boolean}>(source?.id?"connections/"+source.id+"/preview":"connections/test","POST",data);
    const message=result.file_read?"Connection successful. Folder and file access verified.":"Connection successful. Folder access verified.";setStatus(message);notify(message);
   }else setBrowse(true);
  }catch(e){setStatus("");setError((e as Error).message);if(kind==="test")notify((e as Error).message,"error")}finally{setBusy(false)}
 }
 return <Modal title={source?"Edit source":"Add source"} onClose={onClose}><form noValidate ref={formRef} className="source-editor" onSubmit={e=>{e.preventDefault();void perform("save")}}>
 <StorageTypeSelect value={form.protocol} onChange={value=>change("protocol",value)}/>
 {field("name","Source name")}
 {!cloud&&<div className="pair">{field("host","Server hostname")}<label>Port<input type="number" min="1" max="65535" placeholder={port} value={form.port} onChange={e=>change("port",e.target.value)}/></label></div>}
 {form.protocol==="smb"&&field("share","Share name")}
 <div className="pair">{!cloud&&field("username","Username")}<div className="source-password">{field("password",cloud?(source?"Cloud configuration JSON (leave blank to keep)":"Cloud configuration JSON"):source?"Password (leave blank to keep)":"Password",!source)}<button type="button" aria-label={showPassword?"Hide password":"Show password"} onClick={()=>setShowPassword(!showPassword)}><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/>{showPassword&&<path d="M3 3l18 18"/>}</svg></button></div></div>
 {(form.protocol==="gdrive"||form.protocol==="onedrive")&&<div className="source-share-link"><label>Shared folder link (optional)<input type="password" autoComplete="off" value={shareLink} onChange={e=>setShareLink(e.target.value)}/></label><button type="button" disabled={busy||!shareLink||!form.password} onClick={()=>void resolveShare()}>Resolve folder link</button><small>Requires cloud configuration with an access token. The account must have access to the folder.</small></div>}
 <div className="source-path">{field("path","Folder path on server")}<button type="button" disabled={busy} onClick={()=>void perform("browse")}><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M3 6h7l2 3h9v11H3z"/></svg> Browse folders</button></div>
 {form.protocol==="s3"?<div className="source-config-note warning-note"><strong>S3 configuration</strong><span>Enter credentials as JSON. AWS CLI credential JSON is also accepted.</span><code>{'{"provider":"AWS","access_key_id":"…","secret_access_key":"…"}'}</code><span>Optional fields include region, HTTPS endpoint and session_token.</span></div>:<p className={form.protocol==="ftp"?"source-config-note warning-note":"source-config-note info-note"}>{cloud?"Enter provider configuration as JSON. Writable credentials are required for destinations. See Cloud Sync Sources in the documentation.":hints[form.protocol]}</p>}
 <button type="button" className="source-test-button" disabled={busy} onClick={()=>void perform("test")}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5M5.6 8a8 8 0 0 1 13.8-2L20 12M4 12l.6 6A8 8 0 0 0 18.4 16"/></svg>Test connection</button>
 {status&&<small role="status">{status}</small>}{error&&<p role="alert" className="bad">{error}</p>}
 <footer><button type="button" onClick={onClose}>Cancel</button><button className="primary" disabled={busy}>Save source</button></footer>
 </form>{sshReview&&<Modal title="Review SSH server key" onClose={()=>{reviewResult.current?.(false);setSshReview("")}}><p>{sshReview}</p><footer className="source-review-footer"><button onClick={()=>{reviewResult.current?.(false);setSshReview("")}}>Cancel</button><button className="primary" onClick={()=>{reviewResult.current?.(true);setSshReview("")}}>Confirm</button></footer></Modal>}{browse&&<RemoteBrowser sourceId={source?.id?String(source.id):undefined} data={payload()} start={form.path} onClose={()=>setBrowse(false)} onPick={path=>{change("path","/"+path);setBrowse(false)}}/>}</Modal>;
}
function RemoteBrowser({sourceId,data,start,onClose,onPick}:{sourceId?:string;data:Record<string,unknown>&{protocol:string;path:string};start:string;onClose:()=>void;onPick:(p:string)=>void}){
 const [path,setPath]=useState(start.split("/").filter(Boolean).join("/")),[items,setItems]=useState<{name:string;is_directory:boolean}[]>([]),[error,setError]=useState(""),[loading,setLoading]=useState(false);
 const [version,refresh]=useState(0);
 useRemoteLoad();
 function useRemoteLoad(){
  // The effect ignores responses from previous navigation.
  useEffect(()=>{let active=true;setLoading(true);setError("");
   const params=new URLSearchParams({path,...(sourceId?{connection_id:sourceId}:{})});
   const body={...data,path:data.protocol==="smb"?"/"+String(data.path).split("/").filter(Boolean)[0]:"/"};
   apiRequest<{items:{name:string;is_directory:boolean}[]}>("connections/browse?"+params,"POST",body)
    .then(d=>{if(active)setItems(d.items.filter(i=>i.is_directory))}).catch(e=>{if(active){setItems([]);setError(e.message)}}).finally(()=>{if(active)setLoading(false)});
   return()=>{active=false};
  },[path,version,sourceId,data]);
 }
 const parts=path.split("/").filter(Boolean);
 return <Modal title="Browse remote folders" onClose={onClose}><div className="remote-browser source-browser">
 <div className="source-breadcrumbs"><button type="button" disabled={!path} aria-label="Parent folder" onClick={()=>setPath(parts.slice(0,-1).join("/"))}>↑</button>
 {[ "Root",...parts ].map((part,i)=><span key={i}>{i>0&&" / "}<button type="button" className="link" onClick={()=>setPath(parts.slice(0,i).join("/"))}>{part}</button></span>)}</div>
 <div className="source-browser-heading"><b>Folders</b><small>{!loading&&!error&&items.length+" folders"}</small></div>
 <div className="source-folder-list">{loading?<p role="status">Loading…</p>:error?<><p role="alert">{error}</p><button onClick={()=>refresh(v=>v+1)}>Retry folder</button></>:items.length?items.map(i=><button className="remote-folder" key={i.name} onClick={()=>setPath([path,i.name].filter(Boolean).join("/"))}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M3 6h7l2 3h9v11H3z"/></svg><span>{i.name}</span><b>›</b></button>):<p>This folder has no subfolders.</p>}</div>
 <footer><button className="primary" disabled={loading||!!error} onClick={()=>onPick(path)}>Use this folder</button></footer></div></Modal>;
}
export function InlineSource({onCreated}:{onCreated:(id:string)=>void}){
 const [open,setOpen]=useState(false);
 return <><button type="button" className="link" onClick={()=>setOpen(true)}>＋ Add source</button>{open&&<SourceModal onClose={()=>setOpen(false)} onSaved={onCreated}/>}</>;
}
