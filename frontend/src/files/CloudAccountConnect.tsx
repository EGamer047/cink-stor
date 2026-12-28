import { useEffect, useRef, useState } from "react";
import { ApiError, apiRequest } from "../api";
import { Modal } from "../Modal";
import type { OAuthProvider } from "./cloudAccount";
import "./cloudAccount.css";

type ProviderConfig = Record<OAuthProvider, { configured: boolean }>;
type ConnectionStatus = { status: "pending" | "connected" | "error"; message?: string };
type Setup = { configured: boolean; managed_by_env: boolean; public_url: string; client_id: string; redirect_uri: string };

export function CloudAccountConnect({ provider, saved, connectionId, onConnection, onError }: {
 provider: OAuthProvider; saved: boolean; connectionId: string;
 onConnection: (id: string) => void; onError: (message: string) => void;
}) {
 const [configured, setConfigured] = useState<boolean | null>(null);
 const [pending, setPending] = useState("");
 const [starting, setStarting] = useState(false);
 const [message, setMessage] = useState("");
 const [setup, setSetup] = useState<Setup | null>(null);
 const [clientId, setClientId] = useState("");
 const [secret, setSecret] = useState("");
 const [saving, setSaving] = useState(false);
 const [setupError, setSetupError] = useState("");
 const popup = useRef<Window | null>(null);
 const mounted = useRef(true);
 const callbacks = useRef({ onConnection, onError });
 callbacks.current = { onConnection, onError };
 const name = provider === "gdrive" ? "Google Drive" : "Microsoft OneDrive";

 useEffect(() => {
  mounted.current = true;
  let active = true;
  apiRequest<ProviderConfig>("cloud/oauth/providers").then(data => {
   if (active) setConfigured(Boolean(data[provider]?.configured));
  }).catch(() => {
   if (active) { setConfigured(false); setMessage("Unable to check account configuration. Try connecting again."); }
  });
  return () => { active = false; mounted.current = false; popup.current?.close(); };
 }, [provider]);

 useEffect(() => {
  if (!pending) return;
  let active = true;
  let timer: ReturnType<typeof setTimeout>;
  const started = Date.now();
  async function poll() {
   try {
    const result = await apiRequest<ConnectionStatus>("cloud/oauth/connections/" + encodeURIComponent(pending));
    if (!active) return;
    if (result.status === "connected") {
     callbacks.current.onConnection(pending); setPending(""); popup.current?.close(); popup.current = null; return;
    }
    if (result.status === "error") throw Error(result.message || "Account connection failed.");
    if (Date.now() - started > 600000) throw Error("Account connection expired. Try again.");
   } catch (error) {
    if (active) {
     setPending(""); popup.current?.close(); popup.current = null;
     setMessage((error as Error).message); callbacks.current.onError((error as Error).message);
    }
    return;
   }
   if (active) timer = setTimeout(() => void poll(), 1500);
  }
  void poll();
  return () => { active = false; clearTimeout(timer); };
 }, [pending]);

 async function openSetup() {
  setStarting(true);
  try {
   const result = await apiRequest<Setup>("cloud/oauth/setup/" + provider);
   if (!mounted.current) return;
   if (result.configured) { setConfigured(true); setMessage("Configuration is ready. Select Connect account again to authorize."); return; }
   setClientId(result.client_id); setSecret(""); setSetupError("");
   setSetup({ ...result, public_url: result.public_url || window.location.origin });
  } catch (error) {
   if (mounted.current) setMessage(error instanceof ApiError && error.status === 403
    ? "Ask an administrator to configure the " + name + " OAuth application before connecting."
    : (error as Error).message);
  } finally { if (mounted.current) setStarting(false); }
 }

 async function connect() {
  setMessage("");
  if (!configured) { await openSetup(); return; }
  const win = window.open("about:blank", "_blank", "popup,width=620,height=760");
  if (!win) { setMessage("Allow pop-ups for Cink Stor to connect your account."); return; }
  win.opener = null;
  popup.current = win; setStarting(true);
  try {
   const result = await apiRequest<{ authorization_url: string; connection_id: string }>("cloud/oauth/" + provider + "/start", "POST");
   if (!mounted.current) { win.close(); return; }
   win.location.href = result.authorization_url; setPending(result.connection_id);
  } catch (error) {
   win.close(); popup.current = null;
   if (mounted.current) setMessage((error as Error).message);
  } finally { if (mounted.current) setStarting(false); }
 }

 async function saveSetup() {
  if (!setup) return;
  setSaving(true); setSetupError("");
  try {
   await apiRequest<Setup>("cloud/oauth/setup/" + provider, "PUT", {
    public_url: setup.public_url, client_id: clientId, client_secret: secret
   });
   setSecret(""); setSetup(null); setConfigured(true);
   setMessage("Configuration saved. Select Connect account to authorize.");
  } catch (error) { setSetupError((error as Error).message); }
  finally { setSaving(false); }
 }

 return <>
  <section className="cloud-account-connect">
   <strong>Account connection</strong>
   <p>{connectionId ? "Account connected for this source." : saved ? "This source has saved account credentials." : `Connect your ${name} account in your browser to grant folder access.`}</p>
   <button type="button" disabled={configured === null || starting || Boolean(pending)} onClick={() => void connect()}>
    {starting || pending ? "Waiting for authorization…" : connectionId || saved ? "Reconnect account" : "Connect account"}
   </button>
   {pending && <button type="button" onClick={() => { setPending(""); popup.current?.close(); popup.current = null; }}>Cancel connection</button>}
   {configured === false && <p className="warning-note">An administrator must configure the {name} OAuth application before connecting. Select Connect account to set it up.</p>}
   {message && <p role="status" className="warning-note">{message}</p>}
  </section>
  {setup && <Modal title={`Configure ${name} OAuth`} onClose={() => { if (!saving) { setSecret(""); setSetup(null); } }}>
   <form className="cloud-oauth-setup" onSubmit={e => { e.preventDefault(); e.stopPropagation(); void saveSetup(); }}>
    <p>{provider === "gdrive" ? "Create a Google Cloud OAuth client with application type Web application." : "Register a Microsoft Entra application with a Web redirect URI and delegated Microsoft Graph file permissions."} Register the redirect URI below with the provider.</p>
    <label>Public application origin<input value={setup.public_url} readOnly /></label>
    <label>Redirect URI<input value={setup.public_url.replace(/\/$/, "") + "/api/cloud/oauth/" + provider + "/callback"} readOnly /></label>
    <label>Client ID<input required value={clientId} onChange={e => setClientId(e.target.value)} autoComplete="off" /></label>
    <label>Client secret<input required type="password" value={secret} onChange={e => setSecret(e.target.value)} autoComplete="new-password" /></label>
    {setupError && <p role="alert" className="warning-note">{setupError}</p>}
    <footer><button type="button" disabled={saving} onClick={() => { setSecret(""); setSetup(null); }}>Cancel</button><button className="primary" disabled={saving}>{saving ? "Saving…" : "Save configuration"}</button></footer>
   </form>
  </Modal>}
 </>;
}
