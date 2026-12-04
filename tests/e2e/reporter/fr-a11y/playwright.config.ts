import { defineConfig } from "@playwright/test";

// Feature 44 TEST (Objective 1).
// manifest.spec.ts and locales.spec.ts only read files from
// frontend/reporter/public/ and need no browser. a11y.spec.ts opens the
// running Reporter app in a browser and is skipped until REPORTER_URL is set
// (see README.md).
export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  reporter: "list",
});
