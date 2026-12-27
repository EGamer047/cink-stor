import {describe,expect,it} from "vitest";
import {canOpenPage,canWriteArea,firstAccessiblePage,hasPermission,settingsTabsForRole} from "./access";

describe("workspace access",()=>{
 it("preserves built-in role navigation",()=>{
  expect(canOpenPage("general","directories","")).toBe(false);
  expect(canOpenPage("network","sources","")).toBe(true);
  expect(canOpenPage("network","users","")).toBe(false);
  expect(settingsTabsForRole("general")).toEqual(["Profile"]);
  expect(settingsTabsForRole("admin")).toContain("Security");
 });
 it("limits custom roles to granted pages and tabs",()=>{
  const permissions={"sync":"read","settings.network":"write","settings.profile":"read"} as const;
  expect(canOpenPage("custom:1","sync","",permissions)).toBe(true);
  expect(canOpenPage("custom:1","sources","",permissions)).toBe(false);
  expect(canOpenPage("custom:1","settings","#network",permissions)).toBe(true);
  expect(canOpenPage("custom:1","settings","#security",permissions)).toBe(false);
  expect(settingsTabsForRole("custom:1",permissions)).toEqual(["All settings","Profile","Network"]);
  expect(hasPermission({role:"custom:1",permissions},"sync",true)).toBe(false);
  expect(canWriteArea({role:"custom:1",permissions},"settings.network")).toBe(true);
  expect(firstAccessiblePage({role:"custom:1",permissions})).toBe("/ui/sync");
 });
 it("lands on a permitted settings tab when no workspace page is granted",()=>{
  expect(firstAccessiblePage({role:"custom:1",permissions:{"settings.network":"read"}})).toBe("/ui/settings#network");
 });
 it("groups moved settings and preserves legacy links",()=>{
  const permissions={"settings.general":"read","settings.theme":"write"} as const;
  expect(settingsTabsForRole("custom:1",permissions)).toEqual(["All settings","Profile","App details"]);
  expect(canOpenPage("custom:1","settings","#general",permissions)).toBe(true);
  expect(canOpenPage("custom:1","settings","#theme",permissions)).toBe(true);
  expect(settingsTabsForRole("custom:1",{"settings.details":"read"})).toEqual(["All settings","App details"]);
 });
});
