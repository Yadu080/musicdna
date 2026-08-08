/**
 * Regenerate the screenshots used in README.md.
 *
 *   npm run screenshots
 *
 * Drives the locally installed Chrome (via puppeteer-core, so there is no
 * 300 MB browser download), signs in with a throwaway account, and
 * captures each surface at a consistent size. Requires both dev servers
 * to be running.
 */

import { mkdir } from "node:fs/promises";
import path from "node:path";

import puppeteer from "puppeteer-core";

const BASE = process.env.SHOT_BASE ?? "http://127.0.0.1:3000";
const OUT = path.resolve(process.cwd(), "../docs/screenshots");
const CHROME =
  process.env.CHROME_PATH ??
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const ACCOUNT = {
  email: "demo.showcase@musicdna.dev",
  username: "showcase",
  password: "showcase-password-2026",
};

const VIEWPORT = { width: 1440, height: 900, deviceScaleFactor: 2 };

/** Let WebGL settle and entrance animations finish before capturing. */
const settle = (ms) => new Promise((r) => setTimeout(r, ms));

async function fill(page, selector, value) {
  await page.waitForSelector(selector, { timeout: 15000 });
  await page.click(selector, { clickCount: 3 });
  await page.type(selector, value, { delay: 8 });
}

async function shot(page, name, { full = false, wait = 2500 } = {}) {
  await settle(wait);
  await page.screenshot({
    path: path.join(OUT, `${name}.png`),
    fullPage: full,
  });
  console.log(`  captured ${name}.png`);
}

async function main() {
  await mkdir(OUT, { recursive: true });

  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: "new",
    defaultViewport: VIEWPORT,
    args: ["--hide-scrollbars", "--force-color-profile=srgb", "--font-render-hinting=none"],
  });
  const page = await browser.newPage();

  console.log("landing…");
  await page.goto(BASE, { waitUntil: "networkidle2" });
  await shot(page, "01-landing", { wait: 4000 });

  // The live demo galaxy sits at the bottom of the landing page.
  await page.evaluate(() => {
    document.querySelector("#galaxy")?.scrollIntoView({ behavior: "instant" });
  });
  await shot(page, "02-demo-galaxy", { wait: 4000 });

  console.log("account…");
  await page.goto(`${BASE}/signup`, { waitUntil: "networkidle2" });
  await shot(page, "03-signup", { wait: 1500 });

  // Authenticate through NextAuth's own endpoint rather than by driving
  // the form. Clicking through a client-side sign-in is flaky headless
  // (no full navigation fires), and this is deterministic.
  // Warm the auth routes — a first hit while the dev server is still
  // compiling them aborts the fetch.
  await page.goto(`${BASE}/api/auth/csrf`, { waitUntil: "networkidle2" });
  await settle(1500);
  await page.goto(`${BASE}/signup`, { waitUntil: "networkidle2" });

  const signedIn = await page.evaluate(async (acct) => {
    // A fresh CSRF token per attempt — NextAuth rotates it after a failed
    // sign-in, so reusing one silently fails the next call.
    const attempt = async (mode) => {
      for (let i = 0; i < 3; i++) {
        try {
          const { csrfToken } = await (await fetch("/api/auth/csrf")).json();
          await fetch("/api/auth/callback/credentials", {
            method: "POST",
            // NextAuth answers with a 302; following it inside the page
            // context aborts the request before the cookie is applied.
            redirect: "manual",
            body: new URLSearchParams({
              csrfToken,
              email: acct.email,
              username: acct.username,
              password: acct.password,
              mode,
              redirect: "false",
            }),
          });
          const session = await (await fetch("/api/auth/session")).json();
          if (session?.backendAccessToken) return true;
          return false;
        } catch {
          await new Promise((r) => setTimeout(r, 1500));
        }
      }
      return false;
    };
    // Try signing in first — the account usually already exists.
    return (await attempt("login")) || (await attempt("register"));
  }, ACCOUNT);

  if (!signedIn) throw new Error("Could not sign in the showcase account.");

  // Fail loudly rather than silently capturing logged-out pages.
  await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle2" });
  if (!page.url().includes("/dashboard")) {
    const body = await page.evaluate(() => document.body.innerText.slice(0, 200));
    throw new Error(
      `Sign-in failed — landed on ${page.url()}\n${body}`,
    );
  }
  console.log("  signed in ✓");

  console.log("taste survey…");
  await page.goto(`${BASE}/profile`, { waitUntil: "networkidle2" });
  await settle(1500);
  // Pick a few genres so the DNA has something to compute from.
  await page.evaluate(() => {
    const wanted = ["dream pop", "electronic", "ambient", "shoegaze", "techno"];
    for (const b of document.querySelectorAll("button")) {
      if (wanted.includes(b.textContent.trim())) b.click();
    }
    // add a few artists so "Charted so far" isn't an empty card
    const input = document.querySelector("#artist-input");
    if (input) {
      const setV = Object.getOwnPropertyDescriptor(
        window.HTMLInputElement.prototype, "value",
      ).set;
      for (const artist of ["Beach House", "Boards of Canada", "Slowdive", "Bicep"]) {
        setV.call(input, artist);
        input.dispatchEvent(new Event("input", { bubbles: true }));
        [...document.querySelectorAll("button")]
          .find((b) => b.textContent.trim() === "Add")?.click();
      }
    }
    const ta = document.querySelector("#free-text");
    if (ta) {
      const setter = Object.getOwnPropertyDescriptor(
        window.HTMLTextAreaElement.prototype, "value",
      ).set;
      setter.call(ta, "Hazy late-night music for empty highways. Songs that drown the vocals in reverb until the words become weather.");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
  await shot(page, "04-taste-survey", { wait: 1200 });

  await page.evaluate(() => {
    [...document.querySelectorAll("button")]
      .find((b) => b.textContent.includes("Compute my DNA"))?.click();
  });
  await settle(3500);

  console.log("import…");
  await page.goto(`${BASE}/import`, { waitUntil: "networkidle2" });
  await shot(page, "05-import", { wait: 2000 });

  await page.evaluate(() => {
    [...document.querySelectorAll("button")]
      .find((b) => b.textContent.includes("sample library"))?.click();
  });
  await settle(6000);
  await shot(page, "06-dna-report", { wait: 1500, full: true });

  console.log("dashboard…");
  await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle2" });
  await shot(page, "07-dashboard", { wait: 2500, full: true });

  console.log("lab…");
  await page.goto(`${BASE}/analyze`, { waitUntil: "networkidle2" });
  await settle(1200);
  await page.evaluate(() => {
    const ta = document.querySelector("#lyrics");
    if (ta) {
      const setter = Object.getOwnPropertyDescriptor(
        window.HTMLTextAreaElement.prototype, "value",
      ).set;
      setter.call(ta, "Neon rain on the windshield, we drove until the city lights gave up. I miss the ghost of you in the passenger seat — but morning is coming, and I believe it always does.");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    }
  });
  await settle(400);
  await page.evaluate(() => {
    [...document.querySelectorAll("button")]
      .find((b) => b.textContent.includes("Read the weather"))?.click();
  });
  await shot(page, "08-lab", { wait: 3000 });

  console.log("galaxy…");
  await page.goto(`${BASE}/galaxy`, { waitUntil: "networkidle2" });
  await shot(page, "09-galaxy", { wait: 7000 });

  await browser.close();
  console.log(`\nDone — ${OUT}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
