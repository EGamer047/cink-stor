// Share imports between navigation prefetch and React's lazy components.
const files = () => import("./files");
const settings = () => import("./settings");
const users = () => import("./users");

export function prefetchWorkspacePage(page: string) {
 const load = page === "directories" || page === "sources" || page === "files" ? files
  : page === "settings" ? settings : page === "users" ? users : undefined;
 // Failed prefetches must not prevent a normal navigation attempt.
 if (load) void load().catch(() => {});
}

export {files as loadFiles, settings as loadSettings, users as loadUsers};
