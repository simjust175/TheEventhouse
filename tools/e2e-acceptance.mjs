// Client-acceptance journeys in real Chrome against the running backend (server/ serves site + admin + API).
//   TEH_E2E_PASSWORD=<owner password> node tools/e2e-acceptance.mjs [--base http://127.0.0.1:4870/] [--only site,failures,admin,catalogue,mobile]
// Writes qa/acceptance/results.json and screenshots. Uses a throwaway database: it creates enquiries and publishes a catalogue.
import { chromium, request as pwRequest } from 'playwright-core';
import { mkdirSync, writeFileSync } from 'node:fs';

const arg = (k, d) => { const i = process.argv.indexOf(k); return i > -1 ? process.argv[i + 1] : d; };
const BASE = arg('--base', 'http://127.0.0.1:4870/').replace(/\/?$/, '/');
const ONLY = (arg('--only', 'site,failures,admin,catalogue,mobile')).split(',');
const PASSWORD = process.env.TEH_E2E_PASSWORD;
if (!PASSWORD) { console.error('Set TEH_E2E_PASSWORD to the owner password of the test server.'); process.exit(2); }
const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OUT = 'qa/acceptance';
mkdirSync(OUT, { recursive: true });

const results = [], errors = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: !!ok, detail: String(detail).slice(0, 300) }); console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail && !ok ? '  — ' + String(detail).slice(0, 300) : '')); };
const stamp = Date.now().toString(36);
const browser = await chromium.launch({ executablePath: CHROME });

// authenticated API client for verifying what the server actually stored
const api = await pwRequest.newContext({ baseURL: BASE, extraHTTPHeaders: { Origin: BASE.replace(/\/$/, '') } });
const login = await api.post('api/auth/login', { data: { username: 'owner', password: PASSWORD } });
check('owner API login', login.ok(), await login.text());
const csrf = (await login.json()).csrf;
const adminGet = async (p) => (await api.get('api/' + p)).json();
const adminSend = async (method, p, data) => (await api.fetch('api/' + p, { method, data, headers: { 'x-csrf-token': csrf } })).json();
const enquiriesFor = async (email) => (await adminGet('records/enquiries?limit=250&q=' + encodeURIComponent(email))).items.filter((e) => e.email === email);

function newContext(mobile) {
  return browser.newContext(mobile ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : { viewport: { width: 1440, height: 900 } });
}
async function open(ctx, path, tag) {
  const p = await ctx.newPage();
  p.on('pageerror', (e) => errors.push(tag + ' ' + path + ': ' + e.message));
  p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(tag + ' ' + path + ': ' + m.text()); });
  await p.goto(BASE + path, { waitUntil: 'load' });
  await p.waitForTimeout(900);
  return p;
}
const overflow = (p) => p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

async function fillEnquiry(p, who) {
  await p.fill('#f-name', who.name);
  await p.fill('#f-email', who.email);
  await p.fill('#f-phone', '+41 44 000 00 00');
  await p.fill('#f-place', 'Lucerne');
  await p.fill('#f-msg', 'Candlelit dinner for close family. Ivory and sage palette.');
  await p.evaluate(() => { document.querySelector('#f-date').value = '2027-06-15'; document.querySelector('#f-guests').value = '30-80'; TEH.pick && TEH.pick.sync(); });
  for (const v of who.services) await p.locator(`.check:has(input[value="${v}"])`).click();
}

