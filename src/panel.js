'use strict';
const $=id=>document.getElementById(id), refs=[];
const partSize=40*1024;
const say=uiLanguage.bind;
const composer=$('composer');
const SHORT={'gpt-image-2.6-sunburst':'2.6 Sunburst','gpt-image-2.6-flare':'2.6 Flare','gpt-image-2.5-sunburst':'2.5 Sunburst','gpt-image-2.5-flare':'2.5 Flare','gpt-image-2.5':'2.5','gpt-image-2':'2','google-nano-banana':'Nano Banana'};
const SIZE_OPTIONS=[
 {value:'auto',ratio:'自动',dims:'',w:1,h:1,auto:true},
 {value:'1024x1024',ratio:'1:1',dims:'1024×1024',w:1,h:1},
 {value:'960x1280',ratio:'3:4',dims:'960×1280',w:3,h:4},
 {value:'1280x960',ratio:'4:3',dims:'1280×960',w:4,h:3},
 {value:'1536x864',ratio:'16:9',dims:'1536×864',w:16,h:9},
 {value:'864x1536',ratio:'9:16',dims:'864×1536',w:9,h:16},
];
const TICK='<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.4 4.4L19 7.2"/></svg>';
const LOCK='<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>';
const REFRESH='<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.3-4.3L4 8.5M4 4v4.5h4.5"/><path d="M4 13a8 8 0 0 0 14.3 4.3L20 15.5M20 20v-4.5h-4.5"/></svg>';
const SPARK='<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.7 5.1L19 10l-5.3 1.9L12 17l-1.7-5.1L5 10l5.3-1.9L12 3Z"/><path d="M19 15.5l.7 2.1 2.1.7-2.1.7-.7 2.1-.7-2.1-2.1-.7 2.1-.7.7-2.1Z"/></svg>';

let catalog=null,busy=false,fetching=false,current='',deleting=null,prefLoaded=false,initialized=false,savedModel='auto';
let openPopover=null,viewerOpener=null;
let historyItems=[],page=0,savedKey='',historyPrefLoaded=false;

async function req(name,payload={}){
  for(let attempt=0;;attempt++){
    try{return await window.orca.plugin.request('studio.'+name,payload)}
    catch(e){
      const code=e?.code,msg=String(e?.message||'');
      const retryable=code==='rate_limited'||/too many calls|rate_limited/i.test(msg);
      if(retryable&&attempt<4){
        const wait=Math.min(4000,Math.max(200,Number.isFinite(e?.retryAfterMs)?e.retryAfterMs:400*(attempt+1)));
        await new Promise(r=>setTimeout(r,wait));
        continue;
      }
      console.error('[image-studio] request failed',name,code||'',msg);
      throw e;
    }
  }
}
function friendlyError(e){
  const code=e?.code,msg=String(e?.message||'');
  if(code==='too_large'||/message too large|too_large/i.test(msg))return '请求内容过大：请缩短提示词或减少参考图后重试。';
  if(code==='rate_limited'||/too many calls|rate_limited/i.test(msg))return '操作过于频繁，已自动重试仍失败，请稍后再试。';
  if(code==='timeout'||/host did not answer|timed out/i.test(msg))return '绘图后台响应超时，请重试。';
  return '未能连接绘图后台，请重开面板后重试。';
}

