import {pruneDrafts,restoreDrafts,reconcileDrafts} from './session-drafts.js'
import {useZone} from './time.js'
import {api,root} from './api.js'
import {$,$$,announce,dismiss,fail,on,toast} from './ui.js'

export const s={
  session:null, archive:null, catalog:null, ws:null, objects:new Map(), page:'agents', id:'', sub:'',
  pane:null, rail:'', previousPanel:'Agent', extra:[], paneThreads:{}, branch:null, float:'', notch:false,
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
// A shared run can be visible to many people. Only the current decision maker
// sees it in their attention count. The conversation still explains who can act.
export function needsAction(item){
  if(item.kind==='roomTask')return ['open','blocked'].includes(item.state)&&
    (item.assignee===s.ws.actor||(item.state==='blocked'&&mine(item)))
  if(item.kind==='todo')return item.available&&mine(item)&&item.state==='open'
  if(item.kind==='noteCheck')return mine(item)
  if(item.kind==='workflowProposal')return item.state==='pending' && mine(get(item.room))
  return item.status==='waiting' && (item.wait==='room'?item.roomApprover===s.ws.actor:mine(item))
}
export const waiting=()=>s.ws?.inbox.ids.map(get).filter(item=>item&&needsAction(item))||[]
export const jobs=id=>runs().filter(j=>j.thread===id)
export const deferred=j=>j?.decision==='deferred'
export const active=j=>['queued','running','waiting'].includes(j?.status)
export const taskTarget=j=>get(j?.thread)?.target || j?.agent
export const current=()=>get(s.id) || lead()
export const who=address=>s.ws.members.find(m=>m.address===address)?.name || address.split('@')[0]
export const path=()=>root(s.ws.id)
export const draft=id=>{
  if (!s.drafts.has(id)) s.drafts.set(id,{text:'',attachments:[],delegate:'',skill:'',handoff:''})
  return s.drafts.get(id)
}
let renderer, settingUp=false, epoch=0, checking=false, lastUser=0, nextWelcomeCheck=0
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
async function install(wid, reset=false, background=false) {
  const generation=epoch
  const data=await api(root(wid))
  // A poll and the refresh following a command can overlap. A pending poll
  // must never suppress the command result before it reaches the UI.
  if(generation!==epoch)return
  const previous=s.ws
  if(previous && (previous.id!==wid || previous.revision>data.revision ||
     (previous.revision===data.revision && previous.userRevision>data.userRevision)))return
  // A poll can reach the server after an overlapping edit has already painted
  // the very same revision. Replacing its DOM here would interrupt a gesture.
  if(background && !s.offline && !s.error && previous?.revision===data.revision &&
     previous.userRevision===data.userRevision)return
  s.ws=data
  useZone(data.personal.zone)
  s.objects=new Map(data.entries.map(o=>[o.id,o]))
  s.extra=s.extra.filter(id=>get(id))
  if(!previous)restoreDrafts(s)
  reconcileDrafts(s,draw)
  s.offline=false
  s.error=''
  if (previous && previous.id===wid) {
    const old=new Map(previous.entries.map(o=>[o.id,o]))
    const changed=all('job').filter(j=>j.status!==old.get(j.id)?.status || j.wait!==old.get(j.id)?.wait)
    for (const j of changed) {
      announce(j.agentName+' '+(j.wait||j.status))
      document.dispatchEvent(new CustomEvent('job-state',{detail:j}))
    }
    for(const item of all('roomTask')){
      const prior=old.get(item.id)
      if(needsAction(item)&&(!prior||!needsAction(prior)||prior.nudges<item.nudges||prior.state!==item.state)){
        announce('Room task · '+item.state)
        document.dispatchEvent(new CustomEvent('job-state',{detail:item}))
      }
    }
    for(const item of all('todo')){
      const prior=old.get(item.id)
      if(prior&&needsAction(item)&&!needsAction(prior)){
        announce('A reminder is due')
        document.dispatchEvent(new CustomEvent('job-state',{detail:item}))
      }
    }
    for(const check of all('noteCheck'))if(!old.has(check.id)){
      announce('Out-of-date note')
      document.dispatchEvent(new CustomEvent('job-state',{detail:check}))
    }
    for(const p of all('workflowProposal'))if(!old.has(p.id)&&needsAction(p)){
      announce('Workflow proposal needs you')
      document.dispatchEvent(new CustomEvent('job-state',{detail:p}))
    }
  }
  if(!s.ws.personal.notch)s.notch=false
  if (s.float && (!get(s.float) || get(s.float).archived || !s.ws.personal.dock)) s.float=''
  if(window.agentlyCompanion && !s.ws.personal.dock) {
    window.agentlyCompanion.close()
    return
  }
  draw(reset)
}
export async function refresh(includeSession=false, background=false) {
  const wid=s.ws?.id, generation=epoch
  if (includeSession) {
    const session=await api('session')
    if(generation!==epoch)return
    if(session.user.revision>=lastUser){
      s.session=session
      lastUser=session.user.revision
    }
  }
  if (wid && wid===s.ws?.id) await install(wid,false,background)
}
export async function action(op, data, {nonce,session=false,reload=true}={}) {
  const wid=s.ws.id, generation=epoch
  try {
    const result=await api(path()+'/action/'+op,data,nonce)
    if(generation!==epoch)return result
    if (reload && s.ws?.id===wid) await refresh(session)
    return result
  } catch (err) {
    if(generation!==epoch)throw err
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
  if(window.agentlyCompanion)return window.agentlyCompanion.open(route)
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
    s.paneThreads={}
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
  if (!t) return toast('This conversation is unavailable.',true)
  navigate(t.type==='page'&&get(t.page)?'pages/'+t.page:'agents/'+t.target+'/'+t.id)
  requestAnimationFrame(()=>requestAnimationFrame(()=>{
    const attr=job.kind==='roomTask'?'data-room-task':job.kind==='todo'?'data-todo':'data-job'
    const card=$('['+attr+'="'+job.id+'"]')
    card?.scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})
    card?.focus({preventScroll:true})
  }))
}
export async function switchWorkspace(wid, preserve=false) {
  settingUp=true
  const generation=++epoch
  window.dispatchEvent(new Event('workspace-changing'))
  const companion=window.agentlyCompanion
  dismiss()
  Object.assign(s,{ws:null,objects:new Map(),busy:true,filters:{},extra:[],paneThreads:{},pane:null,
    float:'',branch:null,rail:'',notch:false,drafts:companion?.drafts||new Map(),error:''})
  if (!preserve && !companion) history.replaceState(null,'','#agents')
  applyRoute()
  try {
    const session=await api('session')
    if(generation!==epoch)return
    s.session=session
    s.archive=session.archive
    pruneDrafts(session)
    lastUser=session.user.revision
    if(companion && !s.session.workspaces.some(w=>w.id===companion.workspace))return companion.close()
    let selected
    try{selected=localStorage.getItem(localKey())}catch{}
    const key=companion?.workspace || [wid,selected].find(id=>s.session.workspaces.some(w=>w.id===id))
      ||s.session.workspaces[0]?.id
    if (key) {
      if(!companion)try{localStorage.setItem(localKey(),key)}catch{}
      await install(key,true)
    }
    if(generation===epoch)s.offline=false
  } catch (err) {
    if(generation===epoch){
      s.error=err.message
      s.offline=err.status===0
    }
  } finally {
    if(generation===epoch){
      settingUp=false
      s.busy=false
      draw(true)
    }
  }
}
async function checkWelcome(generation) {
  if(!s.session || s.error || performance.now()<nextWelcomeCheck)return
  nextWelcomeCheck=performance.now()+1500
  const session=await api('session')
  if(generation!==epoch)return
  if(session.workspaces.length)return switchWorkspace()
  const changed=JSON.stringify(s.session.invitations)!==JSON.stringify(session.invitations)
  s.session=session
  if(changed){
    draw()
    announce(session.invitations.length+' invitations')
  }
  offline(false)
}
let nextHiddenCheck=0
async function check() {
  if(settingUp||checking||s.closed||s.ending)return
  if(document.hidden){
    if(performance.now()<nextHiddenCheck)return
    // Check session revocation even when desktop notices are off.
    nextHiddenCheck=performance.now()+(s.ws?.personal.banners?4500:20000)
  }
  checking=true
  const generation=epoch
  try {
    if(!s.ws)return await checkWelcome(generation)
    const last=s.archive
    const res=await api(path()+'/revision')
    if (generation!==epoch) return
    if(res.archive && s.archive===last && (last?.state!==res.archive.state || last?.id!==res.archive.id)){
      s.archive=res.archive
      window.dispatchEvent(new Event('export-status'))
    }
    if(res.listener&&res.listener!==s.session.local.id){
      delete s.filters.sessions
      await refresh(true)
    }else if(res.workspace>s.ws.revision||res.user>lastUser||s.offline)await refresh(true,true)
    if(generation===epoch)offline(false)
  } catch (err) {
    if (generation!==epoch) return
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
