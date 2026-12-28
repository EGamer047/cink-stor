import { useEffect, useRef, useState } from "react";
import { apiRequest } from "../api";
import type { OAuthProvider } from "./cloudAccount";

type ProviderConfig = Record<OAuthProvider, { configured: boolean }>;
type ConnectionStatus = { status: "pending" | "connected" | "error"; message?: string };

export function CloudAccountConnect({provider, saved, connectionId, onConnection, onError}: {
 provider: OAuthProvider;
 saved: boolean;
 connectionId: string;
 onConnection: (id: string) => void;
 onError: (message: string) => void;
}) {
 const [configured,setConfigured] = useState<boolean|null>(null);
 const [pending,setPending] = useState("");
 const [starting,setStarting] = useState(false);
 const popup = useRef<Window|null>(null);
 const mounted = useRef(true);
 const callbacks=useRef({onConnection,onError});
 callbacks.current={onConnection,onError};
 const name = provider === "gdrive" ? "Google Drive" : "Microsoft OneDrive";

 useEffect(()=>{
  mounted.current=true;
  let active=true;
  apiRequest<ProviderConfig>("cloud/oauth/providers").then(data=>{
   if(active)setConfigured(Boolean(data[provider]?.configured));
  }).catch(()=>{if(active)setConfigured(false)});
  return()=>{active=false;mounted.current=false;popup.current?.close()};
 },[provider]);

 useEffect(()=>{
  if(!pending)return;
  let active=true;
  let timer: ReturnType<typeof setTimeout>;
  const started=Date.now();
  async function poll(){
   try {
    const result=await apiRequest<ConnectionStatus>("cloud/oauth/connections/"+encodeURIComponent(pending));
    if(!active)return;
    if(result.status==="connected"){
     callbacks.current.onConnection(pending);setPending("");popup.current?.close();popup.current=null;return;
    }
    if(result.status==="error")throw Error(result.message||"Account connection failed.");
    // Identity providers may isolate the popup's browsing context. In that
    // case Window.closed can be true while consent is still open.
    if(Date.now()-started>600000)throw Error("Account connection expired. Try again.");
   }catch(error){
    if(active){setPending("");popup.current?.close();popup.current=null;callbacks.current.onError((error as Error).message)}
    return;
   }
   if(active)timer=setTimeout(()=>void poll(),1500);
  }
  void poll();
  return()=>{active=false;clearTimeout(timer)};
 },[pending]);

 async function connect(){
  const win=window.open("about:blank","_blank","popup,width=620,height=760");
  if(!win){onError("Allow pop-ups for Cink Stor to connect your account.");return}
  win.opener=null;
  popup.current=win;setStarting(true);
  try{
   const result=await apiRequest<{authorization_url:string;connection_id:string}>("cloud/oauth/"+provider+"/start","POST");
   if(!mounted.current){win.close();return}
   win.location.href=result.authorization_url;
   setPending(result.connection_id);
  }catch(error){
   win.close();popup.current=null;
   if(mounted.current)onError((error as Error).message);
  }finally{if(mounted.current)setStarting(false)}
 }

 return <section className="cloud-account-connect">
  <strong>Account connection</strong>
  <p>{connectionId?"Account connected for this source.":saved?"This source has saved account credentials.":`Connect your ${name} account in your browser to grant folder access.`}</p>
  <button type="button" disabled={configured!==true||starting||Boolean(pending)} onClick={()=>void connect()}>
   {starting||pending?"Waiting for authorization…":connectionId||saved?"Reconnect account":"Connect account"}
  </button>
  {pending&&<button type="button" onClick={()=>{setPending("");popup.current?.close();popup.current=null}}>Cancel connection</button>}
  {configured===false&&<p className="warning-note">An administrator must configure the {name} OAuth application on the server before connecting an account.</p>}
 </section>;
}