const currentModel=()=>$('model').value;
const isGoogle=()=>currentModel()==='google-nano-banana';
function modelLabel(id){return id==='auto'?'自动':(SHORT[id]||id.replace(/^gpt-image-/,'gpt ').replace(/[-_]+/g,' ').trim()||id)}
function isModelAvailable(id){
  if(id==='auto')return true;
  if(id==='google-nano-banana')return !!catalog?.googleNanoBanana?.available;
  return !!(catalog?.available&&Array.isArray(catalog.ids)&&catalog.ids.includes(id));
}
function sizeOption(value){return SIZE_OPTIONS.find(o=>o.value===value)||SIZE_OPTIONS[0]}
function allowedSizes(){return SIZE_OPTIONS}
function note(text,kind='',source=''){say($('status'),text||'');$('status').dataset.kind=kind;$('status').dataset.note=source}
function setGoLabel(){const t=busy?'生成中…':(refs.length?'按参考图生成':'生成图片');say($('goLabel'),t);say($('go'),t,'@aria-label')}
function syncPager(){
  const n=historyItems.length;
  $('pager').hidden=n===0;
  if(!n)return;
  $('pageInfo').textContent=(page+1)+' / '+n;
  $('prevBtn').disabled=busy||page<=0;
  $('nextBtn').disabled=busy||page>=n-1;
}
function syncControls(){
  $('go').disabled=busy;$('go').setAttribute('aria-busy',String(busy));setGoLabel();
  $('drop').disabled=busy;$('prompt').disabled=busy;
  $('modelBtn').disabled=busy;$('sizeBtn').disabled=busy;
  const refresh=$('refresh');if(refresh)refresh.disabled=busy||fetching;
  for(const b of document.querySelectorAll('.ref button'))b.disabled=busy;
  syncPager();
}
function updateModelTrigger(){
  const id=currentModel(),el=$('modelLabel');
  if(id==='auto')say(el,'自动');else el.textContent=modelLabel(id);
  say($('modelBtn'),modelLabel(id),'@title');
  $('modelBtn').classList.toggle('pinned-missing',id!=='auto'&&initialized&&!isModelAvailable(id));
}
function updateSizeTrigger(){
  const o=sizeOption($('size').value),label=$('sizeLabel'),dot=$('sizeDot');
  if(o.auto)say(label,'自动');else label.textContent=o.ratio;
  dot.dataset.ratio=o.auto?'auto':o.ratio;
  if(o.auto){dot.style.width='12px';dot.style.height='12px'}
  else{const max=13,scale=max/Math.max(o.w,o.h);dot.style.width=Math.max(7,Math.round(o.w*scale))+'px';dot.style.height=Math.max(7,Math.round(o.h*scale))+'px'}
  if(o.auto)say($('sizeBtn'),'自动','@title');else $('sizeBtn').title=o.ratio+' · '+o.dims;
}
function applyModelConstraints(){
  const allowed=allowedSizes().map(o=>o.value);
  if(!allowed.includes($('size').value))$('size').value='auto';
  updateModelTrigger();updateSizeTrigger();
  if(openPopover==='size')rebuildSizeGrid();
  syncControls();
}

