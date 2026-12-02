/* The Event House — interactive private studio admin. Framework-free and self-contained. */
(() => {
  'use strict';
  const ICONS = {
    home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-6v-7h-4v7H4a1 1 0 0 1-1-1z"/>',
    mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 7 9-7"/>',
    file:'<path d="M6 2h8l5 5v15H6z"/><path d="M14 2v6h5M9 13h7M9 17h7"/>',
    calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 2v6M17 2v6M3 10h18"/>',
    boxes:'<path d="m12 2 5 3-5 3-5-3 5-3Zm-5 3v6l5 3 5-3V5M7 11l-5 3 5 3 5-3M2 14v6l5 3 5-3v-6M17 11l5 3-5 3-5-3m0 0v6l5 3 5-3v-6"/>',
    grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 16-5-5L5 21"/>',
    panel:'<path d="M4 3h16v18H4zM8 8h8M8 12h6M8 16h5"/>',
    users:'<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M18 9a3 3 0 1 0-1-6M19 20v-2a5 5 0 0 0-3-4.6"/>',
    chart:'<path d="M4 20V14h4v6M10 20V9h4v11M16 20V4h4v16M2 20h20"/>',
    settings:'<circle cx="12" cy="12" r="3"/><path d="m9 2-.6 2.4-2 .9-2.2-1.1-2 3.5L4 9.3v5.4l-1.8 1.6 2 3.5 2.2-1.1 2 .9L9 22h6l.6-2.4 2-.9 2.2 1.1 2-3.5-1.8-1.6V9.3l1.8-1.6-2-3.5-2.2 1.1-2-.9L15 2z"/>',
    search:'<circle cx="11" cy="11" r="7"/><path d="m16 16 5 5"/>',
    bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 9h18c0-1-3-2-3-9M10 21h4"/>',
    plus:'<path d="M12 3v18M3 12h18"/>',
    chevronDown:'<path d="m6 9 6 6 6-6"/>',
    arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
    back:'<path d="M20 12H4m6 6-6-6 6-6"/>',
    pin:'<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',
    check:'<path d="m4 12 5 5 11-11"/>',
    clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>',
    more:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    box:'<path d="m12 2 9 5-9 5-9-5 9-5ZM3 7v10l9 5 9-5V7M12 12v10"/>',
    upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 16v5h16v-5"/>',
    pencil:'<path d="m4 20 4.5-1 11-11-3.5-3.5-11 11L4 20ZM14 6l3.5 3.5"/>',
    menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
    x:'<path d="M5 5l14 14M19 5 5 19"/>',
    logout:'<path d="M10 4H4v16h6M14 8l4 4-4 4M8 12h10"/>',
    filter:'<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    trash:'<path d="M4 7h16M10 3h4M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
    download:'<path d="M12 3v13m-5-5 5 5 5-5M4 18v3h16v-3"/>',
    left:'<path d="m15 5-7 7 7 7"/>',
    right:'<path d="m9 5 7 7-7 7"/>',
    eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    warning:'<path d="m12 3 10 18H2L12 3ZM12 9v5m0 4h.01"/>',
    lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    plusSquare:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M12 7v10M7 12h10"/>',
    note:'<path d="M5 3h14v18H5zM8 8h8M8 12h8M8 16h5"/>',
    leaf:'<path d="M20 4C9 4 4 9 4 16a4 4 0 0 0 4 4c7 0 12-5 12-16ZM4 20c4-8 8-10 12-12"/>',
    spark:'<path d="m12 2 1.8 6.2L20 10l-6.2 1.8L12 18l-1.8-6.2L4 10l6.2-1.8L12 2ZM19 17l.8 2.2L22 20l-2.2.8L19 23l-.8-2.2L16 20l2.2-.8L19 17Z"/>'
  };
  const I=(name,size=20)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICONS[name]||ICONS[name.replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]||ICONS.file}</svg>`;
  const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const $=s=>document.querySelector(s);
  const money=n=>'CHF '+(Number(n||0)/100).toLocaleString('en-CH',{minimumFractionDigits:2,maximumFractionDigits:2});
  const currencyInput=n=>(Number(n||0)/100).toFixed(2);
  const dayFmt=s=>{if(!s)return '—'; const a=s.length>10?new Date(s):new Date(s.slice(0,10)+'T12:00:00');return a.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'});};
  const rel=s=>{if(!s)return '—';const d=(Date.now()-new Date(s).getTime())/60000;if(d<1)return 'just now';if(d<60)return `${Math.max(1,Math.floor(d))} min ago`;if(d<1440)return `${Math.floor(d/60)} hr ago`;return dayFmt(s);};
  const monthDate=s=>{const d=new Date((s||'').slice(0,10)+'T12:00:00');return {mon:d.toLocaleDateString('en-GB',{month:'short'}),day:String(d.getDate()).padStart(2,'0')};};
  const statusName=s=>({'new':'New','reviewing':'In Progress','quoted':'Quoted','accepted':'Accepted','declined':'Declined','closed':'Closed',
     'confirmed':'Confirmed','preparing':'In Preparation','completed':'Completed','cancelled':'Cancelled','draft':'Draft',
     'sent':'Sent','published':'Published','active':'Active','archived':'Archived','requested':'Requested','held':'On Hold'}[s]||s||'—');
  const badge=s=>`<span class="status status-${E(s||'draft')}">${s==='confirmed'||s==='accepted'?I('check',14):s==='preparing'?I('clock',14):''}${E(statusName(s))}</span>`;
  const state={csrf:null,user:null,demo:false,route:'dashboard',overview:null,cache:{},activeModal:null,activeDrawer:null,activePopover:null,focusRestore:null,
    filters:{}, eventMonth:new Date().getMonth(),eventYear:new Date().getFullYear(),eventView:'list',quoteLines:[{description:'',quantity:1,unit_price_cents:0}],notifications:0};
  const nav=[['dashboard','Dashboard','home'],['enquiries','Enquiries','mail'],['quotes','Quotes','file'],['events','Events','calendar'],['inventory','Inventory & Rentals','boxes'],['collections','Collections','grid'],['media','Media Library','image'],['content','Website Content','panel'],['contacts','Contacts','users'],['reports','Reports','chart'],['settings','Settings','settings']];
  const labels={dashboard:'Your Events at a Glance',enquiries:'Enquiries',quotes:'Quotations',events:'Events & Calendar',inventory:'Inventory & Rentals',collections:'Collections',media:'Media Library',content:'Website Content',contacts:'Contacts',reports:'Reports',settings:'Settings'};
  const subtitles={enquiries:'Every conversation, beautifully organised.',quotes:'Curate and manage proposals with confidence.',events:'Your upcoming occasions, all in one place.',inventory:'Your collection, availability and bookings.',collections:'Curate the pieces that define your aesthetic.',media:'A considered library of images.',content:'Carefully edit the stories your website tells.',contacts:'The people behind every occasion.',reports:'A clear view of studio activity.',settings:'Your studio identity and preferences.'};
  async function api(path,opts={}){
    const headers={'Accept':'application/json',...(opts.body&&!(opts.body instanceof FormData)?{'Content-Type':'application/json'}:{}),...(state.csrf?{'x-csrf-token':state.csrf}:{}),...(opts.headers||{})};
    let res;try{res=await fetch('/api'+path,{credentials:'same-origin',...opts,headers});}catch(e){throw Error('Cannot reach the admin server. Check your connection.')}
    let data={};try{data=await res.json()}catch{}
    if(!res.ok){if(res.status===401&&state.user){state.user=null;showLogin();}throw Error(typeof data.detail==='string'?data.detail:`Request failed (${res.status})`)}
    return data;
  }
  let toastTimeout;
  function toast(message,type='success'){
    const el=$('#toast');el.textContent=message;el.style.background=type==='error'?'#913e35':'#30241a';el.hidden=false;clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>{el.hidden=true;},4000);
  }
  function svgIcons(root=document){root.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML=I(el.dataset.icon);});}
  function showLogin(){state.user=null;$('#shell').hidden=true;$('#loginView').hidden=false;$('#loginError').textContent='';}
  async function restore(){
    svgIcons();
    try{state.user=await api('/auth/me');state.csrf=state.user.csrf;$('#shell').hidden=false;$('#loginView').hidden=true;await navigate();}
    catch(e){showLogin();}
  }
  $('#loginForm').addEventListener('submit',async e=>{
    e.preventDefault();const form=e.currentTarget;const btn=form.querySelector('button');btn.disabled=true;$('#loginError').textContent='';
    try{const d=await api('/auth/login',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(form)))});state.user=d;state.csrf=d.csrf;
      $('#shell').hidden=false;$('#loginView').hidden=true;await navigate();}
    catch(err){$('#loginError').textContent=err.message;}finally{btn.disabled=false;}
  });
  function routeFromHash(){return (location.hash.replace(/^#\/?/,'').split('?')[0]||'dashboard').split('/')[0];}
  function setPageTitle(route){$('#pageTitle').textContent=labels[route]||'Your Events at a Glance';$('#eyebrow').textContent=route==='dashboard'?'WELCOME BACK':'THE EVENT HOUSE · STUDIO';
    $('#pageSubtitle').hidden=route==='dashboard';$('#pageSubtitle').textContent=subtitles[route]||'';}
  function setNav(){
    $('#sideNav').innerHTML=nav.map(([slug,title,icon],i)=>`${i===7||i===8?'<div class="nav-divider" aria-hidden="true"></div>':''}<a class="nav-link ${slug===state.route?'active':''}" href="#/${slug}" ${slug===state.route?'aria-current="page"':''}>${I(icon)}<span>${E(title)}</span>${slug==='enquiries'&&state.notifications?`<span class="nav-counter">${state.notifications}</span>`:''}</a>`).join('');
  }
  async function navigate(){if(!state.user)return;
    const r=routeFromHash();state.route=labels[r]?r:'dashboard';setPageTitle(state.route);
    $('#shell').classList.remove('nav-open');closePopover();setNav();$('#pageContent').innerHTML='<div class="loading-state"><span class="spinner"></span> Loading workspace…</div>';
    try{
      if(state.route==='dashboard'){await renderDashboard();return}
      if(state.route==='quotes'){await renderQuotes();return}
      if(state.route==='events'){await renderEvents();return}
      if(state.route==='media'){await renderMedia();return}
      if(state.route==='content'){await renderContent();return}
      if(state.route==='reports'){await renderReports();return}
      if(state.route==='settings'){await renderSettings();return}
      if(state.route==='collections'){await renderCollections();return}
      await renderList(state.route);
    }catch(err){$('#pageContent').innerHTML=`<div class="surface empty">${I('warning')}<h3>Something needs attention</h3><p>${E(err.message)}</p><button class="button button-quiet" data-action="refresh">Try again</button></div>`}
  }
  window.addEventListener('hashchange',navigate);
  function sparkChart(values,index){let a=values?.length?values:[0,0,0,0,0,0,0,0];let max=Math.max(1,...a),min=Math.min(...a),v=a.map((t,i)=>({x:i*36,y:30-(t/max)*25}));
    const d='M '+v.map((p,i)=>`${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' L '),area=`${d} L ${v[v.length-1].x} 35 L 0 35 Z`;
    return `<svg class="kpi-spark" viewBox="0 0 252 39" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="spark${index}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#d7a46a" stop-opacity=".32"/><stop offset="1" stop-color="#d7a46a" stop-opacity=".01"/></linearGradient></defs><path fill="url(#spark${index})" d="${area}"/><path class="spark-line" d="${d}"/><circle cx="${v[v.length-1].x}" cy="${v[v.length-1].y}" r="2.2" fill="#d6a261" stroke="none"/></svg>`;
  }
  function KPI(m,i){let icons=['mail','file','calendar','boxes'];let link=['enquiries','quotes','events','inventory'][i];const trend=m.trend===null?`<strong class="none">—</strong>`:`<strong class="${m.trend<0?'down':''}">${m.trend>=0?'↑':'↓'} ${Math.abs(m.trend)}%</strong>`;
    return `<button type="button" class="kpi" data-action="nav" data-route="${link}" aria-label="View ${E(m.label)}"><div class="kpi-top"><span class="kpi-icon">${I(icons[i])}</span><span class="kpi-label">${E(m.label)}</span></div><div class="kpi-mid"><span class="kpi-value">${m.value}</span><span class="kpi-trend">${trend}<small>${m.previous===null?'Current records':'vs. last 30 days'}</small></span></div>${sparkChart(m.spark,i)}</button>`;
  }
  function eventThumb(x){let src=x.image||'/admin/assets/event-wedding.webp';return src.startsWith('/admin/assets/')?src:'/admin/assets/event-wedding.webp';}
  function eventRow(e){const d=monthDate(e.event_date);return `<div class="event-item" tabindex="0" role="button" data-action="detail" data-entity="events" data-id="${e.id}"><div class="date-chip"><span class="month">${E(d.mon)}</span><span class="day">${d.day}</span></div><img class="event-thumb" src="${E(eventThumb(e))}" alt=""><div class="event-copy"><div class="event-title">${E(e.title)}</div><div class="event-place">${I('pin',15)}${E(e.city||'Location to confirm')}</div></div>${badge(e.status)}<button class="row-more" type="button" aria-label="Event actions" data-action="rowmenu" data-entity="events" data-id="${e.id}">${I('more')}</button></div>`}
  function inquiryRow(x){let initials=x.name.split(/\s+/).map(t=>t[0]).slice(0,2).join('').toUpperCase();return `<div class="enquiry-item" tabindex="0" role="button" data-action="detail" data-entity="enquiries" data-id="${x.id}"><span class="avatar">${E(initials)}</span><span class="person-name">${E(x.name)}</span><span class="event-kind">${E(x.event_type)}</span><span class="enquiry-time">${E(rel(x.created_at))}</span>${badge(x.status)}</div>`}
  async function renderDashboard(){const d=await api('/overview');state.overview=d;state.demo=d.demo;state.notifications=d.new_count;$('#demoMark').hidden=!d.demo;setNav();$('#notificationDot').hidden=!d.new_count;
    const ev=d.events.slice(0,3);const en=d.enquiries.slice(0,3);
    $('#pageContent').innerHTML=`<section class="kpi-grid" aria-label="Studio metrics">${d.metrics.map(KPI).join('')}</section>
      <section class="section-grid"><div class="surface events-surface"><div class="section-head"><h2>Upcoming Events</h2><button class="text-link" data-action="nav" data-route="events">View Calendar ${I('arrow')}</button></div>${ev.length?ev.map(eventRow).join(''):emptySmall('No upcoming events yet','Add your first event','events')}</div>
      <div class="collection-feature"><div class="collection-inner"><span class="deco-line" aria-hidden="true"></span><h2>Collections</h2><p>Manage your décor, floral styles and event collections.</p><button class="button" data-action="nav" data-route="collections">View Collections ${I('arrow')}</button></div></div></section>
      <section class="bottom-grid"><div class="surface recent-surface"><div class="section-head"><h2>Recent Enquiries</h2><button class="text-link" data-action="nav" data-route="enquiries">View All ${I('arrow')}</button></div>${en.length?en.map(inquiryRow).join(''):emptySmall('No enquiries yet','Your first enquiries will appear here','enquiries')}</div>
      <div class="surface quick-surface"><div class="section-head"><h2>Quick Actions</h2></div><div class="quick-grid">${[['New Quote','plus','quotes'],['Add Event','calendar','events'],['Add Rental Item','box','inventory'],['Upload Media','image','media'],['Edit Website','file','content']].map(([label,icon,target])=>`<button class="quick-tile" data-action="${target==='content'?'nav':'create'}" data-entity="${target}" data-route="${target}">${I(icon)}<span>${E(label)}</span></button>`).join('')}</div></div></section>`;
  }
  function emptySmall(title,sub,entity){return `<div class="empty" style="padding:25px 12px"><h3>${E(title)}</h3><p>${E(sub)}</p><button class="button button-quiet" data-action="create" data-entity="${entity}">Add ${E(entity.slice(0,-1))}</button></div>`}
  function emptyState(title,sub,entity){return `<div class="surface empty">${I('spark',30)}<h3>${E(title)}</h3><p>${E(sub)}</p>${entity?`<button class="button button-primary" data-action="create" data-entity="${entity}">${I('plus')} Create ${E(entity.slice(0,-1))}</button>`:''}</div>`}
  const configs={
   enquiries:{button:'New Enquiry',columns:['Reference','Customer','Occasion','Event Date','Pieces','Status','Received'],status:['new','reviewing','quoted','accepted','declined','closed','__quarantine']},
   contacts:{button:'Add Contact',columns:['Contact','Email','Phone','Organisation','Added'],status:[]},
   inventory:{button:'Add Rental Item',columns:['Item','Website ID','Category','Owned','Rental Price','Website','Status'],status:['active','archived']}
  };
  function listCols(entity,x){if(entity==='enquiries')return [E(x.reference||'#'+x.id),E(x.name),E(x.event_type||'—')+(x.occasion?`<small class="quiet" style="display:block;margin:0">${E(x.occasion)}</small>`:''),dayFmt(x.event_date),x.item_pieces?`${x.item_pieces} <small class="quiet" style="margin:0">(${x.item_lines} item${x.item_lines>1?'s':''})</small>`:'—',badge(x.status),rel(x.created_at)];
    if(entity==='contacts')return [E(x.name),E(x.email||'—'),E(x.phone||'—'),E(x.company||'—'),dayFmt(x.created_at)];
    return [E(x.name),E(x.public_id||'—'),E(catLabel(x.web_category)||x.category||'—'),x.made_to_order?'<small class="quiet" style="margin:0">Made to order</small>':E(x.quantity_owned),money(x.price_cents),readinessCell(x),badge(x.status)];}
  function readinessCell(x){const r=(state.readiness||{})[x.id];if(!r)return '<span class="quiet" style="margin:0">—</span>';
    if(r.state==='placeholder')return '<span class="tag" title="Design sample from the prototype: never published">Placeholder</span>';
    if(r.state==='incomplete')return `<span class="tag warn">Incomplete</span><small class="quiet" style="display:block;margin:2px 0 0">Needs ${E(r.missing.join(', '))}</small>`;
    return r.on_website?'<span class="tag ok">Ready · on website</span>':'<span class="tag">Ready · hidden</span>';}
  const WEB_CATS={decor:'Décor',florals:'Florals',balloons:'Balloons',tableware:'Tableware',candles:'Candles & lighting',rentals:'Rentals',paper:'Personalised items'};
  const catLabel=id=>WEB_CATS[id]||'';
  async function renderList(entity){const cfg=configs[entity];const filter=state.filters[entity]||{q:'',status:''};const quarantine=entity==='enquiries'&&filter.status==='__quarantine';let qs=new URLSearchParams({q:filter.q,status:quarantine?'':filter.status,limit:250,...(quarantine?{quarantined:1}:{})});const [d,cat]=await Promise.all([api('/records/'+entity+'?'+qs),entity==='inventory'?api('/catalogue/status'):null]);if(cat)state.readiness=cat.readiness;
    const tool=`<div class="view-top"><div class="view-tools"><label class="field-search">${I('search')}<input type="search" class="list-search" data-entity="${entity}" placeholder="Search ${entity}..." value="${E(filter.q)}"></label>${cfg.status.length?`<select class="select-filter" data-filter-entity="${entity}" aria-label="Filter by status"><option value="">All statuses</option>${cfg.status.map(s=>`<option value="${s}" ${filter.status===s?'selected':''}>${s==='__quarantine'?'Suspected spam (held)':statusName(s)}</option>`).join('')}</select>`:''}</div><button class="button button-primary" data-action="create" data-entity="${entity}">${I('plus')}${E(cfg.button)}</button></div>${cat?catalogueBar(cat,d.items):''}${quarantine?`<div class="note warning" style="margin-bottom:16px">${I('warning')} These website submissions tripped an anti-spam check and are held out of your enquiry list and counts. Open one to release it if it is genuine.</div>`:''}`;
    const table=d.items.length?`<div class="surface data-surface"><table class="data-table"><thead><tr>${cfg.columns.map(s=>`<th>${E(s)}</th>`).join('')}<th></th></tr></thead><tbody>${d.items.map(x=>`<tr data-action="detail" data-entity="${entity}" data-id="${x.id}" tabindex="0">${listCols(entity,x).map((v,i)=>`<td class="${i===0?'td-primary':''}">${v}</td>`).join('')}<td><button class="row-more" aria-label="More options" data-action="rowmenu" data-entity="${entity}" data-id="${x.id}">${I('more')}</button></td></tr>`).join('')}</tbody></table></div>`:emptyState('Nothing here yet','Your records will appear here as you add them.',entity);
    $('#pageContent').innerHTML=tool+table;
  }
  function catalogueBar(st,items){const live=st.live;const hasWeb=items.some(x=>x.public_id);
    const plural=(n,w)=>n+' '+w+(n===1?'':'s');
    const issues=[plural(st.ready_count,'piece')+' ready to publish',st.unpublished_changes?'changes not yet published':'',st.placeholder_count?plural(st.placeholder_count,'placeholder')+' (never published)':'',st.incomplete_count?plural(st.incomplete_count,'incomplete item')+' (missing stock, price, photo or details)':'',st.excluded.length?plural(st.excluded.length,'item')+' marked for the website but withheld':''].filter(Boolean).join(' · ');
    const versions=st.publications.length?`<label class="quiet" style="margin:0">Live version <select data-action-change="catalogueLive" aria-label="Live website catalogue version"><option value="0" ${live?'':'selected'}>Built-in preview listings</option>${st.publications.map(p=>`<option value="${p.version}" ${live&&live.version===p.version?'selected':''}>v${p.version} · ${p.item_count} items · ${dayFmt(p.published_at)}</option>`).join('')}</select></label>`:'';
    return `<div class="surface catalogue-bar"><div><span class="eyebrow">WEBSITE CATALOGUE</span><strong>${live?`Live on the website: version ${live.version}, ${live.showing} piece${live.showing===1?'':'s'} in stock`:'The website shows its built-in preview listings (placeholders)'}</strong><p class="quiet">${E(issues)}</p></div><div class="view-tools">${!hasWeb&&st.seed_available?`<button class="button button-quiet" data-action="importSite">${I('download')} Import website listings</button>`:''}${versions}<button class="button button-primary" data-action="publishCatalogue" ${st.ready_count?'':'disabled'}>${I('upload')} Publish to website</button></div></div>`;}
  async function renderQuotes(){const filter=state.filters.quotes||{q:'',status:''};const d=await api('/quotes?'+new URLSearchParams(filter));
    $('#pageContent').innerHTML=`<div class="view-top"><div class="view-tools"><label class="field-search">${I('search')}<input type="search" class="list-search" data-entity="quotes" placeholder="Search quotes..." value="${E(filter.q)}"></label><select class="select-filter" data-filter-entity="quotes"><option value="">All statuses</option>${['draft','sent','accepted','declined','expired'].map(s=>`<option value="${s}" ${filter.status===s?'selected':''}>${statusName(s)}</option>`).join('')}</select></div><button class="button button-primary" data-action="create" data-entity="quotes">${I('plus')}New Quote</button></div>
    ${d.items.length?`<div class="surface data-surface"><table class="data-table"><thead><tr><th>Reference</th><th>Client</th><th>Created</th><th>Value</th><th>Status</th><th></th></tr></thead><tbody>${d.items.map(x=>`<tr data-action="detail" data-entity="quotes" data-id="${x.id}"><td class="td-primary">${E(x.ref)}</td><td>${E(x.contact_name||'Unassigned')}</td><td>${dayFmt(x.created_at)}</td><td>${money(x.total_cents)}</td><td>${badge(x.status)}</td><td><button class="row-more" data-action="rowmenu" data-entity="quotes" data-id="${x.id}">${I('more')}</button></td></tr>`).join('')}</tbody></table></div>`:emptyState('No quotations yet','Create a detailed proposal for your next event.','quotes')}
    <div class="note" style="margin-top:18px">Email delivery is not connected. Download the quotation PDF and send it manually; only mark it as sent after delivery.</div>`;
  }
  function calendarMarkup(items){const month=state.eventMonth,year=state.eventYear;let first=new Date(year,month,1),last=new Date(year,month+1,0).getDate();let offset=(first.getDay()+6)%7;
    let cells=[];for(let i=0;i<42;i++){let day=i-offset+1,cur=new Date(year,month,day),iso=[cur.getFullYear(),String(cur.getMonth()+1).padStart(2,'0'),String(cur.getDate()).padStart(2,'0')].join('-'),ev=items.filter(x=>x.event_date===iso);let outside=cur.getMonth()!==month;let today=iso===`${new Date().getFullYear()}-${String(new Date().getMonth()+1).padStart(2,'0')}-${String(new Date().getDate()).padStart(2,'0')}`;
      cells.push(`<div class="calendar-day ${outside?'outside':''} ${today?'today':''}"><b>${cur.getDate()}</b>${ev.map(x=>`<button class="calendar-event" data-action="detail" data-entity="events" data-id="${x.id}" title="${E(x.title)}">${E(x.title)}</button>`).join('')}</div>`)}
    return `<div class="surface" style="padding:22px"><div class="calendar-controls"><div class="view-tools"><button class="icon-button" data-action="calendarMove" data-delta="-1" aria-label="Previous month">${I('left')}</button><button class="icon-button" data-action="calendarMove" data-delta="1" aria-label="Next month">${I('right')}</button><h2>${first.toLocaleDateString('en-GB',{month:'long',year:'numeric'})}</h2></div><button class="button button-quiet" data-action="calendarToday">Today</button></div><div class="calendar-grid">${['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(x=>`<div class="calendar-weekday">${x}</div>`).join('')}${cells.join('')}</div></div>`;
  }
  async function renderEvents(){const d=await api('/records/events?limit=250');let data=d.items;
    $('#pageContent').innerHTML=`<div class="view-top"><div class="view-tools"><button class="button ${state.eventView==='list'?'button-primary':'button-quiet'}" data-action="eventView" data-view="list">List</button><button class="button ${state.eventView==='calendar'?'button-primary':'button-quiet'}" data-action="eventView" data-view="calendar">Calendar</button></div><button class="button button-primary" data-action="create" data-entity="events">${I('plus')}Add Event</button></div>
      ${state.eventView==='calendar'?calendarMarkup(data):data.length?`<div class="surface data-surface"><table class="data-table"><thead><tr><th>Event</th><th>Date</th><th>City</th><th>Type</th><th>Status</th><th></th></tr></thead><tbody>${data.map(x=>`<tr data-action="detail" data-entity="events" data-id="${x.id}"><td class="td-primary">${E(x.title)}</td><td>${dayFmt(x.event_date)}</td><td>${E(x.city||'—')}</td><td>${E(x.category)}</td><td>${badge(x.status)}</td><td><button class="row-more" data-action="rowmenu" data-entity="events" data-id="${x.id}">${I('more')}</button></td></tr>`).join('')}</tbody></table></div>`:emptyState('A calendar ready for moments','Add an event to begin planning.','events')}`;
  }
  async function renderCollections(){const [d,inv]=await Promise.all([api('/records/collections'),api('/records/inventory')]);state.cache.inventory=inv.items;
    $('#pageContent').innerHTML=`<div class="view-top"><div class="view-tools"><span class="quiet">${d.items.length} curated collection${d.items.length!==1?'s':''}</span></div><button class="button button-primary" data-action="create" data-entity="collections">${I('plus')}New Collection</button></div>
     ${d.items.length?`<div class="module-tiles">${d.items.map(x=>`<article class="surface module-tile">${(x.cover?.startsWith('/admin/assets/')||x.cover?.startsWith('/api/media/'))?`<img class="tile-image" src="${E(x.cover)}" alt="">`:`<div class="tile-thumb-placeholder">${I('leaf')}</div>`}<h3>${E(x.title)}</h3><p>${E(x.description||'Curate a selection of your finest pieces.')}</p><div class="tile-bottom">${badge(x.status)}<button class="button button-quiet" data-action="edit" data-entity="collections" data-id="${x.id}" style="margin-left:auto">Edit ${I('arrow')}</button></div></article>`).join('')}</div>`:emptyState('Start your first collection','Curate collections that make the studio recognisable.','collections')}`;
  }
  async function renderMedia(){const d=await api('/media');$('#pageContent').innerHTML=`<div class="view-top"><span class="quiet">Images and hosted video references for your studio.</span><div class="view-tools"><button class="button button-quiet" data-action="create" data-entity="mediaVideo">${I('plus')} Add Video URL</button><button class="button button-primary" data-action="create" data-entity="media">${I('upload')} Upload Image</button></div></div>
    ${d.items.length?`<div class="media-grid">${d.items.map(x=>`<div class="media-tile">${x.type==='video'?`<div class="tile-thumb-placeholder">${I('eye')}</div>`:`<img src="/api/media/${x.id}/file" alt="${E(x.alt||x.filename)}" loading="lazy">`}<div class="media-caption">${E(x.filename)}<button style="float:right" data-action="delete" data-entity="media" data-id="${x.id}">Remove</button></div></div>`).join('')}</div>`:emptyState('Your media library starts here','Upload properly licensed images for future website content.','media')}`;
  }
  async function renderContent(){const data=await api('/content');state.cache.content=data;
    let cards=data.sections.map(x=>`<form class="surface editor-section content-form" data-key="${E(x.key)}"><span class="eyebrow">WEBSITE CONTENT · DRAFT</span><h3>${x.key[0].toUpperCase()+x.key.slice(1)}</h3><div class="editor-fields">${Object.entries(x.draft).map(([k,v])=>`<div class="field"><label for="content-${E(x.key)}-${E(k)}">${E(k.replaceAll('_',' '))}</label>${String(v).length>110?`<textarea id="content-${E(x.key)}-${E(k)}" name="${E(k)}" rows="3">${E(v)}</textarea>`:`<input id="content-${E(x.key)}-${E(k)}" name="${E(k)}" value="${E(v)}">`}</div>`).join('')}</div><div class="form-actions"><span class="quiet" style="margin-right:auto;font-size:11px">${x.published_at?'Published to content API '+dayFmt(x.published_at):'No API publish yet'}</span><button class="button button-quiet" type="submit">Save Draft</button><button class="button button-primary" type="button" data-action="publish" data-key="${E(x.key)}">Publish to API</button></div></form>`).join('');
    $('#pageContent').innerHTML=`<div class="content-layout"><div>${cards}</div><aside class="surface preview-panel"><span class="eyebrow">INTEGRATION STATUS</span><h3>Website editor</h3><p>Save changes as drafts. Publishing updates this admin's content API only; the public Event House website has not yet been connected.</p><div class="note warning">${I('warning')} Public-site publishing is not enabled. The website's existing design and animations remain unchanged.</div><div style="margin-top:19px"><button class="button button-quiet" data-action="viewPublicContent">${I('eye')} View content API</button></div></aside></div>`;
  }
  async function renderReports(){const d=await api('/reports');const m=d.metrics;
    let reports=[['Total enquiries',m.total_enquiries],['Quotes prepared',m.total_quotes],['Confirmed events',m.confirmed_events],['Accepted quotations',m.accepted_quotes],['Quote conversion',m.conversion_pct===null?'—':m.conversion_pct+'%'],['Accepted quote value',money(m.accepted_total_cents)]];
    let mx=Math.max(1,...d.months.map(x=>x.count));
    $('#pageContent').innerHTML=`<div class="report-cards">${reports.map(([l,v])=>`<div class="surface report-card"><span>${E(l)}</span><strong>${E(v)}</strong></div>`).join('')}</div><div class="surface report-chart"><div class="section-head"><h2>Enquiries over time</h2><span class="quiet">Based on saved records</span></div>${d.months.length?`<div class="bar-chart">${d.months.map(x=>`<div class="bar-chart-col"><div class="bar-chart-bar" title="${E(x.month)}: ${x.count} enquiries" style="height:${Math.max(3,(x.count/mx)*135)}px"></div><small>${E(x.month)}</small></div>`).join('')}</div>`:'<p class="quiet">No enquiry history yet.</p>'}</div>`;
  }
  async function renderSettings(){const d=await api('/settings');$('#pageContent').innerHTML=`<div class="surface editor-section" style="max-width:830px"><span class="eyebrow">THE EVENT HOUSE · PREFERENCES</span><h3 style="font:30px var(--serif);margin:11px 0 22px">Studio settings</h3><form id="settingsForm" class="form-grid">${[['business_name','Studio name'],['business_email','Business email'],['business_phone','Contact number'],['vat_rate','VAT % (0 if not VAT-registered)'],['service_regions','Service regions'],['currency','Currency']].map(([name,label])=>`<div class="field"><label for="s-${name}">${label}</label><input id="s-${name}" name="${name}" value="${E(d[name]||'')}" ${name==='currency'?'readonly':''}></div>`).join('')}<div class="form-actions span2"><button class="button button-primary" type="submit">${I('check')} Save settings</button></div></form><div class="note" style="margin-top:20px">Admin access is protected by password and server-side sessions. New website enquiries can be emailed to the studio once alerts are configured on the server; customers are never emailed automatically.</div><div class="surface-sub" style="margin-top:22px"><h4 style="font:22px var(--serif);margin:0 0 6px">Backup</h4><p class="quiet" style="margin:0 0 12px">Download a verified copy of all enquiries, quotes, inventory and uploaded images. Keep it somewhere safe, away from this server.</p><a class="button button-quiet" href="/api/system/backup" download>${I('download')} Download backup</a></div></div>`;
  }
  const specs={
    enquiries:[['name','Client name','text',true],['email','Email address','email',true],['phone','Phone','tel'],['event_type','Occasion','select',['Wedding','Private celebration','Corporate or gala','Other']],['event_date','Event date','date'],['location','Venue or town','text'],['guest_range','Guests','select',['','Up to 30','30 to 80','80 to 150','150+']],['message','Message / notes','textarea'],['status','Status','select',['new','reviewing','quoted','accepted','declined','closed']]],
    contacts:[['name','Contact name','text',true],['email','Email address','email'],['phone','Phone','tel'],['company','Company','text'],['notes','Notes','textarea']],
    events:[['title','Event name','text',true],['category','Type of event','select',['Wedding','Corporate','Private celebration','Gala','Florals','Other']],['event_date','Event date','date',true],['start_time','Time','time'],['city','Location','text'],['status','Status','select',['preparing','confirmed','completed','cancelled']],['notes','Notes','textarea']],
    inventory:[['name','Item name','text',true],['sku','SKU','text'],['category','Internal category','select',['Florals','Balloons','Candles','Lighting','Sound','Tablescapes','Tableware','Furniture','Decor','Personalised','Other']],['quantity_owned','Quantity owned','number',true],['price_chf','Rental price (CHF)','number',true],['status','Status','select',['active','archived']],['description','Internal description','textarea']],
    collections:[['title','Collection title','text',true],['slug','URL slug','text'],['description','Description','textarea'],['status','Status','select',['draft','published']]]
  };
  function inputMarkup([key,label,type,required],value='',prefix='f'){
    const id=`${prefix}-${key}`,val=value??'',req=required===true?'required':'';
    if(type==='select'){
      let choices=Array.isArray(required)?required.slice():[''];if(val!==''&&!choices.some(x=>(Array.isArray(x)?x[0]:x)===val))choices.unshift(val);
      return `<div class="field"><label for="${id}">${E(label)}</label><select id="${id}" name="${E(key)}">${choices.map(x=>{const [v,l]=Array.isArray(x)?x:[x,x===''?'—':statusName(x)];return `<option value="${E(v)}" ${v===val?'selected':''}>${E(l)}</option>`}).join('')}</select></div>`;
    }
    if(type==='textarea')return `<div class="field span2"><label for="${id}">${E(label)}</label><textarea id="${id}" name="${E(key)}" rows="3">${E(val)}</textarea></div>`;
    return `<div class="field"><label for="${id}">${E(label)}${req?' *':''}</label><input id="${id}" type="${type}" name="${E(key)}" value="${E(val)}" ${req} ${type==='number'?'step="0.01" min="0"':''}></div>`;
  }
  function modal(title,body,eyebrow='THE EVENT HOUSE'){
    state.focusRestore=document.activeElement;$('#modalTitle').textContent=title;$('#modalEyebrow').textContent=eyebrow;$('#modalBody').innerHTML=body;$('#modalOverlay').hidden=false;document.body.style.overflow='hidden';$('#modalBody input, #modalBody select, #modalBody button')?.focus();
  }
  function closeModal(){if($('#modalOverlay').hidden)return;$('#modalOverlay').hidden=true;state.activeModal=null;document.body.style.overflow='';state.focusRestore?.focus?.();}
  function drawer(title,body,eyebrow='RECORD DETAILS'){
    state.focusRestore=document.activeElement;$('#drawerTitle').textContent=title;$('#drawerEyebrow').textContent=eyebrow;$('#drawerBody').innerHTML=body;$('#drawerOverlay').hidden=false;document.body.style.overflow='hidden';}
  function closeDrawer(){if($('#drawerOverlay').hidden)return;$('#drawerOverlay').hidden=true;state.activeDrawer=null;document.body.style.overflow='';state.focusRestore?.focus?.();}
  function formDataObject(form){const r={};new FormData(form).forEach((v,k)=>r[k]=v);return r;}
  async function openCreate(entity,id=null){
    if(entity==='content'){location.hash='#/content';return}
    if(entity==='mediaVideo'){
      modal('Add hosted video',`<form id="videoForm"><div class="form-grid"><div class="field span2"><label for="videoTitle">Video title</label><input id="videoTitle" name="title" required placeholder="For example: Opening hero video"></div><div class="field span2"><label for="videoUrl">Secure video URL (HTTPS)</label><input id="videoUrl" name="url" type="url" required placeholder="https://..."></div><div class="field span2"><label for="videoAlt">Accessible description</label><input id="videoAlt" name="alt" placeholder="Describe the video"></div></div><div class="form-actions"><button class="button button-quiet" type="button" data-close-modal>Cancel</button><button class="button button-primary" type="submit">${I('check')} Add reference</button></div></form>`);
      state.activeModal={type:'mediaVideo'};return;
    }
    if(entity==='media'){modal('Upload an image',`<form id="uploadForm"><div class="form-grid"><div class="field span2"><label for="uploadFile">Image file (JPG, PNG or WebP, max 8 MB)</label><input type="file" id="uploadFile" name="file" accept="image/jpeg,image/png,image/webp" required></div><div class="field span2"><label for="uploadAlt">Alternative text</label><input id="uploadAlt" name="alt" placeholder="Describe the image for accessibility"></div></div><div class="form-actions"><button class="button button-quiet" type="button" data-close-modal>Cancel</button><button class="button button-primary" type="submit">${I('upload')} Upload Image</button></div></form>`);state.activeModal={type:'media'};return;}
    if(entity==='quotes'){await openQuoteForm(id);return}
    const record=id?await api(`${entity==='quotes'?'/quotes/':'/records/'+entity+'/'}${id}`):{};
    let spec=specs[entity];if(!spec)return;
    if(entity==='inventory'){const o=await api('/catalogue/image-options');let details='';try{details=JSON.parse(record.details_json||'[]').join('\n')}catch{}
      spec=spec.concat([['public_id','Website ID (letters, numbers, hyphens)','text'],['web_category','Website category','select',[['','—']].concat(o.categories.map(c=>[c.id,c.label]))],
        ['image','Website photo','select',[['','No photo']].concat(o.media.map(m=>[m.value,'Uploaded · '+m.label]),o.site.map(k=>[k,'Current website photo · '+k]))],['display_order','Display order','number'],
        ['blurb','Website description','textarea'],['details_text','Website details (one per line)','textarea']]);record.details_text=details;}
    const flags=entity==='inventory'?`<div class="field span2"><span class="quiet" style="margin:0 0 6px">Website</span><div class="check-row"><label><input type="checkbox" name="published" ${record.published?'checked':''}> Show on website</label><label><input type="checkbox" name="featured" ${record.featured?'checked':''}> Featured</label><label><input type="checkbox" name="placeholder" ${record.placeholder?'checked':''}> Placeholder: design sample, not real stock (never published)</label><label><input type="checkbox" name="made_to_order" ${record.made_to_order?'checked':''}> Made to order: no stock count, priced per quote</label></div></div>`:'';
    const body=`<form id="entityForm" data-entity="${entity}" data-id="${id||''}"><div class="form-grid">${flags}${spec.map(field=>inputMarkup(field,field[0]==='price_chf'?currencyInput(record.price_cents):record[field[0]]??(field[0]==='status'?{enquiries:'new',events:'preparing',collections:'draft',inventory:'active'}[entity]:''))).join('')}${entity==='collections'?`<div class="field span2"><label for="coverImage">Collection cover</label><select name="cover" id="coverImage"><option value="">No cover image</option>${(await api('/media')).items.filter(x=>x.type==='image').map(x=>`<option value="/api/media/${x.id}/file" ${record.cover===`/api/media/${x.id}/file`?'selected':''}>${E(x.filename)}</option>`).join('')}${record.cover&&record.cover.startsWith('/admin/assets/')?`<option value="${E(record.cover)}" selected>Existing artwork</option>`:''}</select></div><div class="field span2"><label>Products in collection</label><div class="choice-list" id="collectionItemOptions">${(state.cache.inventory||(await api('/records/inventory')).items).map(item=>`<label class="item-choice"><input type="checkbox" name="item_ids" value="${item.id}" ${(record.item_ids||[]).includes(item.id)?'checked':''}> ${E(item.name)}</label>`).join('')}</div></div>`:''}</div><div class="form-actions"><button class="button button-quiet" type="button" data-close-modal>Cancel</button><button class="button button-primary" type="submit">${I('check')} ${id?'Save changes':'Create '+entity.slice(0,-1)}</button></div></form>`;
    modal((id?'Edit ':'New ')+({enquiries:'Enquiry',events:'Event',inventory:'Rental Item',contacts:'Contact',collections:'Collection'}[entity]||entity),body);
    state.activeModal={type:'entity',entity,id};
  }
  async function openQuoteForm(id=null,draft=null){const [contacts,eq,inv,settings]=await Promise.all([api('/records/contacts?limit=250'),api('/records/enquiries?limit=250'),api('/records/inventory?limit=250'),api('/settings')]);
    const record=id?await api(`/quotes/${id}`):(draft||{});if(id&&['accepted','declined'].includes(record.status)){toast('This quotation can no longer be edited.','error');return;}
    state.quoteLines=record.lines?.map(x=>({description:x.description,quantity:x.quantity,unit_price_cents:x.unit_price_cents,inventory_id:x.inventory_id}))||[{description:'Event design and styling',quantity:1,unit_price_cents:0}];
    state.cache.inventory=inv.items;
    let body=`<form id="quoteForm" data-id="${id||''}"><div class="form-grid"><div class="field"><label for="quoteClient">Client</label><select id="quoteClient" name="contact_id"><option value="">Choose a client</option>${contacts.items.map(x=>`<option value="${x.id}" ${x.id===record.contact_id?'selected':''}>${E(x.name)}</option>`).join('')}</select></div><div class="field"><label for="quoteEnquiry">Related enquiry</label><select id="quoteEnquiry" name="enquiry_id"><option value="">Optional</option>${eq.items.map(x=>`<option value="${x.id}" ${x.id===record.enquiry_id?'selected':''}>#${x.id} ${E(x.name)}</option>`).join('')}</select></div><div class="field span2"><label>Quote line items</label><div id="quoteRows"></div><button type="button" class="button button-quiet" data-action="addQuoteLine">${I('plus')} Add a line</button></div><div class="field"><label for="quoteDiscount">Discount (CHF)</label><input name="discount_chf" id="quoteDiscount" type="number" min="0" step="0.01" value="${currencyInput(record.discount_cents||0)}"></div><div class="field"><label for="quoteVat">VAT (%)</label><input id="quoteVat" name="vat_rate" type="number" min="0" max="100" step="0.01" required value="${id?(record.vat_bps/100):E(settings.vat_rate??'')}">${!id&&(settings.vat_rate??'')===''?'<small class="quiet" style="display:block;margin:4px 0 0">VAT status not confirmed in Settings. Enter 0 if the business is not VAT-registered.</small>':''}</div><div class="field"><label for="quoteValid">Valid until</label><input id="quoteValid" name="valid_until" type="date" value="${E(record.valid_until||'')}"></div><div class="field span2"><label for="quoteNotes">Notes / terms</label><textarea id="quoteNotes" name="notes" rows="3">${E(record.notes||'')}</textarea></div></div><div id="quoteTotals" class="quote-summary"></div><div class="form-actions"><button class="button button-quiet" type="button" data-close-modal>Cancel</button><button class="button button-primary" type="submit">${I('check')} ${id?'Save Quote':'Create Quote'}</button></div></form>`;
    modal(id?'Edit quotation':'Prepare a quotation',body,'STUDIO PROPOSAL');state.activeModal={type:'quote',id};renderQuoteRows();
  }
  function renderQuoteRows(){const div=$('#quoteRows');if(!div)return;
    div.innerHTML=state.quoteLines.map((line,i)=>`<div class="quote-line" data-line-index="${i}"><div class="field"><label for="ql-desc-${i}">Description</label><input id="ql-desc-${i}" data-qfield="description" value="${E(line.description)}" required></div><div class="field"><label for="ql-qty-${i}">Qty</label><input id="ql-qty-${i}" data-qfield="quantity" type="number" min="1" step="1" value="${E(line.quantity)}"></div><div class="field"><label for="ql-price-${i}">Unit CHF</label><input id="ql-price-${i}" data-qfield="price" type="number" min="0" step="0.01" value="${currencyInput(line.unit_price_cents)}"></div><button class="icon-button" type="button" data-action="removeQuoteLine" data-index="${i}" aria-label="Remove line">${I('trash')}</button></div>`).join('');renderQuoteTotal();
  }
  function syncQuoteLines(){document.querySelectorAll('.quote-line').forEach((row)=>{const i=Number(row.dataset.lineIndex);state.quoteLines[i]={description:row.querySelector('[data-qfield="description"]').value,quantity:Number(row.querySelector('[data-qfield="quantity"]').value||1),unit_price_cents:Math.round(Number(row.querySelector('[data-qfield="price"]').value||0)*100),inventory_id:(state.quoteLines[i]||{}).inventory_id||null};})}
  function renderQuoteTotal(){const div=$('#quoteTotals');if(!div)return;const sum=state.quoteLines.reduce((s,x)=>s+Math.round((x.quantity||0)*(x.unit_price_cents||0)),0);
    const dis=Math.round(Number($('#quoteDiscount')?.value||0)*100),vat=Number($('#quoteVat')?.value||0);const tax=Math.round(Math.max(0,sum-dis)*vat/100);div.innerHTML=`<div class="summary-row"><span>Subtotal</span><strong>${money(sum)}</strong></div><div class="summary-row"><span>Discount</span><span>− ${money(dis)}</span></div><div class="summary-row"><span>${($('#quoteVat')?.value??'')===''?'VAT (enter a rate)':`VAT (${vat}%)`}</span><span>${money(tax)}</span></div><div class="summary-row total"><span>Total</span><strong>${money(Math.max(0,sum-dis)+tax)}</strong></div>`;
  }
  async function openDetail(entity,id){if(entity==='enquiries')return openEnquiry(id);const rec=await api(`${entity==='quotes'?'/quotes/':'/records/'+entity+'/'}${id}`);const primary=rec.name||rec.title||rec.ref;
    let fields=[];
    const names={email:'Email',phone:'Phone',event_type:'Occasion',event_date:'Event date',location:'Location',guest_range:'Guest count',message:'Message',status:'Status',city:'Location',category:'Type',notes:'Notes',company:'Company',sku:'SKU',quantity_owned:'Quantity owned',price_cents:'Rental price',start_time:'Start time',valid_until:'Valid until',total_cents:'Total',created_at:'Created',updated_at:'Updated'};
    for(const [k,label] of Object.entries(names)){if(rec[k]!==undefined&&rec[k]!==null&&rec[k]!==''&&(k!=='message'||rec[k])){
        let value=k==='status'?badge(rec[k]):['event_date','valid_until','created_at','updated_at'].includes(k)?dayFmt(rec[k]):['price_cents','total_cents'].includes(k)?money(rec[k]):E(rec[k]);fields.push(`<dt>${label}</dt><dd>${value}</dd>`);
      }}
    if(entity==='quotes')fields.push(`<dt>Line items</dt><dd>${rec.lines.map(x=>`${E(x.description)} × ${x.quantity} — ${money(x.amount_cents)}`).join('<br>')}</dd>`);
    let actions=`<button class="button button-quiet" data-action="edit" data-entity="${entity}" data-id="${id}">${I('pencil')} Edit</button>`;
    if(entity==='enquiries')actions+=`<button class="button button-primary" data-action="quoteFromEnquiry" data-id="${id}">${I('plus')} Create Quote</button>`;
    if(entity==='quotes')actions+=`<button class="button button-primary" data-action="pdf" data-id="${id}">${I('download')} Download PDF</button><button class="button button-quiet" data-action="quoteHistory" data-id="${id}">${I('clock')} Revision history</button>`;
    if(entity==='inventory')actions+=`<button class="button button-primary" data-action="reserve" data-id="${id}">${I('calendar')} Reserve</button>`;
    if(entity==='quotes'&&rec.status==='draft')actions+=`<button class="button button-quiet" data-action="markSent" data-id="${id}">Mark Manually Sent</button>`;
    if(entity==='quotes'&&rec.status==='sent')actions+=`<button class="button button-quiet" data-action="acceptQuote" data-id="${id}">Mark Accepted</button>`;
    if(entity!=='quotes')actions+=`<button class="button button-danger" data-action="delete" data-entity="${entity}" data-id="${id}">${I('trash')} Delete</button>`;
    drawer(primary||`Record #${id}`,`<div class="detail-header"><p class="quiet">${E(entity.toUpperCase())} · #${id}${rec.demo?' · ILLUSTRATIVE DATA':''}</p>${badge(rec.status||'draft')}</div><dl class="detail-list">${fields.join('')}</dl><div class="detail-divider"></div><div class="detail-actions">${actions}</div>`);
    state.activeDrawer={entity,id,rec};
  }
  function availabilityText(it){const a=it.availability;if(!it.inventory_id)return '<small>Not linked to an inventory item</small>';if(it.made_to_order||it.fulfilment_type==='partner')return '<small>Made to order: no stock check</small>';if(!a||!a.owned)return '<small>Stock quantity not recorded</small>';if(!a.date)return `<small>${a.owned} owned · add an event date to check</small>`;return `<span class="${it.shortfall?'short':''}">${a.available} of ${a.owned} free</span><small>on ${dayFmt(a.date)}${it.shortfall?' · not enough':''}</small>`;}
  function alertText(e){const n=e.notification;if(!n)return '';
    const retry=`<button type="button" class="inline-retry" data-action="retryAlert" data-id="${e.id}">Retry</button>`;
    if(n.status==='sent')return `Emailed ${dayFmt(n.sent_at)}`;
    if(n.status==='not_configured')return `Not sent: email alerts are not set up ${retry}`;
    if(n.status==='failed')return `<span style="color:#a64a41">Not delivered</span> <small class="quiet" style="margin:0">(${E(n.last_error||'error')}, ${n.attempts} attempt${n.attempts===1?'':'s'})</small> ${retry}`;
    return 'Sending…';}
  async function openEnquiry(id){const e=await api('/enquiries/'+id+'/detail');
    const row=(l,v)=>v?`<dt>${l}</dt><dd>${v}</dd>`:'';
    const consent=e.consent_at?`Given ${dayFmt(e.consent_at)}${e.privacy_version?` <small class="quiet" style="margin:0">(wording ${E(e.privacy_version)})</small>`:''}`:(e.source==='website'?'—':'Entered by the studio');
    const items=e.items.length?`<table class="detail-items"><thead><tr><th>Piece</th><th class="num">Qty</th><th class="num">Availability</th></tr></thead><tbody>${e.items.map(it=>`<tr><td>${E(it.name)}<small>${E(catLabel(it.category)||it.category)}${it.note?' · '+E(it.note):''}${it.fulfilment_type==='partner'?' · partner':''}${it.placeholder?' · placeholder listing: confirm the real piece':''}</small></td><td class="num">${it.quantity}</td><td class="num">${availabilityText(it)}</td></tr>`).join('')}</tbody></table>`:'<p class="quiet" style="margin:0">No pieces selected: an enquiry about services only.</p>';
    const quotes=e.quotes.length?e.quotes.map(q=>`<button class="text-link" data-action="detail" data-entity="quotes" data-id="${q.id}">${E(q.ref)} · ${E(statusName(q.status))} · ${money(q.total_cents)}</button>`).join('<br>'):'';
    let actions=`<button class="button button-primary" data-action="quoteFromEnquiry" data-id="${id}">${I('plus')} Prepare quote from this enquiry</button><button class="button button-quiet" data-action="edit" data-entity="enquiries" data-id="${id}">${I('pencil')} Edit</button>`;
    actions+=e.quarantined?`<button class="button button-quiet" data-action="quarantine" data-hold="0" data-id="${id}">${I('check')} Not spam: release</button>`:(e.source==='website'?`<button class="button button-quiet" data-action="quarantine" data-hold="1" data-id="${id}">${I('warning')} Mark as spam</button>`:'');
    actions+=`<button class="button button-danger" data-action="delete" data-entity="enquiries" data-id="${id}">${I('trash')} Delete</button>`;
    drawer(e.name,`<div class="detail-header"><p class="quiet">ENQUIRY · ${E(e.reference||'#'+id)} · ${e.source==='website'?'WEBSITE':'ADDED BY STUDIO'}${e.demo?' · ILLUSTRATIVE DATA':''}</p>${badge(e.status)}</div>
      ${e.quarantined?`<div class="note warning" style="margin-bottom:16px">${I('warning')} Held as suspected spam (${E(e.quarantine_reason||'flagged')}). It is not listed or counted until you release it.</div>`:''}
      <dl class="detail-list">${row('Email',`<a href="mailto:${E(e.email)}">${E(e.email)}</a>`)}${row('Phone',E(e.phone))}${row('Occasion',E(e.event_type)+(e.occasion?' · '+E(e.occasion):''))}${row('Event date',e.event_date?dayFmt(e.event_date):'Not decided')}${row('Guests',E(e.guest_range))}${row('Venue / town',E(e.location))}${row('Language',E(e.language))}${row('Services',E((e.services||[]).join(', ')))}${row('Message',e.message?`<span class="pre">${E(e.message)}</span>`:'')}${row('Received',dayFmt(e.created_at)+' · '+rel(e.created_at))}${row('Consent',consent)}${row('Owner alert',alertText(e))}${row('Quotes',quotes)}</dl>
      <h3 class="detail-sub">Requested pieces</h3>${items}
      <div class="detail-notes"><h3 class="detail-sub">Studio notes <small class="quiet" style="margin:0;font:12px var(--sans)">private</small></h3><textarea id="enquiryNotes" aria-label="Studio notes">${E(e.internal_notes||'')}</textarea><button class="button button-quiet" style="margin-top:8px" data-action="saveNotes" data-id="${id}">${I('check')} Save notes</button></div>
      <div class="detail-divider"></div><div class="detail-actions">${actions}</div>`);
    state.activeDrawer={entity:'enquiries',id,rec:e};
  }
  function closePopover(){const el=$('#popover');el.hidden=true;state.activePopover=null;}
  function showPopover(button,items){const el=$('#popover');const box=button.getBoundingClientRect();el.innerHTML=items.join('');el.hidden=false;el.style.top=`${Math.min(innerHeight-170,box.bottom+8)}px`;el.style.left=`${Math.max(8,Math.min(innerWidth-225,box.right-210))}px`;state.activePopover=button;}
  function confirmDialog(title,message,confirmLabel,onConfirm){
    modal(title,`<p style="color:var(--muted);line-height:1.65;margin:3px 0 19px">${E(message)}</p><div class="form-actions"><button class="button button-quiet" data-close-modal>Cancel</button><button class="button button-danger" id="confirmYes">${E(confirmLabel)}</button></div>`,'PLEASE CONFIRM');$('#confirmYes').addEventListener('click',async()=>{const btn=$('#confirmYes');btn.disabled=true;try{await onConfirm();closeModal();closeDrawer();toast('Change saved.');await navigate()}catch(e){toast(e.message,'error');btn.disabled=false;}});
  }
  async function openReservation(id){const [inv,events]=await Promise.all([api('/records/inventory/'+id),api('/records/events?limit=250')]);
    const sel=events.items.map(x=>`<option value="${x.id}">${E(x.title)} · ${dayFmt(x.event_date)}</option>`).join('');
    modal('Reserve rental inventory',`<p class="quiet">${E(inv.name)} · ${inv.quantity_owned} owned</p><form id="reservationForm" data-inventory="${id}"><div class="form-grid"><div class="field span2"><label for="reserve-event">Event</label><select id="reserve-event" name="event_id" required><option value="">Choose an event</option>${sel}</select></div><div class="field"><label for="reserve-start">Rental start</label><input type="date" name="start_date" id="reserve-start" required></div><div class="field"><label for="reserve-end">Rental end</label><input type="date" name="end_date" id="reserve-end" required></div><div class="field"><label for="reserve-qty">Quantity</label><input id="reserve-qty" type="number" name="quantity" min="1" value="1" required></div><div class="field"><label for="reserve-status">Reservation</label><select id="reserve-status" name="status"><option value="requested">Requested (does not hold stock)</option><option value="quoted">Quoted (does not hold stock)</option><option value="held">Held (blocks availability)</option><option value="confirmed">Confirmed (blocks availability)</option></select></div></div><div class="note" style="margin-top:15px">Stock is checked atomically before creating a hold or confirmed booking. Requested/quoted items do not reserve stock.</div><div id="reservationAvailability" class="quiet" style="margin-top:10px"></div><div class="form-actions"><button type="button" class="button button-quiet" data-action="checkAvailability">Check Availability</button><button class="button button-primary" type="submit">${I('check')} Save reservation</button></div></form>`, 'RENTAL AVAILABILITY');state.activeModal={type:'reservation',inventory_id:id};
  }
  function notificationMenu(button){const count=state.notifications,held=state.overview?.quarantined_count||0;showPopover(button,[`<div class="quiet" style="padding:9px 12px;font-weight:700">${count?count+' new enquir'+(count===1?'y':'ies'):'No new enquiries'}</div>`,`<button data-action="nav" data-route="enquiries">${I('mail')} Open enquiries</button>`,held?`<button data-action="heldSpam">${I('warning')} ${held} held as suspected spam</button>`:''].filter(Boolean));}
  function accountMenu(button){showPopover(button,[`<div class="quiet" style="padding:11px">Signed in as ${E(state.user.username)}</div>`,`<button data-action="nav" data-route="settings">${I('settings')} Settings</button>`,`<button data-action="logout">${I('logout')} Sign out</button>`]);}
  async function searchShow(){state.focusRestore=document.activeElement;$('#searchOverlay').hidden=false;$('#searchInput').value='';$('#searchResults').innerHTML='<p class="quiet">Start typing to search your workspace.</p>';$('#searchInput').focus();}
  function searchClose(){$('#searchOverlay').hidden=true;state.focusRestore?.focus?.();}
  let qtimer;
  $('#searchInput').addEventListener('input',e=>{clearTimeout(qtimer);const q=e.target.value.trim();if(q.length<2){$('#searchResults').innerHTML='<p class="quiet">Enter at least two characters.</p>';return}
    qtimer=setTimeout(async()=>{try{const d=await api('/search?q='+encodeURIComponent(q));$('#searchResults').innerHTML=d.results.length?d.results.map(x=>`<button class="search-result" data-action="searchResult" data-entity="${x.route}" data-id="${x.id}">${I('search')}<span>${E(x.name)}</span><small>${E(x.type)}</small>${I('arrow')}</button>`).join(''):'<p class="quiet">No matching records.</p>';}catch(err){toast(err.message,'error')}},230);
  });
  document.addEventListener('keydown',e=>{
    if(e.key==='Tab'){
      const active=!$('#modalOverlay').hidden?$('#modalDialog'):!$('#drawerOverlay').hidden?$('#drawerOverlay .detail-drawer'):!$('#searchOverlay').hidden?$('#searchOverlay .search-dialog'):null;
      if(active){const a=Array.from(active.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])')).filter(el=>el.getClientRects().length);
        if(a.length){const first=a[0],last=a[a.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}
      }
    }
    if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if(state.user)searchShow();return;}
    if(e.key==='Escape'){if(!$('#searchOverlay').hidden)searchClose();else if(!$('#modalOverlay').hidden)closeModal();else if(!$('#drawerOverlay').hidden)closeDrawer();else closePopover();}
    if((e.key==='Enter'||e.key===' ')&&e.target.matches('[role="button"][data-action]')){e.preventDefault();e.target.click();}
  });
  document.addEventListener('click',async ev=>{
    if(!$('#popover').hidden&&!ev.target.closest('#popover')&&!ev.target.closest('[data-action="rowmenu"],#accountButton,#notificationButton'))closePopover();
    const el=ev.target.closest('[data-action], [data-close-modal],[data-close-drawer],[data-close-overlay],[data-close-nav]');if(!el)return;
    if(el.hasAttribute('data-close-modal')){closeModal();return}if(el.hasAttribute('data-close-drawer')){closeDrawer();return}if(el.hasAttribute('data-close-overlay')){searchClose();return}if(el.hasAttribute('data-close-nav')){$('#shell').classList.remove('nav-open');return}
    const a=el.dataset.action;if(!a)return;
    ev.preventDefault();if(a==='rowmenu')ev.stopPropagation();
    try{
      if(a==='nav'){location.hash='#/'+el.dataset.route;if(state.route===el.dataset.route)await navigate();closePopover();return}
      if(a==='refresh'){await navigate();return}
      if(a==='heldSpam'){state.filters.enquiries={q:'',status:'__quarantine'};closePopover();if(location.hash==='#/enquiries')await navigate();else location.hash='#/enquiries';return}
      if(a==='create'){closeDrawer();await openCreate(el.dataset.entity);return}
      if(a==='edit'){closeDrawer();await openCreate(el.dataset.entity,Number(el.dataset.id));return}
      if(a==='detail'){if(ev.target.closest('[data-action="rowmenu"]'))return;await openDetail(el.dataset.entity,Number(el.dataset.id));return}
      if(a==='rowmenu'){const entity=el.dataset.entity,id=Number(el.dataset.id);showPopover(el,[`<button data-action="detail" data-entity="${entity}" data-id="${id}">${I('eye')} View details</button>`,`<button data-action="edit" data-entity="${entity}" data-id="${id}">${I('pencil')} Edit</button>`,entity!=='quotes'?`<button data-action="delete" data-entity="${entity}" data-id="${id}">${I('trash')} Delete</button>`:''].filter(Boolean));return}
      if(a==='delete'){const entity=el.dataset.entity,id=Number(el.dataset.id);closePopover();confirmDialog('Delete this record?','This action cannot be undone. Related active records may prevent deletion.','Delete record',()=>api(`/records/${entity}/${id}`,{method:'DELETE'}));return}
      if(a==='eventView'){state.eventView=el.dataset.view;await renderEvents();return}
      if(a==='calendarMove'){let d=new Date(state.eventYear,state.eventMonth+Number(el.dataset.delta),1);state.eventYear=d.getFullYear();state.eventMonth=d.getMonth();await renderEvents();return}
      if(a==='calendarToday'){state.eventYear=new Date().getFullYear();state.eventMonth=new Date().getMonth();await renderEvents();return}
      if(a==='addQuoteLine'){syncQuoteLines();state.quoteLines.push({description:'',quantity:1,unit_price_cents:0});renderQuoteRows();return}
      if(a==='removeQuoteLine'){syncQuoteLines();if(state.quoteLines.length>1)state.quoteLines.splice(Number(el.dataset.index),1);renderQuoteRows();return}
      if(a==='quoteHistory'){
        const rev=await api('/quotes/'+el.dataset.id+'/revisions');closeDrawer();modal('Quotation history',`<div class="editor-fields">${rev.items.map(v=>`<div class="note"><strong>Version ${v.version}</strong> · ${dayFmt(v.created_at)} · ${money(v.snapshot.total_cents)}<br><span class="quiet">${E(v.snapshot.status)} · ${v.snapshot.lines.length} line item(s)</span></div>`).join('')}</div>`,'AUDIT TRAIL');return;
      }
      if(a==='pdf'){const resp=await fetch(`/api/quotes/${el.dataset.id}/pdf`,{credentials:'same-origin'});if(!resp.ok)throw Error('Cannot generate PDF');const blob=await resp.blob(),url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=`The-Event-House-Quotation-${el.dataset.id}.pdf`;link.click();URL.revokeObjectURL(url);return}
      if(a==='markSent'){const id=Number(el.dataset.id);confirmDialog('Mark as sent?','Only confirm after you have personally delivered the quotation to the client. No email is sent by this system.','Mark Manually Sent',()=>api('/quotes/'+id,{method:'PATCH',body:JSON.stringify({status:'sent'})}));return}
      if(a==='acceptQuote'){const id=Number(el.dataset.id);confirmDialog('Mark quote as accepted?','This records acceptance only; rental inventory is not automatically reserved.','Mark Accepted',()=>api('/quotes/'+id,{method:'PATCH',body:JSON.stringify({status:'accepted'})}));return}
      if(a==='reserve'){closeDrawer();await openReservation(Number(el.dataset.id));return}
      if(a==='quoteFromEnquiry'){const id=Number(el.dataset.id);const draft=await api('/enquiries/'+id+'/quote-draft');closeDrawer();await openQuoteForm(null,draft);return}
      if(a==='saveNotes'){const id=Number(el.dataset.id);await api('/enquiries/'+id+'/triage',{method:'PATCH',body:JSON.stringify({internal_notes:$('#enquiryNotes').value})});toast('Notes saved.');return}
      if(a==='retryAlert'){const id=Number(el.dataset.id);const r=await api('/enquiries/'+id+'/notify',{method:'POST'});toast(r.status==='sent'?'Alert delivered.':r.status==='not_configured'?'Email alerts are not set up on this server.':'The alert could not be delivered. The error is shown on the enquiry.');await openEnquiry(id);return}
      if(a==='quarantine'){const id=Number(el.dataset.id),hold=el.dataset.hold==='1';await api('/enquiries/'+id+'/triage',{method:'PATCH',body:JSON.stringify({quarantined:hold})});closeDrawer();toast(hold?'Moved to suspected spam.':'Released to your enquiry list.');await navigate();return}
      if(a==='importSite'){confirmDialog('Import the website listings?','Copies the listings currently shown on the website into your inventory, flagged as placeholders, so you can replace names, photos and quantities with your real pieces. Nothing changes on the website until you publish.','Import listings',()=>api('/catalogue/import-site',{method:'POST'}));return}
      if(a==='publishCatalogue'){const st=await api('/catalogue/status');confirmDialog('Publish the catalogue to the website?',`${st.ready_count} complete piece(s) will replace what visitors see on the Collection page.${st.excluded.length?` ${st.excluded.length} item(s) marked for the website are withheld because they are placeholders or incomplete: ${st.excluded.slice(0,5).map(x=>x.name).join(', ')}${st.excluded.length>5?'…':''}.`:''} Rental pieces at zero stock leave the website automatically; made-to-order pieces stay available to request. You can switch back to an earlier version at any time.`,'Publish to website',()=>api('/catalogue/publish',{method:'POST'}));return}
      if(a==='publish'){const key=el.dataset.key;confirmDialog('Publish this section to the content API?','This updates the admin content API only. The public website is not connected and will not change.','Publish to API',()=>api('/content/'+encodeURIComponent(key)+'/publish',{method:'POST'}));return}
      if(a==='viewPublicContent'){window.open('/api/public/content','_blank','noopener,noreferrer');return}
      if(a==='checkAvailability'){const f=$('#reservationForm');const data=formDataObject(f);if(!data.start_date||!data.end_date)throw Error('Choose the rental start and end dates first');let d=await api(`/inventory/${f.dataset.inventory}/availability?`+new URLSearchParams({start_date:data.start_date,end_date:data.end_date}));$('#reservationAvailability').innerHTML=`<strong>${d.available} available</strong> of ${d.owned} owned (${d.reserved} reserved)`;return}
      if(a==='searchResult'){searchClose();const entity=el.dataset.entity,id=Number(el.dataset.id);location.hash='#/'+entity;await openDetail(entity,id);return}
      if(a==='logout'){closePopover();await api('/auth/logout',{method:'POST'});state.csrf=null;showLogin();return}
    }catch(err){toast(err.message,'error')}
  });
  document.addEventListener('input',ev=>{if(ev.target.closest('#quoteForm')){if(ev.target.matches('[data-qfield]'))syncQuoteLines();renderQuoteTotal();}});
  let filterTimeout;
  document.addEventListener('input',ev=>{if(ev.target.matches('.list-search')){clearTimeout(filterTimeout);const entity=ev.target.dataset.entity;const val=ev.target.value;filterTimeout=setTimeout(()=>{state.filters[entity]??={q:'',status:''};state.filters[entity].q=val;const p=ev.target.selectionStart;navigate().then(()=>{const q=$(`.list-search[data-entity="${entity}"]`);if(q){q.focus();q.setSelectionRange(p,p);}})},300);}});
  document.addEventListener('change',ev=>{if(ev.target.matches('[data-action-change="catalogueLive"]')){const v=Number(ev.target.value);confirmDialog(v?`Show catalogue version ${v} on the website?`:'Show the built-in preview listings?',v?'Visitors will see this earlier published version of your catalogue.':'Visitors will see the placeholder listings built into the website instead of your published catalogue.','Switch version',()=>api('/catalogue/live',{method:'POST',body:JSON.stringify({version:v})}));return}if(ev.target.matches('[data-filter-entity]')){const entity=ev.target.dataset.filterEntity;state.filters[entity]??={q:'',status:''};state.filters[entity].status=ev.target.value;navigate();}});
  document.addEventListener('submit',async ev=>{
    const f=ev.target;if(!['entityForm','quoteForm','uploadForm','videoForm','reservationForm','settingsForm'].includes(f.id)&&!f.matches('.content-form'))return;
    ev.preventDefault();const btn=f.querySelector('[type="submit"]');if(btn)btn.disabled=true;
    try{
      if(f.id==='entityForm'){
        const entity=f.dataset.entity,id=f.dataset.id;const data=formDataObject(f);
        if(entity==='inventory'){data.price_cents=Math.round(Number(data.price_chf||0)*100);delete data.price_chf;data.quantity_owned=Number(data.quantity_owned||0);
          ['published','featured','placeholder','made_to_order'].forEach(k=>data[k]=f.querySelector(`[name="${k}"]`).checked?1:0);data.details_json=String(data.details_text||'').split('\n').map(s=>s.trim()).filter(Boolean);delete data.details_text;
          data.display_order=Number(data.display_order||0);['image','web_category','public_id','blurb'].forEach(k=>{if(data[k]==='')data[k]=k==='public_id'?null:'';});}
        if(entity==='collections'){
          data.item_ids=Array.from(f.querySelectorAll('[name="item_ids"]:checked')).map(x=>Number(x.value));delete data.slug;if(f.querySelector('[name="slug"]').value)data.slug=f.querySelector('[name="slug"]').value;
        }
        for(const k in data)if(data[k]===''&&!(entity==='inventory'&&['image','web_category','blurb'].includes(k)))delete data[k];
        await api(`/records/${entity}${id?'/'+id:''}`,{method:id?'PATCH':'POST',body:JSON.stringify(data)});
        toast(id?'Changes saved.':'Record created.');closeModal();await navigate();
      }else if(f.id==='quoteForm'){
        syncQuoteLines();const data=formDataObject(f);let lines=state.quoteLines.map(x=>({description:x.description,quantity:x.quantity,unit_price_cents:x.unit_price_cents,inventory_id:x.inventory_id||null}));
        if(String(data.vat_rate??'').trim()==='')throw Error('Enter the VAT rate (0 if the business is not VAT-registered).');
        const payload={lines,discount_cents:Math.round(Number(data.discount_chf||0)*100),vat_bps:Math.round(Number(data.vat_rate)*100),notes:data.notes,valid_until:data.valid_until||null};
        if(data.contact_id)payload.contact_id=Number(data.contact_id);if(data.enquiry_id)payload.enquiry_id=Number(data.enquiry_id);
        await api(`/quotes${f.dataset.id?'/'+f.dataset.id:''}`,{method:f.dataset.id?'PATCH':'POST',body:JSON.stringify(payload)});
        closeModal();toast('Quotation saved.');await navigate();
      }else if(f.id==='videoForm'){
        await api('/media/link',{method:'POST',body:JSON.stringify(formDataObject(f))});closeModal();toast('Video reference added.');await navigate();
      }else if(f.id==='uploadForm'){
        await api('/media/upload',{method:'POST',body:new FormData(f)});closeModal();toast('Image uploaded.');await navigate();
      }else if(f.id==='reservationForm'){
        const obj=formDataObject(f);obj.inventory_id=Number(f.dataset.inventory);obj.event_id=Number(obj.event_id);obj.quantity=Number(obj.quantity);await api('/reservations',{method:'POST',body:JSON.stringify(obj)});closeModal();toast('Rental reservation recorded.');await navigate();
      }else if(f.id==='settingsForm'){
        const r=await api('/settings',{method:'PATCH',body:JSON.stringify(formDataObject(f))});toast('Studio settings saved.');
      }else if(f.matches('.content-form')){
        const key=f.dataset.key;await api('/content/'+encodeURIComponent(key),{method:'PATCH',body:JSON.stringify(formDataObject(f))});toast('Draft saved (not published).');await renderContent();
      }
    }catch(err){toast(err.message,'error')}finally{if(btn&&document.contains(btn))btn.disabled=false;}
  });
  $('#searchButton').addEventListener('click',searchShow);
  $('#accountButton').addEventListener('click',e=>accountMenu(e.currentTarget));
  $('#notificationButton').addEventListener('click',e=>notificationMenu(e.currentTarget));
  $('#menuToggle').addEventListener('click',()=>$('#shell').classList.add('nav-open'));
  const shortcut=$('#searchButton kbd');if(shortcut)shortcut.textContent=/Mac|iPhone|iPad/.test(navigator.platform)?'⌘K':'Ctrl K';
  restore();
})();
