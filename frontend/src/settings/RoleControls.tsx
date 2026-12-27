import {useCallback,useEffect,useState} from "react";
import {apiRequest} from "../api";
import {Modal} from "../Modal";
import type {PermissionMap} from "../access";

export type RoleDefinition={id:string;name:string;builtin:boolean;permissions:PermissionMap};
type PermissionOption={id:string;label:string};
type RoleResponse={roles:RoleDefinition[];permissions:PermissionOption[]};
type Policy={kind:string;id:string;name:string;role_names?:Record<string,string>;user_names?:Record<string,string>;policy:{everyone:boolean;roles:string[];users:number[];authority?:string}};
const kindLabels:Record<string,string>={job:"Sync job",directory:"Directory",source:"Sync source",mount:"Mounted storage"};
const destinations:Record<string,string>={job:"/ui/sync",directory:"/ui/directories",source:"/ui/sources",mount:"/ui/directories"};

export function ResourcePolicyOverview() {
 const [policies,setPolicies]=useState<Policy[]|null>(null),[error,setError]=useState("");
 const load=useCallback(async()=>{try{const d=await apiRequest<{policies:Policy[]}>("security/resource-policies");setPolicies(d.policies);setError("")}catch(e){setError((e as Error).message)}},[]);
 useEffect(()=>{void load()},[load]);
 return <section className="settings-control-card" aria-labelledby="resource-policy-heading">
  <header className="settings-control-header"><div><h3 id="resource-policy-heading">Configured resource access</h3><p className="info-note">Resources with access rules that differ from the default.</p></div><button type="button" onClick={()=>void load()}>Refresh</button></header>
  {error&&<p role="alert">{error}</p>}
  {!policies&&!error&&<p role="status">Loading access rules…</p>}
  {policies?.length===0&&<p className="info-note">No non-default access rules are configured.</p>}
  {!!policies?.length&&<div className="settings-table-wrap"><table><thead><tr><th scope="col">Resource</th><th scope="col">Type</th><th scope="col">Allowed access</th><th scope="col">Manage</th></tr></thead><tbody>{policies.map(p=><tr key={p.kind+":"+p.id}>
   <th scope="row">{p.name}</th><td>{kindLabels[p.kind]||p.kind}</td>
   <td>{p.policy.everyone?"Everyone":[...(p.policy.roles||[]).map(r=>"Role: "+(p.role_names?.[r]||r)),...(p.policy.users||[]).map(u=>p.user_names?.[String(u)]||"User #"+u),...(p.policy.authority?["Authority: "+p.policy.authority]:[])].join(", ")||"No explicit subjects"}</td>
   <td>{destinations[p.kind]&&<a href={destinations[p.kind]+(p.kind==="job"?"?job=":p.kind==="mount"?"":"?select=")+(p.kind==="mount"?"":encodeURIComponent(p.id))}>Open {kindLabels[p.kind]||"resource"}</a>}</td>
  </tr>)}</tbody></table></div>}
 </section>;
}

export function RoleControls() {
 const [data,setData]=useState<RoleResponse|null>(null),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [editing,setEditing]=useState<RoleDefinition|"new"|null>(null),[name,setName]=useState(""),[grants,setGrants]=useState<PermissionMap>({});
 const [deleting,setDeleting]=useState<RoleDefinition|null>(null),[busy,setBusy]=useState(false);
 const load=useCallback(async()=>{try{setData(await apiRequest<RoleResponse>("security/roles"));setError("")}catch(e){setError((e as Error).message)}},[]);
 useEffect(()=>{void load()},[load]);
 function edit(r:RoleDefinition|"new"){setEditing(r);setName(r==="new"?"":r.name);setGrants(r==="new"?{"settings.profile":"write","settings.theme":"write"}:{...r.permissions});setError("");setNotice("")}
 async function save(){
  if(!editing)return;setBusy(true);setError("");
  try{await apiRequest("security/roles"+(editing==="new"?"":"/"+encodeURIComponent(editing.id)),editing==="new"?"POST":"PUT",{name:name.trim(),permissions:grants});setEditing(null);setNotice("Role saved.");await load()}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 async function remove(){
  if(!deleting)return;setBusy(true);setError("");
  try{await apiRequest("security/roles/"+encodeURIComponent(deleting.id),"DELETE");setDeleting(null);setNotice("Role deleted.");await load()}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }
 return <section className="settings-control-card" aria-labelledby="role-controls-heading">
  <header className="settings-control-header"><div><h3 id="role-controls-heading">Application roles</h3><p className="info-note">Create custom roles and assign them in User management. Built-in roles remain unchanged.</p></div><button className="primary" type="button" onClick={()=>edit("new")} disabled={!data}>Create role</button></header>
  {error&&!editing&&!deleting&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
  {!data&&!error&&<p role="status">Loading roles…</p>}
  <div className="role-list">{data?.roles.map(r=><div className="role-list-row" key={r.id}><div><strong>{r.name}</strong><small>{r.builtin?"Built-in role":"Custom role"}</small></div>
   {!r.builtin&&<div className="role-actions"><button type="button" onClick={()=>edit(r)}>Edit</button><button type="button" onClick={()=>{setDeleting(r);setError("");setNotice("")}}>Delete</button></div>}
  </div>)}</div>
  {editing&&<Modal title={editing==="new"?"Create role":"Edit role"} onClose={()=>{if(!busy){setEditing(null);setError("")}}}>
   <form className="role-editor" onSubmit={e=>{e.preventDefault();void save()}}>
    <label>Role name<input required maxLength={64} value={name} onChange={e=>setName(e.target.value)}/></label>
    <p className="info-note">Write access includes read access. Profile and theme permissions can be adjusted for each custom role.</p>
    <div className="settings-table-wrap"><table><thead><tr><th scope="col">Application area</th><th scope="col">Permission</th></tr></thead><tbody>{data?.permissions.map(p=><tr key={p.id}><th scope="row"><label htmlFor={"grant-"+p.id}>{p.label}</label></th><td>
     <select id={"grant-"+p.id} value={grants[p.id]||""} onChange={e=>setGrants(old=>{const next={...old};if(e.target.value)next[p.id]=e.target.value as "read"|"write";else delete next[p.id];return next})}>
      <option value="">No access</option><option value="read">Read</option><option value="write">Read and write</option>
     </select></td></tr>)}</tbody></table></div>
    {error&&<p role="alert">{error}</p>}<footer><button type="button" disabled={busy} onClick={()=>setEditing(null)}>Cancel</button><button type="submit" className="primary" disabled={busy}>{busy?"Saving…":"Save role"}</button></footer>
   </form>
  </Modal>}
  {deleting&&<Modal title="Delete role?" onClose={()=>{if(!busy)setDeleting(null)}}><p>Delete {deleting.name}? Roles assigned to users cannot be deleted.</p>{error&&<p role="alert">{error}</p>}<footer><button type="button" disabled={busy} onClick={()=>setDeleting(null)}>Cancel</button><button type="button" className="danger" disabled={busy} onClick={()=>void remove()}>Delete role</button></footer></Modal>}
 </section>;
}
