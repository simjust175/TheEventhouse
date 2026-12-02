// Exports the website's built-in (placeholder) catalogue from site/assets/js/products.js to
// server/seed/site-catalogue.json, which the admin's "Import website listings" action reads.
// Run after editing products.js:  node tools/export-catalogue-seed.mjs   (--check fails if the seed is stale)
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';

const src = fs.readFileSync(path.resolve('site/assets/js/products.js'), 'utf8');
const ctx = { window: {} };
vm.runInNewContext(src, ctx);
const seed = {
  note: 'Generated from site/assets/js/products.js by tools/export-catalogue-seed.mjs. Placeholder listings: replace with client-approved records.',
  categories: ctx.window.TEH_CATEGORIES,
  products: ctx.window.TEH_PRODUCTS
};
const out = path.resolve('server/seed/site-catalogue.json');
const json = JSON.stringify(seed, null, 2) + '\n';
if (process.argv.includes('--check')) {
  const cur = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replace(/\r\n/g, '\n') : '';
  if (cur !== json) { console.error('server/seed/site-catalogue.json is out of date: run node tools/export-catalogue-seed.mjs'); process.exit(1); }
  console.log('catalogue seed up to date (' + seed.products.length + ' listings)');
} else {
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, json);
  console.log('wrote', path.relative(process.cwd(), out), '(' + seed.products.length + ' listings)');
}
