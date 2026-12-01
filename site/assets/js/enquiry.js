/* The Event House — enquiry review + live submission.
   Success is only shown once the studio's server returns a reference for the stored enquiry.
   Retries reuse one Idempotency-Key, so a repeated click or a lost response never creates a duplicate. */
(function () {
  'use strict';
  var TEH = window.TEH, $ = TEH.$, esc = TEH.esc;
  var list = $('[data-sel-list]'), countEl = $('[data-sel-count]'), form = $('[data-enq-form]'), wrap = $('[data-enq-form-wrap]');
  var alertEl = $('[data-enq-alert]'), submitBtn = $('[data-enq-submit]');
  var API = ((window.TEH_API && window.TEH_API.base) || '').replace(/\/$/, '');
  var PRIVACY_VERSION = 'draft-2026-12'; // bump when the client approves final privacy wording
  var ATTEMPT_KEY = 'teh-enquiry-attempt';

  function render() { TEH.rerender(list, renderList, $('#sel-title')); }
  function renderList() {
    var items = TEH.basket.items(), n = TEH.basket.count();
    countEl.textContent = items.length ? n + (n === 1 ? ' piece' : ' pieces') + ' in your enquiry. Adjust quantities as needed.' : '';
    if (!items.length) {
      list.innerHTML = '<div class="enq__empty"><p>No pieces added yet. You can still send an enquiry about your event, or browse the collection first.</p><a class="link-arrow" href="collection.html">Browse the collection <svg class="arrow" viewBox="0 0 24 12" aria-hidden="true"><use href="#i-arrow"/></svg></a></div>';
      return;
    }
    list.innerHTML = items.map(function (i) {
      var p = TEH_FIND(i.id);
      return '<div class="line-item">' + TEH.thumb(p, 'sm') +
        '<div><span class="line-item__cat">' + esc(TEH.catLabel(p.cat)) + (i.note ? ' · ' + esc(i.note) : '') + '</span><p class="line-item__name">' + esc(p.name) + '</p>' +
        '<button type="button" class="line-item__remove" data-remove="' + p.id + '">Remove<span class="sr-only"> ' + esc(p.name) + '</span></button></div>' +
        '<div class="qty" role="group" aria-label="Quantity for ' + esc(p.name) + '"><button type="button" data-dec="' + p.id + '" aria-label="Decrease">−</button><output aria-live="polite">' + i.qty + '</output><button type="button" data-inc="' + p.id + '" aria-label="Increase">+</button></div></div>';
    }).join('');
  }
  TEH.basket.on(render);
  render();

  // prefill from the homepage bar / carousel / services links
  var q = new URL(location.href).searchParams;
  var P = TEH.pick, date = $('#f-date');
  if (P) date.min = P.iso(P.today()); // local date: toISOString() is UTC and can be a day out around midnight
  if (q.get('type') && $('#f-type option[value="' + q.get('type') + '"]')) $('#f-type').value = q.get('type');
  if (q.get('date') && (!P || P.parse(q.get('date')))) date.value = q.get('date');
  if (q.get('guests') && $('#f-guests option[value="' + q.get('guests') + '"]')) $('#f-guests').value = q.get('guests');
  if (q.get('service')) { var s = $('input[name=service][value="' + q.get('service') + '"]'); if (s) s.checked = true; }
  if (TEH.basket.items().some(function (i) { return TEH_FIND(i.id).cat === 'rentals'; })) { var r = $('input[name=service][value=rentals]'); if (r) r.checked = true; }
  // bespoke Occasion / Date / Guests / Language controls, built after the prefill so they show it
  if (P) P.enhance(form);
  // choosing a specific occasion keeps the broad occasion consistent (e.g. Birthday -> Private celebration)
  var BROAD = { wedding: 'wedding', engagement: 'private', birthday: 'private', anniversary: 'private', dinner: 'private',
    'baby-shower': 'private', mitzvah: 'private', corporate: 'corporate', gala: 'corporate', other: 'other' };
  $('#f-occasion').addEventListener('change', function () {
    var b = BROAD[this.value];
    if (b && $('#f-type').value !== b) { $('#f-type').value = b; if (P) P.sync(); }
  });

  /* ---------- validation ---------- */
  var FIELD = { name: '#f-name', email: '#f-email', phone: '#f-phone', consent: '[name=consent]' };
  function setErr(input, msg) {
    var f = input.closest('.field') || input.closest('.consent');
    var el = document.getElementById(input.getAttribute('aria-describedby'));
    if (f) f.classList.toggle('has-error', !!msg);
    input.setAttribute('aria-invalid', msg ? 'true' : 'false');
    if (el) el.textContent = msg || '';
  }
  function validate() {
    var ok = true, first = null;
    var name = $('#f-name'), email = $('#f-email'), phone = $('#f-phone'), consent = form.querySelector('[name=consent]');
    var checks = [
      [name, name.value.trim().length >= 2 ? '' : 'Please tell us your name.'],
      [email, /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.value.trim()) ? '' : 'Please enter a valid email address.'],
      [phone, !phone.value.trim() || /^[0-9+()./\s-]{5,40}$/.test(phone.value.trim()) ? '' : 'Please enter a valid telephone number, or leave it empty.'],
      [consent, consent.checked ? '' : 'Please confirm we may reply to you.']
    ];
    checks.forEach(function (c) { setErr(c[0], c[1]); if (c[1]) { ok = false; first = first || c[0]; } });
    if (first) first.focus();
    return ok;
  }
  form.querySelector('[name=consent]').addEventListener('change', function () { if (this.checked) setErr(this, ''); });
  ['#f-name', '#f-email', '#f-phone'].forEach(function (s) { $(s).addEventListener('blur', function () { if ($(s).getAttribute('aria-invalid') === 'true') validate(); }); });

  /* ---------- transport ---------- */
  var formToken = null;
  function fetchToken() {
    return fetch(API + '/api/public/enquiry-token', { credentials: 'omit', cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('token ' + r.status); return r.json(); })
      .then(function (d) { formToken = d.token; return d.token; });
  }
  fetchToken().catch(function () { /* retried on submit; an unreachable server is reported then */ });

  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var b = new Uint8Array(16); window.crypto.getRandomValues(b);
    b[6] = (b[6] & 15) | 64; b[8] = (b[8] & 63) | 128;
    var h = Array.prototype.map.call(b, function (x) { return (x + 256).toString(16).slice(1); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }
  var memKey = null;
  function attemptKey(fresh) {
    var k = null;
    try { k = fresh ? null : sessionStorage.getItem(ATTEMPT_KEY); } catch (e) { k = fresh ? null : memKey; }
    if (!k) { k = uuid(); try { sessionStorage.setItem(ATTEMPT_KEY, k); } catch (e) { /* storage unavailable: keep in memory */ } }
    memKey = k;
    return k;
  }
  function clearAttempt() { memKey = null; try { sessionStorage.removeItem(ATTEMPT_KEY); } catch (e) { /* ignore */ } }

  function payload() {
    var data = new FormData(form);
    return {
      name: data.get('name'), email: data.get('email'), phone: data.get('phone'),
      type: data.get('type'), occasion: data.get('occasion') || '', date: data.get('date') || '', guests: data.get('guests'),
      place: data.get('place'), services: data.getAll('service'), lang: data.get('lang'), message: data.get('message'),
      consent: !!form.querySelector('[name=consent]').checked, privacy_version: PRIVACY_VERSION,
      website: data.get('website') || '', form_token: formToken,
      items: TEH.basket.items().map(function (i) { var p = TEH_FIND(i.id); return { id: i.id, qty: i.qty, name: p.name, cat: p.cat, note: i.note || '' }; })
    };
  }

  function post(body, key) {
    var ctrl = window.AbortController ? new AbortController() : null;
    var timer = ctrl && setTimeout(function () { ctrl.abort(); }, 20000);
    return fetch(API + '/api/public/enquiries', {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify(body), signal: ctrl ? ctrl.signal : undefined
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      return res.json().catch(function () { return {}; }).then(function (d) { return { status: res.status, data: d }; });
    }, function (err) { if (timer) clearTimeout(timer); throw err; });
  }

  // One logical submission: refreshes an expired form token or a conflicting key once, never more.
  function send(body) {
    var key = attemptKey(false), retried = false;
    function go() {
      var ready = body.form_token ? Promise.resolve() : fetchToken().then(function (t) { body.form_token = t; },
        function (err) { err.notSent = true; throw err; }); // nothing was posted yet
      return ready
        .then(function () { return post(body, key); })
        .then(function (r) {
          if (retried) return r;
          if (r.status === 400 && r.data.code === 'token') { retried = true; body.form_token = null; return go(); }
          if (r.status === 409 && r.data.code === 'idempotency_conflict') { retried = true; key = attemptKey(true); return go(); }
          return r;
        });
    }
    return go();
  }

  /* ---------- UI states ---------- */
  function busy(on) {
    submitBtn.disabled = on;
    submitBtn.setAttribute('aria-busy', on ? 'true' : 'false');
    TEH.setBtnText(submitBtn, on ? 'Sending…' : 'Send enquiry');
  }
  function showAlert(title, text) {
    alertEl.innerHTML = '<strong>' + esc(title) + '</strong>' + (text ? '<p>' + esc(text) + '</p>' : '');
    alertEl.hidden = false;
    TEH.scrollTo(alertEl, { offset: -160 });
  }
  function hideAlert() { alertEl.hidden = true; alertEl.textContent = ''; }

  function showErrors(errors) {
    var first = null, other = [];
    Object.keys(errors).forEach(function (k) {
      var el = FIELD[k] && form.querySelector(FIELD[k]);
      if (el) { setErr(el, errors[k]); first = first || el; } else other.push(errors[k]);
    });
    if (other.length || !first) showAlert('Please check your enquiry.', other.join(' ') || 'Some details could not be accepted.');
    if (first) first.focus();
  }

  function success(d, body, items) {
    var label = function (sel) { var o = form.querySelector(sel); return o.options[o.selectedIndex].text; };
    var when = body.date ? (P && P.parse(body.date) ? P.long(P.parse(body.date)) : body.date) : 'To be decided';
    var services = body.services.map(function (v) { var i = form.querySelector('input[name=service][value="' + v + '"]'); return i ? i.nextElementSibling.textContent : v; });
    wrap.innerHTML = '<div class="enq__done" tabindex="-1" role="status">' +
      '<span class="overline overline--spaced">Enquiry received</span>' +
      '<h2 class="ptitle">Thank you, ' + esc(String(body.name).trim().split(/\s+/)[0]) + '</h2>' +
      '<p class="lead">The studio has received your enquiry and will reply personally to ' + esc(String(body.email).trim()) + '.</p>' +
      '<dl><dt>Reference</dt><dd class="enq__ref" data-enq-reference>' + esc(d.reference) + '</dd>' +
      '<dt>Occasion</dt><dd>' + esc(label('#f-type')) + (body.occasion ? ' · ' + esc(label('#f-occasion')) : '') + '</dd>' +
      '<dt>Date</dt><dd>' + esc(when) + '</dd>' +
      '<dt>Guests</dt><dd>' + esc(label('#f-guests')) + '</dd>' +
      '<dt>Services</dt><dd>' + esc(services.length ? services.join(', ') : 'Not specified') + '</dd>' +
      '<dt>Pieces</dt><dd>' + (items.length ? items.map(function (i) { return esc(i.name) + ' × ' + i.qty; }).join('<br>') : 'None selected') + '</dd></dl>' +
      '<p class="note">This is an enquiry, not a booking or a purchase: availability and prices are confirmed in your personal proposal. Please keep your reference for any questions.</p>' +
      '<div style="display:flex;gap:1.2rem;flex-wrap:wrap"><a class="btn btn--primary" href="enquiry.html">Start a new enquiry</a><a class="btn" href="index.html">Back to home</a></div></div>';
    countEl.textContent = items.length ? 'Sent with your enquiry ' + d.reference + '.' : '';
    list.innerHTML = items.length ? '<div class="enq__empty"><p>' + items.map(function (i) { return esc(i.name) + ' × ' + i.qty; }).join('<br>') + '</p></div>' : '';
    var done = $('.enq__done', wrap);
    done.focus();
    TEH.scrollTo(done, { offset: -120 });
  }

  var sending = false;
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (sending) return;
    hideAlert();
    if (!validate()) return;
    sending = true; busy(true);
    var body = payload(), items = body.items;
    send(body).then(function (r) {
      if ((r.status === 201 || r.status === 200) && r.data.ok && r.data.reference) {
        clearAttempt();
        TEH.basket.clear();   // only once the studio holds a copy of the selection
        success(r.data, body, items);
        return;
      }
      if (r.status === 422 && r.data.errors) { showErrors(r.data.errors); return; }
      var msg = {
        429: ['Please wait a few minutes.', r.data.detail],
        503: ['Online enquiries are paused at the moment.', 'Your details are still here. Please try again a little later.'],
        403: ['This enquiry could not be accepted from this page.', 'Please reload the page and try again.'],
        413: ['Your enquiry is too long.', 'Please shorten your message and try again.']
      }[r.status] || ['Your enquiry has not been sent.', 'Something went wrong on our side. Your details are still here: please try again.'];
      showAlert(msg[0], msg[1]);
    }).catch(function (err) {
      if (err && err.notSent) {
        showAlert('Your enquiry has not been sent.', 'We could not reach the studio just now. Your details are still here: please check your connection and try again.');
        return;
      }
      showAlert('We could not confirm that your enquiry was received.',
        'Please check your connection and press “Send enquiry” again. If the first attempt did arrive, it will not be sent twice.');
    }).then(function () {
      sending = false;
      if (document.contains(submitBtn)) busy(false);
    });
  });
})();
