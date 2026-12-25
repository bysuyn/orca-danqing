import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {randomUUID,createHash} from 'node:crypto';
import {spawn,execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {settings,primary} from './options.mjs';
import {fileURLToPath} from 'node:url';

const root=path.join(process.env.LOCALAPPDATA || os.tmpdir(),'OrcaImageStudio','jobs-v2');
// Full-size PNG results are written here; override with STUDIO_OUTPUT_DIR.
const saved=process.env.STUDIO_OUTPUT_DIR
  ?path.resolve(process.env.STUDIO_OUTPUT_DIR)
  :path.join(os.homedir(),'Pictures','ImageStudio');
const run=promisify(execFile), runOpts={windowsHide:true,timeout:25000,maxBuffer:256*1024};
const uuid=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
function findOnPath(names){
  for(const dir of (process.env.PATH||'').split(path.delimiter)){
    if(!dir)continue;
    for(const name of names){
      const candidate=path.join(dir,name);
      try{if(fs.statSync(candidate).isFile())return candidate}catch{}
    }
  }
  return null;
}
function resolvePython(){
  const explicit=process.env.STUDIO_PYTHON||process.env.PYTHON;
  if(explicit)return explicit;
  const local=process.env.LOCALAPPDATA;
  if(process.platform==='win32'&&local){
    for(const base of [path.join(local,'Python'),path.join(local,'Programs','Python')]){
      let dirs=[];
      try{dirs=fs.readdirSync(base).sort().reverse()}catch{}
      for(const dir of dirs){
        const exe=path.join(base,dir,'python.exe');
        try{if(fs.statSync(exe).isFile())return exe}catch{}
      }
    }
  }
  const onPath=findOnPath(process.platform==='win32'?['python.exe','py.exe']:['python3','python']);
  if(onPath)return onPath;
  return process.platform==='win32'?'py':'python3';
}
const python=resolvePython();
const runner=fileURLToPath(new URL('./render.py',import.meta.url));
const byteCap=8*1024*1024, chunkCap=96*1024;
const fail=s=>{throw Error(s)};
const safeDir=id=>{if(typeof id!=='string'||!uuid.test(id))fail('无效任务');return path.join(root,id)};
function snapshot(id) {
  const dir=safeDir(id), p=path.join(dir,'state.json');
  const s=JSON.parse(fs.readFileSync(p,'utf8'));
  if(s.status==='running' && Date.now()-fs.statSync(p).mtimeMs>18*60000) return {status:'failed',message:'上次任务已中断，可以重新生成。'};
  return {...s,id};
}
function latest() {
  const file=path.join(root,'latest');
  return fs.existsSync(file)?snapshot(fs.readFileSync(file,'utf8')):{status:'idle'};
}
function prune(){
  // Only known files in this plugin's UUID jobs, after seven days. Never touch saved PNGs.
  for(const x of fs.readdirSync(root,{withFileTypes:true})){
    if(!x.isDirectory()||!uuid.test(x.name))continue;
    const d=safeDir(x.name);
    if(Date.now()-fs.statSync(d).mtimeMs<7*86400000)continue;
    if(fs.existsSync(path.join(root,'latest')) && fs.readFileSync(path.join(root,'latest'),'utf8')===x.name)continue;
    for(const f of fs.readdirSync(d))if(/^(?:image_\d+\.png|preview-\d+\.webp|settings\.json|prompt\.txt|state\.(?:json|tmp)|ref-\d+\.bin|clean-\d+\.png)$/.test(f))fs.unlinkSync(path.join(d,f));
    if(!fs.readdirSync(d).length)fs.rmdirSync(d);
  }
}
export default function activate(orca){
  fs.mkdirSync(root,{recursive:true});prune();
  let draft, lastCatalog, pending;
  const bind=(n,fn)=>orca.panels.handle(n,async(input,ctx)=>{
    if(ctx?.panel?.surface!=='panel'||ctx.panel.contributionId!=='image-studio') fail('未授权面板');
    return fn(input||{});
  });
  const modelPref=path.join(path.dirname(root),'panel-prefs.json'),modelPattern=/^(?:auto|gpt-image-[a-z0-9][a-z0-9._-]{0,63}|google-nano-banana)$/;
  bind('studio.prefsRead',()=>{
    try{const model=JSON.parse(fs.readFileSync(modelPref,'utf8')).model;return {model:modelPattern.test(model)?model:'auto'}}catch{return {model:'auto'}}
  });
  bind('studio.prefsWrite',({model})=>{
    if(typeof model!=='string'||!modelPattern.test(model))fail('无效模型');
    const tmp=modelPref+'.'+randomUUID()+'.tmp';
    try{fs.writeFileSync(tmp,JSON.stringify({model}),{flag:'wx'});fs.renameSync(tmp,modelPref)}finally{fs.rmSync(tmp,{force:true})}
    return {model};
  });
  bind('studio.status',async({id})=>{
    if(!id){
      try{return latest()}catch(e){console.error('[image-studio] latest read failed',e);return {status:'idle'}}
    }
    if(typeof id!=='string'||!uuid.test(id))fail('无效任务');
    let lastErr;
    for(let i=0;i<4;i++){
      try{return snapshot(id)}
      catch(e){lastErr=e;if(i<3)await new Promise(r=>setTimeout(r,50))}
    }
    console.error('[image-studio] status read failed',lastErr);
    return {status:'failed',id,message:'任务状态暂时不可用，请稍后重试。'};
  });
  const historyPref=path.join(path.dirname(root),'panel-history.json'),historyKeyPattern=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}:\d{1,3}$/;
  bind('studio.history',()=>{
    const items=[];
    for(const x of fs.readdirSync(root,{withFileTypes:true})){
      if(!x.isDirectory()||!uuid.test(x.name))continue;
      let s;try{s=JSON.parse(fs.readFileSync(path.join(root,x.name,'state.json'),'utf8'))}catch{continue}
      for(const r of s.results||[]){
        if(!r||r.deleted||!Number.isInteger(r.index)||r.index<1)continue;
        const file=path.join(saved,`绘图-${x.name}-${r.index}.png`);
        let st;try{st=fs.statSync(file)}catch{continue}
        if(!st.isFile()||st.size<=0)continue;
        items.push({id:x.name,index:r.index,width:r.width||0,height:r.height||0,sha256:r.sha256||'',model:s.model||'',mtime:Math.round(st.mtimeMs),finished:s.finished||0,filename:path.basename(file)});
      }
    }
    items.sort((a,b)=>(b.mtime-a.mtime)||(b.finished-a.finished)||(b.index-a.index));
    return {items:items.slice(0,500)};
  });
  bind('studio.historyRead',()=>{
    try{const key=JSON.parse(fs.readFileSync(historyPref,'utf8')).key;return {key:typeof key==='string'&&historyKeyPattern.test(key)?key:''}}catch{return {key:''}}
  });
  bind('studio.historyWrite',({key})=>{
    if(key!==''&&(typeof key!=='string'||!historyKeyPattern.test(key)))fail('无效历史位置');
    const tmp=historyPref+'.'+randomUUID()+'.tmp';
    try{fs.writeFileSync(tmp,JSON.stringify({key:key||''}),{flag:'wx'});fs.renameSync(tmp,historyPref)}finally{fs.rmSync(tmp,{force:true})}
    return {key:key||''};
  });
  const pref=path.join(path.dirname(root),'panel-language.json'),languages=new Set(['auto','zh-CN','en']);
  bind('studio.languageRead',()=>{
    try{const mode=JSON.parse(fs.readFileSync(pref,'utf8')).mode;return {mode:languages.has(mode)?mode:'auto'}}catch{return {mode:'auto'}}
  });
  bind('studio.languageWrite',({mode})=>{
    if(!languages.has(mode))fail('Invalid language');
    const tmp=pref+'.'+randomUUID()+'.tmp';
    try{fs.writeFileSync(tmp,JSON.stringify({mode}),{flag:'wx'});fs.renameSync(tmp,pref)}finally{fs.rmSync(tmp,{force:true})}
    return {mode};
  });
  bind('studio.models',async()=>{
    try{const r=await run(python,['-B',fileURLToPath(new URL('./models.py',import.meta.url))],runOpts);lastCatalog=JSON.parse(r.stdout)}
    catch{lastCatalog={available:false,error:'network',ids:[],known:[],primary:false,fallback:false,autoOrder:[],tested:[],otherImageIds:[],googleImageIds:[],googleChatIds:[],minimaxImageListed:false,googleCredentialConfigured:false,cliSupportsGoogleImage:false,googleNanoBanana:{available:false,reason:'network'}}}
    return lastCatalog;
  });
  bind('studio.prepare',({prompt,sizes,options})=>{
    if(latest().status==='running')fail('已有任务正在生成');
    if(typeof prompt!=='string'||!prompt.trim()||[...prompt].length>32000)return {error:'提示词须为 1 至 32000 个字符。'};
    if(!Array.isArray(sizes)||sizes.length>16||sizes.some(x=>!Number.isSafeInteger(x)||x<=0||x>byteCap)||sizes.reduce((a,b)=>a+b,0)>2*byteCap)return {error:'限 16 张；单张 8 MiB，合计 16 MiB。'};
    let opts;try{opts=settings(options,prompt)}catch(e){return {error:e.message}}
    const google=opts.model==='google-nano-banana';
    if(opts.model!=='auto'){
      const listed=google?!!lastCatalog?.googleNanoBanana?.available:(!!lastCatalog?.available&&!!lastCatalog.ids?.includes(opts.model));
      if(!listed)return {error:'当前目录未验证此模型；请刷新模型列表。'};
    }
    if(google&&sizes.length>3)return {error:'Nano Banana 最多使用 3 张参考图；请移除多余图片或换用其他模型。'};
    if(google&&[...prompt.trim()].length>15000)return {error:'Nano Banana 提示词过长；请缩短后重试。'};
    draft={id:randomUUID(),opts,prompt:prompt.trim(),sizes,parts:sizes.map(()=>[]),bytes:sizes.map(()=>0),at:Date.now()};
    return {id:draft.id};
  });
  function get(id){if(!draft||draft.id!==id||Date.now()-draft.at>120000)fail('输入已过期，请重试');return draft}
  bind('studio.chunk',({id,i,b64,offset})=>{
    const d=get(id);
    if(!Number.isInteger(i)||i<0||i>=d.sizes.length||typeof b64!=='string'||!b64.length||b64.length>chunkCap*4/3||!(/^[\w+/]+=*$/).test(b64)||offset!==d.bytes[i])fail('无效上传');
    const buf=Buffer.from(b64,'base64');
    if(buf.length+offset>d.sizes[i]||buf.toString('base64')!==b64)fail('无效上传');
    d.parts[i].push(buf);d.bytes[i]+=buf.length;d.at=Date.now();
    return {ok:true};
  });
  bind('studio.start',({id})=>{
    const d=get(id);if(latest().status==='running'||d.bytes.some((n,i)=>n!==d.sizes[i]))fail('任务忙或参考图不完整');
    const dir=safeDir(id);
    fs.mkdirSync(dir);draft=null;
    fs.writeFileSync(path.join(dir,'prompt.txt'),d.prompt);
    fs.writeFileSync(path.join(dir,'settings.json'),JSON.stringify(d.opts));
    d.parts.forEach((chunks,i)=>fs.writeFileSync(path.join(dir,'ref-'+String(i).padStart(2,'0')+'.bin'),Buffer.concat(chunks)));
    const state=path.join(dir,'state.json');
    const initialModel=d.opts.model==='auto'?(lastCatalog?.autoOrder?.[0]||(lastCatalog?.googleNanoBanana?.available?'google-nano-banana':primary)):d.opts.model;
    fs.writeFileSync(state,JSON.stringify({status:'running',model:initialModel}));
    fs.writeFileSync(path.join(root,'latest'),id);
    const child=spawn(python,['-B',runner,dir,saved],{stdio:'ignore',windowsHide:true,shell:false});
    const failed=()=>{if(snapshot(id).status==='running'){
      fs.writeFileSync(state,JSON.stringify({status:'failed',message:'本机 Python 后台未能完成任务，请检查运行环境。'}));
      for(const f of fs.readdirSync(dir))if(/^(?:prompt\.txt|ref-\d+\.bin|clean-\d+\.png)$/.test(f))fs.unlinkSync(path.join(dir,f));
    }};
    child.once('error',failed); child.once('exit',(code)=>{if(code!==0)failed()});child.unref();
    return {id,status:'running'};
  });
  function asset({id,index},verify=false){
    const s=snapshot(id), r=s.results?.find(x=>x.index===index&&!x.deleted);
    if(s.status!=='done'||!r||!Number.isInteger(index)||index<1||index>10)fail('结果不存在');
    const file=path.join(saved,'绘图-'+id+'-'+index+'.png');
    if(fs.realpathSync.native(file).toLowerCase()!==file.toLowerCase()||!fs.lstatSync(file).isFile())fail('结果位置已改变');
    if(verify&&createHash('sha256').update(fs.readFileSync(file)).digest('hex')!==r.sha256)fail('原文件已被更改');
    return {s,r,file};
  }
  bind('studio.preview',p=>{asset(p);return {base64:fs.readFileSync(path.join(safeDir(p.id),'preview-'+p.index+'.webp')).toString('base64')}});
  bind('studio.exportChunk',p=>{
    const offset=p?.offset;
    if(!Number.isSafeInteger(offset)||offset<0)fail('无效导出');
    const {file}=asset(p,offset===0);
    const size=fs.statSync(file).size;
    if(!size||offset>=size)fail('无效导出');
    const len=Math.min(32*1024,size-offset),buf=Buffer.allocUnsafe(len),fd=fs.openSync(file,'r');
    try{const n=fs.readSync(fd,buf,0,len,offset);if(n!==len)fail('无效导出')}finally{fs.closeSync(fd)}
    return {name:path.basename(file),total:size,offset,base64:buf.toString('base64')};
  });
  bind('studio.copy',async p=>{
    const {file}=asset(p,true);
    const ps=path.join(process.env.SystemRoot,'System32','WindowsPowerShell','v1.0','powershell.exe');
    const cmd="$ErrorActionPreference='Stop';Add-Type -AssemblyName System.Windows.Forms,System.Drawing;$im=[Drawing.Image]::FromFile($env:STUDIO_RESULT_PNG);try{[Windows.Forms.Clipboard]::SetImage($im)}finally{$im.Dispose()}";
    await run(ps,['-NoProfile','-NonInteractive','-STA','-Command',cmd],{...runOpts,env:{SystemRoot:process.env.SystemRoot,TEMP:os.tmpdir(),STUDIO_RESULT_PNG:file}});return {ok:true};
  });
  bind('studio.confirmDelete',p=>{asset(p,true);pending={id:p.id,index:p.index,token:randomUUID(),until:Date.now()+60000};return {token:pending.token}});
  bind('studio.delete',p=>{
    if(!pending||p.id!==pending.id||p.index!==pending.index||p.token!==pending.token||Date.now()>pending.until)fail('删除确认已失效');
    pending=null;const {s,r,file}=asset(p,true);fs.unlinkSync(file);r.deleted=true;
    const dir=safeDir(p.id);const tmp=path.join(dir,'state.tmp');fs.writeFileSync(tmp,JSON.stringify(s));fs.renameSync(tmp,path.join(dir,'state.json'));
    fs.rmSync(path.join(dir,'preview-'+p.index+'.webp'),{force:true});return {ok:true};
  });
}