function positionPopover(pop,trigger){
  pop.hidden=false;pop.style.visibility='hidden';pop.style.left='0px';pop.style.top='0px';
  const vw=document.documentElement.clientWidth||innerWidth,vh=document.documentElement.clientHeight||innerHeight,edge=14;
  const r=trigger.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight;
  let left=Math.min(r.left,vw-w-edge);left=Math.max(edge,left);
  let top=r.bottom+6;
  if(top+h>vh-edge)top=Math.max(edge,r.top-h-6);
  top=Math.min(top,Math.max(edge,vh-h-edge));
  pop.style.left=left+'px';pop.style.top=top+'px';pop.style.visibility='';
}
function closePopovers(){
  for(const [pop,btn] of [[$('modelPopover'),$('modelBtn')],[$('sizePopover'),$('sizeBtn')]]){
    pop.hidden=true;btn.setAttribute('aria-expanded','false');
  }
  openPopover=null;
}
function modelItems(){
  const cur=currentModel(),list=[{id:'auto'}];
  if(catalog?.googleNanoBanana?.available)list.push({id:'google-nano-banana'});
  for(const id of (Array.isArray(catalog?.ids)?catalog.ids:[]))if(!list.some(x=>x.id===id))list.push({id});
  if(cur!=='auto'&&!list.some(x=>x.id===cur))list.push({id:cur,unavailable:true});
  return list;
}
function rebuildModelPopover(){
  const pop=$('modelPopover');pop.replaceChildren();
  const head=document.createElement('div');head.className='pop-head pop-head-row';
  const title=document.createElement('span');say(title,'模型');head.append(title);
  const refresh=document.createElement('button');refresh.type='button';refresh.id='refresh';refresh.className='pop-refresh';
  refresh.innerHTML=REFRESH;const rl='刷新当前接口模型';say(refresh,rl,'@title');say(refresh,rl,'@aria-label');
  refresh.disabled=busy||fetching;refresh.onclick=e=>{e.stopPropagation();models()};head.append(refresh);
  pop.append(head);
  const list=document.createElement('div');list.className='model-list';
  for(const item of modelItems()){
    const b=document.createElement('button');b.type='button';b.className='model-item';b.dataset.model=item.id;
    b.setAttribute('role','option');b.setAttribute('aria-selected',String(item.id===currentModel()));
    if(item.unavailable){b.disabled=true;b.dataset.unavailable='true';say(b,'当前所选模型不可用','@title')}
    const glyph=document.createElement('span');glyph.className='glyph';glyph.setAttribute('aria-hidden','true');
    const name=document.createElement('span');name.className='name';
    if(item.id==='auto')say(name,'自动 · 最佳可用');else name.textContent=SHORT[item.id]||modelLabel(item.id);
    const lock=document.createElement('span');lock.className='lock';lock.innerHTML=LOCK;
    const tick=document.createElement('span');tick.className='tick';tick.innerHTML=TICK;
    b.append(glyph,name,lock,tick);
    b.onclick=()=>{if(!item.unavailable)chooseModel(item.id)};
    list.append(b);
  }
  pop.append(list);
}
function toggleModelPopover(){
  if(busy)return;
  if(openPopover==='model'){closePopovers();return}
  closePopovers();rebuildModelPopover();
  $('modelBtn').setAttribute('aria-expanded','true');openPopover='model';
  positionPopover($('modelPopover'),$('modelBtn'));
}
function chooseModel(id){
  if(busy)return;closePopovers();
  $('model').value=id;applyModelConstraints();
  if($('status').dataset.note==='model')note('');
  req('prefsWrite',{model:id}).catch(()=>{});
}
function rebuildSizeGrid(){
  const grid=$('sizeGrid');grid.replaceChildren();
  const list=allowedSizes(),cur=$('size').value;
  for(const o of list){
    const b=document.createElement('button');b.type='button';b.className='size-tile';
    b.dataset.size=o.value;b.setAttribute('aria-pressed',String(o.value===cur));
    const icon=document.createElement('span');icon.className='ratio-icon';
    if(o.auto){icon.innerHTML=SPARK}
    else{const i=document.createElement('i');const max=22,scale=max/Math.max(o.w,o.h);i.style.width=Math.max(9,Math.round(o.w*scale))+'px';i.style.height=Math.max(9,Math.round(o.h*scale))+'px';icon.append(i)}
    const txt=document.createElement('span');txt.className='size-txt';
    const bEl=document.createElement('b');
    if(o.auto)say(bEl,'自动');else bEl.textContent=o.ratio;
    txt.append(bEl);
    if(!o.auto){const s=document.createElement('small');s.textContent=o.dims;txt.append(s)}
    b.append(icon,txt);
    b.onclick=()=>chooseSize(o.value);
    grid.append(b);
  }
}
function toggleSizePopover(){
  if(busy)return;
  if(openPopover==='size'){closePopovers();return}
  closePopovers();rebuildSizeGrid();
  $('sizeBtn').setAttribute('aria-expanded','true');openPopover='size';
  positionPopover($('sizePopover'),$('sizeBtn'));
}
function chooseSize(value){
  if(busy)return;closePopovers();
  const allowed=allowedSizes().map(o=>o.value);
  if(!allowed.includes(value))return;
  $('size').value=value;updateSizeTrigger();
}
$('modelBtn').onclick=toggleModelPopover;
$('sizeBtn').onclick=toggleSizePopover;
document.addEventListener('pointerdown',e=>{
  if(!openPopover)return;
  const pop=openPopover==='model'?$('modelPopover'):$('sizePopover');
  const trig=openPopover==='model'?$('modelBtn'):$('sizeBtn');
  if(!pop.contains(e.target)&&!trig.contains(e.target))closePopovers();
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    if(openPopover){e.preventDefault();closePopovers();return}
    if(!$('viewer').hidden){e.preventDefault();closeViewer()}
  }
});
window.addEventListener('resize',()=>{if(openPopover)closePopovers()});
window.addEventListener('wheel',()=>{if(openPopover)closePopovers()},{passive:true});
window.addEventListener('touchmove',()=>{if(openPopover)closePopovers()},{passive:true});