/* Journey 1: browse > add mixed pieces > change quantities > consent > submit > stored */
async function siteJourney(mobile) {
  const tag = mobile ? 'mobile' : 'desktop';
  const ctx = await newContext(mobile);
  const p = await open(ctx, 'collection.html', tag);
  await p.evaluate(() => { TEH.basket.clear(); sessionStorage.clear(); });
  await p.locator('[data-cgrid] [data-add="amber-candle"]').click();
  await p.waitForTimeout(300);
  await p.locator('[data-cgrid] [data-add="linen-tablecloth"]').click();
  await p.waitForTimeout(300);
  check(`${tag}: two pieces from different categories in basket`, (await p.evaluate(() => TEH.basket.items().map((i) => i.id).join(','))) === 'amber-candle,linen-tablecloth');
  await p.locator('.basket-btn[data-basket-open]').first().click();
  await p.waitForTimeout(700);
  for (let i = 0; i < 3; i++) { await p.locator('[data-drawer] [data-inc="linen-tablecloth"]').click(); await p.waitForTimeout(120); }
  await p.locator('[data-drawer] [data-inc="amber-candle"]').click();
  check(`${tag}: quantities changed in drawer`, (await p.evaluate(() => JSON.stringify(TEH.basket.items().map((i) => i.qty)))) === '[2,4]');
  await p.screenshot({ path: `${OUT}/${tag}-1-basket.png` });
  await Promise.all([p.waitForURL(/enquiry\.html/), p.locator('[data-drawer-cta]').click()]);
  await p.waitForTimeout(1200);
  const formOpened = Date.now();
  const lines = await p.locator('[data-sel-list] .line-item').count();
  check(`${tag}: enquiry page lists both pieces`, lines === 2, lines);

  // client-side validation: nothing is posted while required details are missing
  let posted = 0; p.on('request', (r) => { if (r.url().includes('/api/public/enquiries') && r.method() === 'POST') posted++; });
  await p.locator('[data-enq-submit]').click();
  await p.waitForTimeout(400);
  const errs = await p.evaluate(() => [...document.querySelectorAll('.field__error')].map((e) => e.textContent).filter(Boolean));
  check(`${tag}: empty submit shows field errors and posts nothing`, errs.length >= 3 && posted === 0, JSON.stringify(errs));
  const who = { name: `Ada ${tag} ${stamp}`, email: `ada.${tag}.${stamp}@example.test`, services: ['planning', 'florals', 'lighting-sound'] };
  await fillEnquiry(p, who);
  // pick a specific occasion through the bespoke listbox, as a visitor would
  try {
    await p.locator('#f-occasion').locator('xpath=preceding-sibling::button[1]').click();
    await p.locator('[role=option]:has-text("Birthday")').first().click();
  } catch (e) { await p.evaluate(() => { document.querySelector('#f-occasion').value = 'birthday'; TEH.pick.sync(); }); }
  await p.locator('[data-enq-submit]').click();
  await p.waitForTimeout(400);
  check(`${tag}: consent is required`, posted === 0 && /confirm/i.test(await p.locator('#e-consent').textContent()));
  await p.locator('[name=consent]').check();
  check(`${tag}: consent error clears once ticked`, (await p.locator('#e-consent').textContent()) === '');
  // a person needs more than TEH_MIN_FILL_SECONDS (3 s) to fill the form; faster submissions are held as spam
  await p.waitForTimeout(Math.max(0, 3600 - (Date.now() - formOpened)));
  await p.screenshot({ path: `${OUT}/${tag}-2-form.png`, fullPage: false });
  await p.locator('[data-enq-submit]').click();
  const refEl = p.locator('[data-enq-reference]');
  await refEl.waitFor({ timeout: 15000 });
  const ref = (await refEl.textContent()).trim();
  check(`${tag}: success shows server reference`, /^EH-\d{4}-[A-Z2-9]{5}$/.test(ref), ref);
  check(`${tag}: basket cleared only after success`, (await p.evaluate(() => TEH.basket.count())) === 0);
  check(`${tag}: selection column confirms what was sent`, /Sent with your enquiry/.test(await p.locator('[data-sel-count]').textContent()));
  check(`${tag}: success copy says it is not a booking`, /not a booking/.test(await p.locator('.enq__done').textContent()));
  check(`${tag}: no horizontal overflow on confirmation`, (await overflow(p)) <= 0);
  await p.screenshot({ path: `${OUT}/${tag}-3-received.png` });
  const stored = await enquiriesFor(who.email);
  check(`${tag}: exactly one enquiry stored`, stored.length === 1 && stored[0].reference === ref, JSON.stringify(stored.map((s) => s.reference)));
  if (stored[0]) {
    const d = await adminGet(`enquiries/${stored[0].id}/detail`);
    check(`${tag}: stored basket lines and quantities`, JSON.stringify(d.items.map((i) => [i.product_id, i.quantity])) === '[["amber-candle",2],["linen-tablecloth",4]]', JSON.stringify(d.items));
    check(`${tag}: stored event details`, d.event_date === '2027-06-15' && d.guest_range === '30 to 80' && d.occasion === 'Birthday' && d.event_type === 'Private celebration' && d.location === 'Lucerne' && d.consent_at,
      JSON.stringify({ date: d.event_date, g: d.guest_range, o: d.occasion, t: d.event_type }));
    // 'rentals' is ticked automatically because the basket holds a rental piece
    check(`${tag}: stored services`, JSON.stringify(d.services) === JSON.stringify(['Event planning', 'Rentals', 'Florals', 'Lighting & sound']), JSON.stringify(d.services));
  }
  await ctx.close();
  return { ref, email: who.email };
}

