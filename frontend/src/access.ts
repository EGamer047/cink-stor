export type PermissionMap = Record<string, "read"|"write">;
export type AccessSession = {role?:string;permissions?:PermissionMap};

const pageAreas:Record<string,string> = {
 dashboard:"dashboard",sync:"sync",directories:"directories",sources:"sources",files:"files",users:"users"
};
const tabAreas:Record<string,string[]> = {
 Profile:["settings.profile","settings.theme"],Notifications:["settings.notifications"],
 Backups:["settings.backups"],Logs:["settings.logs"],"App details":["settings.details","settings.general"],
 Changelog:["settings.changelog"],Security:["settings.security"],Network:["settings.network"]
};
const tabSlugs:Record<string,string> = Object.fromEntries(Object.keys(tabAreas).map(t=>[t.toLowerCase().replaceAll(" ","-"),t]));
tabSlugs.general="App details";
tabSlugs.theme="Profile";

export function canReadSetting(session:AccessSession|null|undefined,area:string) {
 if((session?.role==="general"||session?.role==="network")&&["settings.profile","settings.theme"].includes(area))return true;
 return hasPermission(session,area);
}
export function hasPermission(session:AccessSession|null|undefined,area:string,write=false) {
 if(session?.role==="admin")return true;
 const level=session?.permissions?.[area];
 return level==="write"||(!write&&level==="read");
}
export function canWriteArea(session:AccessSession|null|undefined,area:string) {
 if(session?.role==="admin")return true;
 if(session?.role==="general")return ["sync","files"].includes(area);
 if(session?.role==="network")return ["sync","files","directories","sources"].includes(area);
 return hasPermission(session,area,true);
}
export function canReadOptionalArea(session:AccessSession|null|undefined,area:string) {
 return !session?.role?.startsWith("custom:")||hasPermission(session,area);
}
export function canOpenPage(role:string|undefined,page:string,hash:string,permissions?:PermissionMap) {
 if(role==="admin")return true;
 if(role!=="general"&&role!=="network"){
  if(!role?.startsWith("custom:"))return false;
  const session={role,permissions};
  if(page==="settings"){
   const tabs=settingsTabsForRole(role,permissions);
   const tab=tabSlugs[hash.replace(/^#/,"").toLowerCase()];
   return !!tabs.length&&(!hash||!!tab&&tabs.includes(tab));
  }
  return !!pageAreas[page]&&hasPermission(session,pageAreas[page]);
 }
 if(page==="users")return false;
 if(role==="general"&&["directories","sources"].includes(page))return false;
 if(page==="settings"&&hash&&!["#profile","#theme"].includes(hash.toLowerCase()))return false;
 return true;
}
export function settingsTabsForRole(role:string|undefined,permissions?:PermissionMap) {
 if(role==="admin")return ["All settings","Profile","Notifications","Backups","Security","Network","Logs","App details","Changelog"];
 if(role==="general"||role==="network")return ["Profile"];
 if(!role?.startsWith("custom:"))return [];
 const tabs=Object.entries(tabAreas).filter(([,areas])=>areas.some(area=>hasPermission({role,permissions},area))).map(([tab])=>tab);
 return tabs.length?["All settings",...tabs]:[];
}
export function firstAccessiblePage(session:AccessSession) {
 for(const page of Object.keys(pageAreas))if(canOpenPage(session.role,page,"",session.permissions))return "/ui/"+page;
 const tabs=settingsTabsForRole(session.role,session.permissions);
 return tabs.length?"/ui/settings#"+(tabs[0]==="All settings"?tabs[1]:tabs[0]).toLowerCase().replaceAll(" ","-"):"/ui/settings#profile";
}
