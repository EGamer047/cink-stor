import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CloudAccountConnect } from "./CloudAccountConnect";
import { isOAuthProvider, megaCredentials } from "./cloudAccount";

describe("cloud account controls", () => {
 it("uses browser consent for Google Drive and OneDrive only", () => {
  expect(["gdrive","onedrive","mega","s3","sftp"].map(isOAuthProvider)).toEqual([true,true,false,false,false]);
 });
 it("keeps MEGA credentials in separate fields", () => {
  expect(megaCredentials(" user@example.com "," secret ")).toEqual({user:"user@example.com",pass:" secret "});
 });
 it("shows connection and reconnect states without displaying credentials", () => {
  const common={provider:"onedrive" as const,connectionId:"",onConnection:()=>{},onError:()=>{}};
  const fresh=renderToStaticMarkup(<CloudAccountConnect {...common} saved={false}/>);
  const saved=renderToStaticMarkup(<CloudAccountConnect {...common} saved/>);
  const connected=renderToStaticMarkup(<CloudAccountConnect {...common} saved={false} connectionId="opaque-id"/>);
  expect(fresh).toContain("Connect account");
  expect(saved).toContain("Reconnect account");
  expect(connected).toContain("Account connected");
  expect(connected).not.toContain("opaque-id");
 });
});