/* Journey 2: failures never show success; retries never duplicate */
async function failureJourney() {
  const ctx = await newContext(false);
  const p = await open(ctx, 'collection.html', 'failures');
  await p.evaluate(() => { TEH.basket.clear(); sessionStorage.clear(); TEH.basket.add('glass-votive', 30); });
  await p.goto(BASE + 'enquiry.html'); await p.waitForTimeout(900);
  const who = { name: 'Retry Tester', email: `retry.${stamp}@example.test`, services: ['tableware'] };
  await fillEnquiry(p, who);
  await p.locator('[name=consent]').check();
  const alertText = async () => (await p.locator('[data-enq-alert]').isVisible()) ? (await p.locator('[data-enq-alert]').textContent()) : '';

  // a) the network drops before the request reaches the server
  await p.route('**/api/public/enquiries', (r) => r.abort('internetdisconnected'));
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(800);
  check('failure: network error shows an error, not success', /could not confirm/i.test(await alertText()) && !(await p.locator('[data-enq-reference]').count()), await alertText());
  check('failure: basket kept after error', (await p.evaluate(() => TEH.basket.count())) === 30);
  check('failure: form data kept after error', (await p.inputValue('#f-email')) === who.email);
  await p.unroute('**/api/public/enquiries');

  // b) the server fails
  await p.route('**/api/public/enquiries', (r) => r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"boom"}' }));
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(800);
  check('failure: server error says "not been sent"', /has not been sent/i.test(await alertText()), await alertText());
  await p.screenshot({ path: `${OUT}/failure-server-error.png` });
  await p.unroute('**/api/public/enquiries');

  // c) server validation errors are mapped onto the fields
  await p.route('**/api/public/enquiries', (r) => r.fulfill({ status: 422, contentType: 'application/json', body: JSON.stringify({ ok: false, code: 'validation', errors: { email: 'Please enter a valid email address.' } }) }));
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(600);
  check('failure: server field error shown on the field', /valid email/.test(await p.locator('#e-email').textContent()));
  await p.unroute('**/api/public/enquiries');

  // d) the enquiry is stored but the response is lost: the retry returns the same reference, no duplicate
  let lost = 0;
  await p.route('**/api/public/enquiries', async (r) => { lost++; await r.fetch(); await r.abort('connectionreset'); });
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(1500);
  check('failure: lost response is not shown as success', /could not confirm/i.test(await alertText()) && lost === 1, await alertText());
  check('failure: server did store the lost-response attempt', (await enquiriesFor(who.email)).length === 1);
  await p.unroute('**/api/public/enquiries');
  await p.locator('[data-enq-submit]').click();
  await p.locator('[data-enq-reference]').waitFor({ timeout: 15000 });
  const stored = await enquiriesFor(who.email);
  check('failure: retry confirms the same single enquiry', stored.length === 1 && stored[0].reference === (await p.locator('[data-enq-reference]').textContent()).trim(),
    JSON.stringify(stored.map((s) => s.reference)));
  await ctx.close();
}