async function models(){
  fetching=true;syncControls();
  try{
    if(!prefLoaded){
      try{const p=await req('prefsRead');savedModel=p&&typeof p.model==='string'&&p.model?p.model:'auto'}catch{savedModel='auto'}
      prefLoaded=true;
    }
    if(!initialized){$('model').value=savedModel||'auto';initialized=true}
    try{const m=await req('models');catalog=m}
    catch{catalog={available:false,ids:[],googleNanoBanana:{available:false}}}
    applyModelConstraints();
    if(currentModel()!=='auto'&&!isModelAvailable(currentModel()))note('已选模型当前不可用，请刷新或改选其他模型。','failed','model');
    else if($('status').dataset.note==='model')note('');
    if(openPopover==='model'){rebuildModelPopover();positionPopover($('modelPopover'),$('modelBtn'))}
  }finally{fetching=false;syncControls()}
}
function lock(active){busy=active;if(active)closePopovers();syncControls()}
function updateRefs(){
  $('refs').replaceChildren();
  refs.forEach((r,i)=>{
    const box=document.createElement('div'),img=document.createElement('img'),del=document.createElement('button');
    box.className='ref';img.src=r.url;say(img,'参考图 '+(i+1),'@alt');del.type='button';del.textContent='×';
    const label='移除参考图 '+(i+1);say(del,label,'@title');say(del,label,'@aria-label');
    del.onclick=()=>{URL.revokeObjectURL(r.url);refs.splice(i,1);updateRefs()};
    box.append(img,del);$('refs').append(box);
  });
  syncControls();
}
function limitError(files){
  const all=[...refs.map(r=>({size:r.file.size})),...files];
  if(all.length>16||all.some(f=>!f.size||f.size>8388608)||all.reduce((a,f)=>a+f.size,0)>16777216)return '参考图限 16 张单帧 PNG、JPEG、WebP；每张不超过 8 MiB，合计不超过 16 MiB。';
  if(isGoogle()&&all.length>3)return 'Nano Banana 最多使用 3 张参考图；请移除多余图片或换用其他模型。';
  return '';
}
async function add(files){
  if(busy)return false;files=Array.from(files);
  if(files.some(f=>!['image/png','image/jpeg','image/webp'].includes(f.type))){note('参考图限 16 张单帧 PNG、JPEG、WebP；每张不超过 8 MiB，合计不超过 16 MiB。','failed');return false}
  const err=limitError(files);
  if(err){note(err,'failed');return false}
  for(const file of files)refs.push({file,url:URL.createObjectURL(file)});
  updateRefs();return true;
}
$('drop').onclick=()=>{if(!busy)$('picker').click()};
$('picker').onchange=e=>{add(e.target.files);e.target.value=''};
for(const n of ['dragover','drop'])document.addEventListener(n,e=>{e.preventDefault();if(n==='drop'){composer.classList.remove('over');add(e.dataTransfer.files)}else composer.classList.add('over')});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)composer.classList.remove('over')});
document.addEventListener('paste',e=>{const fs=Array.from(e.clipboardData?.items||[]).filter(i=>i.kind==='file').map(i=>i.getAsFile()).filter(Boolean);if(fs.length){e.preventDefault();add(fs)}});

/* History pagination: browse all saved results, one page at a time. */
const itemKey=it=>it?`${it.id}:${it.index}`:'';
async function fetchHistory(){
  const r=await req('history');
  historyItems=Array.isArray(r?.items)?r.items:[];
}
async function renderCurrent(){
  $('results').replaceChildren();
  const it=historyItems[page];
  if(it){
    try{await display({id:it.id},{index:it.index,width:it.width,height:it.height})}
    catch(e){console.error('[image-studio] display failed',e)}
  }
  syncPager();
}
async function loadHistory(preferKey=null,prefer=false){
  await fetchHistory();
  let key;
  if(prefer){key=preferKey||''}
  else{
    if(!historyPrefLoaded){
      try{const p=await req('historyRead');savedKey=p&&typeof p.key==='string'?p.key:''}catch{savedKey=''}
      historyPrefLoaded=true;
    }
    key=savedKey;
  }
  let idx=key?historyItems.findIndex(it=>itemKey(it)===key):-1;
  page=idx>=0?idx:0;
  if(page>=historyItems.length)page=Math.max(0,historyItems.length-1);
  await renderCurrent();
}
function persistKey(){
  const key=itemKey(historyItems[page]);
  if(key===savedKey)return;
  savedKey=key;req('historyWrite',{key}).catch(()=>{});
}
async function goPage(delta){
  if(busy||!historyItems.length)return;
  const next=Math.max(0,Math.min(historyItems.length-1,page+delta));
  if(next===page)return;
  page=next;note('');
  await renderCurrent();persistKey();
}
async function refreshHistoryAfterDelete(){
  const oldPage=page;
  try{await fetchHistory()}catch(e){console.error('[image-studio] history refresh failed',e)}
  page=historyItems.length?Math.min(oldPage,historyItems.length-1):0;
  note('');
  await renderCurrent();persistKey();
}
$('prevBtn').onclick=()=>goPage(-1);
$('nextBtn').onclick=()=>goPage(1);

