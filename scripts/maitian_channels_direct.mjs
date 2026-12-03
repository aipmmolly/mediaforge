// Deliberately exposes only fill and verify. No draft save, submit or schedule.
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const [op, target, project] = process.argv.slice(2);
if (!['inspect', 'fill', 'verify'].includes(op) || !/^[a-f0-9]{32}$/i.test(target || ''))
  throw Error('需要具体的官方发表页 Chrome target ID');
const load = n => import(pathToFileURL(path.resolve('src', n + '.mjs')));
const {config} = await load('feishu');
const d = await load('driver');
const s = await load('chrome-shim');
const port = Number(config.chromePort || 9333);
if (d.mode !== 'direct' || (config.disabled || []).includes('channels') || !Number.isInteger(port))
  throw Error('实际麦田配置不是已启用的视频号 direct');
const pids = execFileSync('lsof', ['-ti', 'tcp:' + port, '-sTCP:LISTEN'], {encoding:'utf8'}).trim().split('\n');
if (pids.length !== 1 || !/^\d+$/.test(pids[0])) throw Error('原专用 Chrome 监听进程不唯一');
const argv = execFileSync('ps', ['-p',pids[0],'-o','command='], {encoding:'utf8'});
if (!argv.includes('--user-data-dir=' + s.PROFILE + ' ') || !argv.includes('--remote-debugging-port=' + port + ' '))
  throw Error('原专用 Chrome 的 Profile 或端口未匹配，不启动替代实例');
const endpoint = 'http://127.0.0.1:' + port;
const route = /^https:\/\/channels\.weixin\.qq\.com\/platform\/post\/create(?:[?#]|$)/;
const list = await fetch(endpoint + '/json/list', {redirect:'error',signal:AbortSignal.timeout(2000)}).then(r=>r.json());
if (!list.some(x=>x.type==='page' && x.id===target && route.test(x.url))) throw Error('原官方发表页不存在');
const {pluginDir} = await load('plugin');
globalThis.chrome = s.chrome;
const adapter = (await import(pathToFileURL(path.join(pluginDir(), 'lib/platforms/channels.js')))).default;
const configProject = JSON.parse(fs.readFileSync(path.join(project, 'publish.json'), 'utf8'));
const p = configProject.platforms.channels;
if (Object.keys(configProject.platforms).join() !== 'channels' || 'schedule' in configProject || configProject.video !== '成片.mp4')
  throw Error('工程不是视频号单平台非定时任务');
const video = path.join(project, configProject.video);
const R = "document.querySelector('wujie-app')?.shadowRoot";
const read = tab => d.evaluate(tab, String.raw`(()=>{
 const r=${R}, ed=r?.querySelector('.input-editor'), title=r?.querySelector('input[placeholder*="填写短标题"]')?.value;
 const videoInputs=[...(r?.querySelectorAll('input[type=file][accept^="video"]')||[])];
 const videos=[...(r?.querySelectorAll('video')||[])];
 const bs=[...(r?.querySelectorAll('button')||[])].filter(b=>b.getClientRects().length&&b.innerText.trim()==='发表');
 const fault=/上传失败|视频违规|请完成验证|操作频繁|上传出错|暂无权限|重新登录|扫码登录/.test(r?.querySelector('body')?.innerText||document.body.innerText);
 return {title, body:ed?.innerText, blank:!!ed&&title===''&&!ed.innerText.trim()&&videoInputs.length===1&&!videoInputs[0].files.length&&!videos.length,
  media:videos.some(v=>v.readyState>=1&&v.currentSrc.startsWith('https:')), fault,
  publish:bs.length===1&&!bs[0].disabled&&bs[0].getAttribute('aria-disabled')!=='true',
  unscheduled:r?.querySelector('input[type=radio][value="0"]')?.checked===true};
})()`);
try {
 const matches=[];
 for (const t of await d.adoptTabs(route)) {
   const info = await s.chrome.debugger.sendCommand({tabId:t}, 'Target.getTargetInfo');
   if (info.targetInfo?.targetId === target) matches.push(t);
 }
 if (matches.length!==1) throw Error('不能唯一认领指定发表页');
 const t=matches[0], page=await read(t);
 if (!page || page.fault) throw Error('官方发表页不可用或有权限/风控提示');
 if (op==='inspect') {
   if (!page.blank || !page.unscheduled) throw Error('不是可用的空白非定时发表页');
   console.log(JSON.stringify({blank_compose_verified:true}));
 } else {
   if (op==='fill') {
     if (!page.blank || !page.unscheduled) throw Error('不是空白非定时发表页，不选文件');
     await adapter.fill({tabId:t,p,video,log:()=>{},note:()=>{},fail:x=>{throw Error(x)}});
   }
   const normalize = s => (s || '').replace(/\u200b/g,'').replace(/\r\n/g,'\n').replace(/[ \u00a0]+\n/g,'\n').trim();
   for(let k=0;k<(op==='fill'?95:1);k++){
     const x=await read(t);
     if (!x || x.fault) throw Error('视频号上传失败或页面权限异常');
     const full = normalize(x.body)===normalize(p.body+'\n'+p.topics.map(y=>'#'+y).join(' '));
     if (full && x.title===p.shortTitle && x.media && x.publish && x.unscheduled && await d.evaluate(t,adapter.uploadDone)) {
       console.log(JSON.stringify({status:'compose_ready',upload_complete:true,media_preview_present:true,
        body_exact:true,topics_exact:true,title_exact:true,publish_button_enabled:true,scheduled:false,published:false}));
       process.exitCode=0;
       break;
     }
     if(k===(op==='fill'?94:0)) {
       const differences = [!full && '文案或话题',x.title!==p.shortTitle && '标题',!x.media && '远程视频预览',
         !x.publish && '发表状态', !x.unscheduled && '非定时状态'].filter(Boolean);
       if (!await d.evaluate(t, adapter.uploadDone)) differences.push('上传进度');
       throw Error('发表页未通过核验：' + differences.join('、') + '；不重传');
     }
     await d.sleep(1800);
   }
 }
} finally { await d.close(); s.closeConnection(); }
