import {api, root} from './api.js'
import {$, $$, announce, closeMenu, dismiss, fail, guard, on, toast} from './ui.js'

export const s={
  session:null, catalog:null, ws:null, objects:new Map(), page:'agents', id:'', sub:'',
  pane:null, rail:'', previousPanel:'Agent', extra:[], branch:null, float:'', notch:false,
  drafts:new Map(), filters:{}, offline:false, busy:false, error:'', callbacks:[], renders:0
}
const localKey=()=> 'workspace-'+s.session.user.address
export const all=kind=>s.ws?.entries.filter(o=>o.kind===kind) || []
export const get=id=>s.objects.get(id)
export const lead=()=>all('agent').find(a=>a.lead)
export const mine=obj=>obj?.owner===s.ws.actor
export const agents=()=>all('agent').filter(a=>!a.archived)
export const mainThread=id=>all('thread').find(t=>t.type==='main' && t.target===id)
export const runs=()=>all('job').filter(j=>!j.parentJob)
export const jobs=id=>runs().filter(j=>j.thread===id)
export const active=j=>['queued','running','waiting'].includes(j?.status)
export const taskTarget=j=>get(j?.thread)?.target || j?.agent
export const current=()=>get(s.id) || lead()
export const who=address=>s.ws.members.find(m=>m.address===address)?.name || address.split('@')[0]
export const path=()=>root(s.ws.id)
export const draft=id=>{
  if (!s.drafts.has(id)) s.drafts.set(id,{text:'',attachments:[],delegate:'',skill:'',handoff:''})
  return s.drafts.get(id)
}
let renderer, settingUp=false, requestId=0, checking=false, lastUser=0
export function afterDraw(fn) {s.callbacks.push(fn)}
export function draw(reset=false) {
  if (!renderer) return
  const app=$('#app')
  const focus=app.contains(document.activeElement)?document.activeElement:null
  const selector=focus?.dataset.focus
  const surface=focus?.closest('[data-scroll]')?.dataset.scroll
  const key=focus?.dataset.cmd
  const value=focus?.dataset.key
  const start=focus?.selectionStart, end=focus?.selectionEnd
  const scroll=new Map()
  for (const el of $$('[data-scroll]',app)) {
    const bottom=el.matches('[data-bottom]') && el.scrollTop+el.clientHeight>=el.scrollHeight-65
    scroll.set(el.dataset.scroll,[bottom?Infinity:el.scrollTop,el.scrollLeft])
  }
  $('#tip').hidden=true
  app.innerHTML=renderer()
  s.renders++
  for (const el of $$('[data-scroll]',app)) {
    const prior=scroll.get(el.dataset.scroll)
    if (prior && !reset) {
      el.scrollTop=prior[0]===Infinity?el.scrollHeight:prior[0]
      el.scrollLeft=prior[1]
    } else if (el.hasAttribute('data-bottom')) el.scrollTop=el.scrollHeight
  }
  if (focus && !reset) {
    const next=selector?$$('[data-focus]',app).find(x=>x.dataset.focus===selector):
      key?$$('[data-cmd]',app).find(x=>x.dataset.cmd===key && x.dataset.key===value && x.closest('[data-scroll]')?.dataset.scroll===surface):null
    next?.focus({preventScroll:true})
    if (next && start!=null) next.setSelectionRange(start,end)
  }
  s.callbacks.forEach(fn=>fn())
}
function offline(state) {
  if (s.offline===state) return
  s.offline=state
  draw()
  announce(state?'Offline. Your unsent text stays in this window.':'Reconnected')
}
async function install(wid, reset=false) {
  const seq=++requestId
  const data=await api(root(wid))
  if (seq!==requestId) return
  const previous=s.ws
  s.ws=data
  s.objects=new Map(data.entries.map(o=>[o.id,o]))
  s.offline=false
  s.error=''
  if (previous && previous.id===wid) {
    const old=new Map(previous.entries.filter(o=>o.kind==='job').map(o=>[o.id,o.status]))
    const changed=all('job').filter(j=>j.status!==old.get(j.id))
    for (const j of changed) {
      announce(j.agentName+' '+(j.wait||j.status))
      document.dispatchEvent(new CustomEvent('job-state',{detail:j}))
    }
  }
  if (s.float && (!get(s.float) || get(s.float).archived || !s.ws.personal.dock)) s.float=''
  draw(reset)
}
export async function refresh(includeSession=false) {
  const wid=s.ws?.id
  if (includeSession) {
    s.session=await api('session')
    lastUser=s.session.user.revision
  }
  if (wid && wid===s.ws?.id) await install(wid)
}
export async function action(op, data, {nonce,session=false,reload=true}={}) {
  const wid=s.ws.id
  try {
    const result=await api(path()+'/action/'+op,data,nonce)
    if (reload && s.ws?.id===wid) await refresh(session)
    return result
  } catch (err) {
    if (err.status===409) await refresh()
    if (err.status===0) offline(true)
    throw err
  }
}
export function preference(group, values) {
  const previous=Object.fromEntries(Object.keys(values).map(k=>[k,s.ws[group][k]]))
  return action('settings',{group,values,previous},{session:group==='personal'})
}
export function navigate(route) {
  dismiss()
  const where='#'+route.replace(/^#/, '')
  if (location.hash===where) applyRoute()
  else location.hash=where
}
export function applyRoute() {
  dismiss()
  const [page,id='',sub='']=location.hash.slice(1).split('/')
  const changed=s.page!==page || s.id!==id
  s.page=page || 'agents'
  s.id=id
  s.sub=sub
  if (changed) {
    s.rail=''
    s.branch=null
    s.pane=null
    s.extra=[]
  }
  s.float=''
  s.notch=false
  draw(true)
  $('#page')?.focus({preventScroll:true})
}
export function openJob(job) {
  if(job?.parentJob)job=get(job.parentJob)
  if(!job) return toast('This conversation is unavailable.',true)
  const t=get(job.thread)
  navigate('agents/'+t.target+'/'+t.id)
  requestAnimationFrame(()=>requestAnimationFrame(()=>{
    const card=$('[data-job="'+job.id+'"]')
    card?.scrollIntoView({block:'center',behavior:'smooth'})
    card?.focus({preventScroll:true})
  }))
}
export async function switchWorkspace(wid, preserve=false) {
  settingUp=true
  requestId++
  dismiss()
  Object.assign(s,{ws:null,objects:new Map(),busy:true,filters:{},extra:[],pane:null,
    float:'',branch:null,rail:'',notch:false,drafts:new Map(),error:''})
  if (!preserve) history.replaceState(null,'','#agents')
  applyRoute()
  try {
    s.session=await api('session')
    lastUser=s.session.user.revision
    const key=[wid,localStorage.getItem(localKey())].find(id=>s.session.workspaces.some(w=>w.id===id))
      ||s.session.workspaces[0]?.id
    if (key) {
      localStorage.setItem(localKey(),key)
      await install(key,true)
    }
    s.offline=false
  } catch (err) {
    s.error=err.message
    s.offline=err.status===0
  } finally {
    settingUp=false
    s.busy=false
    draw(true)
  }
}
async function check() {
  if (settingUp || checking || !s.ws || document.hidden) return
  checking=true
  const id=s.ws.id
  try {
    const res=await api(path()+'/revision')
    if (s.ws?.id!==id) return
    if (res.workspace!==s.ws.revision || res.user!==lastUser || s.offline) await refresh(true)
    offline(false)
  } catch (err) {
    if (s.ws?.id!==id) return
    if (err.status===404) await switchWorkspace()
    else if (err.status===0) offline(true)
    else fail(err)
  } finally {checking=false}
}
export async function start(view) {
  renderer=view
  try {
    s.catalog=await api('catalog')
    await switchWorkspace(null,true)
  } catch (err) {s.error=err.message;draw()}
}
on('retry',()=>s.ws?check():start(renderer))
on('go',navigate)
on('workspace',id=>switchWorkspace(id))
on('job',id=>openJob(get(id)))
on('pref',key=>{
  const [group,k,val]=key.split('|')
  const value=typeof s.ws[group][k]==='string'?val:JSON.parse(val)
  return preference(group,{[k]:value})
})
window.addEventListener('hashchange',applyRoute)
window.addEventListener('online',()=>s.ws?check():start(renderer))
window.addEventListener('offline',()=>offline(true))
document.addEventListener('visibilitychange',check)
setInterval(check,380)
