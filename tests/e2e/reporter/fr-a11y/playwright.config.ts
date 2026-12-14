import { defineConfig } from "@playwright/test";

// Feature 44 TEST (Objective 1).
// manifest.spec.ts and locales.spec.ts only read files from
// frontend/reporter/public/ and need no browser. a11y.spec.ts and
// pwa-offline.spec.ts open the running Reporter app in a browser and are
// skipped until REPORTER_URL is set (see README.md). fixtures/ holds the
// test data used to check the tests themselves.
export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  // Each run prints to the screen and also saves a report (both folders are
  // in .gitignore): playwright-report/index.html to read in a browser, and
  // test-results/junit.xml for CI.
  reporter: [
    ["list"],
    ["html", { outputFolder: "playwright-report", open: "never" }],
    ["junit", { outputFile: "test-results/junit.xml" }],
  ],
});
