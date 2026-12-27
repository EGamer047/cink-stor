import {useEffect,useState} from "react";
import {apiRequest} from "../api";

type NetworkSettings={rate_kib:number;api_performance_enabled:boolean};
export function NetworkLimit({canWrite,onConfig}:{canWrite:boolean;onConfig:(enabled:boolean)=>void}) {
 const [settings,setSettings]=useState<NetworkSettings|null>(null);
 const [rate,setRate]=useState("0"),[error,setError]=useState(""),[saved,setSaved]=useState(false),[busy,setBusy]=useState(false);
 useEffect(()=>{let active=true;void apiRequest<NetworkSettings>("settings/network").then(s=>{if(active){setSettings(s);setRate(String(s.rate_kib));onConfig(s.api_performance_enabled)}}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[onConfig]);
 async function save() {
  if(!/^\d+$/.test(rate)||Number(rate)>2147483647){setError("Enter a whole number from 0 to 2147483647.");return}
  setBusy(true);setError("");setSaved(false);
  try{const s=await apiRequest<NetworkSettings>("settings/network","PUT",{rate_kib:Number(rate)});setSettings(s);setRate(String(s.rate_kib));onConfig(s.api_performance_enabled);setSaved(true)}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 return <section className="settings-control-card">
  <h3>Application bandwidth limit</h3>
  <p className="info-note">Shared limit for app-managed transfers across concurrent sync jobs. Job limits continue to apply. Zero means unlimited.</p>
  {settings&&<form className="settings-form" onSubmit={e=>{e.preventDefault();void save()}}>
   <label>Global limit (KiB/s)<input type="number" min="0" max="2147483647" step="1" value={rate} readOnly={!canWrite} required onChange={e=>{setRate(e.target.value);setSaved(false)}}/></label>
   {canWrite&&<button className="primary" disabled={busy||Number(rate)===settings.rate_kib} type="submit">{busy?"Saving…":"Save bandwidth limit"}</button>}
  </form>}
  {!settings&&!error&&<p role="status">Loading bandwidth settings…</p>}
  {error&&<p role="alert">{error}</p>}{saved&&<p role="status">Bandwidth limit saved.</p>}
 </section>;
}
