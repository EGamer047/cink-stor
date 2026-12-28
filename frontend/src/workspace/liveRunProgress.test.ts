import {describe,it,expect} from "vitest";
import {liveRunProgress} from "./liveRunProgress";

describe("live run details",()=>{
  it("preserves the selected run's progress",()=>{
    expect(liveRunProgress("a",{run_id:"a",bytes_done:42})).toEqual({run_id:"a",bytes_done:42});
  });
  it("does not display a newer run for an older status link",()=>{
    expect(liveRunProgress("a",{run_id:"b",bytes_done:42})).toEqual({run_id:"a"});
  });
  it("retains the selected run id while status is unavailable",()=>{
    expect(liveRunProgress("a")).toEqual({run_id:"a"});
  });
});