/* Journey 3: owner reviews the enquiry, prepares a quotation, downloads the PDF */
async function adminJourney(sub) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const p = await open(ctx, 'admin/', 'admin');
  await p.fill('#loginForm [name=password]', PASSWORD);
  await p.locator('#loginForm button[type=submit]').click();
  await p.locator('#shell:not([hidden])').waitFor();
  check('admin: owner signs in', true);
  await p.goto(BASE + 'admin/#/enquiries'); await p.waitForTimeout(1000);
  const row = p.locator('tr', { hasText: sub.ref });
  check('admin: enquiry listed with its reference', await row.count() === 1);
  check('admin: list shows piece count', /6/.test(await row.textContent()), await row.textContent());
  await row.click(); await p.waitForTimeout(800);
  const drawerText = await p.locator('#drawerBody').textContent();
  check('admin: detail shows requested pieces and quantities', /Amber Glass Candle/.test(drawerText) && /Linen Tablecloth/.test(drawerText) && /Requested pieces/.test(drawerText));
  check('admin: detail shows consent and services', /Consent/.test(drawerText) && /Lighting & sound/.test(drawerText));
  await p.screenshot({ path: `${OUT}/admin-1-enquiry.png` });
  await p.fill('#enquiryNotes', 'Called back 1 Dec; prefers ivory.');
  await p.locator('[data-action=saveNotes]').click(); await p.waitForTimeout(500);
  await p.locator('[data-action=quoteFromEnquiry]').click(); await p.waitForTimeout(900);
  const descs = await p.$$eval('[data-qfield=description]', (els) => els.map((e) => e.value));
  const qtys = await p.$$eval('[data-qfield=quantity]', (els) => els.map((e) => e.value));
  check('admin: quote pre-filled from the basket', JSON.stringify(descs) === '["Amber Glass Candle","Linen Tablecloth"]' && JSON.stringify(qtys) === '["2","4"]', JSON.stringify({ descs, qtys }));
  await p.fill('#ql-price-0', '12.50'); await p.fill('#ql-price-1', '35');
  await p.locator('[data-action=addQuoteLine]').click();
  await p.fill('#ql-desc-2', 'Design, delivery and installation'); await p.fill('#ql-price-2', '650');
  await p.screenshot({ path: `${OUT}/admin-2-quote.png` });
  const totals = await p.locator('#quoteTotals').textContent();
  check('admin: live total matches (25 + 140 + 650 = 815, +8.1% VAT)', /815\.00/.test(totals) && /881\.02/.test(totals), totals);
  await p.locator('#quoteForm button[type=submit]').click(); await p.waitForTimeout(1000);
  const stored = (await enquiriesFor(sub.email))[0];
  const detail = await adminGet(`enquiries/${stored.id}/detail`);
  check('admin: quote saved, linked, enquiry marked quoted', detail.quotes.length === 1 && detail.quotes[0].total_cents === 88102 && detail.status === 'quoted', JSON.stringify(detail.quotes));
  check('admin: private notes saved', detail.internal_notes === 'Called back 1 Dec; prefers ivory.');
  await p.goto(BASE + 'admin/#/quotes'); await p.waitForTimeout(900);
  await p.locator('tr', { hasText: detail.quotes[0].ref }).click(); await p.waitForTimeout(700);
  const [dl] = await Promise.all([p.waitForEvent('download'), p.locator('[data-action=pdf]').click()]);
  const path = `${OUT}/quote-${detail.quotes[0].ref}.pdf`; await dl.saveAs(path);
  const { readFileSync } = await import('node:fs');
  check('admin: quotation PDF downloads', readFileSync(path).subarray(0, 4).toString() === '%PDF');
  await ctx.close();
}

