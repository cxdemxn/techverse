import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); }
catch { ({ chromium } = await import(process.env.PLAYWRIGHT_MODULE || '/home/cxdemxn/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs')); }
const base = process.env.BASE_URL || 'http://127.0.0.1:8000';
const browser = await chromium.launch({ headless: true });
const errors = [];
await fs.mkdir('test-results/motion', { recursive: true });
try {
  for (const width of [1440, 768, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    page.on('pageerror', error => errors.push(error.message));
    for (const app of ['techverse-global', 'tg-housing']) {
      await page.goto(`${base}/${app}/`);
      await page.locator('.hero h1').waitFor();
      await page.waitForFunction(() => window.gsap?.version === '3.15.0');
      await page.waitForFunction(() => gsap.globalTimeline.getChildren().some(t => t.isActive()));
      await page.waitForTimeout(1300);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${app}: overflow at ${width}`);
      await page.screenshot({ path: `test-results/motion/${app}-${width}.png` });
      // Visit every section; all content must end fully visible with transforms released.
      for (const section of await page.locator('main section').all()) {
        await section.scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
      }
      assert(await page.locator('main').evaluate(main => [...main.querySelectorAll('h1,h2,p,article,figure')].every(el => getComputedStyle(el).visibility !== 'hidden' && Number(getComputedStyle(el).opacity) === 1)), 'Content stayed hidden');
      await page.screenshot({ path: `test-results/motion/${app}-${width}-full.png`, fullPage: true });
      await page.evaluate(() => scrollTo(0, 0));
      if (width === 390) {
        await page.getByRole('button', { name: 'Toggle navigation' }).click();
        await page.waitForTimeout(300);
        assert(await page.locator('.desktop-nav.open').count() === 1);
        await page.getByRole('button', { name: 'Toggle navigation' }).click();
      }
      await page.getByRole('button', { name: 'Sign in', exact: true }).click();
      await page.locator('dialog[open]').waitFor();
      await page.keyboard.press('Escape');
      await page.locator('dialog').waitFor({ state: 'detached' });
      assert.equal(await page.locator('dialog').count(), 0);
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.reload();
      await page.locator('.hero h1').waitFor();
      await page.waitForFunction(() => !!window.gsap);
      assert.equal(await page.evaluate(() => gsap.globalTimeline.getChildren().filter(t => t.isActive()).length), 0, 'Reduced motion created animations');
      await page.emulateMedia({ reducedMotion: 'no-preference' });
      await page.waitForFunction(() => gsap.globalTimeline.getChildren().some(t => t.isActive()));
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.waitForTimeout(100);
      assert.equal(await page.locator('.hero').evaluate(el => [...el.querySelectorAll('*')].filter(e => e.style.transform || e.style.opacity).length), 0, 'Preference change left styles behind');
      await page.emulateMedia({ reducedMotion: 'no-preference' });
    }
    await page.close();
  }
  const page = await browser.newPage();
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(`${base}/techverse-global/`);
  await page.waitForFunction(() => !!window.gsap);
  for (let i = 0; i < 4; i++) {
    await page.goto(`${base}/techverse-global/#resources`);
    await page.locator('#search').fill('solar');
    assert.equal(await page.locator('.resource-card').count(), 1);
    await page.goto(`${base}/techverse-global/#home`);
    await page.locator('.hero h1').waitFor();
  }
  await page.waitForTimeout(1500);
  assert.equal(await page.evaluate(() => gsap.globalTimeline.getChildren().filter(t => t.isActive()).length), 0, 'Route changes leaked active animations');
  await page.close();
  // Block the animation engine: the site's application must still work.
  const fallback = await browser.newPage();
  fallback.on('pageerror', error => errors.push(error.message));
  await fallback.route('**/vendor/gsap.min.js', route => route.abort());
  await fallback.goto(`${base}/techverse-global/`);
  await fallback.locator('.hero h1').waitFor();
  await fallback.getByRole('link', { name: 'Resources', exact: true }).click();
  await fallback.locator('#search').fill('solar');
  assert.equal(await fallback.locator('.resource-card').count(), 1);
  await fallback.close();
  assert.deepEqual(errors, []);
  console.log('PASS: GSAP motion, three viewport widths, scroll visibility, menus, dialogs, route cleanup, live reduced-motion changes and engine failure fallback.');
} finally { await browser.close(); }
