'use strict';
const $ = id => document.getElementById(id);
let current = null, sdkReady = false, selection = 0;
const say = t => { $('message').textContent = t; };
function title(t) { if (sdkReady) window.deska.setTitle(t).catch(e=>console.warn(e.code || 'sdk')); }
function add(list,text,cls) { const node=document.createElement('li'); node.textContent=text; if(cls)node.className=cls; list.append(node); return node; }
function show(r) {
  current=r; $('empty').hidden=!!r; $('report').hidden=!r; $('clear').disabled=!r;
  $('copy').disabled=!r || !sdkReady; $('save').disabled=!r || !sdkReady;
  if(!r){ title('Shiny HQ'); return; }
  $('title').textContent=r.title; $('meta').textContent=`${r.steps.filter(x=>x.done).length}/${r.steps.length} entregas revisadas · ${Math.floor(r.elapsed_seconds/60)} min ${r.elapsed_seconds%60} s de trabajo registrado`;
  $('delivery').textContent=r.deliverable; $('limitations').replaceChildren(); $('steps').replaceChildren(); $('refs').replaceChildren();
  if(!r.limitations.length) add($('limitations'),'No registradas.');
  r.limitations.forEach(x=>add($('limitations'),x));
  r.steps.forEach(x=>{const li=add($('steps'),'','step');const strong=document.createElement('strong');strong.textContent=(x.done?'✓ ':'○ ')+x.department;li.append(strong,document.createTextNode(x.objective));});
  if(!r.sources.length) add($('refs'),'No se incluyeron referencias en este informe.');
  r.sources.forEach(x=>{const li=add($('refs'),`[${x.id}] ${x.title}`);if(x.url){const url=document.createElement('span');url.className='source-url';url.textContent=x.url;li.append(url);}else li.append(document.createTextNode(' (local)'));});
  title('Informe revisado');
}
$('file').addEventListener('change',async e=>{
  const file=e.target.files[0], ticket=++selection; if(!file)return;
  try{if(file.size>1_000_000)throw new Error('El informe supera 1 MB.');const data=ShinyReport.validate(JSON.parse(await file.text()));if(ticket!==selection)return;show(data);say('Informe cargado. Es una copia local, no una conexión en vivo.');}
  catch(err){if(ticket===selection)say(err.message||'No se pudo abrir el informe.');} finally{e.target.value='';}
});
$('clear').addEventListener('click',()=>{selection++;show(null);say('Informe retirado de la vista. El archivo original permanece intacto.');});
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));document.querySelectorAll('.page').forEach(p=>p.hidden=p.id!==b.dataset.tab);}));
$('copy').addEventListener('click',async()=>{try{if(!current || !sdkReady)return;await window.deska.clipboard.write(ShinyReport.plain(current));say('Copiado. Revisa el contenido antes de compartirlo.');}catch(e){say('No se pudo copiar: '+(e.code||'error'));}});
$('save').addEventListener('click',async()=>{try{if(!current || !sdkReady)return;const saved=await window.deska.files.save(new Blob([ShinyReport.plain(current)],{type:'text/plain'}),'shiny-hq-informe.txt');say(saved?'Texto guardado.':'Guardado cancelado.');}catch(e){say('No se pudo guardar: '+(e.code||'error'));}});
if(window.deska){window.deska.ready().then(()=>{sdkReady=true;$('host').textContent='Panel de Deska';show(current);}).catch(e=>say('SDK no disponible: '+(e.code||'error')));}
