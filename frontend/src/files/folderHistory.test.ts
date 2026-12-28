import {afterEach,describe,expect,it,vi} from "vitest";
import {readFolderHistory,restoreFolder,saveFolderLocation} from "./folderHistory";
afterEach(()=>vi.unstubAllGlobals());
describe("folder history",()=>{
 it("remembers independent locations and the last source",()=>{
  const values=new Map<string,string>();
  vi.stubGlobal("sessionStorage",{getItem:(k:string)=>values.get(k),setItem:(k:string,v:string)=>values.set(k,v)});
  const local={kind:"local" as const,id:"media",path:"photos/2026"},remote={kind:"remote" as const,id:"server",path:"archive"};
  let history=saveFolderLocation("user:1",{},local);
  history=saveFolderLocation("user:1",history,remote);
  expect(readFolderHistory("user:1").lastSource).toBe("remote:server");
  expect(restoreFolder(local,readFolderHistory("user:1"))).toEqual(local);
  expect(restoreFolder(remote,history)).toEqual(remote);
  expect(readFolderHistory("user:2")).toEqual({lastSource:undefined,paths:{}});
 });
 it("rejects invalid stored paths and tolerates unavailable storage",()=>{
  vi.stubGlobal("sessionStorage",{getItem:()=>'{"paths":{"local:media":"../secret"}}',setItem:()=>{throw Error("blocked")}});
  expect(restoreFolder({kind:"local",id:"media"},readFolderHistory("key")).path).toBe("");
  expect(saveFolderLocation("key",{}, {kind:"local",id:"media",path:"valid"}).paths?.["local:media"]).toBe("valid");
 });
});
