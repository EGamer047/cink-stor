import {describe, expect, it} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {NotificationProviderIcon} from "./NotificationProviderIcon";

describe("notification provider icons", () => {
 it("renders a distinct decorative vector for every integration", () => {
  const icons=["telegram","gotify","discord","slack","teams","ntfy","pushover","email"]
   .map(provider=>renderToStaticMarkup(<NotificationProviderIcon provider={provider}/>));
  expect(new Set(icons).size).toBe(8);
  for(const icon of icons) {
   expect(icon).toContain('aria-hidden="true"');
   expect(icon).toContain('viewBox="0 0 24 24"');
  }
 });
});