/* Journey 4: owner edits the catalogue and publishes it; the public Collection page follows */
async function catalogueJourney() {
  const ctx = await newContext(false);
  const p = await open(ctx, 'admin/', 'catalogue');
  await p.fill('#loginForm [name=password]', PASSWORD);
  await p.locator('#loginForm button[type=submit]').click();
  await p.locator('#shell:not([hidden])').waitFor();
  await p.goto(BASE + 'admin/#/inventory'); await p.waitForTimeout(1000);
  if (await p.locator('[data-action=importSite]').count()) {
    await p.locator('[data-action=importSite]').click(); await p.locator('#confirmYes').click(); await p.waitForTimeout(1200);
  }
  const bar = await p.locator('.catalogue-bar').textContent();
  check('catalogue: status bar shows the preview listings and their placeholders', /preview listings/.test(bar) && /placeholder/.test(bar), bar);
  const rowFor = (name) => p.locator('tr', { hasText: name }).first();
  check('catalogue: imported pieces are marked Placeholder', /Placeholder/.test(await rowFor('Amber Glass Candle').textContent()));
  check('catalogue: nothing publishable while only placeholders exist', await p.locator('[data-action=publishCatalogue]').isDisabled());
  const editItem = async (name, fill) => {
    await rowFor(name).click(); await p.waitForTimeout(600);
    await p.locator('#drawerBody [data-action=edit]').click(); await p.waitForTimeout(800);
    await fill(); await p.locator('#entityForm button[type=submit]').click(); await p.waitForTimeout(1200);
  };
  // step 1: real name and stock, ticked for the website, but no price yet -> Incomplete, still not publishable
  const newName = 'Amber Hurricane Candle ' + stamp;
  await editItem('Amber Glass Candle', async () => {
    await p.fill('#f-name', newName);
    await p.fill('#f-quantity_owned', '24');
    await p.locator('#entityForm [name=placeholder]').uncheck();
    await p.locator('#entityForm [name=published]').check();
    await p.screenshot({ path: `${OUT}/catalogue-1-edit.png` });
  });
  const incomplete = await rowFor(newName).textContent();
  check('catalogue: a piece without a price is Incomplete and says what is missing', /Incomplete/.test(incomplete) && /price/.test(incomplete), incomplete);
  check('catalogue: incomplete pieces cannot be published', await p.locator('[data-action=publishCatalogue]').isDisabled());
  // step 2: add the price -> Ready, publish
  await editItem(newName, async () => { await p.fill('[name=price_chf]', '12.50'); });
  check('catalogue: complete real stock is Ready', /Ready · on website/.test(await rowFor(newName).textContent()));
  await p.screenshot({ path: `${OUT}/catalogue-1b-readiness.png` });
  await p.locator('[data-action=publishCatalogue]').click(); await p.waitForTimeout(500);
  await p.locator('#confirmYes').click(); await p.waitForTimeout(1200);
  const after = await p.locator('.catalogue-bar').textContent();
  check('catalogue: publish creates a live version with only the real piece', /Live on the website: version \d+, 1 piece in stock/.test(after), after);
  await p.screenshot({ path: `${OUT}/catalogue-2-published.png` });
  let site = await open(ctx, 'collection.html', 'catalogue');
  let names = await site.$$eval('.ccard__name', (els) => els.map((e) => e.textContent));
  check('catalogue: public Collection shows only the published real piece', names.length === 1 && names[0] === newName, names.join(' | '));
  check('catalogue: "placeholders" notice hidden for a real catalogue', await site.locator('[data-preview-note]').isHidden());
  await site.evaluate(() => TEH.basket.clear());
  await site.locator('[data-cgrid] [data-add="amber-candle"]').click();
  await site.evaluate(() => TEH.basket.set('amber-candle', 500));
  check('catalogue: basket cannot exceed owned stock (24)', (await site.evaluate(() => TEH.basket.items()[0].qty)) === 24);
  await site.evaluate(() => TEH.basket.clear());
  await site.screenshot({ path: `${OUT}/catalogue-3-site.png` });
  // zero stock leaves the website at once; restocking brings it back without republishing
  const inv = (await adminGet('records/inventory?limit=250')).items.find((x) => x.public_id === 'amber-candle');
  await adminSend('PATCH', `records/inventory/${inv.id}`, { quantity_owned: 0 });
  await site.reload(); await site.waitForTimeout(900);
  check('catalogue: zero-stock piece is not offered on the website', (await site.locator('.ccard').count()) === 0);
  await adminSend('PATCH', `records/inventory/${inv.id}`, { quantity_owned: 24 });
  // made to order (no stock count): ticked in the admin form, it stays Ready at zero stock and is never capped
  await editItem(newName, async () => {
    await p.fill('#f-quantity_owned', '0');
    await p.locator('#entityForm [name=made_to_order]').check();
  });
  const mto = await rowFor(newName).textContent();
  check('catalogue: a made-to-order piece needs no stock count and stays Ready', /Made to order/.test(mto) && /Ready · on website/.test(mto), mto);
  await site.reload(); await site.waitForTimeout(900);
  await site.locator('[data-cgrid] [data-add="amber-candle"]').click();
  await site.evaluate(() => TEH.basket.set('amber-candle', 120));
  check('catalogue: a made-to-order piece stays on the website and is not capped by stock',
    (await site.locator('.ccard').count()) === 1 && (await site.evaluate(() => TEH.basket.items()[0].qty)) === 120);
  await site.evaluate(() => TEH.basket.clear());
  await p.screenshot({ path: `${OUT}/catalogue-4-made-to-order.png` });
  await adminSend('PATCH', `records/inventory/${inv.id}`, { quantity_owned: 24, made_to_order: 0 });
  // rollback to the built-in preview listings
  await p.reload(); await p.waitForTimeout(1200);
  await p.locator('[data-action-change=catalogueLive]').selectOption('0'); await p.waitForTimeout(400);
  if (await p.locator('#confirmYes').count()) { await p.locator('#confirmYes').click(); }
  await p.waitForTimeout(1200);
  await site.reload(); await site.waitForTimeout(900);
  check('catalogue: rollback restores the preview listings with their notice', (await site.locator('.ccard').count()) === 18 && await site.locator('[data-preview-note]').isVisible());
  await ctx.close();
}

