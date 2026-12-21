import {s,action,current,draw,get,mainThread,afterDraw,navigate} from './state.js'
import {$,$$,dismiss,on,fire,guard,row,menu,toast,announce} from './ui.js'

const supported=item=>item?.kind==='agent'||item?.kind==='room'
let pending=''
function focusPane(id){
  pending=id
  draw()
}
function focusIfReady(){
  if(!pending)return
  const pane=$$('.conversation').find(p=>p.dataset.target===pending)
  if(!pane){pending='';return}
  const el=$('.composer textarea,.chat-notice button',pane)
  if(el){
    pending=''
    el.focus({preventScroll:true})
    el.scrollIntoView({block:'nearest',inline:'nearest'})
  }
}
afterDraw(focusIfReady)

export function paneThread(id) {
  const t=get(id===current().id?s.sub:s.paneThreads[id])
  return t?.kind==='thread'&&t.target===id?t:mainThread(id)
}
export function showThread(thread){
  if(!thread)return toast('This conversation is unavailable.',true)
  if(thread.type==='page'&&get(thread.page))return navigate('pages/'+thread.page)
  if(s.page==='agents'&&s.extra.includes(thread.target)){
    dismiss()
    s.paneThreads[thread.target]=thread.id
    focusPane(thread.target)
  }else navigate('agents/'+thread.target+'/'+thread.id)
}
on('show-thread',id=>showThread(get(id)))
on('back-main',id=>showThread(mainThread(id)))

on('agent',async (id,el,event)=>{
  dismiss()
  if(event&&(event.metaKey||event.ctrlKey||event.shiftKey))return fire('split',id)
  const wid=s.ws.id
  if(!mainThread(id)&&get(id)?.kind==='agent')await action('thread.main',{id})
  if(wid!==s.ws?.id)return
  s.extra=[]
  s.paneThreads={}
  navigate('agents/'+id)
})
on('open-alone',id=>{
  const t=paneThread(id)
  s.extra=[]
  s.paneThreads={}
  navigate('agents/'+id+(t&&t.type!=='main'?'/'+t.id:''))
})
on('split',id=>{
  if(!supported(get(id)))return
  if(s.page!=='agents'||!supported(current())||s.id&&!get(s.id))return fire('agent',id)
  if(id===current().id||s.extra.includes(id))return focusPane(id)
  if(s.extra.length>=7)return toast('Up to eight chats can be open.')
  s.extra.push(id)
  focusPane(id)
  announce(get(id).name+' opened alongside')
})
on('close-pane',id=>{
  if(!s.extra.length)return
  const primary=current().id
  if(id===primary){
    const next=s.extra.shift()
    const t=paneThread(next)
    s.id=next
    s.sub=t&&t.type!=='main'?t.id:''
    delete s.paneThreads[next]
    s.rail=''
    s.branch=null
    s.pane=null
    history.replaceState(null,'','#agents/'+next+(s.sub?'/'+s.sub:''))
  }else{
    s.extra=s.extra.filter(key=>key!==id)
    delete s.paneThreads[id]
  }
  focusPane(current().id)
  announce('Pane closed')
})

function context(el){
  const id=el.dataset.key
  const alongside=s.page==='agents'&&id!==current().id&&!s.extra.includes(id)
  menu(el,(alongside?row('Columns2','Open side by side','split',id):'')+
    row('Maximize2','Open on its own','open-alone',id)+
    (get(id).kind==='agent'?row('Pin','Agent dock','dock-menu',id):row('Settings','Room settings','room-details',id)))
}
document.addEventListener('contextmenu',e=>{
  const btn=e.target.closest('.roster-row,.lead-card')
  if(btn){e.preventDefault();context(btn)}
})
document.addEventListener('keydown',e=>{
  const btn=e.target.closest('.roster-row,.lead-card')
  if(btn&&(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10')){
    e.preventDefault()
    context(btn)
  }
})
document.addEventListener('dragstart',e=>{
  const el=e.target.closest('.roster-row,.lead-card')
  if(el)e.dataTransfer.setData('application/agent',el.dataset.key)
})
document.addEventListener('dragover',e=>{
  if(e.dataTransfer.types.includes('application/agent')&&e.target.closest('.panes'))e.preventDefault()
})
document.addEventListener('drop',e=>{
  const id=e.dataTransfer.getData('application/agent')
  if(id&&supported(get(id))&&e.target.closest('.panes')){
    e.preventDefault()
    guard(fire)('split',id)
  }
})
