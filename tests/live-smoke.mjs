import assert from "node:assert/strict";
import { chromium } from "playwright";

const baseURL = (process.env.BASE_URL || "https://meetflow-0b1t.onrender.com").replace(/\/$/, "");
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const pageErrors = [];
page.on("pageerror", error => pageErrors.push(error.message));

try {
  const health = await page.request.get(`${baseURL}/health`);
  assert.equal(health.status(), 200, "Health endpoint should return HTTP 200");
  assert.deepEqual(await health.json(), { status: "ok" }, "Health endpoint JSON should be healthy");

  const login = await page.goto(`${baseURL}/login`, { waitUntil: "domcontentloaded", timeout: 45000 });
  assert.equal(login.status(), 200, "Login page should load");
  assert.match(await page.title(), /MeetFlow/i, "Login page title should identify MeetFlow");
  await page.locator('input[type="email"]').waitFor({ state: "visible", timeout: 15000 });
  await page.locator('input[type="password"]').waitFor({ state: "visible", timeout: 15000 });

  const protectedPage = await page.goto(`${baseURL}/dashboard`, { waitUntil: "domcontentloaded", timeout: 45000 });
  assert.ok([200, 301, 302, 303].includes(protectedPage.status()), "Dashboard request should return a normal response");
  assert.match(page.url(), /\/login(?:\?|$)/, "Unauthenticated dashboard visit should redirect to login");

  const css = await page.request.get(`${baseURL}/static/css/main.css`);
  assert.equal(css.status(), 200, "Main stylesheet should be available");
  const js = await page.request.get(`${baseURL}/static/js/main.js`);
  assert.equal(js.status(), 200, "Main JavaScript should be available");

  assert.deepEqual(pageErrors, [], `Browser page errors: ${pageErrors.join("; ")}`);
  console.log("PASS: health, login form, protected dashboard redirect, CSS, JavaScript, and browser runtime.");
} finally {
  await browser.close();
}