/* Owner alert status and backup download (no email credentials on the test server) */
async function opsChecks(sub) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const p = await open(ctx, 'admin/', 'ops');
  await p.fill('#loginForm [name=password]', PASSWORD);
  await p.locator('#loginForm button[type=submit]').click();
  await p.locator('#shell:not([hidden])').waitFor();
  await p.goto(BASE + 'admin/#/enquiries'); await p.waitForTimeout(1000);
  await p.locator('tr', { hasText: sub.ref }).click(); await p.waitForTimeout(800);
  const text = await p.locator('#drawerBody').textContent();
  check('alerts: without credentials the owner alert is shown as not sent (never faked)', /Owner alert/.test(text) && /Not sent: email alerts are not set up/.test(text), text.slice(text.indexOf('Owner alert'), text.indexOf('Owner alert') + 80));
  await p.locator('[data-action=retryAlert]').click(); await p.waitForTimeout(800);
  check('alerts: retry without credentials still reports not sent', /not set up/.test(await p.locator('#drawerBody').textContent()));
  await p.goto(BASE + 'admin/#/settings'); await p.reload(); await p.waitForTimeout(1200); // closes the enquiry drawer
  const [dl] = await Promise.all([p.waitForEvent('download'), p.locator('a[href="/api/system/backup"]').click()]);
  const path = `${OUT}/../acceptance-backup.tar.gz`; await dl.saveAs(path);
  const { readFileSync, unlinkSync } = await import('node:fs');
  const head = readFileSync(path).subarray(0, 2);
  check('backup: owner can download a backup archive from Settings', head[0] === 0x1f && head[1] === 0x8b && /event-house-backup-/.test(dl.suggestedFilename()), dl.suggestedFilename());
  unlinkSync(path); // contains test data only, but never keep backups in the repository
  await ctx.close();
}

