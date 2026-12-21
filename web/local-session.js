import {api} from './api.js'
import {s,afterDraw,draw} from './state.js'
import {pruneDrafts} from './session-drafts.js'
import {$,button,clock,date,dialog,field,footer,h,on,toast} from './ui.js'
import {block,setting,open} from './settings-ui.js'

const tabs=window.BroadcastChannel?new BroadcastChannel('agently.account'):null
export function closeLocalSession(signedOut=false,broadcast=true){
  if(s.closed)return
  s.closed=true
  const user=s.session?.user
  if(user&&broadcast)tabs?.postMessage({instance:user.instance,epoch:s.session.local.epoch,signedOut})
  window.dispatchEvent(new Event('workspace-changing'))
  pruneDrafts({workspaces:[]})
  if(user)try{localStorage.removeItem('workspace-'+user.address)}catch{}
  s.drafts.clear()
  if(window.agentlyCompanion)return window.agentlyCompanion.close()
  location.replace(signedOut?'/signed-out.html':'/closed.html')
}
window.addEventListener('account-closed',event=>closeLocalSession(event.detail))
tabs?.addEventListener('message',({data})=>{
  if(s.session&&data?.instance===s.session.user.instance&&data.epoch===s.session.local.epoch){
    closeLocalSession(data.signedOut,false)
  }
})
window.addEventListener('pageshow',event=>{
  if(event.persisted)location.reload()
})

// Stop new revision polls during the last write. Otherwise our own tab may
// see a normal 410 between the commit and its confirmation response.
export async function finishSession(path,body){
  s.ending=true
  try{
    const result=await api(path,body)
    if(result.here||result.deleted)closeLocalSession(!!result.here)
  }finally{s.ending=false}
}
const label=item=>item.port?'Local server · '+item.port:'Local server'
const seen=item=>item.active?'Last contact '+date(item.active)+' at '+clock(item.active):'Local session'
const here=()=>s.session.local
function pageActive(){
  return s.page==='settings'&&s.id==='devices'&&s.ws&&!s.closed
}
async function check(redraw=true){
  if(!pageActive()||s.filters.sessions?.loading)return
  const pending=s.filters.sessions={loading:true,items:s.filters.sessions?.items}
  if(redraw)draw()
  try{pending.items=await api('account/sessions')}
  catch(error){pending.error=error.message}
  finally{
    pending.loading=false
    if(s.filters.sessions===pending&&pageActive())draw()
  }
}
afterDraw(()=>{
  if(!pageActive())delete s.filters.sessions
  else if(!s.filters.sessions)check(false)
})
on('check-sessions',()=>check())
export function signedIn(){
  const {items=[],loading,error}=s.filters.sessions||{}
  const mine=items.find(i=>i.here)
  const peers=items.filter(i=>!i.here)
  const intro='Each entry is a local server for this account. All tabs on one server share a session. A server that quit unexpectedly may still appear here.'
  return block('Signed in on',
    setting('This computer',label(here())+(mine?' · '+seen(mine):''),open('Sign out','end-here'))+
    peers.map(item=>setting(label(item),seen(item),open('Sign out','end-elsewhere',item.id))).join('')+
    (peers.length>1?setting('Other sessions','Keep this session open.',open('Sign out everywhere else','end-elsewhere','all')):'')+
    (error?`<p role="alert" class="danger">${h(error)}</p>`:''),
    'local only',button(loading?'Checking…':error?'Retry':'Refresh','check-sessions','','quiet',loading?'disabled':''),'server-sessions',intro)
}
on('end-here',()=>{
  const current=here().id
  dialog('Sign out of this local server?',`<p>All tabs on this server will lose access. Unsent chat drafts in those tabs will be cleared. Your account, saved work and settings will stay in the database.</p>
    <p class="dialog-hint">Other local servers can keep processing jobs. To use this server again, stop and restart it on your computer.</p>
    ${footer('Sign out')}`,{
    submit:()=>finishSession('account/sign-out',{current,mode:'here'})
  })
})
on('end-elsewhere',key=>{
  const peers=s.filters.sessions?.items?.filter(i=>!i.here&&(key==='all'||i.id===Number(key)))||[]
  if(!peers.length)return check()
  const current=here().id,mode=key==='all'?'elsewhere':'other'
  const targets=peers.map(p=>p.id),address=s.session.user.address
  dialog(mode==='elsewhere'?'Sign out everywhere else?':'Sign out another server?',`<p>Your current session will stay open. The following servers will lose access until restarted.</p>
    <div class="stack">${peers.map(item=>`<div>${h(label(item))} · ${seen(item)}</div>`).join('')}</div>
    <p class="dialog-hint">Tabs on these servers will clear unsent chat drafts when they reconnect. Saved work stays in the database.</p>
    ${field('confirm','Type '+address+' to confirm','','required autocomplete="off" spellcheck="false" autofocus')}
    ${footer('Sign out','Cancel','disabled')}`,{
    init:form=>{
      form.oninput=()=>{$('[type=submit]',form).disabled=form.elements.confirm.value!==address}
    },
    submit:async({confirm},form)=>{
      try{
        const result=await api('account/sign-out',{current,mode,targets,confirm})
        toast(result.ended===1?'Signed out one other session':'Signed out '+result.ended+' other sessions')
      }catch(error){
        if(error.status===409){
          form.oninput=null
          $('.form-end',form).innerHTML=button('Close','dismiss','','primary')
        }
        throw error
      }finally{
        if(pageActive())await check()
      }
    }
  })
})
