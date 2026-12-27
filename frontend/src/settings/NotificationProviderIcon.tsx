import type {ReactNode} from "react";

// Compact vector marks keep provider identification available without network requests.
const marks: Record<string, ReactNode> = {
 webhook: <><path d="M8 8a4 4 0 1 1 7 2m2 3a4 4 0 1 1-3 7M9 19a4 4 0 1 1-4-7m3-4 6 11m3-6-12 3" fill="none" stroke="#E6A85A" strokeWidth="2" strokeLinecap="round"/></>,
 sns: <><rect x="2" y="2" width="20" height="20" rx="4" fill="#C925D1"/><path d="m5 7 7 5 7-5v10l-7-5-7 5Z" fill="none" stroke="white" strokeWidth="1.6" strokeLinejoin="round"/></>,
 telegram: <><path fill="#229ED9" d="M21.6 3.5 2.8 10.8c-1.3.5-1.3 1.3-.2 1.6l4.8 1.5 1.8 5.5c.2.6.1.8.7.8.4 0 .7-.2.9-.5l2.3-2.2 4.8 3.5c.9.5 1.6.2 1.9-.9L23 4.8c.3-1.4-.5-2-1.4-1.3Z"/><path fill="white" d="m8 13.5 11-7c.5-.3.9-.1.5.3l-9 8.2-.4 3.2-1.6-4.4Z"/></>,
 gotify: <><path fill="#32A852" d="M12 2a7 7 0 0 0-7 7v4l-2 4h18l-2-4V9a7 7 0 0 0-7-7Z"/><path fill="#32A852" d="M9 19a3 3 0 0 0 6 0Z"/><path stroke="white" strokeWidth="1.5" fill="none" d="M15 9a3 3 0 1 0 0 4v-2h-3"/></>,
 discord: <><path fill="#5865F2" d="M19.6 5.3a17 17 0 0 0-4.2-1.4l-.5 1a15 15 0 0 0-5.8 0l-.5-1a17 17 0 0 0-4.2 1.4C1.7 9.3 1 13.2 1.4 17a17 17 0 0 0 5.2 2.6l1.1-1.8-1.6-.8.4-.3a13.8 13.8 0 0 0 11 0l.4.3-1.6.8 1.1 1.8a17 17 0 0 0 5.2-2.6c.5-4.4-.8-8.2-3-11.7Z"/><ellipse cx="8.4" cy="12.2" rx="1.6" ry="1.9" fill="white"/><ellipse cx="15.6" cy="12.2" rx="1.6" ry="1.9" fill="white"/></>,
 slack: <><g fill="#36C5F0"><rect x="2" y="8" width="9" height="4" rx="2"/><rect x="7" y="3" width="4" height="4" rx="2"/></g><g fill="#2EB67D"><rect x="12" y="2" width="4" height="9" rx="2"/><rect x="17" y="7" width="4" height="4" rx="2"/></g><g fill="#ECB22E"><rect x="13" y="12" width="9" height="4" rx="2"/><rect x="13" y="17" width="4" height="4" rx="2"/></g><g fill="#E01E5A"><rect x="8" y="13" width="4" height="9" rx="2"/><rect x="3" y="13" width="4" height="4" rx="2"/></g></>,
 teams: <><circle cx="16" cy="5" r="3" fill="#6264A7"/><circle cx="21" cy="8" r="2" fill="#8587C8"/><path fill="#8587C8" d="M17 11h6v5a3 3 0 0 1-6 0Z"/><path fill="#6264A7" d="M9 10h10v7a5 5 0 0 1-10 0Z"/><rect x="1" y="7" width="13" height="13" rx="2" fill="#5053A5"/><path fill="white" d="M4 10h7v2H8.5v6h-2v-6H4Z"/></>,
 ntfy: <><path fill="#2693C9" d="M12 3a6 6 0 0 0-6 6v4l-2 4h16l-2-4V9a6 6 0 0 0-6-6Zm-3 16a3 3 0 0 0 6 0Z"/><path d="M3 5 1 9m20-4 2 4" fill="none" stroke="#2693C9" strokeWidth="2" strokeLinecap="round"/></>,
 pushover: <><rect x="2" y="2" width="20" height="20" rx="5" fill="#2496D4"/><path fill="white" d="M5 7h8l6 5-6 5H5l6-5Z"/></>,
 email: <><rect x="2" y="5" width="20" height="14" rx="3" fill="#64748B"/><path d="m4 8 8 6 8-6" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></>,
};

export function NotificationProviderIcon({provider}:{provider:string}) {
 return <span className="notification-provider-icon" aria-hidden="true">
  <svg viewBox="0 0 24 24" focusable="false">{marks[provider] || marks.email}</svg>
 </span>;
}
