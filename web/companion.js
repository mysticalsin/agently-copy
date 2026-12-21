// A user-initiated, same-origin Document Picture-in-Picture window. Its app
// client has its own DOM, focus, scroll and polling. The windows share drafts,
// never a serialized copy of a workspace, and the child cannot change workspace.
import {rememberDraft} from './session-drafts.js'
import {s,lead,draw,refresh,navigate,afterDraw,get} from './state.js'
import {on,fire,toast,guard,$,dismiss} from './ui.js'

export const host=window.agentlyCompanion
export const supported=!host && typeof window.documentPictureInPicture?.requestWindow==='function'
let child=null
let peerChanged
let opening=false

function changed(thread) {
  if(!s.ws||s.busy)return
  if(!thread || [...document.querySelectorAll('.composer')].some(el=>el.dataset.thread===thread))draw()
}
export function signalDraft(thread) {
  rememberDraft(s,thread)
  if(host)host.changed(thread)
  else if(child && !child.closed)peerChanged?.(thread)
}

function closeChild(){
  child?.close()
}
window.addEventListener('workspace-changing',closeChild)
window.addEventListener('draft-delivered',event=>signalDraft(event.detail))
afterDraw(()=>{if(child && !s.ws?.personal.dock)closeChild()})
if(host)host.connect(changed)

function prepareDocument(win) {
  const doc=win.document
  doc.title='Agent dock'
  doc.documentElement.lang='en'
  doc.documentElement.className='companion'
  for (const sheet of document.querySelectorAll('link[rel=stylesheet]')) {
    const link=doc.createElement('link')
    link.rel='stylesheet'
    link.href=sheet.href
    doc.head.append(link)
  }
  // Start with empty regions, so there is no snapshot of an active dialog,
  // toast, workspace switcher or the previous chat on the secondary display.
  for(const id of ['app','dialog','alerts','announcer','tip']){
    const shell=doc.importNode(document.getElementById(id),false)
    shell.removeAttribute('open')
    if(id==='tip')shell.hidden=true
    doc.body.append(shell)
  }
  const script=doc.createElement('script')
  script.type='module'
  script.src=new URL('./main.js',import.meta.url).href
  script.onerror=()=>{win.close();toast('Couldn’t load the floating chat.',true)}
  doc.body.append(script)
}

async function detach(id) {
  if(!supported || child || opening || !s.ws.personal.dock)return
  const wid=s.ws.id
  const agent=get(id)||lead()
  opening=true
  try {
    const win=await window.documentPictureInPicture.requestWindow({
      width:404+Math.ceil(56*s.ws.personal.dockSize/100),height:564
    })
    if(s.ws?.id!==wid||!s.ws.personal.dock){win.close();return}
    child=win
    const valid=()=>child===win && !win.closed && s.ws?.id===wid
    win.agentlyCompanion=Object.freeze({
      workspace:wid,agent:agent.id,drafts:s.drafts,
      connect(fn){if(valid())peerChanged=fn},
      changed(thread){if(valid()){rememberDraft(s,thread);changed(thread)}},
      close(){if(valid())win.close()},
      browse:guard(async(agent,url)=>{
        if(!valid())return
        window.focus()
        await refresh()
        if(!valid())return
        win.close()
        await fire('read-link',{agent,url})
      }),
      open:guard(async route=>{
        if(!valid())return
        window.focus()
        await refresh()
        if(!valid())return
        navigate(route)
        win.close()
      })
    })
    win.addEventListener('pagehide',()=>{
      if(child!==win)return
      child=null
      peerChanged=null
      s.detached=false
      draw()
      $('.dock-face')?.focus({preventScroll:true})
    },{once:true})
    s.float=''
    s.detached=true
    dismiss()
    draw()
    prepareDocument(win)
  } catch {
    child?.close()
    toast('Your browser couldn’t open a floating window. Use the dock inside this window.',true)
  } finally {opening=false}
}
on('detach',detach)
on('attach-dock',()=>host?host.close():closeChild())
export async function showCompanion(){
  if(!host || !s.ws)return
  const agent=get(host.agent)
  await fire('float',agent&&!agent.archived?agent.id:lead().id)
  const field=$('.float-chat textarea')
  if(field)field.focus()
}
