'use strict';
// The worker and persisted job records use Chinese messages. Keep the original
// UI message and its bindings so switching locales never re-runs a job.
const uiLanguage=(()=>{
  const en=new Map(Object.entries({
    '丹青':'Orca Danqing','生成设置':'Generation settings','生成结果':'Results','高级设置':'Advanced settings',
    '添加参考图':'Add references','关闭':'Close','更多比例':'More ratios',
    '自动 · 最佳可用':'Auto · best available','自动 · Sunburst 2.6 优先':'Auto · Sunburst 2.6 first',
    'Antigravity 内置图像工具':'Antigravity built-in image tool',
    '本机 Antigravity 图像工具不可用。':'Local Antigravity image tool is unavailable.',
    '此接口已实测生图与编辑。':'Generation and editing tested on this endpoint.',
    '目录已列；尚未实测出图。':'Listed in the catalog; image output not tested.',
    '未在目录发现；不可选。':'Not listed in the catalog; unavailable.',
    '目录不可用，无法核实此型号。':'Catalog unavailable; this model could not be verified.',
    '目录不可用，无法核实其他型号。':'Catalog unavailable; other models could not be verified.',
    '未发现 Gemini 或 MiniMax 生图型号。':'No Gemini or MiniMax image models found.',
    '未发现 Google/Gemini 图像型号。':'No Google/Gemini image model found.',
    '目录含其他图像型号；当前 CLI 无适配。':'Other image models are listed; this CLI has no adapter for them.',
    '当前目录未列出 2.6。':'The catalog does not list 2.6.',
    '当前目录没有可用的 gpt-image 型号。':'No usable gpt-image model in the catalog.',
    '绘图台':'Orca Danqing','提示词':'Prompt','描述画面，或写下要修改的地方…':'Describe the image or the changes you want…',
    '参考图':'Reference images','可选 · 最多 16 张':'Optional · up to 16','＋　拖入、粘贴或选择图片':'+  Drop, paste or choose images',
    'PNG、JPEG、WebP；单张 8 MiB，合计 16 MiB':'PNG, JPEG or WebP; 8 MiB per image, 16 MiB total',
    '模型':'Model','模型与来源':'Models & sources','来源':'Sources',
    '刷新当前接口模型':'Refresh available models','背景':'Background','数量':'Quantity','质量':'Quality','尺寸':'Size','比例':'Aspect ratio',
    '减少数量':'Decrease quantity','增加数量':'Increase quantity','生成选项':'Generation options',
    'Nano Banana 每次 1 张':'Nano Banana returns one image at a time.',
    'Nano Banana 不支持此选项':'Nano Banana does not support this option.',
    '预览暂不可用':'Preview unavailable',
    '上一张':'Previous image','下一张':'Next image',
    '提示词中的比例不受支持；支持 1:1、3:4、4:3、16:9、9:16。':'Unsupported prompt aspect ratio. Choose 1:1, 3:4, 4:3, 16:9 or 9:16.',
    '提示词中的尺寸不受支持；支持 1024×1024、960×1280、1280×960、1536×864、864×1536。':'Unsupported prompt size. Choose 1024×1024, 960×1280, 1280×960, 1536×864 or 864×1536.',
    '所选尺寸不受当前模型支持；支持 1024×1024、960×1280、1280×960、1536×864 与 864×1536。':'The selected size is not supported; choose 1024×1024, 960×1280, 1280×960, 1536×864 or 864×1536.',
    '提示词中的比例不受支持；支持 1:1、3:2、2:3、4:3、3:4、16:9、9:16。':'Unsupported prompt aspect ratio. Choose 1:1, 3:2, 2:3, 4:3, 3:4, 16:9 or 9:16.',
    '提示词中的尺寸不受支持；支持 1024×1024、1536×1024、1024×1536、1280×960、960×1280、1536×864、864×1536、2048×2048、3840×2160。':'Unsupported prompt size. Choose 1024×1024, 1536×1024, 1024×1536, 1280×960, 960×1280, 1536×864, 864×1536, 2048×2048 or 3840×2160.',
    '所选尺寸不受当前模型支持；支持 1024×1024、1536×1024、1024×1536、1280×960、960×1280、1536×864、864×1536、2048×2048 与 3840×2160。':'The selected size is not supported; choose 1024×1024, 1536×1024, 1024×1536, 1280×960, 960×1280, 1536×864, 864×1536, 2048×2048 or 3840×2160.',

    '选择参考图':'Choose reference images','上一级':'Up one folder','图片':'Pictures','下载':'Downloads','桌面':'Desktop',
    '添加':'Add','正在读取…':'Reading…','此文件夹没有图片':'No images in this folder',
    '无法读取文件夹，请重试。':'Could not read this folder. Try again.',
    '无法读取所选图片，请重试。':'Could not read the selected images. Try again.',

    '在当前窗口预览':'Preview in this window','图片预览':'Image preview','关闭预览':'Close preview',
    '当前所选模型不可用':'The selected model is unavailable',
    '复制失败：请检查原文件或重试。':'Copy failed. Check the original file and try again.',
    '当前平台暂不支持复制图片，请使用另存为。':'Copying images to the clipboard is not supported on this platform. Use Save as instead.',
    '删除确认失败，请重试。':'Delete confirmation failed. Try again.',
    '已选模型当前不可用，请刷新或改选其他模型。':'The selected model is currently unavailable. Refresh or choose another model.',
    '请求内容过大：请缩短提示词或减少参考图后重试。':'The request is too large. Shorten the prompt or use fewer reference images and try again.',
    '操作过于频繁，已自动重试仍失败，请稍后再试。':'Too many requests. Automatic retries failed; try again shortly.',
    '绘图后台响应超时，请重试。':'Orca Danqing timed out. Try again.',
    '任务状态暂时不可用，请稍后重试。':'Job status is temporarily unavailable. Try again shortly.',
    'Nano Banana 每次只生成 1 张。':'Nano Banana generates one image per job.',
    'Nano Banana 不支持质量或背景选项。':'Nano Banana does not support quality or background options.',
    'Nano Banana 最多使用 3 张参考图；请移除多余图片或换用其他模型。':'Nano Banana accepts at most 3 reference images. Remove extras or choose another model.',
    'Nano Banana 提示词过长；请缩短后重试。':'The prompt is too long for Nano Banana. Shorten it and try again.',
    '按请求提交；若返回图像不符合透明设置，将提示。':'A warning appears if the image does not match your transparency setting.',
    '数量为单次请求值。上游可能少返回，不会自动补单。':'Images requested per job. Fewer may be returned; no extra requests are placed.',
    '将所选质量传给接口；仅凭返回像素无法独立确认质量档。':'The quality setting is sent to the API. It cannot be verified from the pixels alone.',
    '自动':'Auto','不透明':'Opaque','透明':'Transparent','自动（1 张）':'Auto (1 image)','低':'Low','中':'Medium','高':'High',
    '生成图片':'Generate image','按参考图生成':'Generate with references','生成中…':'Generating…',
    '等待生成':'No images yet.','当前没有已保存的结果。':'No saved results remain.',
    '删除这张结果图？':'Delete this image?','取消':'Cancel','确认删除':'Delete image','删除':'Delete',
    '在 Orca 打开':'Open in Orca','复制图片':'Copy image','另存为':'Save as…','已删除该结果。':'Image deleted.',
    '已另存为。':'Saved to the selected location.','已取消另存为。':'Save cancelled.',
    '当前环境不支持另存为。':'Saving is not available in this environment.',
    '另存为失败：请检查保存位置或重试。':'Save failed. Check the location and try again.',
    '删除未完成；确认已过期或文件已改变。':'Could not delete the image. The confirmation expired or the file changed.',
    '已在 Orca 打开。':'Opened in Orca.','已复制图片。':'Image copied.',
    '参考图限 16 张单帧 PNG、JPEG、WebP；每张不超过 8 MiB，合计不超过 16 MiB。':'Choose up to 16 single-frame PNG, JPEG or WebP images; 8 MiB each, 16 MiB total.',
    '模型目录暂不可用，未添加手选项。':'Model catalog unavailable. No manual selections were added.',
    '模型目录不可用。':'Model catalog unavailable.','正在生成…':'Generating…',
    '生成失败，请重试。':'Generation failed. Please try again.','未能连接绘图后台，请重开面板后重试。':'Could not reach Orca Danqing. Reopen the panel and try again.',
    '请先填写提示词。':'Enter a prompt first.','提示词超过 32000 个字符。':'The prompt is longer than 32,000 characters.',
    '正在准备输入…':'Preparing input…','参考图未传完，本次没有提交给图像接口。请重新选择图片并重试。':'Reference upload did not finish. Nothing was submitted. Choose the images and try again.',
    '提示词须为 1 至 32000 个字符。':'Enter a prompt of 1 to 32,000 characters.','限 16 张；单张 8 MiB，合计 16 MiB。':'Limit: 16 images, 8 MiB each and 16 MiB total.',
    '当前目录未验证此模型；请刷新模型列表。':'This model was not verified. Refresh the model list.',
    '不支持的生成选项':'Unsupported generation option.',
    '提示词中的比例不能由当前模型精确指定；支持 1:1、3:2、2:3；gpt-image-2 与 Nano Banana 另支持 4:3、3:4、16:9、9:16。':'Unsupported prompt aspect ratio. Choose 1:1, 3:2 or 2:3; gpt-image-2 and Nano Banana also support 4:3, 3:4, 16:9 and 9:16.',
    '提示词含多组尺寸，请只保留一个输出尺寸。':'The prompt contains conflicting sizes. Specify one output size.',
    '提示词中的尺寸不受当前模型支持；支持 1024×1024、1536×1024、1024×1536；gpt-image-2 与 Nano Banana 另支持 1280×960、960×1280、1536×864、864×1536、2048×2048、3840×2160。':'Unsupported prompt size. Choose 1024×1024, 1536×1024 or 1024×1536; gpt-image-2 and Nano Banana also support 1280×960, 960×1280, 1536×864, 864×1536, 2048×2048 and 3840×2160.',
    '所选尺寸不受当前模型支持；gpt-image-2 支持 4:3、3:4、16:9、9:16、2048×2048 与 3840×2160。':'The selected size is not supported by this model; gpt-image-2 supports 4:3, 3:4, 16:9, 9:16, 2048×2048 and 3840×2160.',
    '当前接口配置不完整。':'The API configuration is incomplete.','未找到已安装的 imagegen CLI。':'The installed imagegen CLI was not found.',
    '参考图无法解码：请选择单帧 PNG、JPEG 或 WebP，最多 1600 万像素。':'Could not decode the reference. Use a single-frame PNG, JPEG or WebP of up to 16 megapixels.',
    '接口认证失败':'API authentication failed','接口拒绝了请求':'The API denied the request','接口限流或额度不足':'Rate limit or quota reached',
    '接口未接受本次请求或所选参数':'The API rejected the request or its settings','接口未找到请求的资源':'The API could not find the resource','图像接口调用失败':'The image API request failed',
    '图像接口暂时不可用（中转暂无可用账号）':'Image API temporarily unavailable (no compatible relay account)',
    '接口没有返回可保存的 PNG。':'The API did not return a PNG to save.','图像接口超时，未自动切换模型。':'The API timed out. The model was not switched.',
    '后台未完成任务，请检查本机 CLI 和磁盘空间。':'The job did not finish. Check the local CLI and available disk space.',
    '上次任务已中断，可以重新生成。':'The previous job was interrupted. You can generate again.',
    '本机 Python 后台未能完成任务，请检查运行环境。':'The local Python worker failed. Check the runtime.',
    '缺少 Python 依赖 Pillow；请运行 pip3 install -r requirements.txt（或使用虚拟环境并通过 STUDIO_PYTHON 指定 Python）。':'Missing Python dependency Pillow. Run pip3 install -r requirements.txt (or use a virtual environment and set STUDIO_PYTHON).',
    '当前目录没有可用的图像型号。':'No usable image model in the catalog.','所有候选模型均被上游拒绝。':'The provider rejected every candidate model.',
    '未找到或无法使用本机 Antigravity CLI。':'The local Antigravity CLI was not found or cannot run.',
    'Antigravity 尚未登录；请先在 Orca 的 Antigravity 账户中登录后重试。':'Antigravity is not signed in. Sign in to your Antigravity account in Orca and try again.',
    'Nano Banana 额度或频率受限，请稍后重试。':'Nano Banana is rate-limited or out of quota. Try again later.',
    'Nano Banana 生成超时，请稍后重试。':'Nano Banana timed out. Try again later.',
    'Nano Banana 没有生成图片。':'Nano Banana did not create an image.',
    'Nano Banana 没有返回可保存的图片。':'Nano Banana did not return a savable image.',
    'Nano Banana 返回的图片无法解码。':'The image returned by Nano Banana could not be decoded.',
    'Nano Banana 生成失败，请稍后重试。':'Nano Banana failed. Try again later.'
  }));
  const rules=[
    [/^(\d+) 张$/,(_,n)=>n+(n==='1'?' image':' images')],
    [/^已选 (\d+) 张$/,(_,n)=>n+' selected'],
    [/^参考图 (\d+)$/,(_,i)=>'Reference image '+i],[/^移除参考图 (\d+)$/,(_,i)=>'Remove reference image '+i],
    [/^第 (\d+) 张生成结果$/,(_,i)=>'Generated image '+i],
    [/^仅删除第 (\d+) 张已保存的 PNG，不影响其他结果。$/,(_,i)=>'Only the saved PNG for image '+i+' will be deleted. Other results are kept.'],
    [/^(.+)失败：请检查原文件或重试。$/,(_,a)=>(en.get(a)||'Action')+' failed. Check the original file and try again.'],
    [/^正在读取参考图 (\d+) \/ (\d+) · (\d+)%$/,(_,i,n,p)=>'Reading reference '+i+' of '+n+' · '+p+'%'],
    [/^请求 (\d+x\d+)，第 (\d+) 张实际为 (\d+)×(\d+)。$/,(_,s,i,w,h)=>'Requested '+s+'; image '+i+' is '+w+'×'+h+'.'],
    [/^请求比例 (.+)，实际为 (\d+)×(\d+)。$/,(_,r,w,h)=>'Requested aspect ratio '+r+'; got '+w+'×'+h+'.'],
    [/^第 (\d+) 张未返回透明背景。$/,(_,i)=>'Image '+i+' did not have a transparent background.'],
    [/^第 (\d+) 张含透明像素，未满足不透明请求。$/,(_,i)=>'Image '+i+' contains transparent pixels despite the opaque setting.'],
    [/^请求 (\d+) 张，实际返回 (\d+) 张。$/,(_,n,r)=>'Requested: '+n+'. Returned: '+r+'.'],
    [/^(.+)，请检查配置或稍后重试。$/,(_,e)=>(en.get(e)||'Request failed')+'. Check the configuration or try again later.'],
    [/^(.+) · 未列出$/,(_,m)=>m+' · not listed'],
    [/^(.+) · 不可用$/,(_,m)=>m+' · unavailable'],
    [/^已自动改用 (.+) 生成。$/,(_,m)=>'Automatically switched to '+m+'.']
  ];
  let mode='auto',lang='';
  const bindings=new WeakMap();
  const language=()=>{
    const tag=mode==='auto'?(window.orca?.locale||navigator.language||'en'):mode;
    return /^zh(?:[-_]|$)/i.test(tag)?'zh-CN':'en';
  };
  function translate(source){
    if(lang==='zh-CN'||!source.trim())return source;
    if(en.has(source))return en.get(source);
    if(!/\p{Script=Han}/u.test(source))return source;
    // Old job records store multiple completion warnings in one string.
    const parts=source.split(/\u3000|(?<=。)\s+(?=\S)/);
    if(parts.length>1)return parts.filter(Boolean).map(translate).join(' ');
    for(const [re,format] of rules){const m=re.exec(source);if(m)return format(...m)}
    return 'Orca Danqing could not complete this action.';
  }
  function paint(el,prop,value){
    const t=translate(value);
    if(prop.startsWith('@'))el.setAttribute(prop.slice(1),t);
    else el[prop]=t;
  }
  function bind(el,value,prop='textContent'){
    let props=bindings.get(el);if(!props){props=new Map();bindings.set(el,props)}
    props.set(prop,value);paint(el,prop,value);
  }
  function refresh(){
    const next=language();if(next===lang)return;
    lang=next;document.documentElement.lang=lang;
    const walker=document.createTreeWalker(document.documentElement,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
    for(let el=walker.currentNode;el;el=walker.nextNode()){
      const props=bindings.get(el);if(props)for(const [p,v] of props)paint(el,p,v);
    }
  }
  lang=language();document.documentElement.lang=lang;
  const walk=document.createTreeWalker(document.documentElement,NodeFilter.SHOW_TEXT);
  let n;while(n=walk.nextNode()){
    if(!n.parentElement?.closest('script,style,textarea')&&n.nodeValue.trim()&&/\p{Script=Han}/u.test(n.nodeValue))bind(n,n.nodeValue,'nodeValue');
  }
  for(const el of document.querySelectorAll('[title],[placeholder],[aria-label]'))for(const name of ['title','placeholder','aria-label']){
    if(el.hasAttribute(name))bind(el,el.getAttribute(name),'@'+name)
  }
  // Orca exposes frame.locale, but no documented localeChanged event.
  const sync=()=>{if(mode==='auto')refresh()};
  window.orca?.on?.('theme',sync);window.addEventListener('focus',sync);window.addEventListener('languagechange',sync);
  document.addEventListener('visibilitychange',sync);
  window.setInterval(()=>{if(!document.hidden)sync()},1200);
  return {bind,translate};
})();
