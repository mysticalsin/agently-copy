import {s,get,all,mine,action,refresh,path,afterDraw} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,$$,h,on,fire,button,dialog,dismiss,select,field,footer,date,clock,disabled,confirmAction,rev,toast} from './ui.js'

const choices=['By hand','Daily','Weekly']
const plan=()=>all('auditPlan')[0]
const reports=()=>all('audit').filter(a=>a.url===s.ws.workspace.website).reverse()
const when=ms=>date(ms,{month:'short',day:'numeric'})+' · '+clock(ms)
export function enabledSite(address){
  try{return s.session.capabilities.sites.includes(new URL(address).origin)}
  catch{return false}
}
function checks(audit){
  return `<div class="flex wrap">${Object.entries(audit.checks).map(([k,v])=>`<span class="pill ${v?'good':''}">${icon(v?'Check':'Minus',12)}${h(k)}</span>`).join('')}</div>`
}

export function health(title){
  const site=s.ws.workspace.website
  const latest=reports()[0],watch=plan()
  const check=s.ws.admin?button('Check now','audit','','quiet'):''
  return title('Site health',check)+
    `<div class="tickets health">${button(h(site),'site-url','','link')}
     ${watch?.webError?`<small class="danger">${h(watch.webError)}</small>`:''}
     ${latest?`<small>${when(latest.checked)} · ${latest.duration} ms · Page download</small>${checks(latest)}`:
        `<p class="muted">${watch?'First check pending':'Manual check available for enabled sites.'}</p>`}
     ${button(watch?'Daily checks and history':'Checks and history','audit-history','','link')}
    </div>`
}
on('site-url',()=>{
  if(!s.ws.admin) return fire('audit-history')
  const previous=s.ws.workspace.website
  dialog('Company website',field('website','Website',previous,'type="url" placeholder="https://example.org"')+
    `<p class="dialog-hint">Only public pages enabled on this computer are available. ${plan()?'Changing the website turns off its daily check.':''}</p>`+
    footer(),{submit:data=>action('settings',{group:'workspace',values:data,previous:{website:previous}})})
})
on('audit',async (_,el)=>{
  el.disabled=true
  el.textContent='Checking…'
  const wid=s.ws.id
  try{
    await api(path()+'/audit',{})
    if(wid===s.ws?.id)await refresh()
  } finally {el.disabled=false;el.textContent='Check now'}
})
function reportRows(list){
  return list.map(item=>`<details class="card" data-audit="${item.id}" ${item===list[0]?'open':''}>
      <summary>${when(item.checked)} · ${item.automatic?'Daily':'Manual'}</summary>
      <div class="stack"><strong>${h(item.title)}</strong>
      <small>${item.duration} ms${item.length?' · '+item.length.toLocaleString()+' bytes':''}</small>${checks(item)}</div></details>`).join('')||'<small>No successful checks yet.</small>'
}
function auditContent(){
  const url=s.ws.workspace.website,watch=plan(),available=enabledSite(url)
  const list=reports()
  return `<h3>${h(url||'No website yet')}</h3>
    <p class="dialog-hint">Checks measure download time and six HTML signals. These do not assess visual accessibility, rendered speed or search ranking.</p>
    ${!available?'<p class="dialog-hint">This site isn’t enabled on the local server.</p>':''}
    ${watch?`<p>Daily checks ${available?'':'paused'} · ${when(watch.webDue)}</p>${watch.webError?`<small class="danger">Last check · ${h(watch.webError)}</small>`:''}`:''}
    ${s.ws.admin&&url?button(watch?'Turn off daily checks':'Check every day','site-daily',watch?.id||'','btn',disabled(!watch&&!available)):''}
    <h3>History</h3>
    ${reportRows(list)}`
}
function signature(){
  const watch=plan()
  return [s.ws.id,s.ws.admin,s.ws.workspace.website,watch?.id,watch?.version,reports()[0]?.id].join('|')
}
afterDraw(()=>{
  const el=$('#dialog[open] [data-health-history]')
  if(!el)return
  if(!s.ws){dismiss();return}
  if(el.dataset.healthHistory===signature())return
  const expanded=new Map($$('details',el).map(d=>[d.dataset.audit,d.open]))
  const focused=el.contains(document.activeElement)?document.activeElement:null
  const key=focused?.closest('details')?.dataset.audit
  el.dataset.healthHistory=signature()
  el.innerHTML=auditContent()
  for(const item of $$('details',el)){
    if(expanded.has(item.dataset.audit))item.open=expanded.get(item.dataset.audit)
    if(key===item.dataset.audit)$('summary',item).focus({preventScroll:true})
  }
  if(focused&&!key)$('button',el)?.focus({preventScroll:true})
})
on('audit-history',()=>{
  dialog('Site health',`<div class="stack" data-health-history="${h(signature())}">${auditContent()}</div>`,{form:false,cls:'side-sheet',width:472})
})
on('site-daily',previous=>{
  const url=s.ws.workspace.website
  const explain=previous?'Existing reports stay in Site health.':
    'This computer will read '+url+' now and once every 24 hours while the local server is available. Reports are visible to the workspace. No sign-in details are used.'
  confirmAction(previous?'Turn off daily checks?':'Check this page daily?',explain,previous?'Turn off':'Start checks',async()=>{
    await action('site.daily',{url,previous,enabled:!previous})
    toast(previous?'Daily checks turned off':'Daily checks scheduled')
  })
})

export function refreshControls(src,items){
  if(src.type!=='Webpage')return ''
  const parent=get(src.site)
  if(parent)return `<div class="card stack"><h3>From ${h(parent.title)}</h3>
    <small>${h(parent.cadence)} · Last checked ${when(src.checked)}</small>
    ${button('Open website in Sources','go','brain/website/'+parent.id,'btn')}</div>`
  const pending=items.some(k=>k.state==='pending')
  const enabled=enabledSite(src.url)
  return `<div class="card stack"><h3>Keep it up to date</h3>
    <small>${h(src.cadence||'By hand')}${src.checked?' · Last checked '+when(src.checked):''}</small>
    ${!src.enabled?'<small>Source disabled</small>':!enabled?'<small>Website unavailable on this server.</small>':
      pending?'<small>Review the current text before refreshing.</small>':src.webDue?`<small>Next check · ${when(src.webDue)}</small>`:''}
    ${src.webError?`<small class="danger">${h(src.webError)}</small>`:''}
    ${mine(src)&&src.enabled?`<div class="flex wrap">
       ${button('Refresh now','refresh-page',src.id,'btn',disabled(pending||!enabled))}
       ${button('Change frequency','page-frequency',src.id,'quiet',disabled(!enabled&&!src.webDue))}
    </div>`:''}</div>`
}
on('page-frequency',id=>{
  const src=get(id)
  dialog('Keep it up to date',select('cadence','Check for changes',enabledSite(src.url)?choices:['By hand'],src.cadence)+
    `<p class="dialog-hint">The local server reads ${h(src.url)} without a sign-in. Updates replace the current text and go to review. Earlier versions are kept.</p>`+
    footer(),{submit:async data=>{
      await action('source.cadence',{...rev(src),...data})
      await fire('source',id)
    }})
})
on('refresh-page',id=>{
  const src=get(id)
  confirmAction('Refresh this page?',`Read ${src.url} again. If the text has changed, the new version will wait for review. Earlier versions remain available.`,
    'Check for changes',async()=>{
      const wid=s.ws.id
      const result=await api(path()+'/refresh-page',rev(src))
      if(s.ws?.id!==wid)return
      await refresh()
      await fire('source',id)
      toast(result.changed?'New text waiting for review':'The source is up to date')
    })
})
