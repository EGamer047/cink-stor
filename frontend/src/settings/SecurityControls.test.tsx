import {describe,expect,it} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {ChakraProvider} from "@chakra-ui/react";
import {system} from "../theme";
import {SecurityControls} from "./SecurityControls";

describe("read-only security settings",()=>{
 it("shows current values without interactive controls",()=>{
  const html=renderToStaticMarkup(<ChakraProvider value={system}>
   <SecurityControls admin={false} data={{resource_access_enabled:false,strict_resource_access:false,critical_verification:true}}/>
  </ChakraProvider>);
  expect(html.match(/type="checkbox"/g)).toHaveLength(3);
  expect(html.match(/disabled=""/g)).toHaveLength(3);
  expect(html).toContain('checked=""');
  expect(html).toContain("Settings are read-only");
  expect(html).not.toContain("Create role");
 });
});
