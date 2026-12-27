import {useEffect,useState} from "react";
import {Box,Text,Stack} from "@chakra-ui/react";
import {apiRequest} from "../api";
import {NetworkLimit} from "./NetworkLimit";
import {PerformancePanel} from "./PerformancePanel";
import "./network-controls.css";
export function NetworkControls({canWrite}:{canWrite:boolean}) {
 const [usage,setUsage]=useState<{bytes:number;files:number;runs:number}|null>(null),[error,setError]=useState("");
 const [performanceEnabled,setPerformanceEnabled]=useState(false);
 useEffect(()=>{void apiRequest<{bytes:number;files:number;runs:number}>("settings/usage").then(setUsage).catch(e=>setError(e.message))},[]);
 return <Stack className="network-controls">
 <NetworkLimit canWrite={canWrite} onConfig={setPerformanceEnabled}/>
 <Box id="sync-usage" className="box controls-box network-usage-card"><Text fontWeight="bold">Lifetime sync usage</Text><small className="info-note">Across all sync jobs. Transfer size includes partial transfers.</small>{usage?<div className="usage-grid">{[["Data transferred",formatBytes(usage.bytes),"blue"],["Files copied",String(usage.files),"purple"],["Sync runs",String(usage.runs),"mint"]].map(([label,value,color],i)=><div className="metric-card" key={label} style={{"--metric-color":"var(--"+color+")"} as React.CSSProperties}><div className="metric-title">{label}</div><div className="metric-value"><span className="metric-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true"><path d={["M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4","M6 3h8l4 4v14H6zM14 3v5h4","M21 10a9 9 0 0 0-16-4L3 9m0-6v6h6M3 14a9 9 0 0 0 16 4l2-3m0 6v-6h-6"][i]}/></svg></span><strong>{value}</strong></div></div>)}</div>:<Text>Loading usage statistics</Text>}</Box>
 {error&&<Text role="alert">{error}</Text>}
 {performanceEnabled&&<PerformancePanel/>}
 </Stack>;
}
function formatBytes(bytes:number) {
 const units=["B","KiB","MiB","GiB","TiB"];let i=0;
 while(bytes>=1024&&i<units.length-1){bytes/=1024;i++}
 return bytes.toFixed(i?1:0)+" "+units[i];
}
