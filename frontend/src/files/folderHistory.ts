export type FolderLocation={kind:"local"|"remote";id:string;path:string};
export type FolderHistory={lastSource?:string;paths?:Record<string,string>};
const sourceKey=(source:Pick<FolderLocation,"kind"|"id">)=>source.kind+":"+source.id;
const safePath=(path:unknown):path is string=>typeof path==="string"&&!path.startsWith("/")&&!path.includes("\\")&&!path.split("/").some(part=>part===".."||part==="."||part.includes("\0"));
export function readFolderHistory(key:string):FolderHistory {
 try{
  const data=JSON.parse(sessionStorage.getItem(key)||"{}") as FolderHistory;
  if(!data||typeof data!=="object")return {};
  const paths=Object.fromEntries(Object.entries(data.paths||{}).filter(([k,v])=>/^(local|remote):.+/.test(k)&&safePath(v)));
  return {lastSource:typeof data.lastSource==="string"?data.lastSource:undefined,paths};
 }catch{return {}}
}
export function saveFolderLocation(key:string,history:FolderHistory,location:FolderLocation):FolderHistory {
 if(!safePath(location.path))return history;
 const id=sourceKey(location),next={lastSource:id,paths:{...history.paths,[id]:location.path}};
 try{sessionStorage.setItem(key,JSON.stringify(next))}catch{/* Storage may be unavailable. */}
 return next;
}
export function restoreFolder(source:Pick<FolderLocation,"kind"|"id">,history:FolderHistory):FolderLocation {
 const path=history.paths?.[sourceKey(source)];
 return {kind:source.kind,id:source.id,path:safePath(path)?path:""};
}
