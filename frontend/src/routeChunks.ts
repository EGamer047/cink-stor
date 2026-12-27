// Share imports between navigation prefetch and React's lazy components.
function cachedImport<T>(load:()=>Promise<T>) {
 let pending:Promise<T>|undefined;
 return ()=>pending ??= load().catch(error=>{pending=undefined;throw error});
}
const files = cachedImport(() => import("./files"));
const settings = cachedImport(() => import("./settings"));
const users = cachedImport(() => import("./users"));

export function prefetchWorkspacePage(page: string) {
 const load = page === "directories" || page === "sources" || page === "files" ? files
  : page === "settings" ? settings : page === "users" ? users : undefined;
 // Failed prefetches must not prevent a normal navigation attempt.
 if (load) void load().catch(() => {});
}

export {files as loadFiles, settings as loadSettings, users as loadUsers};
