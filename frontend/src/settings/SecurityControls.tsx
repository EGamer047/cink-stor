import {useEffect,useRef,useState} from "react";
import {Button,Box,Text,Stack} from "@chakra-ui/react";
import {ResourceAccessSetting} from "./ResourceAccessSetting";
import {PasswordField,Switch} from "./SettingFields";
import {apiRequest} from "../api";
import {waitForOperation} from "../files/sourceRequest";
import {publishSettingsPatch} from "./settingsChanges";
import {ResourcePolicyOverview,RoleControls} from "./RoleControls";
import {notify} from "../notifications";
export function SecurityControls({data,mfa=false,admin=false}:{data:Record<string,unknown>;mfa?:boolean;admin?:boolean}) {
 const [pending,setPending]=useState<boolean|null>(null);
 if(!admin)return <Stack className="security-controls security-readonly" gap="0">
  <Box className="box controls-box"><Text fontWeight="bold">Resource access controls</Text>
   <ReadOnlySwitch checked={!!data.resource_access_enabled}>Enable resource access controls</ReadOnlySwitch>
   <ReadOnlySwitch checked={!!data.strict_resource_access}>Strict resource control</ReadOnlySwitch>
  </Box>
  {!!data.resource_access_enabled&&<ResourcePolicyOverview/>}
  <Box className="box controls-box critical-verification"><Text fontWeight="bold">Critical-action verification</Text>
   <ReadOnlySwitch checked={data.critical_verification!==false}>Require verification for critical actions</ReadOnlySwitch>
  </Box>
  <small className="security-readonly-caption">Settings are read-only for your role.</small>
 </Stack>;
 return <Stack className="security-controls" gap="0">
 {admin&&<ResourceAccessSetting enabled={!!data.resource_access_enabled} strict={!!data.strict_resource_access}/>}
 {!!data.resource_access_enabled&&<ResourcePolicyOverview/>}
 {admin&&<RoleControls/>}
  {admin&&<Box className="box controls-box critical-verification"><Text fontWeight="bold">Critical-action verification</Text><Switch checked={data.critical_verification!==false} onChange={setPending}>Require verification for critical actions</Switch><small className="warning-note">When enabled, creating or downloading backups, saving backup settings, and setting up or changing the backup password require your Cink Stor login password and an MFA code if configured. Restoring a backup and changing this setting always require verification.</small></Box>}
 {pending!==null&&<CriticalDialog enabled={pending} mfa={mfa} onClose={()=>setPending(null)} onConfirm={async(password,code)=>{const result=await waitForOperation(()=>apiRequest<{enabled:boolean}>("settings/critical-verification","PUT",{enabled:pending,password,code}));publishSettingsPatch(window,{critical_verification:result.enabled});setPending(null)}}/>}
 </Stack>;
}
function ReadOnlySwitch({checked,children}:{checked:boolean;children:React.ReactNode}) {
 return <label className="switch security-readonly-switch"><input type="checkbox" checked={checked} disabled readOnly/><span className="switch-track" aria-hidden="true"/>{children}<span className="security-readonly-value" aria-hidden="true">{checked?"On":"Off"}</span></label>;
}
function CriticalDialog({enabled,mfa,onClose,onConfirm}:{enabled:boolean;mfa:boolean;onClose:()=>void;onConfirm:(password:string,code:string)=>Promise<void>}) {
 const ref=useRef<HTMLDialogElement>(null);

 const [password,setPassword]=useState(""),[code,setCode]=useState("");
 useEffect(()=>{const d=ref.current;d?.showModal();return()=>d?.close()},[]);
 return <dialog aria-label={`${enabled?"Enable":"Disable"} critical-action verification`} ref={ref} onCancel={onClose} style={{width:"min(740px, 95vw)",maxWidth:740,margin:"auto",padding:24,borderRadius:12,background:"var(--cink-card)",color:"var(--cink-ink)"}}>
 <form onSubmit={async e=>{e.preventDefault();try{await onConfirm(password,code);notify("Critical-action verification updated.")}catch(err){notify((err as Error).message,"error")}}}><Stack gap="3">
 <Box display="flex" justifyContent="space-between" alignItems="center"><Text fontWeight="bold">{enabled?"Enable":"Disable"} critical-action verification</Text><Button type="button" variant="outline" aria-label="Close dialog" onClick={onClose}><svg width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2" fill="none" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></Button></Box>
 <Text>{enabled?"Require your login password and MFA if configured for backup creation, downloads, settings and backup password setup and changes.":"Anyone with an active session could create or download backups and change the backup password with the current backup password. Restore still requires verification."}</Text>
 <Text>Confirm your identity to change this setting.</Text>
 <PasswordField label="Current password" value={password} set={setPassword}/>
 {mfa&&<label>Authenticator or recovery code<input autoComplete="one-time-code" required value={code} onChange={e=>setCode(e.target.value)}/></label>}
 <Box display="flex" justifyContent="flex-end" gap="2"><Button type="button" variant="outline" onClick={onClose}>Cancel</Button><Button type="submit">Confirm change</Button></Box>
 </Stack></form></dialog>
}
