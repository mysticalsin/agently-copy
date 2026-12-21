import {s,current,get,draw,path,afterDraw} from './state.js'
import {usingBrowser,controlStrip,readProgress,replaceAddress} from './browser-run.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,on,fire,h,ib,button,dialog,dismiss,confirmAction,disabled,fields,guard,toast} from './ui.js'

const sessionKey=id=>'browser-'+id
const session=id=>s.filters[sessionKey(id)] ||= {url:'',entries:[],index:-1,busy:false,revision:0}

// Privacy lists only browsers used in this window, plus the lead. Never expose
// another window’s URL, a path, a query or data from a different workspace.
export function browserData(id){
  const b=s.filters[sessionKey(id)]
  return b && {
    count:b.entries.length,
    hosts:[...new Set(b.entries.map(page=>new URL(page.url).host))],
    canClear:!!(b.entries.length||b.url||b.busy||b.error)
  }
}

function article(page,id,index){
  const links=page.links||[]
  return `<article class="web-reader" data-scroll="page-${id}-${index}">
    <div class="line"><strong>Read-only text</strong>${button(icon('Brain',14)+'Add to Brain','reader-add',id,'btn')}</div>
    <p>${h(page.text||'No readable text on this page.')}</p>
    ${page.truncated?'<small>Only the first 250,000 characters are shown.</small>':''}
    ${links.length?`<div class="stack reader-links"><small>On the same site</small>
      ${links.map((url,i)=>button(h(url),'reader-link',id+'|'+i,'link')).join('')}</div>`:''}</article>`
}

export function browser(a){
  const b=session(a.id),page=b.entries[b.index]
  const task=usingBrowser(a.id),locked=task&&task.status!=='waiting'
  const url=locked?task.browser.urls[task.browser.pages.length]:b.url
  return `<div class="browser">
    <form class="address" data-agent="${a.id}">
      ${ib('ChevronLeft','Back','browser-back',a.id,'',16,disabled(locked||b.index<=0))}
      ${ib('ChevronRight','Forward','browser-forward',a.id,'',16,disabled(locked||b.index+1>=b.entries.length))}
      ${ib('RotateCw','Refresh','browser-refresh',a.id,'',16,disabled(locked||b.busy))}
      <label>${icon('Lock',14)}<input name="url" aria-label="Website address" data-focus="url-${a.id}" placeholder="Enter a website address" autocomplete="off" maxlength="2048" value="${h(url)}" ${disabled(locked)}></label>
    </form>
    ${task?controlStrip(task,b.busy||b.error?null:page):''}
    ${locked?readProgress(task):b.busy?'<div class="load" role="status">Loading webpage…</div>':b.error?
      `<div class="browser-empty" role="alert">${icon('WifiOff',28)}<strong>Couldn’t load this page</strong>
        <p class="form-error">${h(b.error)}</p>${button('Retry','browser-refresh',a.id,'btn')}${page?button('Return to page','reader-return',a.id,'quiet'):''}</div>`:
      page?article(page,a.id,b.index):task?.browser.pages.length?readProgress(task):
      `<div class="browser-empty">${icon('Globe',28,2)}<strong>${h(a.name)}’s browser</strong>
        <p>Read public pages enabled on this computer. Each room and agent has a separate history in this window.</p>
        <p class="muted">Website sign-ins require an isolated native browser.</p></div>`}
    <div class="browser-foot"><small>On this computer</small>${button('Clear browser data','browser-clear',a.id,'quiet')}</div>
  </div>`
}

