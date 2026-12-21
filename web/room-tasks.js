// The same room record drives the transcript, status panel and personal inbox.
import {s,all,action,get,active,mine,who,openJob,afterDraw,needsAction} from './state.js'
import {icon,face} from './icons.js'
import {$,h,on,fire,button,field,area,select,footer,rev,date,clock,dialog,dismiss,toast} from './ui.js'

export const assignedTasks=id=>all('roomTask').filter(t=>t.room===id).sort((a,b)=>b.updated-a.updated)
export const unfinished=t=>t.state==='open'||t.state==='blocked'
const person=address=>address===s.ws.actor?'You':who(address)
const people=room=>[room.owner,...room.members]
const stamp=t=>date(t)+' · '+clock(t)
const state=t=>({open:'Open',blocked:'Blocked',completed:'Completed',cancelled:'Cancelled'})[t.state]
const target=t=>[t.id,t.version].join('|')

export function roomBar(room){
  const assigned=assignedTasks(room.id).filter(unfinished)
  const jobs=all('job').filter(j=>j.room===room.id&&!j.parentJob&&active(j))
  const count=assigned.length+jobs.length
  const yours=assigned.filter(t=>t.assignee===s.ws.actor).length+jobs.filter(needsAction).length
  return `<div class="room-progress">
    ${button(`${icon('ListChecks',15)}<span class="fill clip">${h(room.goal||'Set a goal in Status')}</span>
      <span>${count} open · ${yours} yours</span>${icon('ChevronRight',14)}`,'room-status',room.id,'',
      `aria-label="Open status · ${count} open · ${yours} yours"`)}
    ${button(icon('Plus',14)+'<span>Assign task</span>','room-assign',room.id,'quiet','aria-label="Assign task"')}
  </div>`
}

export function roomTaskTicket(t){
  return button(face(get(t.lead),24)+`<span class="fill">
    <strong class="clip">${h(t.title)}</strong>
    <span class="clip">${h(get(t.room)?.name)} · ${h(person(t.assignee))} · ${state(t)}${t.nudges?' · '+t.nudges+'/3':''}</span></span>`+
    icon('ChevronRight',14),'room-task',t.id,'ticket')
}

export function roomTaskCard(t,kind){
  const latest=t.events.at(-1)
  return `<article class="todo-card room-task-card" data-room-task="${t.id}" tabindex="-1"
    data-focus="assignment-${kind}-${t.id}" aria-label="Room task · ${h(t.title)}">
    <div class="line"><small>${h(person(t.owner))} → ${h(person(t.assignee))}</small>
      <small>${state(t)}${t.nudges?' · '+t.nudges+'/3 follow-ups':''}</small></div>
    <h3>${h(t.title)}</h3>${t.text?`<p>${h(t.text)}</p>`:''}
    ${latest.note?`<small>${h(latest.event)} · ${stamp(latest.at)}</small><p>${h(latest.note)}</p>`:''}
    ${button(unfinished(t)&&t.assignee===s.ws.actor?'Update task':'View task','room-task',t.id,'btn')}
  </article>`
}

// If membership changes, a previously open form must disappear along with
// the conversation. Preserve unsaved progress notes on a concurrent edit.
export function watchRoom(box,room,item=null){
  box.dataset.watchRoom=room.id
  if(item)box.dataset.watchTask=target(item)
}
afterDraw(()=>{
  const box=$('#dialog[open] [data-watch-room]')
  if(!box)return
  if(!get(box.dataset.watchRoom)){dismiss();return}
  if(!box.dataset.watchTask||box.matches('[aria-busy=true]'))return
  const [id,version]=box.dataset.watchTask.split('|')
  if(!get(id)){dismiss();return}
  if(get(id).version===Number(version)||$('.room-change',box))return
  for(const control of box.querySelectorAll('button[type=submit],[data-cmd=room-task-edit]'))control.disabled=true
  const notice=document.createElement('p')
  notice.setAttribute('role','alert')
  notice.className='room-change dialog-hint'
  notice.innerHTML='The task changed. Copy any unsaved note before reloading. '+button('Reload task','room-task',id,'link')
  $('.dialog-title',box).after(notice)
})