$('cancel').onclick=()=>$('confirm').close();
$('confirm').onclose=()=>{if(!$('confirm').open)deleting=null};
$('remove').onclick=async()=>{
  const target=deleting;if(!target)return;$('confirm').close();
  try{
    await req('delete',{...target.p,token:target.token});
    await refreshHistoryAfterDelete();
    if(!historyItems.length)note('');
  }catch{note('删除未完成；确认已过期或文件已改变。','failed')}
};
async function readExport(p){
  const chunks=[];let total=null,name='',offset=0;
  while(total===null||offset<total){
    const r=await req('exportChunk',{...p,offset});
    if(!r||typeof r.base64!=='string'||!Number.isSafeInteger(r.total)||r.total<=0||r.total>64*1024*1024)throw Error('invalid export');
    if(total===null){total=r.total;name=r.name||''}
    const bin=atob(r.base64),c=new Uint8Array(bin.length);
    for(let i=0;i<bin.length;i++)c[i]=bin.charCodeAt(i);
    if(!c.length)throw Error('invalid export');
    chunks.push(c);offset+=c.length;
    if(offset>total||chunks.length>4096)throw Error('invalid export');
  }
  const out=new Uint8Array(total);let pos=0;
  for(const c of chunks){if(pos+c.length>total)throw Error('invalid export');out.set(c,pos);pos+=c.length}
  if(pos!==total)throw Error('invalid export');
  return {bytes:out,name};
}
async function saveResultAs(p){
  if(!window.orca?.files?.saveAs)throw Error('saveAs unavailable');
  const {bytes,name}=await readExport(p);
  return window.orca.files.saveAs({suggestedName:name||('绘图-'+p.id+'-'+p.index+'.png'),mimeType:'image/png',data:bytes});
}
function closeViewer(){
  if($('viewer').hidden)return;
  $('viewer').hidden=true;$('viewerImg').removeAttribute('src');
  if(viewerOpener&&document.contains(viewerOpener))viewerOpener.focus();
  viewerOpener=null;
}
async function openViewer(p,opener){
  try{
    const preview=await req('preview',p);
    if(!preview?.base64)throw Error('preview unavailable');
    const img=$('viewerImg');img.src='data:image/webp;base64,'+preview.base64;say(img,'图片预览','@alt');
    viewerOpener=opener||null;$('viewer').hidden=false;$('viewerClose').focus();
  }catch(e){console.error('[image-studio] preview failed',e);note('预览暂不可用','failed')}
}
$('viewerClose').onclick=closeViewer;
$('viewer').onclick=e=>{if(e.target===$('viewer'))closeViewer()};

