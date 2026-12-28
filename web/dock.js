import {paint as positionDock} from './dock-position.js'
import {unread} from './read-markers.js'
import {notch} from './notch.js'
import {s,all,waiting as needsYou,agents,lead,get,mainThread,action,draw,preference} from './state.js'
import {host,supported} from './companion.js'
import {messages,composer,focusComposer} from './conversation.js'
import {face} from './icons.js'
import {$,$$,on,fire,guard,h,ib,button,menu,row,dismiss,selected,clamp,disabled,announce} from './ui.js'

export function pins() {
  return s.ws.member.pins.filter(key=>get(key) && !get(key).archived && !get(key).lead)
}
function pinned(a,temporary=false){
  const dot=s.ws.personal.dots && unread(a)
  return button(`${face(a,23)}${dot?'<i aria-hidden="true" class="new-dot"></i>':''}`,'float',a.id,'dock-face'+selected(s.float===a.id)+(temporary?' temporary':''),
    `aria-label="Chat with ${h(a.name)}" aria-pressed="${s.float===a.id}" aria-description="${dot?'New reply. ':''}Shift F10 opens the conversation menu." aria-keyshortcuts="Shift+F10 Alt+ArrowUp Alt+ArrowDown" data-tip="${h(a.name)}"`)
}
function floating(a) {
  const t=mainThread(a.id)
  if(!t) return ''
  return `<section class="float-chat" aria-label="${h(a.name)} floating chat">
    <header>${face(a,20)}<strong class="clip fill">${h(a.name)}</strong>${ib('Ellipsis','Conversation menu','dock-menu',a.id,'',16)}${ib('X','Close floating chat','float-close',a.id,'',16)}</header>
    ${messages(t,'float')}${composer(t,'float')}</section>`
}
export function dock(){
  const p=s.ws.personal
  if(!p.dock||s.detached) return notch()
  const list=pins()
  const temporary=p.transient?agents().filter(a=>!a.lead && !list.includes(a.id) && (s.float===a.id || unread(a))):[]
  const waiting=needsYou().length>0
  const a=get(s.float)||(host?lead():null)
  return notch()+`<div class="dock-assembly ${p.edge.toLowerCase()} ${p.hideDock&&!a?'auto-hide':''} ${p.strip?'strip':''} ${waiting?'waiting':''}" style="--mag:${p.dockSize/100};--dy:${p.dockY}%">
    <nav class="agent-dock" aria-label="Agent dock" data-scroll="dock">
      ${pinned(lead())}${list.map(key=>pinned(get(key))).join('')}
      ${temporary.map(a=>pinned(a,true)).join('')}
      ${ib('Plus','Pin an agent','dock-add','','',18)}
    </nav>
    ${a?floating(a):''}</div>`
}
on('float',async id=>{
  const wid=s.ws.id
  dismiss()
  if(s.float===id) return fire('float-close',id)
  if(!mainThread(id)) await action('thread.main',{id})
  if(s.ws?.id!==wid||!get(id)||get(id).archived||!mainThread(id))return
  s.float=id
  s.notch=false
  draw()
  $('.float-chat')?.classList.add('entering')
  focusComposer(mainThread(id).id,'float')
})
function focusDock(id){
  const back=$('.dock-face[data-key="'+id+'"]')||$('.agent-dock [data-cmd=dock-add]')
  back?.focus({preventScroll:true})
}
on('float-close',id=>{
  if(host)return host.close()
  s.float=''
  draw()
  focusDock(id)
})
on('dock-add',(_,el)=>{
  const choices=agents().filter(a=>!a.lead && !pins().includes(a.id))
  menu(el,`<small>Pin an agent</small>${choices.map(a=>button(face(a,21)+h(a.name),'dock-pin',a.id,'menu-item')).join('')}
    ${!choices.length?row('Plus','Hire an agent','hire'):''}<hr>${row('Settings','Agent dock settings','go','settings/dock')}`,{side:true,width:224})
})
on('dock-menu',(id,el)=>{
  const a=get(id),list=pins(),index=list.indexOf(id),pinned=index>=0
  const reply=unread(a)
  const plan=all('job').findLast(j=>j.roomPlan!==undefined && j.thread===mainThread(id)?.id)
  const setup=plan && all('roomSetup').find(r=>r.job===plan.id)
  const html=row('Maximize2','Open in Agently','agent',id)+
    (plan && !setup?row('UsersRound','Review room','room-form','plan|'+plan.id):'')+
    (setup && get(setup.target)?row('UsersRound','Open room','agent',setup.target):'')+
    (a.lead?'':row(pinned?'PinOff':'Pin',pinned?'Remove from dock':'Keep on the dock','dock-pin',id))+
    (reply?row('CheckCheck','Mark as read','dock-read',reply.id+'|'+reply.version):'')+
    (pinned?row('ArrowUp','Move up','dock-up',id,'',disabled(index===0))+
      row('ArrowDown','Move down','dock-down',id,'',disabled(index===list.length-1)):'')+
    (host?row('Laptop','In the app window','attach-dock'):supported?row('Maximize2','Above other apps','detach',id):'')+
    '<hr>'+row('Settings','Agent dock settings','go','settings/dock')
  const anchor=el?.isConnected?el:$('.dock-face[data-key="'+id+'"]')||$('.workspace')
  menu(anchor,html,{side:true,width:216})
})
async function savePins(list,id,source){
  const wid=s.ws.id
  await preference('member',{pins:list})
  // The menu disappeared when its item was activated. Leave settings controls
  // and any focus moved elsewhere while the change was saving alone.
  if(source?.matches('[role=menuitem]') && s.ws?.id===wid && document.activeElement===document.body)focusDock(id)
}
on('dock-pin',(id,source)=>{
  const list=pins()
  const pinned=list.includes(id)
  if (pinned) {
    if(s.float===id)s.float=''
  }
  return savePins(pinned?list.filter(k=>k!==id):[...list,id],id,source)
})
function move(id,by,source){
  const list=pins(), i=list.indexOf(id)
  const to=clamp(i+by,0,list.length-1)
  if(i<0 || i===to) return
  list.splice(i,1)
  list.splice(to,0,id)
  return savePins(list,id,source)
}
on('dock-up',(id,source)=>move(id,-1,source))
on('dock-down',(id,source)=>move(id,1,source))
document.addEventListener('contextmenu',e=>{
  const el=e.target.closest('.dock-face')
  if(!el)return
  e.preventDefault()
  guard(fire)('dock-menu',el.dataset.key,el)
})
document.addEventListener('pointerdown',e=>{
  if(!host&&s.float&&!e.target.closest('.dock-assembly,#popover,dialog')) {
    const agent=get(s.float)
    s.float=''
    // Retain the rest of the DOM so the intended outside click still lands.
    $('.float-chat')?.remove()
    $('.dock-assembly')?.classList.toggle('auto-hide',s.ws.personal.hideDock)
    const temporary=$('.dock-face.temporary.active')
    if(temporary && agent && !unread(agent)){
      temporary.remove()
      positionDock()
    }
    for(const btn of $$('.dock-face')){btn.classList.remove('active');btn.setAttribute('aria-pressed','false')}
  }
})
document.addEventListener('keydown',e=>{
  if(e.defaultPrevented||$('#dialog[open]'))return
  if(e.key==='Escape' && s.float) guard(fire)('float-close',s.float)
  const dock=e.target.closest('.agent-dock')
  if(dock&& !e.ctrlKey && !e.metaKey){
    const buttons=$$('button',dock)
    const i=buttons.indexOf(e.target.closest('button'))
    const map={Home:0,End:buttons.length-1,ArrowDown:i+1,ArrowUp:i-1}
    if(i>=0&&Object.hasOwn(map,e.key)){
      e.preventDefault()
      if(e.altKey){
        const agent=buttons[i].dataset.key
        if(pins().includes(agent)&&e.key.startsWith('Arrow')){
          guard(fire)(e.key==='ArrowUp'?'dock-up':'dock-down',agent)
        }else announce('Only pinned agents can move. Linus stays first.')
      }else buttons[clamp(map[e.key],0,buttons.length-1)].focus()
      return
    }
  }
  if((e.key==='F10'&&e.shiftKey)||e.key==='ContextMenu'){
    const el=e.target.closest('.dock-face')
    if(el){e.preventDefault();guard(fire)('dock-menu',el.dataset.key,el)}
  }
})
