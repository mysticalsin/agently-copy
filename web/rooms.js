import {s,all,get,mine,action,active} from './state.js'
import {button,dialog,on,h,row,footer,area,rev,date,clock} from './ui.js'

function score(decisions,days){
  const after=Date.now()-days*86400000
  const recent=decisions.filter(j=>j.ended>after)
  const accepted=recent.filter(j=>j.decision==='approved'&&!j.edited&&j.status==='completed')
  const percent=recent.length?Math.round(100*accepted.length/recent.length)+'%':'—'
  return `<div class="card stack"><small>Last ${days} days</small><h1>${percent}</h1>
    <small>${accepted.length} of ${recent.length} decisions approved as asked</small></div>`
}
on('room-status',id=>{
  const r=get(id)
  const tasks=all('job').filter(j=>j.room===id&&!j.parentJob).reverse()
  const decisions=tasks.filter(j=>!active(j) && j.proposal && ['approved','denied'].includes(j.decision))
  const lessons=all('knowledge').filter(k=>k.room===id && k.slot==='Room feedback' &&
    k.state==='approved' && get(k.source)?.enabled && k.created>Date.now()-7*86400000)
  const task=j=>row(active(j)?'Activity':'ReceiptText',j.prompt.slice(0,86),active(j)?'job':'receipt',j.id,
    `<small>${h(j.agentName)} · ${h(j.wait||j.status)}</small>`)
  dialog('Status',`<div class="line"><h3>${h(r.name)}</h3>${mine(r)?button('Edit goal','room-form',id,'quiet'):''}</div>
    <div class="prewrap">${h(r.goal||'The first message sets this room’s goal.')}</div>
    <h3>Tasks</h3>
    <div>${tasks.filter(active).map(task).join('')||'<p class="muted">No active tasks.</p>'}</div>
    <h3>How its work lands</h3>
    <div class="field-row">${score(decisions,7)}${score(decisions,28)}</div>
    <h4>Lessons this week · ${lessons.length}</h4>
    <div>${lessons.map(k=>row('Brain',k.title,'knowledge',k.id)).join('')||'<small>No feedback yet.</small>'}</div>
    <h3>Previous work</h3><div>${tasks.filter(j=>!active(j)).slice(0,30).map(task).join('')||'<small>No finished work.</small>'}</div>
    ${button('Members','room-details',id,'btn')}`,{form:false,width:520,cls:'side-sheet'})
})

on('room-lesson',id=>{
  const job=get(id)
  dialog('Tell the room why',`<p class="dialog-hint">This feedback will be visible to everyone in ${h(get(job.room).name)}. It cannot change the room’s rules, permissions or past decisions.</p>
    ${area('text','What should change?','','maxlength="4000" rows="6" autofocus required')}
    ${footer('Save to room memory')}`,{
      submit:data=>action('room.feedback',{...rev(job),...data})
    })
})
