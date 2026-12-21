import {suggestion} from './discovery-view.js'
import {visibleAgents} from './roster.js'
import './room-editor.js'
import {paneThread} from './panes.js'
import {icon,face} from './icons.js'
import {s,all,lead,needsAction,waiting,current,action,get,mine,jobs,active,mainThread,draw,preference,navigate,afterDraw} from './state.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,field,footer,disabled,rev,guard,relative,selected,empty,confirmAction} from './ui.js'
import {frame} from './shell.js'
import {messages,composer,targetAgent} from './conversation.js'
import './rooms.js'
import {roomBar,assignedTasks,unfinished,watchRoom} from './room-tasks.js'
import {rail,canEditThread} from './rail.js'

function listRow(a){
  const history=all('job').filter(j=>a.kind==='room'?j.room===a.id:j.agent===a.id)
  const latest=history.at(-1)
  const running=history.find(needsAction)||history.find(active)
  const status=running?.status||latest?.status
  const personTasks=a.kind==='room'?assignedTasks(a.id).filter(unfinished):[]
  const taskLabel=personTasks.some(needsAction)?'Needs you':personTasks.length&&!running?personTasks.length+' open':''
  const caption=taskLabel||{waiting:running&&needsAction(running)?'Needs you':'Waiting',running:'Replying',queued:'Queued',completed:'Done',failed:'Failed',cancelled:(latest?.decision==='deferred'?'Not sent':'Cancelled')}[status] || (a.kind==='room'?a.agents.length+' agents':a.title)
  return button(`${a.kind==='room'?icon('UsersRound',22):face(a,28)}<span class="roster-names"><span class="clip">${h(a.name)}</span><small class="clip">${h(caption)}</small></span><small>${relative(Math.max(latest?.updated||a.created,personTasks[0]?.updated||0))}</small>`,'agent',a.id,'roster-row'+selected(current().id===a.id),`draggable="true" aria-current="${current().id===a.id}"`)
}
function roster(){
  const t=lead(),attention=waiting(),list=visibleAgents()
  return `<div class="roster" data-scroll="roster">
    ${button(`${face(t,30)}<strong>Linus</strong><small>Chief of staff</small>`,'agent',t.id,'lead-card','draggable="true"')}
    <div class="list-head">${button('Rooms','go','rooms')}${ib('Plus','New room','room-form','','',14)}</div>
    ${all('room').map(listRow).join('')}
    ${attention.length?button(icon('Inbox',15)+`<span class="fill">Needs you</span><small>${attention.length}</small>`,'attention-list','by-agent','quiet roster-needs'):''}
    ${suggestion()}
    <div class="list-head"><span class="fill">Agents</span>${ib('ListFilter','Filter agents','agent-filter','','',14)}${ib('Plus','Hire an agent','hire','','',14)}</div>
    ${list.map(listRow).join('')}
    <div class="list-head outside">Outside agents ${ib('Plus','Add an outside agent','outside-menu','','',14)}</div>
    ${all('outside').map(a=>row('Globe',a.name,'outside',a.id)).join('')}
  </div><div class="resize-side" role="separator" aria-label="Resize sidebar" tabindex="0" aria-orientation="vertical" aria-valuemin="190" aria-valuemax="480" aria-valuenow="${s.ws.member.listWidth}" data-focus="resize-list" data-resize="listWidth"></div>`
}
function rooms(){
  const list=all('room')
  if(!list.length)return `<div class="rooms-empty">
    <p>Put agents and people in one room. Everyone in it reads the conversation. @ asks one of them.</p>
    ${button(icon('Plus',15)+' New room','room-form','','primary')}</div>`
  return `<header class="chat-title">${ib('PanelLeft','Toggle sidebar','toggle-list')}<h3>Rooms</h3><div class="fill"></div>${button('New room','room-form','','btn')}</header>
    <div class="rooms-page">${list.map(listRow).join('')}</div>`
}
export function activeThread(){
  return paneThread(current().id)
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
      ${compact?ib('Maximize2','Open on its own','open-alone',target.id)+ib('X','Close pane','close-pane',target.id):''}
      ${thread && !['main','page'].includes(thread.type)?ib('Ellipsis','Chat options','thread-actions',thread.id):''}
      ${side?ib('X','Back to main chat','back-main',target.id):''}
      ${room && !split?ib('Activity','Status','room-status',target.id)+ib('UsersRound','Members','room-details',target.id)+ib('ListChecks','Workflows','flows',target.id):''}
      ${!split?ib('PanelRight','Toggle panel','toggle-panel','',selected(s.rail),16):''}
    </div>
    ${room&&thread?.type==='main'?roomBar(target):''}
    ${thread?messages(thread):'<div class="load" role="status">Opening chat…</div>'}
    ${thread?.type==='page'?get(thread.page)?button('Continue in Page chat','open-page',thread.page,'btn'):'<div class="chat-notice">This page is no longer available.</div>':
      thread && a && !a.archived && !thread.closed?composer(thread):thread?`<div class="chat-notice">${thread.closed?'This chat is closed.':'This agent is unavailable.'}${thread.closed?(canEditThread(thread)?button('Reopen','reopen',thread.id,'link'):''):button('Manage','go','marketplace/yours','link')}</div>`:''}
  </section>`
}
export function chatPage() {
  const list=s.ws.member.collapsed?'':roster()
  if (s.page==='rooms') return frame(list,rooms(),'rooms')
  const selectedAgent=current()
  if(!['agent','room'].includes(selectedAgent.kind) || (s.id&&!get(s.id))) return frame(list,empty('Lock','Conversation unavailable','Check the workspace and your access.',button('Back to Linus','go','agents','btn')),'chat')
  if(s.sub && activeThread()?.id!==s.sub)return frame(list,empty('Lock','Thread unavailable','Check the thread link and your access.',button('Back to main chat','agent',selectedAgent.id,'btn')),'chat')
  const panes=[selectedAgent,...s.extra.map(get).filter(Boolean)]
  const content=`<div class="panes" data-scroll="panes" data-count="${Math.min(panes.length,4)}">${panes.map((a,i)=>pane(a,paneThread(a.id),i>0)).join('')}</div>${rail(selectedAgent,activeThread())}`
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
on('panel-agent',id=>id===current().id?fire('panel','Agent'):fire('agent',id))
on('toggle-list',()=>preference('member',{collapsed:!s.ws.member.collapsed}))
on('agent-filter',(_,el)=>menu(el,['All','Mine','Workspace','A–Z'].map(k=>row('',k,'agent-order',k,(s.filters.agents||'All')===k?icon('Check'):'')).join(''),{width:168}))
on('agent-order',key=>{s.filters.agents=key;draw()})
on('threads',(id,el)=>{
  const list=all('thread').filter(t=>t.target===id)
  menu(el,list.map(t=>row(t.type==='main'?'MessageCircle':'MessagesSquare',t.name+(t.closed?' · Closed':''),'show-thread',t.id,t.id===paneThread(id)?.id?icon('Check'):'')).join('')+
    '<hr>'+row('Plus','New side chat','new-side',id),{width:238})
})
on('reopen',id=>action('thread.change',{...rev(get(id)),changes:{closed:false}}))
on('room-details',id=>{
  const r=get(id)
  const box=dialog(r.name,`<p>${h(r.goal)}</p><small>${r.shared?'Shared with selected teammates':'Only you and its agents'}</small>
    <div>${r.agents.map(key=>get(key)?row('Bot',get(key).name,'agent',key,key===r.lead?'<small>Lead</small>':''):'<p>Unavailable agent</p>').join('')}</div>
    <div class="stack">${[r.owner,...r.members].map(person=>`<div class="flex">${icon('UserRound')}${h(person)}</div>`).join('')}</div>
    ${r.rules?`<h4>Rules</h4><p>${h(r.rules)}</p>`:''}
    <small>${h(r.permission||'Ask me first')} · ${h(r.location)}</small>
    ${button('Status','room-status',id,'btn')+button('Workflows','flows',id,'btn')}
    ${mine(r)?button('Members and settings','room-form',id,'btn')+button('Delete room','room-delete',id,'quiet danger'):button('Leave room','room-leave',id,'quiet danger')}`,{form:false})
  watchRoom(box,r)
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
