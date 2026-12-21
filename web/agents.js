import {icon,face} from './icons.js'
import {s,all,agents,lead,needsAction,current,action,get,mine,jobs,active,mainThread,draw,preference,navigate,afterDraw} from './state.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,dismiss,field,area,footer,checked,disabled,rev,guard,toast,relative,selected,empty,confirmAction,select,checkbox} from './ui.js'
import {frame} from './shell.js'
import {messages,composer,targetAgent} from './conversation.js'
import './rooms.js'
import {rail,canEditThread} from './rail.js'

function listRow(a){
  const history=all('job').filter(j=>a.kind==='room'?j.room===a.id:j.agent===a.id)
  const latest=history.at(-1)
  const running=history.find(needsAction)||history.find(active)
  const status=running?.status||latest?.status
  const caption={waiting:running&&needsAction(running)?'Needs you':'Waiting',running:'Replying',queued:'Queued',completed:'Done',failed:'Failed',cancelled:'Cancelled'}[status] || (a.kind==='room'?a.agents.length+' agents':a.title)
  return button(`${a.kind==='room'?icon('UsersRound',22):face(a,28)}<span class="roster-names"><span class="clip">${h(a.name)}</span><small class="clip">${h(caption)}</small></span><small>${relative(latest?.updated||a.created)}</small>`,'agent',a.id,'roster-row'+selected(current().id===a.id),`draggable="true" aria-current="${current().id===a.id}"`)
}
// Keep the initial roster order until there is an actual conversation.
function byActivity(){
  const latest=new Map()
  for(const job of all('job'))latest.set(job.agent,Math.max(latest.get(job.agent)||0,job.updated))
  return agents().sort((a,b)=>Number(b.lead)-Number(a.lead)||(latest.get(b.id)||0)-(latest.get(a.id)||0))
}
function roster(){
  const t=lead()
  let list=byActivity().filter(a=>!a.lead)
  if (s.filters.agents==='Mine') list=list.filter(mine)
  if (s.filters.agents==='Workspace') list=list.filter(a=>a.scope==='workspace')
  if (s.filters.agents==='A–Z') list.sort((a,b)=>a.name.localeCompare(b.name))
  return `<div class="roster" data-scroll="roster">
    ${button(`${face(t,30)}<strong>Linus</strong><small>Chief of staff</small>`,'agent',t.id,'lead-card','draggable="true"')}
    <div class="list-head">${button('Rooms','go','rooms')}${ib('Plus','New room','room-form','','',14)}</div>
    ${all('room').map(listRow).join('')}
    <div class="list-head"><span class="fill">Agents</span>${ib('ListFilter','Filter agents','agent-filter','','',14)}${ib('Plus','Hire an agent','hire','','',14)}</div>
    ${list.map(listRow).join('')}
    <div class="list-head outside">Outside agents ${ib('Plus','Add an outside agent','outside-menu','','',14)}</div>
    ${all('outside').map(a=>row('Globe',a.name,'outside',a.id)).join('')}
  </div><div class="resize-side" role="separator" aria-label="Resize sidebar" tabindex="0" aria-orientation="vertical" aria-valuemin="190" aria-valuemax="480" aria-valuenow="${s.ws.member.listWidth}" data-focus="resize-list" data-resize="listWidth"></div>`
}
function rooms(){
  const list=all('room')
  if(!list.length)return `<div class="rooms-empty">
    <p>Put agents and people in one room. Everyone in it reads the conversation. Use @ to ask one agent.</p>
    ${button(icon('Plus',15)+' New room','room-form','','primary')}</div>`
  return `<header class="chat-title">${ib('PanelLeft','Toggle sidebar','toggle-list')}<h3>Rooms</h3><div class="fill"></div>${button('New room','room-form','','btn')}</header>
    <div class="rooms-page">${list.map(listRow).join('')}</div>`
}
export function activeThread(){
  const target=current()
  const thread=get(s.sub)
  return thread?.kind==='thread' && thread.target===target.id ? thread:mainThread(target.id)
}
function pane(target,thread,split=false) {
  const room=target.kind==='room', a=targetAgent(target)
  const side=thread?.type==='side'
  const compact=split||s.extra.length
  return `<section class="conversation ${compact?'compact':''}" aria-label="${h(target.name)}" data-target="${target.id}">
    <div class="chat-title">
      ${split?'':ib('PanelLeft','Toggle sidebar','toggle-list','','',16)}
      ${button(`${room?icon('UsersRound',20):face(target,22)}<span class="clip">${h(target.name)}</span>`,room?'room-details':'panel-agent',target.id,'heading-agent')}
      ${side?'':`<span class="slash">/</span>${button(`<span class="clip">${h(thread?.name||'Main chat')}</span>${icon('ChevronDown',13)}`,'threads',target.id,'thread-name')}`}
      <div class="fill"></div>
      ${split?ib('Maximize2','Open alone','agent',target.id)+ib('X','Close pane','close-pane',target.id):''}
      ${thread && thread.type!=='main'?ib('Ellipsis','Chat options','thread-actions',thread.id):''}
      ${side?ib('X','Back to main chat','agent',target.id):''}
      ${room && !split?ib('Activity','Status','room-status',target.id)+ib('UsersRound','Members','room-details',target.id)+ib('ListChecks','Workflows','flows',target.id):''}
      ${!split?ib('PanelRight','Toggle panel','toggle-panel','',selected(s.rail),16):''}
    </div>
    ${thread?messages(thread):'<div class="load" role="status">Opening chat…</div>'}
    ${thread && a && !a.archived && !thread.closed?composer(thread):thread?`<div class="chat-notice">${thread.closed?'This chat is closed.':'This agent is unavailable.'}${thread.closed?(canEditThread(thread)?button('Reopen','reopen',thread.id,'link'):''):button('Manage','go','marketplace/yours','link')}</div>`:''}
  </section>`
}
export function chatPage() {
  const list=s.ws.member.collapsed?'':roster()
  if (s.page==='rooms') return frame(list,rooms(),'rooms')
  const selectedAgent=current()
  if(!['agent','room'].includes(selectedAgent.kind) || (s.id&&!get(s.id))) return frame(list,empty('Lock','Conversation unavailable','Check the workspace and your access.',button('Back to Linus','go','agents','btn')),'chat')
  if(s.sub && activeThread()?.id!==s.sub)return frame(list,empty('Lock','Thread unavailable','Check the thread link and your access.',button('Back to main chat','agent',selectedAgent.id,'btn')),'chat')
  const panes=[selectedAgent,...s.extra.map(get).filter(Boolean)]
  const content=`<div class="panes" data-count="${Math.min(panes.length,4)}">${panes.map((a,i)=>pane(a,i===0?activeThread():mainThread(a.id),i>0)).join('')}</div>${rail(selectedAgent,activeThread())}`
  return frame(list,content,'chat')
}
const opening=new Set()
afterDraw(()=>{
  for(const pane of $$('.conversation')) {
    const id=pane.dataset.target
    if(!mainThread(id) && get(id)?.kind==='agent' && !get(id).archived && !opening.has(id)) {
      opening.add(id)
      guard(action)('thread.main',{id}).finally(()=>opening.delete(id))
    }
  }
})
on('agent',async (id,el,event)=>{
  dismiss()
  if(event && (event.metaKey||event.ctrlKey||event.shiftKey)) return fire('split',id)
  if (!mainThread(id) && get(id)?.kind==='agent') await action('thread.main',{id})
  s.extra=[]
  navigate('agents/'+id)
})
on('split',id=>{
  if(id===current().id || s.extra.includes(id)) return
  if (s.extra.length>=7) return toast('Up to eight chats can be open.')
  s.extra.push(id)
  draw()
})
on('close-pane',id=>{s.extra=s.extra.filter(key=>key!==id);draw()})
on('panel-agent',id=>id===current().id?fire('panel','Agent'):fire('agent',id))
on('toggle-list',()=>preference('member',{collapsed:!s.ws.member.collapsed}))
on('agent-filter',(_,el)=>menu(el,['All','Mine','Workspace','A–Z'].map(k=>row('',k,'agent-order',k,(s.filters.agents||'All')===k?icon('Check'):'')).join(''),{width:168}))
on('agent-order',key=>{s.filters.agents=key;draw()})
on('threads',(id,el)=>{
  const list=all('thread').filter(t=>t.target===id)
  menu(el,list.map(t=>row(t.type==='main'?'MessageCircle':'MessagesSquare',t.name+(t.closed?' · Closed':''),'go','agents/'+id+'/'+t.id,t.id===activeThread()?.id?icon('Check'):'')).join('')+
    '<hr>'+row('Plus','New side chat','new-side',id),{width:238})
})
on('reopen',id=>action('thread.change',{...rev(get(id)),changes:{closed:false}}))
on('room-details',id=>{
  const r=get(id)
  dialog(r.name,`<p>${h(r.goal)}</p><small>${r.shared?'Shared with selected teammates':'Only you and its agents'}</small>
    <div>${r.agents.map(key=>get(key)?row('Bot',get(key).name,'agent',key,key===r.lead?'<small>Lead</small>':''):'<p>Unavailable agent</p>').join('')}</div>
    <div class="stack">${[r.owner,...r.members].map(person=>`<div class="flex">${icon('UserRound')}${h(person)}</div>`).join('')}</div>
    ${r.rules?`<h4>Rules</h4><p>${h(r.rules)}</p>`:''}
    <small>${h(r.permission||'Ask me first')} · ${h(r.location)}</small>
    ${button('Status','room-status',id,'btn')+button('Workflows','flows',id,'btn')}
    ${mine(r)?button('Members and settings','room-form',id,'btn')+button('Delete room','room-delete',id,'quiet danger'):button('Leave room','room-leave',id,'quiet danger')}`,{form:false})
})
on('room-form',key=>{
  const plan=key?.startsWith('plan|')?get(key.slice(5)):null
  const r=get(key), initial=r?.agents||[lead().id]
  const agentsList=byActivity()
  const list=agentsList.map(a=>`<label class="participant">${face(a,28)}<span class="fill">${h(a.name)}<small>Agent</small></span><input type="checkbox" name="agents" value="${a.id}" ${checked(initial.includes(a.id))}></label>`).join('')
  const team=s.ws.members.filter(m=>m.address!==s.ws.actor)
  dialog(r?'Room settings':'New room',`<input type="text" name="name" required maxlength="100" value="${h(r?.name||plan?.roomPlan)}" aria-label="Room name" placeholder="What’s it for? e.g. Larkspur deal" autofocus>
    <div><small>Who’s in it</small><div class="participant-list">${list}</div></div>
    ${r||plan?`${select('lead','Lead',agentsList.map(a=>[a.id,a.name]),r?.lead||initial[0])}
      <div class="field-row">
        ${select('location','Where it works',['Agent default','Local'],r?.location)}
        ${select('permission','Room access',r?.shared?['Ask me first','Read only']:['Ask me first','Read only','Just do it'],r?.permission)}
      </div>
      <small>Local runs on this computer. When selected, other members need your approval for each run. Agent default uses each agent’s configured location.</small>
      ${area('goal','Goal',r?.goal,'maxlength="4000"')}${area('rules','Rules',r?.rules,'maxlength="10000"')}
      ${select('reports','Reports to',[['','No manager'],...s.ws.members.map(m=>[m.address,m.name])],r?.reports)}
      ${checkbox('shared','People in the workspace you add',r?.shared)}
      <p class="dialog-hint">Sharing gives these people access to the room history and files. Remove private agents, including personal Linus, before sharing. Changes stop outstanding jobs.</p>
      ${team.map(m=>checkbox('members',h(m.name+' · '+m.address),r?.members.includes(m.address),m.address)).join('')}`:''}
    ${footer(r?'Save':'Create room')}`,{
    cls:'room-form',width:522,init:box=>{
      box.oninput=()=>{$('[type=submit]',box).disabled=!box.elements.name.value.trim()||!$('input[name=agents]:checked',box)}
      box.oninput()
    },submit:async (data,box)=>{
      const input=new FormData(box)
      const ids=input.getAll('agents')
      const saved=await action('room.save',{...data,agents:ids,members:input.getAll('members'),shared:!!data.shared,plan:plan?.id||'',
        lead:ids.includes(data.lead)?data.lead:ids[0],...(r?rev(r):{})})
      navigate('agents/'+saved.id)
    }
  })
})
on('room-delete',id=>{
  const r=get(id)
  dialog('Delete room',`<p>All room conversations, schedules and files will be permanently deleted.</p>${field('name','Type '+r.name+' to confirm','','required')}${footer('Delete room')}`,{submit:async data=>{
    await action('room.delete',{...rev(r),...data});navigate('rooms')
  }})
})
on('room-leave',id=>confirmAction('Leave room?','You’ll lose access to the conversation and files.','Leave',async()=>{
  await action('room.leave',rev(get(id)));navigate('rooms')
},true))
document.addEventListener('contextmenu',e=>{
  const btn=e.target.closest('.roster-row,.lead-card')
  if(!btn) return
  e.preventDefault()
  const id=btn.dataset.key
  menu(btn,row('Columns2','Open alongside','split',id)+row('Maximize2','Open alone','agent',id)+
    (get(id).kind==='agent'?row('Pin','Agent dock','dock-menu',id):row('Settings','Room settings','room-details',id)))
})
document.addEventListener('dragstart',e=>{
  const el=e.target.closest('.roster-row,.lead-card')
  if(el) e.dataTransfer.setData('application/agent',el.dataset.key)
})
document.addEventListener('drop',e=>{
  const id=e.dataTransfer.getData('application/agent')
  if(id && get(id) && e.target.closest('.panes')) {e.preventDefault();guard(fire)('split',id)}
})
