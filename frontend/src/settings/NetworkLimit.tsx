import {useEffect,useState} from "react";
import {apiRequest} from "../api";
import {notify} from "../notifications";

type NetworkSettings={rate_kib:number;enabled:boolean;api_performance_enabled:boolean};
export function NetworkLimit({canWrite,onConfig}:{canWrite:boolean;onConfig:(enabled:boolean)=>void}) {
 const [settings,setSettings]=useState<NetworkSettings|null>(null);
 const [rate,setRate]=useState("0"),[loadFailed,setLoadFailed]=useState(false),[retry,setRetry]=useState(0),[busy,setBusy]=useState(false);
 const [enabled,setEnabled]=useState(false);
 useEffect(()=>{let active=true;void apiRequest<NetworkSettings>("settings/network").then(s=>{if(active){setLoadFailed(false);setSettings(s);setRate(String(s.rate_kib));setEnabled(s.enabled);onConfig(s.api_performance_enabled)}}).catch(e=>{if(active){setLoadFailed(true);notify(e.message,"error")}});return()=>{active=false}},[onConfig,retry]);
 async function save() {
  if(!/^\d+$/.test(rate)||Number(rate)>2147483647){notify("Enter a whole number from 0 to 2147483647.","warning");return}
  if(enabled&&Number(rate)===0){notify("Set a positive bandwidth limit before enabling it.","warning");return}
  setBusy(true);
  try{const s=await apiRequest<NetworkSettings>("settings/network","PUT",{rate_kib:Number(rate),enabled});setSettings(s);setRate(String(s.rate_kib));setEnabled(s.enabled);onConfig(s.api_performance_enabled);window.dispatchEvent(new Event("cink-settings-change"));notify("Bandwidth limit saved.")}
  catch(e){notify((e as Error).message,"error")}finally{setBusy(false)}
 }
 return <section className="settings-control-card network-limit-card">
  <h3>Application bandwidth limit</h3>
  <p className="info-note">Shared limit for app-managed transfers across concurrent sync jobs. Job limits continue to apply. Disabling the limit keeps its configured speed.</p>
  {settings&&<form className="settings-form" noValidate onSubmit={e=>{e.preventDefault();void save()}}>
   <label className="switch"><input type="checkbox" role="switch" checked={enabled} disabled={!canWrite} onChange={e=>setEnabled(e.target.checked)}/><span className="switch-track" aria-hidden="true"/>Enable application bandwidth limit</label>
   <label>Global limit (KiB/s)<input type="number" min="0" max="2147483647" step="1" value={rate} readOnly={!canWrite} required onChange={e=>setRate(e.target.value)}/></label>
   {canWrite&&<button className="primary" disabled={busy||(Number(rate)===settings.rate_kib&&enabled===settings.enabled)} type="submit">{busy?"Saving…":"Save bandwidth limit"}</button>}
  </form>}
  {!settings&&(loadFailed?<button type="button" onClick={()=>{setLoadFailed(false);setRetry(n=>n+1)}}>Retry loading settings</button>:<p role="status">Loading bandwidth settings…</p>)}
 </section>;
}
