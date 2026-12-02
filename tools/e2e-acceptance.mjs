// The seven-step client-acceptance journey (issue #2, QUALITY LOCK §C) in real Chrome against a running backend
// (server/ serves site + admin + API). The same script runs locally (rehearsal) and against staging.
//
//   TEH_E2E_PASSWORD=<owner password> node tools/e2e-acceptance.mjs [--base http://127.0.0.1:4870/]
//       [--staging] [--expect-commit <sha>] [--vat <percent>] [--out qa/acceptance]
//       [--only site,failures,admin,catalogue,mobile,ops,limits]
//
// It creates test enquiries (and, on fresh data only, edits and publishes a catalogue), so run it against a
// throwaway database or disposable staging data. The public form must be open (TEH_PUBLIC_INTAKE=1) for the run.
// Restart persistence and the restore rehearsal are evidenced by tools/ops-drill.mjs and merged in here.
// Writes <out>/results.json (per-step summary, commit, base) and screenshots.
import { chromium, request as pwRequest } from 'playwright-core';
import { mkdirSync, writeFileSync, readFileSync, existsSync, unlinkSync } from 'node:fs';
import { randomUUID } from 'node:crypto';

const arg = (k, d) => { const i = process.argv.indexOf(k); return i > -1 ? process.argv[i + 1] : d; };
const flag = (k) => process.argv.includes(k);
const BASE = arg('--base', 'http://127.0.0.1:4870/').replace(/\/?$/, '/');
const STAGING = flag('--staging');
const EXPECT_COMMIT = arg('--expect-commit', '');
const ONLY = (arg('--only', 'site,failures,admin,catalogue,mobile,ops,limits')).split(',');
const OUT = arg('--out', STAGING ? 'qa/staging' : 'qa/acceptance');
const PASSWORD = process.env.TEH_E2E_PASSWORD;
if (!PASSWORD) { console.error('Set TEH_E2E_PASSWORD to the owner password of the test server.'); process.exit(2); }
const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
mkdirSync(OUT, { recursive: true });

const STEPS = { 1: 'Customer browses', 2: 'Customer selects', 3: 'Customer submits', 4: 'Owner receives',
  5: 'Owner quotes', 6: 'Owner publishes', 7: 'Operations survive' };
const results = [], errors = [], pending = { 1: [], 2: [], 3: [], 4: [], 5: [], 6: [], 7: [] };
let STEP = 0;
const step = (n) => { STEP = n; };
const check = (name, ok, detail = '') => { results.push({ step: STEP, name, ok: !!ok, detail: String(detail).slice(0, 300) }); console.log(`[${STEP}] ` + (ok ? 'PASS ' : 'FAIL ') + name + (detail && !ok ? '  — ' + String(detail).slice(0, 300) : '')); };
const todo = (n, text) => { if (pending[n].includes(text)) return; pending[n].push(text); console.log(`[${n}] TODO ${text}`); };
const stamp = Date.now().toString(36);
const browser = await chromium.launch({ executablePath: CHROME });

// authenticated API client for verifying what the server actually stored
const api = await pwRequest.newContext({ baseURL: BASE, extraHTTPHeaders: { Origin: BASE.replace(/\/$/, '') } });
step(7);
const health = await (await api.get('api/health')).json();
check('health: service answers', health.status === 'ok', JSON.stringify(health));
if (EXPECT_COMMIT) check('health: deployed commit is the one under test', health.commit && EXPECT_COMMIT.startsWith(health.commit), `${health.commit} vs ${EXPECT_COMMIT}`);
if (!health.public_intake_enabled) {
  console.error('The public enquiry form is closed on this server (TEH_PUBLIC_INTAKE). Open it for the acceptance run only.');
  process.exit(2);
}
const login = await api.post('api/auth/login', { data: { username: 'owner', password: PASSWORD } });
check('owner API login', login.ok(), login.ok() ? '' : await login.text());
const csrf = (await login.json()).csrf;
const setCookie = login.headers()['set-cookie'] || '';
const adminGet = async (p, headers) => (await api.get('api/' + p, headers ? { headers } : undefined)).json();
const adminSend = async (method, p, data) => (await api.fetch('api/' + p, { method, data, headers: { 'x-csrf-token': csrf } })).json();
const enquiriesFor = async (email, held = false) => (await adminGet(`records/enquiries?limit=250${held ? '&quarantined=1' : ''}&q=` + encodeURIComponent(email))).items.filter((e) => e.email === email);
const settings = await adminGet('settings');

