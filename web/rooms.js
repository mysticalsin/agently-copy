import {watchRoom,assignedTasks,unfinished,roomTaskTicket} from './room-tasks.js'
import {all,get,mine,action,active,afterDraw} from './state.js'
import {$,$$,button,dialog,on,h,row,footer,area,rev} from './ui.js'

function score(decisions,days){
  const after=Date.now()-days*86400000
  const recent=decisions.filter(j=>j.ended>after)
  const accepted=recent.filter(j=>j.decision==='approved'&&!j.edited&&j.status==='completed')
  const percent=recent.length?Math.round(100*accepted.length/recent.length)+'%':'—'
  return `<div class="card stack"><small>Last ${days} days</small><h1>${percent}</h1>
    <small>${accepted.length} of ${recent.length} decisions approved as asked</small></div>`
}
function status(r){
  const id=r.id
  const assigned=assignedTasks(id)
  const tasks=all('job').filter(j=>j.room===id&&!j.parentJob).reverse()
  const decisions=tasks.filter(j=>!active(j) && j.proposal && ['approved','denied'].includes(j.decision))
  const lessons=all('knowledge').filter(k=>k.room===id && k.slot==='Room feedback' &&
    k.state==='approved' && get(k.source)?.enabled && k.created>Date.now()-7*86400000)
  const task=j=>row(active(j)?'Activity':'ReceiptText',j.prompt.slice(0,86),active(j)?'job':'receipt',j.id,
    `<small>${h(j.agentName)} · ${h(j.wait||j.status)}</small>`)
  return `<div class="line"><h3>${h(r.name)}</h3>${mine(r)?button('Edit goal','room-form',id,'quiet'):''}</div>
    <div class="prewrap">${h(r.goal||'The first message sets this room’s goal.')}</div>
    <div class="line"><h3>Tasks</h3>${button('Assign task','room-assign',id,'btn')}</div>
    <div>${assigned.filter(unfinished).map(roomTaskTicket).join('')+tasks.filter(active).map(task).join('')||'<p class="muted">No active tasks.</p>'}</div>
    <h3>How its work lands</h3>
    <div class="field-row">${score(decisions,7)}${score(decisions,28)}</div>
    <h4>Lessons this week · ${lessons.length}</h4>
    <div>${lessons.map(k=>row('Brain',k.title,'knowledge',k.id)).join('')||'<small>No feedback yet.</small>'}</div>
    <h3>Previous work</h3><div>${assigned.filter(t=>!unfinished(t)).slice(0,30).map(roomTaskTicket).join('')+tasks.filter(j=>!active(j)).slice(0,30).map(task).join('')||'<small>No finished work.</small>'}</div>
    ${button('Members','room-details',id,'btn')}`
}
on('room-status',id=>{
  const r=get(id)
  if(!r)return
  const html=status(r)
  const box=dialog('Status',`<div class="room-status">${html}</div>`,{form:false,width:520,cls:'side-sheet'})
  $('.room-status',box).rendered=html
  watchRoom(box,r)
})

afterDraw(()=>{
  const body=$('#dialog[open] .room-status')
  const room=body&&get(body.parentElement.dataset.watchRoom)
  if(!room)return
  const html=status(room)
  if(body.rendered===html)return
  const current=body.contains(document.activeElement)?document.activeElement.dataset:null
  const dlg=$('#dialog'),top=dlg.scrollTop
  body.innerHTML=html
  body.rendered=html
  if(current){
    const control=$$('[data-cmd]',body).find(el=>el.dataset.key===current.key&&el.dataset.cmd===current.cmd)
    ;(control||$('[data-cmd=dismiss]',dlg)).focus({preventScroll:true})
  }
  dlg.scrollTop=top
})

on('room-lesson',id=>{
  const job=get(id)
  const box=dialog('Tell the room why',`<p class="dialog-hint">This feedback will be visible to everyone in ${h(get(job.room).name)}. It cannot change the room’s rules, permissions or past decisions.</p>
    ${area('text','What should change?','','maxlength="4000" rows="6" autofocus required')}
    ${footer('Save to room memory')}`,{
      submit:data=>action('room.feedback',{...rev(job),...data})
    })
  watchRoom(box,get(job.room))
})