const options=room=>people(room).map(address=>[address,address===s.ws.actor?'You':person(address)+' · '+address])
export function assign(room,assignee=s.ws.actor,onAdded){
  if(!room||!people(room).includes(assignee))return toast('This person left the room.',true)
  const nonce=crypto.randomUUID()
  const box=dialog('Assign task',`<p class="dialog-hint">Everyone in ${h(room.name)} can see this task and its updates. It appears in the assignee’s Needs you.</p>
    ${field('title','Task','','required autofocus maxlength="180" placeholder="Check the board deck"')}
    ${area('text','Details','','rows="3" maxlength="4000"')}
    ${select('assignee','Assigned to',options(room),assignee)}
    ${select('cadence','Follow up after no progress',['Never','Hourly','Daily','Every three days'],'Never')}
    <small>Follow-ups stay in the room. Three without an update mark the task blocked.</small>
    ${footer('Assign task')}`,{
    submit:async data=>{
      const t=await action('room.assign',{...rev(room),...data},{nonce})
      if(!box.isConnected||!get(t.id))return
      onAdded?.()
      openJob(t)
    }
  })
  watchRoom(box,room)
}
on('room-assign',id=>assign(get(id)))

const ops={progress:'Add progress',block:'Mark blocked',resume:'Resume',complete:'Complete task',
  reassign:'Reassign',cancel:'Cancel task'}
function allowed(t){
  if(!unfinished(t))return []
  const r=get(t.room),list=[]
  if(t.assignee===s.ws.actor){
    if(t.state==='blocked')list.push('resume')
    else list.push('progress','block')
    list.push('complete')
  }
  if(mine(t)||mine(r)){
    if(people(r).length>1)list.push('reassign')
    list.push('cancel')
  }
  return list
}

on('room-task-chat',id=>openJob(get(id)))
on('room-task',id=>{
  const t=get(id)
  if(!t)return toast('This task is unavailable.',true)
  const r=get(t.room)
  const controls=allowed(t).map(op=>button(ops[op],'room-task-edit',target(t)+'|'+op,
    op==='complete'?'primary':op==='cancel'?'quiet danger':'btn')).join('')
  const box=dialog('Room task',`<div class="line">${button(icon('UsersRound')+h(r.name),'room-task-chat',id,'link')}
      <small>${state(t)}</small></div>
    <h2>${h(t.title)}</h2>${t.text?`<p class="prewrap">${h(t.text)}</p>`:''}
    <div class="line"><span>Assigned to</span><strong>${h(person(t.assignee))}</strong></div>
    ${t.next?`<small>Next follow-up ${stamp(t.next)} · ${t.nudges} of 3 so far</small>`:''}
    ${controls?`<div class="flex wrap">${controls}</div>`:''}
    <h3>Activity</h3><ol class="room-log">${[...t.events].reverse().map(e=>`<li>
      <div class="line"><strong>${h(e.event)}${e.event==='Follow-up'?' '+e.count+'/3':''}</strong><small>${stamp(e.at)}</small></div>
      ${e.by?`<small>${h(person(e.by))}${['Assigned','Reassigned'].includes(e.event)?' → '+h(person(e.assignee)):''}</small>`:''}
      ${e.note?`<p class="prewrap">${h(e.note)}</p>`:''}</li>`).join('')}</ol>
    ${t.trimmed?'<small>Showing the most recent 100 updates.</small>':''}
    ${button('Open status','room-status',r.id,'btn')}`,{form:false,width:480})
  watchRoom(box,r,t)
})
on('room-task-edit',key=>{
  const [id,version,operation]=key.split('|')
  const t=get(id)
  if(t?.version!==Number(version)||!allowed(t).includes(operation))return fire('room-task',id)
  const room=get(t.room)
  const prompt={progress:'Progress',block:'What is blocking you?',complete:'Outcome'}[operation]
  const box=dialog(ops[operation],`<h3>${h(t.title)}</h3>
    <p class="dialog-hint">Visible to everyone in ${h(room.name)}.</p>
    ${operation==='reassign'?select('assignee','Assigned to',options(room).filter(([address])=>address!==t.assignee)):''}
    ${area('note',prompt||'Note (optional)','',`maxlength="2000" rows="4" autofocus ${prompt?'required':''}`)}
    ${footer(ops[operation],'Back')}`,{
    submit:async data=>{
      await action('room.task',{...rev(t),operation,...data})
      if(box.isConnected&&get(id))await fire('room-task',id)
    }
  })
  $('[data-cmd=dismiss].quiet',box).dataset.cmd='room-task'
  $('[data-cmd=room-task]',box).dataset.key=id
  watchRoom(box,room,t)
})