/* Mobile layout of the new states */
async function mobileChecks() {
  const ctx = await newContext(true);
  const p = await open(ctx, 'enquiry.html', 'mobile');
  check('mobile: enquiry page has no horizontal overflow', (await overflow(p)) <= 0, await overflow(p));
  await p.route('**/api/public/enquiries', (r) => r.fulfill({ status: 503, contentType: 'application/json', body: '{"ok":false,"code":"intake_disabled"}' }));
  await fillEnquiry(p, { name: 'Mobile Person', email: `m.${stamp}@example.test`, services: ['balloons'] });
  await p.locator('[name=consent]').check();
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(800);
  const box = await p.locator('[data-enq-alert]').boundingBox();
  check('mobile: error alert visible and within the viewport width', box && box.x >= 0 && box.x + box.width <= 390, JSON.stringify(box));
  await p.screenshot({ path: `${OUT}/mobile-error.png` });
  const svc = await p.locator('.checks .check').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
  check('mobile: service options are ≥ 40px touch targets', svc.every((h) => h >= 40), JSON.stringify(svc));
  const home = await open(ctx, 'index.html', 'mobile');
  await home.evaluate(() => { const el = document.querySelector('.features'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 200); });
  await home.waitForTimeout(1500);
  await home.locator('.features').screenshot({ path: `${OUT}/mobile-home-features.png` });
  const labels = await home.$$eval('.features li span', (els) => els.map((e) => e.innerHTML.replace(/<br\s*\/?>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim()));
  check('home: grouped service taxonomy shown', JSON.stringify(labels) === JSON.stringify(['Planning & design', 'Florals & balloons', 'Décor & rentals', 'Lighting & sound', 'Premium tableware', 'Personalised items']), JSON.stringify(labels));
  check('mobile: homepage has no horizontal overflow', (await overflow(home)) <= 0);
  const admin = await open(ctx, 'admin/', 'mobile');
  await admin.fill('#loginForm [name=password]', PASSWORD);
  await admin.locator('#loginForm button[type=submit]').click();
  await admin.locator('#shell:not([hidden])').waitFor();
  await admin.goto(BASE + 'admin/#/enquiries'); await admin.waitForTimeout(1000);
  await admin.locator('tbody tr').first().click(); await admin.waitForTimeout(700);
  await admin.screenshot({ path: `${OUT}/mobile-admin-enquiry.png` });
  const dbox = await admin.locator('.detail-drawer').boundingBox();
  check('mobile: admin enquiry drawer fits the phone', dbox && dbox.width <= 390 && dbox.x >= 0, JSON.stringify(dbox));
  await ctx.close();
}

let desktopSub = null;
try {
  if (ONLY.includes('site')) { desktopSub = await siteJourney(false); await siteJourney(true); }
  if (ONLY.includes('failures')) await failureJourney();
  if (ONLY.includes('admin') && desktopSub) { await adminJourney(desktopSub); await opsChecks(desktopSub); }
  if (ONLY.includes('catalogue')) await catalogueJourney();
  if (ONLY.includes('mobile')) await mobileChecks();
} catch (e) {
  check('journey completed without an exception', false, e.stack || e.message);
}
check('no page errors or console errors', errors.length === 0, errors.join(' | '));
await browser.close(); await api.dispose();
const failed = results.filter((r) => !r.ok);
writeFileSync(`${OUT}/results.json`, JSON.stringify({ base: BASE, run: new Date().toISOString(), passed: results.length - failed.length, total: results.length, results }, null, 2));
console.log(`\n${results.length - failed.length} / ${results.length} checks passed`);
process.exit(failed.length ? 1 : 0);