function newContext(mobile, extra = {}) {
  return browser.newContext({ ...(mobile ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : { viewport: { width: 1440, height: 900 } }), ...extra });
}
async function open(ctx, path, tag) {
  const p = await ctx.newPage();
  p.on('pageerror', (e) => errors.push(tag + ' ' + path + ': ' + e.message));
  p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(tag + ' ' + path + ': ' + m.text()); });
  await p.goto(BASE + path, { waitUntil: 'load' });
  await p.waitForTimeout(900);
  return p;
}
async function adminPage(ctx, tag) {
  const p = await open(ctx, 'admin/', tag);
  await p.fill('#loginForm [name=password]', PASSWORD);
  await p.locator('#loginForm button[type=submit]').click();
  await p.locator('#shell:not([hidden])').waitFor();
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

/* Two pieces from different categories that allow at least 4 of each: from the live catalogue when one is published. */
async function pickPieces(p) {
  return p.evaluate(() => {
    const ok = TEH_PRODUCTS.filter((x) => !x.max || x.max >= 4);
    const a = ok[0], b = ok.find((x) => x.cat !== a.cat);
    return [a, b].map((x) => ({ id: x.id, name: x.name, cat: x.cat }));
  });
}

/* Steps 1–4: browse > add mixed pieces > change quantities > consent > submit (double-click) > stored once */
async function siteJourney(mobile) {
  const tag = mobile ? 'mobile' : 'desktop';
  const ctx = await newContext(mobile);
  step(1);
  const p = await open(ctx, 'collection.html', tag);
  await p.evaluate(() => { TEH.basket.clear(); sessionStorage.clear(); });
  const live = await p.evaluate(() => !!window.TEH_CATALOGUE_VERSION);
  const cards = await p.$$eval('.ccard', (els) => els.map((e) => ({ img: !!e.querySelector('img[src]'), cat: e.querySelector('.ccard__cat')?.textContent.trim(), text: e.textContent })));
  check(`${tag}: every listing shows a category`, cards.length > 0 && cards.every((c) => c.cat), cards.length);
  check(`${tag}: no listing shows an invented price`, cards.every((c) => !/CHF\s*\d|\d+[.,]\d{2}\s*CHF/.test(c.text)));
  if (live) {
    check(`${tag}: a published client catalogue is live, without the "placeholders" notice`, await p.locator('[data-preview-note]').isHidden());
    check(`${tag}: every published listing has a photo`, cards.every((c) => c.img), JSON.stringify(cards.map((c) => c.img)));
  } else {
    check(`${tag}: preview listings are labelled as placeholders`, await p.locator('[data-preview-note]').isVisible());
    if (STAGING) check(`${tag}: a client catalogue is published (preview placeholders are not acceptable on staging)`, false, 'no published catalogue');
    else todo(1, 'Browse the real client catalogue on staging (only preview placeholders exist locally)');
  }
  const [a, b] = await pickPieces(p);
  step(2);
  await p.locator(`[data-cgrid] [data-add="${a.id}"]`).click(); await p.waitForTimeout(300);
  await p.locator(`[data-cgrid] [data-add="${b.id}"]`).click(); await p.waitForTimeout(300);
  check(`${tag}: two pieces from different categories in basket`, (await p.evaluate(() => TEH.basket.items().map((i) => i.id).join(','))) === `${a.id},${b.id}`);
  const unnamed = await p.$$eval('[data-cgrid] [data-add]', (els) => els.filter((e) => !(e.getAttribute('aria-label') || e.textContent).trim()).length);
  check(`${tag}: every "add" control has an accessible name`, unnamed === 0, unnamed);
  await p.locator('.basket-btn[data-basket-open]').first().click();
  await p.waitForTimeout(700);
  for (let i = 0; i < 3; i++) { await p.locator(`[data-drawer] [data-inc="${b.id}"]`).click(); await p.waitForTimeout(120); }
  await p.locator(`[data-drawer] [data-inc="${a.id}"]`).click();
  check(`${tag}: quantities changed in drawer`, (await p.evaluate(() => JSON.stringify(TEH.basket.items().map((i) => i.qty)))) === '[2,4]');
  await p.screenshot({ path: `${OUT}/${tag}-1-basket.png` });
  await Promise.all([p.waitForURL(/enquiry\.html/), p.locator('[data-drawer-cta]').click()]);
  await p.waitForTimeout(1200);
  const formOpened = Date.now();
  const lines = await p.locator('[data-sel-list] .line-item').count();
  check(`${tag}: enquiry page lists both pieces`, lines === 2, lines);

  step(3);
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
  if (mobile) await p.locator('[data-enq-submit]').click();
  else await p.locator('[data-enq-submit]').dblclick(); // an impatient double-click must not create two enquiries
  const refEl = p.locator('[data-enq-reference]');
  await refEl.waitFor({ timeout: 15000 });
  const ref = (await refEl.textContent()).trim();
  check(`${tag}: success shows server reference`, /^EH-\d{4}-[A-Z2-9]{5}$/.test(ref), ref);
  check(`${tag}: basket cleared only after success`, (await p.evaluate(() => TEH.basket.count())) === 0);
  check(`${tag}: selection column confirms what was sent`, /Sent with your enquiry/.test(await p.locator('[data-sel-count]').textContent()));
  check(`${tag}: success copy says it is not a booking`, /not a booking/.test(await p.locator('.enq__done').textContent()));
  check(`${tag}: no horizontal overflow on confirmation`, (await overflow(p)) <= 0);
  await p.screenshot({ path: `${OUT}/${tag}-3-received.png` });
  step(4);
  const stored = await enquiriesFor(who.email);
  check(`${tag}: exactly one enquiry stored${mobile ? '' : ' (after a double-click)'}`, stored.length === 1 && stored[0].reference === ref, JSON.stringify(stored.map((s) => s.reference)));
  if (stored[0]) {
    const d = await adminGet(`enquiries/${stored[0].id}/detail`);
    check(`${tag}: stored basket lines and quantities`, JSON.stringify(d.items.map((i) => [i.product_id, i.quantity])) === JSON.stringify([[a.id, 2], [b.id, 4]]), JSON.stringify(d.items));
    check(`${tag}: stored event details`, d.event_date === '2027-06-15' && d.guest_range === '30 to 80' && d.occasion === 'Birthday' && d.event_type === 'Private celebration' && d.location === 'Lucerne' && d.consent_at,
      JSON.stringify({ date: d.event_date, g: d.guest_range, o: d.occasion, t: d.event_type }));
    const want = ['Event planning', 'Florals', 'Lighting & sound'];
    check(`${tag}: stored services`, want.every((s) => d.services.includes(s)), JSON.stringify(d.services));
  }
  await ctx.close();
  return { ref, email: who.email, a, b };
}

/* Step 3: failures never show success; retries never duplicate */
async function failureJourney(piece) {
  step(3);
  const ctx = await newContext(false);
  const p = await open(ctx, 'collection.html', 'failures');
  await p.evaluate((id) => { TEH.basket.clear(); sessionStorage.clear(); TEH.basket.add(id, 3); }, piece.id);
  await p.goto(BASE + 'enquiry.html'); await p.waitForTimeout(900);
  const who = { name: 'Retry Tester', email: `retry.${stamp}@example.test`, services: ['tableware'] };
  await fillEnquiry(p, who);
  await p.locator('[name=consent]').check();
  await p.waitForTimeout(3200); // a real person's pace, so the spam guard does not hold it
  const alertText = async () => (await p.locator('[data-enq-alert]').isVisible()) ? (await p.locator('[data-enq-alert]').textContent()) : '';

  // a) the network drops before the request reaches the server
  await p.route('**/api/public/enquiries', (r) => r.abort('internetdisconnected'));
  await p.locator('[data-enq-submit]').click(); await p.waitForTimeout(800);
  check('failure: network error shows an error, not success', /could not confirm/i.test(await alertText()) && !(await p.locator('[data-enq-reference]').count()), await alertText());
  check('failure: basket kept after error', (await p.evaluate(() => TEH.basket.count())) === 3);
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

/* Step 4: suspected spam is held, never alerts, and the sender sees nothing different */
async function spamCheck() {
  step(4);
  const email = `held.${stamp}@example.test`;
  const token = (await (await api.get('api/public/enquiry-token')).json()).token;
  const r = await api.post('api/public/enquiries', { headers: { 'Idempotency-Key': randomUUID() }, data: {
    name: 'Held Sender', email, phone: '', type: 'other', date: '', guests: '', consent: true, message: 'cheap offers',
    privacy_version: 'draft-2026-12', items: [], website: 'https://spam.example', form_token: token } });
  const body = await r.json();
  check('spam: the sender gets the normal acknowledgement (nothing revealed)', r.status() === 201 && /^EH-/.test(body.reference || ''), JSON.stringify(body));
  check('spam: held out of the enquiry list', (await enquiriesFor(email)).length === 0);
  const held = await enquiriesFor(email, true);
  check('spam: kept in the "suspected spam" list for the owner', held.length === 1 && held[0].quarantined === 1, JSON.stringify(held.map((h) => h.quarantine_reason)));
  if (held[0]) check('spam: no owner alert for held enquiries', !(await adminGet(`enquiries/${held[0].id}/detail`)).notification);
}

/* Steps 4–5: owner reviews the enquiry, sees the alert outcome, prepares a quotation, downloads the PDF */
async function adminJourney(sub) {
  step(4);
  const ctx = await newContext(false, { acceptDownloads: true });
  const p = await adminPage(ctx, 'admin');
  check('admin: owner signs in', true);
  await p.goto(BASE + 'admin/#/enquiries'); await p.waitForTimeout(1000);
  const row = p.locator('tr', { hasText: sub.ref });
  check('admin: enquiry listed with its reference', await row.count() === 1);
  check('admin: list shows piece count', /6/.test(await row.textContent()), await row.textContent());
  await row.click(); await p.waitForTimeout(800);
  const drawerText = await p.locator('#drawerBody').textContent();
  check('admin: detail shows requested pieces and quantities', drawerText.includes(sub.a.name) && drawerText.includes(sub.b.name) && /Requested pieces/.test(drawerText));
  check('admin: detail shows consent and services', /Consent/.test(drawerText) && /Lighting & sound/.test(drawerText));
  await p.screenshot({ path: `${OUT}/admin-1-enquiry.png` });
  // owner alert: the recorded outcome is the real one
  const stored = (await enquiriesFor(sub.email))[0];
  if (health.owner_alerts_configured) {
    let n = null;
    for (let i = 0; i < 20 && (!n || n.status === 'pending' || n.status === 'sending'); i++) { await p.waitForTimeout(500); n = (await adminGet(`enquiries/${stored.id}/detail`)).notification; }
    check('alerts: delivered once and recorded as sent', n && n.status === 'sent' && n.attempts === 1 && n.sent_at, JSON.stringify(n));
    await p.reload(); await p.waitForTimeout(900); await p.locator('tr', { hasText: sub.ref }).click(); await p.waitForTimeout(800);
    check('alerts: admin shows "Emailed" with no retry offered', /Emailed/.test(await p.locator('#drawerBody').textContent()) && !(await p.locator('[data-action=retryAlert]').count()));
    const again = await api.post(`api/enquiries/${stored.id}/notify`, { headers: { 'x-csrf-token': csrf } });
    check('alerts: a delivered alert is never sent twice', again.status() === 409, again.status());
    todo(4, `Confirm the alert email for ${sub.ref} arrived exactly once in the studio inbox (manual)`);
  } else {
    check('alerts: without credentials the owner alert is shown as not sent (never faked)', /Owner alert/.test(drawerText) && /Not sent: email alerts are not set up/.test(drawerText), drawerText.slice(drawerText.indexOf('Owner alert'), drawerText.indexOf('Owner alert') + 80));
    await p.locator('[data-action=retryAlert]').click(); await p.waitForTimeout(800);
    check('alerts: retry without credentials still reports not sent', /not set up/.test(await p.locator('#drawerBody').textContent()));
    if (STAGING) check('alerts: owner email alerts are configured on staging', false, 'TEH_RESEND_API_KEY / TEH_NOTIFY_TO / TEH_NOTIFY_FROM not set');
    else todo(4, 'Real alert delivery (configured Resend + internal inbox) on staging');
  }
  await p.fill('#enquiryNotes', 'Called back; prefers ivory.');
  await p.locator('[data-action=saveNotes]').click(); await p.waitForTimeout(500);

  step(5);
  await p.locator('[data-action=quoteFromEnquiry]').click(); await p.waitForTimeout(900);
  const descs = await p.$$eval('[data-qfield=description]', (els) => els.map((e) => e.value));
  const qtys = await p.$$eval('[data-qfield=quantity]', (els) => els.map((e) => e.value));
  check('admin: quote pre-filled from the basket', descs.length === 2 && descs[0].startsWith(sub.a.name) && descs[1].startsWith(sub.b.name) && JSON.stringify(qtys) === '["2","4"]', JSON.stringify({ descs, qtys }));
  await p.fill('#ql-price-0', '12.50'); await p.fill('#ql-price-1', '35');
  await p.locator('[data-action=addQuoteLine]').click();
  await p.fill('#ql-desc-2', 'Design, delivery and installation'); await p.fill('#ql-price-2', '650');
  // VAT is never assumed: without a confirmed rate in Settings the quote cannot be saved until one is entered
  const vatSetting = String(settings.vat_rate ?? '');
  if (vatSetting === '') {
    check('quote: VAT field starts empty while VAT status is unconfirmed', (await p.inputValue('#quoteVat')) === '' && /not confirmed/.test(await p.locator('#quoteForm').textContent()));
    await p.locator('#quoteForm button[type=submit]').click(); await p.waitForTimeout(800);
    check('quote: cannot be saved without a VAT rate', (await adminGet(`enquiries/${stored.id}/detail`)).quotes.length === 0);
    if (STAGING) check('quote: the studio\'s VAT status is confirmed in Settings', false, 'vat_rate is empty');
    else todo(5, 'Record the client\'s confirmed VAT status in Settings (0 if not VAT-registered)');
  }
  const vat = vatSetting !== '' ? vatSetting : arg('--vat', '0');
  await p.fill('#quoteVat', vat);
  const tax = Math.round(81500 * Number(vat) / 100), total = 81500 + tax;
  const money = (c) => (c / 100).toFixed(2);
  await p.screenshot({ path: `${OUT}/admin-2-quote.png` });
  const totals = await p.locator('#quoteTotals').textContent();
  check(`quote: live total matches (25 + 140 + 650 = 815, VAT ${vat}% = ${money(tax)})`, totals.includes('815.00') && totals.replace(/[’']/g, '').includes(money(total)), totals);
  await p.locator('#quoteForm button[type=submit]').click(); await p.waitForTimeout(1000);
  const detail = await adminGet(`enquiries/${stored.id}/detail`);
  check('quote: saved with the right total, linked, enquiry marked quoted', detail.quotes.length === 1 && detail.quotes[0].total_cents === total && detail.status === 'quoted', JSON.stringify(detail.quotes));
  check('admin: private notes saved', detail.internal_notes === 'Called back; prefers ivory.');
  await p.goto(BASE + 'admin/#/quotes'); await p.waitForTimeout(900);
  await p.locator('tr', { hasText: detail.quotes[0].ref }).click(); await p.waitForTimeout(700);
  const [dl] = await Promise.all([p.waitForEvent('download'), p.locator('[data-action=pdf]').click()]);
  const path = `${OUT}/quote-${detail.quotes[0].ref}.pdf`; await dl.saveAs(path);
  check('quote: PDF downloads', readFileSync(path).subarray(0, 4).toString() === '%PDF');
  await ctx.close();
}

/* Step 6: the owner edits and publishes the catalogue; the public Collection page follows. Mutating only on
   fresh data (nothing published, no real inventory); against a real catalogue it verifies read-only. */
async function catalogueJourney() {
  step(6);
  const st0 = await adminGet('catalogue/status');
  const inv0 = (await adminGet('records/inventory?limit=250')).items;
  const fresh = !st0.live && inv0.every((x) => x.placeholder);
  if (!fresh) {
    check('catalogue: every live piece passed the readiness gate', st0.live && Object.values(st0.readiness).filter((r) => r.on_website).every((r) => r.state === 'ready'), JSON.stringify(st0.live));
    const pub = await (await api.get('api/public/catalogue')).json();
    check('catalogue: the public catalogue matches the live version (stock-checked)', pub.live && pub.products.length === st0.live.showing, `${pub.products?.length} vs ${st0.live?.showing}`);
    check('catalogue: earlier versions exist to roll back to', (st0.publications || st0.versions || []).length >= 1 || st0.live.version >= 1);
    todo(6, 'Publish/rollback was not exercised because this server holds a real catalogue (run on fresh staging data first)');
    return;
  }
  const ctx = await newContext(false);
  const p = await adminPage(ctx, 'catalogue');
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
  // real name and stock, ticked for the website, but no price yet -> Incomplete, still not publishable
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
  // add the price -> Ready, publish
  await editItem(newName, async () => { await p.fill('[name=price_chf]', '12.50'); });
  check('catalogue: complete real stock is Ready', /Ready · on website/.test(await rowFor(newName).textContent()));
  await p.screenshot({ path: `${OUT}/catalogue-1b-readiness.png` });
  await p.locator('[data-action=publishCatalogue]').click(); await p.waitForTimeout(500);
  await p.locator('#confirmYes').click(); await p.waitForTimeout(1200);
  const after = await p.locator('.catalogue-bar').textContent();
  check('catalogue: publish creates a live version with only the real piece', /Live on the website: version \d+, 1 piece in stock/.test(after), after);
  await p.screenshot({ path: `${OUT}/catalogue-2-published.png` });
  const site = await open(ctx, 'collection.html', 'catalogue');
  const names = await site.$$eval('.ccard__name', (els) => els.map((e) => e.textContent));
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

/* Step 2 (mobile controls) and layout of the error states */
async function mobileChecks() {
  step(2);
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
  step(1);
  const home = await open(ctx, 'index.html', 'mobile');
  await home.evaluate(() => { const el = document.querySelector('.features'); window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 200); });
  await home.waitForTimeout(1500);
  await home.locator('.features').screenshot({ path: `${OUT}/mobile-home-features.png` });
  const labels = await home.$$eval('.features li span', (els) => els.map((e) => e.innerHTML.replace(/<br\s*\/?>/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim()));
  check('home: grouped service taxonomy shown', JSON.stringify(labels) === JSON.stringify(['Planning & design', 'Florals & balloons', 'Décor & rentals', 'Lighting & sound', 'Premium tableware', 'Personalised items']), JSON.stringify(labels));
  check('mobile: homepage has no horizontal overflow', (await overflow(home)) <= 0);
  step(4);
  const admin = await adminPage(ctx, 'mobile');
  await admin.goto(BASE + 'admin/#/enquiries'); await admin.waitForTimeout(1000);
  await admin.locator('tbody tr').first().click(); await admin.waitForTimeout(700);
  await admin.screenshot({ path: `${OUT}/mobile-admin-enquiry.png` });
  const dbox = await admin.locator('.detail-drawer').boundingBox();
  check('mobile: admin enquiry drawer fits the phone', dbox && dbox.width <= 390 && dbox.x >= 0, JSON.stringify(dbox));
  await ctx.close();
}

/* Step 7: protected admin, cookies, HTTPS, client address and host checks, backup download */
async function opsChecks() {
  step(7);
  const anon = await pwRequest.newContext({ baseURL: BASE });
  check('ops: admin data requires sign-in', (await anon.get('api/records/enquiries')).status() === 401 && (await anon.get('api/system/backup')).status() === 401);
  check('ops: session cookie is HttpOnly and SameSite=Strict', /HttpOnly/i.test(setCookie) && /SameSite=strict/i.test(setCookie), setCookie.replace(/teh_session=[^;]+/, 'teh_session=…'));
  const sys = await adminGet('system/check');
  writeFileSync(`${OUT}/system-check.json`, JSON.stringify({ ...sys, client_ip_seen: sys.client_ip_seen ? '(recorded)' : null }, null, 2));
  const forged = await adminGet('system/check', { 'X-Forwarded-For': '203.0.113.77' });
  check('ops: a forged X-Forwarded-For does not change the client address', forged.client_ip_seen === sys.client_ip_seen && forged.client_ip_seen !== '203.0.113.77', `${sys.client_ip_seen} -> ${forged.client_ip_seen}`);
  if (sys.allowed_hosts?.length) {
    const bad = await anon.get('', { headers: { Host: 'evil.example' } });
    check('ops: unknown Host header is refused', bad.status() === 400, bad.status());
  } else if (STAGING) check('ops: allowed hosts configured', false, 'allowed_hosts is empty');
  else todo(7, 'Host check with TEH_ALLOWED_HOSTS set (staging)');
  if (STAGING) {
    check('ops: served over HTTPS', BASE.startsWith('https://'));
    const plain = await anon.get(BASE.replace(/^https:/, 'http:'), { maxRedirects: 0 }).catch(() => null);
    check('ops: plain HTTP redirects to HTTPS', plain && [301, 302, 307, 308].includes(plain.status()) && /^https:/.test(plain.headers().location || ''), plain && plain.status());
    check('ops: session cookie is Secure', /;\s*Secure/i.test(setCookie));
    check('ops: production configuration has no problems', sys.production_mode && sys.problems.length === 0, JSON.stringify(sys.problems));
    check('ops: data lives on the mounted persistent disk', sys.storage?.separate_volume === true, JSON.stringify(sys.storage));
  } else {
    todo(7, 'HTTPS, Secure cookie, production configuration and persistent disk (staging only)');
  }
  await anon.dispose();
  // backup download from Settings (contains test data only here; never kept in the repository)
  const ctx = await newContext(false, { acceptDownloads: true });
  const p = await adminPage(ctx, 'ops');
  await p.goto(BASE + 'admin/#/settings'); await p.waitForTimeout(1200);
  const [dl] = await Promise.all([p.waitForEvent('download'), p.locator('a[href="/api/system/backup"]').click()]);
  const path = `${OUT}/../acceptance-backup-${stamp}.tar.gz`; await dl.saveAs(path);
  const head = readFileSync(path).subarray(0, 2);
  check('backup: owner can download a backup archive from Settings', head[0] === 0x1f && head[1] === 0x8b && /event-house-backup-/.test(dl.suggestedFilename()), dl.suggestedFilename());
  unlinkSync(path);
  await ctx.close();
  // restart persistence and the restore rehearsal: evidence from tools/ops-drill.mjs on the same server
  const drillFile = `${OUT}/ops-drill.json`;
  const drill = existsSync(drillFile) ? JSON.parse(readFileSync(drillFile, 'utf8')) : null;
  if (drill && drill.base === BASE) {
    check('ops: data survived a service restart (ops drill)', drill.restart_verified === true, JSON.stringify(drill.restart));
    check('ops: a backup was restored and verified (ops drill)', drill.restore_verified === true, JSON.stringify(drill.restore));
  } else todo(7, 'Restart persistence and restore rehearsal: run tools/ops-drill.mjs against this server');
}

/* Step 4: rate limiting holds without revealing anything. Uses held (honeypot) posts so no alert is ever sent. */
async function rateLimitCheck() {
  step(4);
  let limited = null;
  for (let i = 0; i < 25 && !limited; i++) {
    const token = (await (await api.get('api/public/enquiry-token')).json()).token;
    const r = await api.post('api/public/enquiries', { headers: { 'Idempotency-Key': randomUUID(), 'X-Forwarded-For': `198.51.100.${i}` }, data: {
      name: 'Limit Probe', email: `limit.${stamp}@example.test`, phone: '', type: 'other', date: '', guests: '', consent: true,
      message: 'rate limit probe', privacy_version: 'draft-2026-12', items: [], website: 'probe', form_token: token } });
    if (r.status() === 429) limited = { attempt: i + 1, body: await r.json() };
  }
  check('limits: repeated submissions are rate limited even with forged forwarding headers', !!limited, 'no 429 within 25 attempts');
  if (limited) check('limits: the refusal reveals no customer data', !JSON.stringify(limited.body).includes('limit.') && limited.body.code === 'rate_limited', JSON.stringify(limited.body));
}

let desktopSub = null;
try {
  if (ONLY.includes('site')) { desktopSub = await siteJourney(false); await siteJourney(true); }
  if (ONLY.includes('failures') && desktopSub) await failureJourney(desktopSub.a);
  if (ONLY.includes('admin') && desktopSub) { await spamCheck(); await adminJourney(desktopSub); }
  if (ONLY.includes('catalogue')) await catalogueJourney();
  if (ONLY.includes('mobile')) await mobileChecks();
  if (ONLY.includes('ops')) await opsChecks();
  if (ONLY.includes('limits')) await rateLimitCheck(); // last: it uses up this client's submission allowance
} catch (e) {
  check('journey completed without an exception', false, e.stack || e.message);
}
step(7);
check('no page errors or console errors', errors.length === 0, errors.join(' | '));
await browser.close(); await api.dispose();

const failed = results.filter((r) => !r.ok);
const steps = Object.entries(STEPS).map(([n, title]) => {
  const rs = results.filter((r) => r.step === Number(n));
  const bad = rs.filter((r) => !r.ok);
  const status = !rs.length ? 'NOT RUN' : bad.length ? 'FAIL' : pending[n].length ? 'INCOMPLETE' : 'PASS';
  return { step: Number(n), title, status, passed: rs.length - bad.length, total: rs.length, failed: bad.map((r) => r.name), pending: pending[n] };
});
writeFileSync(`${OUT}/results.json`, JSON.stringify({ base: BASE, staging: STAGING, commit: health.commit || null, run: new Date().toISOString(),
  passed: results.length - failed.length, total: results.length, steps, results }, null, 2));
console.log(`\n${STAGING ? 'STAGING' : 'LOCAL'} acceptance at ${BASE} (commit ${health.commit || 'unknown'})`);
for (const s of steps) console.log(`  ${s.step}. ${s.title.padEnd(20)} ${s.status.padEnd(11)} ${s.passed}/${s.total}${s.pending.length ? '  pending: ' + s.pending.join('; ') : ''}`);
console.log(`\n${results.length - failed.length} / ${results.length} checks passed`);
process.exit(failed.length ? 1 : 0);
