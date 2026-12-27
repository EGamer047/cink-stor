import {notify} from "../notifications";
import {Switch} from "./SettingFields";
import "./controls-parity.css";
import "./settings-followup.css";
/* eslint-disable @typescript-eslint/no-explicit-any -- Settings API response */
import {useEffect,useState} from "react";
import {Button,Text,Stack} from "@chakra-ui/react";
import {apiRequest} from "../api";
import {waitForOperation} from "../files/sourceRequest";
import {publishSettingsPatch} from "./settingsChanges";
export function GeneralControls({data,canWrite=true}:{data:Record<string,any>;canWrite?:boolean}) {
 const [form,setForm]=useState(data),[error,setError]=useState("");
 useEffect(()=>setForm(f=>({...f,timezone:data.timezone,idle_minutes:data.idle_minutes,clock_hours:data.clock_hours,clock_date:data.clock_date,dashboard_show_manual:data.dashboard_show_manual})),[data.timezone,data.idle_minutes,data.clock_hours,data.clock_date,data.dashboard_show_manual]);
 const set=(k:string,v:unknown)=>setForm(f=>({...f,[k]:v}));
 const zones=Array.from(new Set([form.timezone||"UTC","UTC",...(Intl.supportedValuesOf?.("timeZone")||["Asia/Colombo","Europe/London","America/New_York"])])).sort();
 const dates=[["short","Localized short"],["long","Localized long"],["iso","YYYY-MM-DD · 2026-12-20"],["dmy","DD/MM/YYYY · 20/12/2026"],["mdy","MM/DD/YYYY · 12/20/2026"],["dmy-dash","DD-MM-YYYY · 20-12-2026"],["day-month","20 Dec 2026"],["month-day","Dec 20, 2026"]];
 async function save(){try{const changes={timezone:form.timezone,idle_minutes:Number(form.idle_minutes),clock_hours:form.clock_hours,clock_date:form.clock_date,dashboard_show_manual:!!form.dashboard_show_manual};await waitForOperation(()=>apiRequest("settings/general","PUT",changes));publishSettingsPatch(window,changes);window.dispatchEvent(new Event("cink-settings-change"));setError("");notify("General settings saved.")}catch(e){setError((e as Error).message)}}
 return <Stack className="general-controls" gap="4"><Text color="fg.muted">Configure the time zone used by schedules and activity.</Text>
 <form className="settings-form" onSubmit={e=>{e.preventDefault();void save()}}><fieldset disabled={!canWrite} className="general-settings-fields"><Stack gap="3">
 <label>Application time zone<select aria-label="Application time zone" value={form.timezone||"UTC"} onChange={e=>set("timezone",e.target.value)}>{zones.map(z=><option key={z} value={z}>{z.replaceAll("_"," ")}</option>)}</select></label>
 <p className="info-note">Scheduled jobs and activity use this time zone.</p>
 <label>Automatic sign out<select aria-label="Automatic sign out" value={form.idle_minutes??5} onChange={e=>set("idle_minutes",Number(e.target.value))}>{Array.from(new Set([0,1,5,10,15,30,60,Number(form.idle_minutes??5)])).sort((a,b)=>a-b).map(n=><option key={n} value={n}>{n?n+" minutes":"Never"}</option>)}</select></label>
 <p className="info-note">Background syncs continue after sign out.</p>
 <fieldset className="segmented-setting"><legend>Clock time format</legend>{["12","24"].map(v=><label key={v}><input type="radio" name="clock_hours" checked={(form.clock_hours||"24")===v} onChange={()=>set("clock_hours",v)}/><span>{v}-hour</span></label>)}</fieldset>
 <label>Clock date format<select aria-label="Clock date format" value={form.clock_date||"short"} onChange={e=>set("clock_date",e.target.value)}>{dates.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label>
 <Switch checked={!!form.dashboard_show_manual} onChange={v=>set("dashboard_show_manual",v)}>Show manual sync jobs on the dashboard</Switch>
 <p className="info-note">When enabled, the Schedules card becomes Sync Jobs and includes manual jobs.</p>
 <Button className="primary" type="submit" alignSelf="start">Save general settings</Button></Stack></fieldset></form>
 {error&&<Text role="alert">{error}</Text>}</Stack>
}
