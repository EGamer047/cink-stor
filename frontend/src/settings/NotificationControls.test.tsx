import {describe, expect, it} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {ChakraProvider} from "@chakra-ui/react";
import {system} from "../theme";
import {Integration} from "./NotificationControls";

describe("private notification destinations", () => {
 it.each(["ntfy", "pushover"] as const)("keeps %s destination out of rendered markup", provider => {
  const html = renderToStaticMarkup(<ChakraProvider value={system}>
   <Integration provider={provider} config={{configured:true, target:"private-destination"}} onSaved={()=>{}}/>
  </ChakraProvider>);
  expect(html).not.toContain("private-destination");
  expect(html).toContain("leave blank to keep");
  expect(html).toContain('type="password"');
 });
});
