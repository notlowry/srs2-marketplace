// SVG → PNG для Word через отдельный Chrome. Node25+, без npm зависимостей.
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const profile=path.join(root,'artifacts/private/final/chrome-profile');
const output=path.join(root,'docs/figures');
await fs.mkdir(profile,{recursive:true});
await fs.mkdir(output,{recursive:true});
await fs.rm(path.join(profile,'DevToolsActivePort'),{force:true});
const chrome=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',[
  '--headless=new','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
  '--user-data-dir='+profile,'--ignore-certificate-errors','--no-first-run',
  '--no-default-browser-check','--disable-background-networking','--disable-sync',
  '--disable-extensions','--metrics-recording-only','about:blank'
],{stdio:['ignore','ignore','pipe']});
let stderr='';chrome.stderr.on('data',x=>{stderr=(stderr+x).slice(-12000);});
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let socket,sequence=0;const pending=new Map();
function send(method,params={},sessionId){
  const id=++sequence;
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error('CDP timeout: '+method));},60000);
    pending.set(id,{resolve:x=>{clearTimeout(timer);resolve(x);},reject:x=>{clearTimeout(timer);reject(x);}});
    socket.send(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})}));
  });
}
try{
  let port;
  for(let i=0;i<150;i++){
    try{port=(await fs.readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0];if(port)break;}catch{}
    if(chrome.exitCode!==null)throw new Error('Chrome stopped: '+stderr);
    await delay(200);
  }
  if(!port)throw new Error('Chrome DevTools unavailable: '+stderr);
  const version=await(await fetch('http://127.0.0.1:'+port+'/json/version')).json();
  socket=new WebSocket(version.webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  socket.onmessage=({data})=>{const message=JSON.parse(data);if(message.id&&pending.has(message.id)){const p=pending.get(message.id);pending.delete(message.id);message.error?p.reject(new Error(message.error.message)):p.resolve(message.result);}};
  const target=await send('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await send('Target.attachToTarget',{targetId:target.targetId,flatten:true});
  const command=(method,params)=>send(method,params,sessionId);
  await command('Page.enable');await command('Runtime.enable');
  await command('Emulation.setDeviceMetricsOverride',{width:1000,height:1000,deviceScaleFactor:2,mobile:false});
  async function evaluate(expression){
    const r=await command('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  }
  async function navigate(url,condition='document.readyState==="complete"'){
    await command('Page.navigate',{url});
    for(let i=0;i<150;i++){
      try{if(await evaluate(condition)){await delay(350);return;}}catch{}
      await delay(200);
    }
    throw new Error('Page not ready: '+url);
  }
  const sources=(await fs.readdir(path.join(root,'docs/diagrams'))).filter(x=>x.endsWith('.svg'));
  for(const file of sources){
    await navigate(pathToFileURL(path.join(root,'docs/diagrams',file)).href);
    const size=await evaluate(`(()=>{let s=document.documentElement;let v=s.viewBox.baseVal;s.style.width='1200px';s.style.height=(1200*v.height/v.width)+'px';return {width:1200,height:Math.ceil(1200*v.height/v.width)}})()`);
    const result=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width:size.width,height:size.height,scale:1}});
    await fs.writeFile(path.join(output,file.replace('.svg','.png')),Buffer.from(result.data,'base64'));
    console.log(file);
  }
}finally{
 if(socket?.readyState===1){try{await send('Browser.close');}catch{}socket.close();}
 if(chrome.exitCode===null)chrome.kill('SIGTERM');
}
