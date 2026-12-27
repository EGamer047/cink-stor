import {describe,expect,it,vi} from "vitest";
import {animateToast,placeToastHost} from "./toastPresentation";

describe("toast presentation",()=>{
 it("moves the same host only when the active dialog changes",()=>{
  const host={parentElement:null} as unknown as HTMLElement;
  const appendChild=vi.fn(function(this:HTMLElement){Object.assign(host,{parentElement:this})});
  const body={appendChild} as unknown as HTMLElement,dialog={appendChild} as unknown as HTMLElement;
  let dialogs:HTMLElement[]=[];
  const doc={body,querySelectorAll:()=>dialogs} as unknown as Document;
  placeToastHost(host,doc);
  placeToastHost(host,doc);
  dialogs=[dialog];placeToastHost(host,doc);placeToastHost(host,doc);
  dialogs=[];placeToastHost(host,doc);
  expect(appendChild).toHaveBeenCalledTimes(3);
  expect(host.parentElement).toBe(body);
 });
 it("honors reduced motion and uses distinct enter and exit durations",()=>{
  const durations:number[]=[];
  const animate=(...args:unknown[])=>{durations.push((args[1] as {duration:number}).duration)};
  const element={animate} as unknown as HTMLElement;
  expect(animateToast(element,false,true)).toBeUndefined();
  animateToast(element,false,false);animateToast(element,true,false);
  expect(durations).toEqual([250,200]);
 });
});