async function display(s,item){
  const p={id:s.id,index:item.index},box=document.createElement('figure'),frame=document.createElement('div'),img=document.createElement('img'),buttons=document.createElement('div');
  const preview=await req('preview',p).catch(e=>{console.error('[image-studio] preview failed',e);return null});
  box.className='result';frame.className='frame';
  if(preview?.base64){img.src='data:image/webp;base64,'+preview.base64;say(img,'第 '+item.index+' 张生成结果','@alt');img.width=item.width;img.height=item.height;frame.append(img)}
  else{frame.classList.add('missing');const ph=document.createElement('span');say(ph,'预览暂不可用');frame.append(ph)}
  buttons.className='actions';
  for(const [action,label] of [['open','在 Orca 打开'],['copy','复制图片'],['saveAs','另存为'],['confirmDelete','删除']]){
    const b=document.createElement('button');b.type='button';say(b,label);
    if(action==='open')say(b,'在当前窗口预览','@title');
    b.onclick=async()=>{
      b.disabled=true;
      try{
        if(action==='open'){await openViewer(p,b);return}
        if(action==='saveAs'){const res=await saveResultAs(p);if(res?.status!=='saved')console.debug('[image-studio] saveAs cancelled');return}
        const v=await req(action,p);
        if(action==='confirmDelete'){deleting={p,token:v.token};say($('target'),'仅删除第 '+p.index+' 张已保存的 PNG，不影响其他结果。');$('confirm').showModal()}
      }catch(e){
        console.error('[image-studio] action failed',action,e);
        if(action==='saveAs')note('另存为失败：请检查保存位置或重试。','failed');
        else if(action==='copy')note(String(e?.message||'').includes('暂不支持复制图片')?'当前平台暂不支持复制图片，请使用另存为。':'复制失败：请检查原文件或重试。','failed');
        else if(action==='confirmDelete')note('删除确认失败，请重试。','failed');
      }finally{b.disabled=false}
    };buttons.append(b)
  }
  box.append(frame,buttons);$('results').append(box);
}
function b64(bytes){let s='';for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(s)}

async function syncJob(s,initial){
  if(s.status==='running'){lock(true);note('正在生成…','running');return 'running'}
  if(s.status==='failed'){lock(false);note(s.message||'生成失败，请重试。','failed');return 'stop'}
  if(s.status==='done'){
    if(initial){
      const it=historyItems[page];
      if(it&&it.id===s.id&&s.message)note(s.message,'done');else note('');
      lock(false);
    }else{
      const first=(s.results||[]).find(r=>r&&!r.deleted);
      await loadHistory(first?`${s.id}:${first.index}`:'',true);
      persistKey();
      note(s.message||'',s.message?'done':'');
      lock(false);
    }
    return 'stop';
  }
  if(initial){note('');lock(false)}
  return 'stop';
}
async function follow(s,initial=false){
  let state=s;
  try{
    let r=await syncJob(state,initial);
    while(r==='running'){
      await new Promise(r=>setTimeout(r,1200));
      state=await req('status',{id:current});
      r=await syncJob(state,false);
    }
  }catch(e){console.error('[image-studio] follow failed',e);lock(false);note(friendlyError(e),'failed')}
}
function failed(e){if(e)console.error('[image-studio] follow failed',e);lock(false);note(friendlyError(e),'failed')}
$('form').onsubmit=async e=>{
  e.preventDefault();if(busy)return;
  if(currentModel()!=='auto'&&!isModelAvailable(currentModel())){note('已选模型当前不可用，请刷新或改选其他模型。','failed','model');return}
  const prompt=$('prompt').value.trim();if(!prompt){note('请先填写提示词。','failed');$('prompt').focus();return}
  if([...prompt].length>32000){note('提示词超过 32000 个字符。','failed');return}
  lock(true);note('正在准备输入…','running');
  let phase='prepare';
  try{
    const options={model:currentModel(),size:$('size').value};
    const {id,error}=await req('prepare',{prompt,sizes:refs.map(r=>r.file.size),options});
    if(error){note(error,'failed');lock(false);return}current=id;
    phase='upload';
    for(let i=0;i<refs.length;i++){const src=refs[i].file;for(let offset=0;offset<src.size;offset+=partSize){
      note('正在读取参考图 '+(i+1)+' / '+refs.length+' · '+Math.floor(offset*100/src.size)+'%','running');
      const bytes=new Uint8Array(await src.slice(offset,offset+partSize).arrayBuffer());await req('chunk',{id,i,offset,b64:b64(bytes)});
    }}
    phase='start';
    await follow(await req('start',{id}));
  }catch(err){
    console.error('[image-studio] submit failed',phase,err);
    if(phase==='upload'){lock(false);note('参考图未传完，本次没有提交给图像接口。请重新选择图片并重试。','failed')}
    else failed(err)
  }
};
updateModelTrigger();updateSizeTrigger();rebuildSizeGrid();syncControls();
models();
lock(true);
(async()=>{
  try{await loadHistory(null,false)}catch(e){console.error('[image-studio] history failed',e);historyItems=[];page=0;syncPager()}
  try{const s=await req('status');current=s.id||'';await follow(s,true)}catch(e){failed(e)}
})();
