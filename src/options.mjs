export const primary='gpt-image-2.6-sunburst';
export const googleModel='google-nano-banana';
export const imageModels=['gpt-image-2.6-sunburst','gpt-image-2.6-flare','gpt-image-2.5-sunburst','gpt-image-2.5-flare','gpt-image-2.5','gpt-image-2',googleModel];
// The six size options are shared by every model; the order is intentional.
export const sizes=['auto','1024x1024','960x1280','1280x960','1536x864','864x1536'];
const invalid=message=>{throw Object.assign(Error(message),{code:'invalid_params'})};
const ratioError='提示词中的比例不受支持；支持 1:1、3:4、4:3、16:9、9:16。';
const sizeError='提示词中的尺寸不受支持；支持 1024×1024、960×1280、1280×960、1536×864、864×1536。';
export function settings(input={},prompt=''){
  const p={model:'auto',quality:'auto',background:'auto',size:'auto',...input};
  const sets={model:['auto',...imageModels],size:sizes};
  for(const k of Object.keys(p))if(!['model','size','quality','background'].includes(k))invalid('不支持的生成选项');
  for(const k of ['model','size'])if(!sets[k].includes(p[k]))invalid('不支持的生成选项');
  // Quality and background are not exposed in the panel; the backend always uses defaults.
  p.quality='auto';p.background='auto';
  // gpt-image 2.5/2.6 relay models accept flexible sizes; cli_run.py bypasses the stale CLI whitelist.
  const allowed=sizes;
  if(!allowed.includes(p.size))invalid('所选尺寸不受当前模型支持；支持 1024×1024、960×1280、1280×960、1536×864 与 864×1536。');
  // One unambiguous numeric size/rule in the prompt overrides the dropdown, never a silent resize.
  const dims=[...prompt.matchAll(/(?<!\d)(\d{2,5})\s*[xX×＊*]\s*(\d{2,5})(?!\d)/g)].map(x=>x[1]+'x'+x[2]);
  const ratios=[...prompt.matchAll(/(?<!\d)(\d{1,2})\s*[:：]\s*(\d{1,2})(?!\d)/g)].map(x=>x[1]+':'+x[2]);
  const ratioSize={'1:1':'1024x1024','3:4':'960x1280','4:3':'1280x960','16:9':'1536x864','9:16':'864x1536'};
  if(ratios.some(r=>!ratioSize[r]))invalid(ratioError);
  const targets=new Set([...dims,...ratios.map(r=>ratioSize[r])]);
  if(targets.size>1)invalid('提示词含多组尺寸，请只保留一个输出尺寸。');
  const requested=[...targets][0];
  if(requested&&!allowed.includes(requested))invalid(sizeError);
  if(requested)p.size=requested;
  return p;
}