async function read(id,url,replace=false) {
  const target=get(id)
  if(!target || target.archived)return
  const live=usingBrowser(id)
  if(live&&live.status!=='waiting')return toast('Take over before opening another page.')
  const b=session(id)
  if(!url?.trim())return $('.address input')?.focus()
  const seq=++b.revision
  b.busy=true
  b.error=''
  b.url=url.trim()
  draw()
  try {
    const context=target.kind==='room'?{agent:target.lead,room:id}:{agent:id}
    const data=await api(path()+'/read-page',{...context,url:b.url})
    if(seq!==b.revision || s.filters[sessionKey(id)]!==b || !get(id))return
    if(!replace){b.index++;b.entries.length=b.index}
    b.entries[b.index]=data
    if(b.entries.length>25){b.entries.shift();b.index--}
  } catch(error){
    if(seq===b.revision)b.error=error.message
  } finally {
    if(seq===b.revision && s.filters[sessionKey(id)]===b){
      b.busy=false
      draw()
    }
  }
}
function move(id,step){
  const b=session(id)
  if(!b.entries[b.index+step])return
  b.revision++
  b.index+=step
  b.url=b.entries[b.index].url
  b.error=''
  b.busy=false
  draw()
}
document.addEventListener('input',e=>{
  const form=e.target.closest('.address')
  if(form)session(form.dataset.agent).url=e.target.value
})
document.addEventListener('submit',guard(e=>{
  if(e.target.matches('.address'))return read(e.target.dataset.agent,fields(e.target).url)
}))
on('reader-change',key=>{
  const job=get(key.split('|')[0])
  const b=job?.browser && session(job.browser.target)
  if(b&&!b.busy&&!b.error)return replaceAddress(key,b.entries[b.index])
})
on('browser-back',id=>move(id,-1))
on('browser-forward',id=>move(id,1))
on('reader-return',id=>move(id,0))
on('browser-refresh',id=>{
  const b=session(id)
  return read(id,b.url,b.entries[b.index]?.url===b.url)
})
on('reader-link',key=>{
  const [id,n]=key.split('|'),b=session(id)
  return read(id,b.entries[b.index]?.links[n])
})
on('browser-clear',id=>confirmAction('Clear browser data?',
  'Remove this window’s page history for '+(get(id)?.name||'this browser')+'? Saved Brain sources and chat receipts stay in the workspace.',
  'Clear',()=>{delete s.filters[sessionKey(id)];draw()}))
afterDraw(()=>{
  for(const key of Object.keys(s.filters)){
    if(!key.startsWith('browser-'))continue
    const a=get(key.slice(8))
    if(!a||a.archived)delete s.filters[key]
  }
})
on('reader-add',async id=>{
  const b=session(id),url=b.entries[b.index].url
  await fire('brain-new','||Webpage')
  const field=$('#dialog [name=url]')
  field.value=url
  const access=$('#dialog [name=access]')
  access.value=id
  access.dispatchEvent(new Event('change',{bubbles:true}))
  field.dispatchEvent(new Event('input',{bubbles:true}))
  field.focus()
})

function site(url){
  try {
    const parsed=new URL(url)
    if(parsed.username || parsed.password || parsed.search || parsed.hash)return
    if(parsed.protocol==='https:' || (parsed.protocol==='http:' && ['localhost','127.0.0.1'].includes(parsed.hostname)))return parsed.href
  } catch {}
}

export function chatLink(text){
  const url=site(text)
  return url?button(h(text),'open-web',url,'link chat-link'):h(text)
}
on('open-web',(url,el)=>{
  const job=get(el.closest('[data-job]')?.dataset.job)
  const src=site(url)
  if(!src)return
  if(s.ws.personal.links==='Your browser'){
    return dialog('Open in your browser?',`<p class="source-url">${h(src)}</p><small>The website may see your normal browser’s sign-in.</small>
      <footer class="form-end">${button('Cancel','dismiss','','quiet')}<a class="btn" href="${h(src)}" rel="noopener noreferrer" target="_blank">Open website</a></footer>`,{form:false})
  }
  if(!job)return toast('Open the message in chat first.')
  // A delegated reply still belongs to its originating conversation.
  const owner=get(job.thread)?.target
  if(!owner)return toast('Open the conversation to follow this link.')
  if(window.agentlyCompanion)return window.agentlyCompanion.browse(owner,src)
  return fire('read-link',{agent:owner,url:src})
})
on('read-link',async ({agent,url})=>{
  const src=url&&site(url),wid=s.ws.id
  if((url&&!src) || !get(agent) || get(agent).archived)return toast('This agent is unavailable.')
  dismiss()
  const here=current()
  s.float=''
  if(s.page!=='agents'||here.id!==agent){
    const ready=new Promise(resolve=>window.addEventListener('hashchange',resolve,{once:true}))
    await fire('agent',agent)
    await ready
  }
  if(wid!==s.ws?.id || current()?.id!==agent)return
  if(s.rail!=='Browser')await fire('panel','Browser')
  else draw()
  if(src)await read(agent,src)
  else ($('.browser-control button')||$('.address input'))?.focus()
})
