import {s,all,runs,agents,lead,current,get,mainThread,action,draw,preference,navigate,mine,afterDraw} from './state.js'
import {host,supported} from './companion.js'
import {messages,composer,focusComposer} from './conversation.js'
import {icon,face,mark} from './icons.js'
import {$,$$,on,fire,guard,h,ib,button,menu,row,dialog,dismiss,selected,rev,toast,empty,clamp} from './ui.js'

let hover, drag, wasDragged=false

export function pins() {
  return s.ws.member.pins.filter(key=>get(key) && !get(key).archived && !get(key).lead)
}
function latest(agent){
  const thread=mainThread(agent.id)
  const last=all('job').findLast(j=>j.thread===thread?.id && (j.ended || j.status==='waiting'))
  return last
}
function unseen(agent){
  const last=latest(agent)
  return last && last.updated>(s.ws.member.read[last.thread] || 0)
}
async function markSeen(agent) {
  const thread=mainThread(agent.id)
  if(!thread || !unseen(agent)) return
  const read=Object.fromEntries(Object.entries({...s.ws.member.read,[thread.id]:latest(agent).updated}).slice(-1000))
  await preference('member',{read})
}
function pinned(a,temporary=false){
  const dot=s.ws.personal.dots && unseen(a)
  return button(`${face(a,23)}${dot?'<i aria-hidden="true" class="new-dot"></i>':''}`,'float',a.id,'dock-face'+selected(s.float===a.id)+(temporary?' temporary':''),
    `aria-label="Chat with ${h(a.name)}" aria-pressed="${s.float===a.id}" data-tip="${h(a.name)}"`)
}
function floating(a) {
  const t=mainThread(a.id)
  if(!t) return ''
  return `<section class="float-chat" aria-label="${h(a.name)} floating chat">
    <header>${face(a,20)}<strong class="clip fill">${h(a.name)}</strong>${ib('Ellipsis','Conversation menu','dock-menu',a.id,'',16)}${ib('X','Close floating chat','float-close',a.id,'',16)}</header>
    ${messages(t,'float')}${composer(t,'float')}</section>`
}
function notch(){
  const p=s.ws.personal
  if(!p.notch||host) return ''
  const waiting=all('job').filter(j=>j.status==='waiting')
  const working=runs().filter(j=>['queued','running'].includes(j.status))
  const done=runs().filter(j=>j.ended>Date.now()-(j.status==='failed'?60000:12000)&&!s.ws.member.dismissed.includes(j.id)).reverse()
  const visible=[...(p.cards?waiting:[]),...(p.live?working:[]),...(p.cards?done:[])]
  const resting=p.rest==='Linus'?face(lead(),17):mark(16)
  const content=visible.length?visible.map(j=>`<div class="notch-row">
    ${face(get(j.agent),24)}<div class="fill"><strong>${h(j.agentName)}</strong><small>${h(j.wait||j.status)} · ${h(j.prompt.slice(0,56))}</small></div>
    ${button(j.wait?'Review':'Open','job',j.id,'btn')}
    ${j.ended?ib('X','Dismiss update','dismiss-update',j.id):''}</div>`).join(''):'<p>No current activity</p>'
  return `<div class="notch ${s.notch?'open':''}" style="--nw:${284*p.notchWidth/100}px;--nh:${33*p.notchHeight/100}px">
    ${button(`${visible.length?face(get(visible[0].agent),18):resting}<span class="fill"></span>${waiting.length||icon('Ellipsis',18)}`,'notch','','notch-trigger',`aria-label="Agent activity" aria-expanded="${s.notch}"`)}
    ${s.notch?`<div class="notch-content" data-scroll="notch">${content}<div class="line">${button('Canvas','go','canvas','quiet')}${button('Notch settings','go','settings/notch','quiet')}</div></div>`:''}</div>`
}
export function dock(){
  const p=s.ws.personal
  if(!p.dock||s.detached) return notch()
  const list=pins()
  const temporary=p.transient?agents().filter(a=>!a.lead && !list.includes(a.id) && (s.float===a.id || unseen(a))):[]
  const waiting=all('job').some(j=>j.status==='waiting' && mine(j))
  const a=get(s.float)||(host?lead():null)
  return notch()+`<div class="dock-assembly ${p.edge.toLowerCase()} ${p.hideDock&&!a?'auto-hide':''} ${p.strip?'strip':''} ${waiting?'waiting':''}" style="--mag:${p.dockSize/100};--dy:${p.dockY}%">
    <nav class="agent-dock" aria-label="Agent dock" data-scroll="dock">
      ${pinned(lead())}${list.map(key=>pinned(get(key))).join('')}
      ${temporary.map(a=>pinned(a,true)).join('')}
      ${ib('Plus','Pin an agent','dock-add','','',18)}
    </nav>
    ${a?floating(a):''}</div>`
}
function placeDock(){
  const box=$('.dock-assembly')
  if(!box) return
  const margin=Math.min(innerHeight/2,box.clientHeight/2+10)
  const y=clamp(drag?.to??innerHeight*s.ws.personal.dockY/100,margin,innerHeight-margin)
  box.style.top=y+'px'
  const chat=$('.float-chat',box)
  if(chat) {
    const trigger=$('.dock-face.active',box)?.getBoundingClientRect()
    const origin=box.getBoundingClientRect().top
    const center=trigger?trigger.top+trigger.height/2:y
    const gap=chat.offsetHeight/2+10
    chat.style.top=(clamp(center,gap,innerHeight-gap)-origin)+'px'
  }
}
afterDraw(placeDock)
window.addEventListener('resize',placeDock)
document.addEventListener('scroll',event=>{
  if(event.target.matches?.('.agent-dock'))placeDock()
},true)
on('float',async id=>{
  if(wasDragged) { wasDragged=false;return }
  dismiss()
  if(s.float===id) return fire('float-close',id)
  if(!mainThread(id)) await action('thread.main',{id})
  s.float=id
  s.notch=false
  draw()
  focusComposer(mainThread(id).id,'float')
  await markSeen(get(id))
})
on('float-close',id=>{
  if(host)return host.close()
  s.float=''
  draw()
  $('.dock-face[data-key="'+id+'"]')?.focus({preventScroll:true})
})
on('dock-add',(_,el)=>{
  const choices=agents().filter(a=>!a.lead && !pins().includes(a.id))
  menu(el,`<small>Pin an agent</small>${choices.map(a=>button(face(a,21)+h(a.name),'dock-pin',a.id,'menu-item')).join('')}
    ${!choices.length?row('Plus','Hire an agent','hire'):''}<hr>${row('Settings','Agent dock settings','go','settings/dock')}`,{side:true,width:224})
})
on('dock-menu',(id,el)=>{
  const a=get(id), pinned=pins().includes(id)
  const plan=all('job').findLast(j=>j.roomPlan!==undefined && j.thread===mainThread(id)?.id)
  const setup=plan && all('roomSetup').find(r=>r.job===plan.id)
  const html=row('Maximize2','Open in Agently','agent',id)+
    (plan && !setup?row('UsersRound','Review room','room-form','plan|'+plan.id):'')+
    (setup && get(setup.target)?row('UsersRound','Open room','agent',setup.target):'')+
    (a.lead?'':row(pinned?'PinOff':'Pin',pinned?'Remove from dock':'Keep on the dock','dock-pin',id))+
    (pinned?row('ArrowUp','Move up','dock-up',id)+row('ArrowDown','Move down','dock-down',id):'')+
    (host?row('Laptop','In the app window','attach-dock'):supported?row('Maximize2','Above other apps','detach',id):'')+
    '<hr>'+row('Settings','Agent dock settings','go','settings/dock')
  const anchor=el?.isConnected?el:$('.dock-face[data-key="'+id+'"]')||$('.workspace')
  menu(anchor,html,{side:true,width:216})
})
on('dock-pin',id=>{
  const list=pins()
  const pinned=list.includes(id)
  if (pinned) {
    if(s.float===id)s.float=''
  }
  return preference('member',{pins:pinned?list.filter(k=>k!==id):[...list,id]})
})
function move(id,by){
  const list=pins(), i=list.indexOf(id)
  const to=clamp(i+by,0,list.length-1)
  if(i<0 || i===to) return
  list.splice(i,1)
  list.splice(to,0,id)
  return preference('member',{pins:list})
}
on('dock-up',id=>move(id,-1))
on('dock-down',id=>move(id,1))
on('dismiss-update',id=>preference('member',{dismissed:[...s.ws.member.dismissed,id].slice(-200)}))
on('notch',()=>{s.notch=!s.notch;draw()})
document.addEventListener('contextmenu',e=>{
  const el=e.target.closest('.dock-face')
  if(!el)return
  e.preventDefault()
  guard(fire)('dock-menu',el.dataset.key,el)
})
document.addEventListener('pointerdown',e=>{
  const el=e.target.closest('.agent-dock')
  if(el && e.button===0) {
    wasDragged=false
    drag={y:e.clientY,initial:el.parentElement.getBoundingClientRect().top+el.clientHeight/2,el:el.parentElement}
  }
  if(!host&&s.float&&!e.target.closest('.dock-assembly,#popover,dialog')) {
    s.float=''
    // Retain the rest of the DOM so the intended outside click still lands.
    $('.float-chat')?.remove()
    $('.dock-assembly')?.classList.toggle('auto-hide',s.ws.personal.hideDock)
    for(const btn of $$('.dock-face')){btn.classList.remove('active');btn.setAttribute('aria-pressed','false')}
  }
  if(s.notch&&!e.target.closest('.notch,#popover,dialog')) {
    s.notch=false
    $('.notch-content')?.remove()
    $('.notch')?.classList.remove('open')
    $('.notch-trigger')?.setAttribute('aria-expanded','false')
  }
})
document.addEventListener('pointermove',e=>{
  if(!drag || Math.abs(e.clientY-drag.y)<5 && !wasDragged) return
  wasDragged=true
  drag.to=clamp(drag.initial+e.clientY-drag.y,0,innerHeight)
  placeDock()
})
document.addEventListener('pointercancel',()=>{
  if(drag){drag=null;wasDragged=false;placeDock()}
})
document.addEventListener('pointerup',()=>{
  if(drag && wasDragged){
    guard(preference)('personal',{dockY:Math.round(100*drag.to/innerHeight)}).finally(placeDock)
    setTimeout(()=>{wasDragged=false},80)
  }
  drag=null
})
document.addEventListener('keydown',e=>{
  if(e.defaultPrevented||$('#dialog[open]'))return
  if(!host&&e.altKey&&e.code==='Space'&&s.ws?.personal.notch){
    e.preventDefault()
    guard(fire)('notch')
  }
  if(e.key==='Escape' && s.float) guard(fire)('float-close',s.float)
  if(e.key==='Escape' && s.notch) guard(fire)('notch')
  if((e.key==='F10'&&e.shiftKey)||e.key==='ContextMenu'){
    const el=e.target.closest('.dock-face')
    if(el){e.preventDefault();guard(fire)('dock-menu',el.dataset.key,el)}
  }
})
document.addEventListener('pointerover',e=>{
  if(!e.target.closest('.notch') || s.notch) return
  clearTimeout(hover)
  hover=setTimeout(()=>{if($('.notch:hover')&&!s.notch){s.notch=true;draw()}},260)
})
document.addEventListener('job-state',e=>{
  const j=e.detail
  if(!j.room && ['completed','failed','waiting'].includes(j.status)){
    if(j.agent===s.float && get(j.agent)) guard(markSeen)(get(j.agent))
  }
  if(j.ended && s.ws.personal.notch) setTimeout(()=>{if(s.ws && s.ws.personal.notch)draw()},j.status==='failed'?60100:12100)
})
