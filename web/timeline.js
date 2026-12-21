import {agents,all,get,lead,runs,s,draw} from './state.js'
import {dayKey,minutes,clock} from './time.js'
import {button,h,clamp,on,row,menu} from './ui.js'
import {icon,face} from './icons.js'

const mode=()=>s.filters.timeline||'Day'
const position=stamp=>clamp((minutes(stamp)-480)/720*100,0,100)

function entries(){
  const today=dayKey()
  const jobs=runs().map(item=>({item,stamp:item.started||item.created}))
  const due=all('schedule').filter(q=>q.enabled).flatMap(item=>
    (item.occurrences||[item.next]).map(stamp=>({item,stamp})))
  return [...jobs,...due].filter(entry=>dayKey(entry.stamp)===today).sort((a,b)=>a.stamp-b.stamp)
}

// Reserve space in fractions of the axis so resizing a widget needs no extra
// layout reads. Equal starts and the two clipped ends get distinct rows.
export function arrange(items){
  const ends=[]
  const blocks=items.map(entry=>{
    const left=clamp(position(entry.stamp),0.3,86.1)
    let level=ends.findIndex(edge=>edge<=left)
    if(level===-1)level=ends.length
    ends[level]=left+13.6
    return {...entry,left,level}
  })
  return {height:48+36*Math.max(0,ends.length-1),blocks}
}
function badge({item,stamp,left,level}){
  const title=item.name||item.prompt
  const label=clock(stamp)+' · '+title
  return button(`<span class="clip">${h(label)}</span>`,item.kind==='schedule'?'schedule':'job',item.id,'timeline-item',
    `style="left:${left}%;top:${9+level*36}px" data-tip="${h(label.slice(0,200))}" aria-label="${h(label.slice(0,300))}" data-focus="timeline-${item.id}-${stamp}"`)
}
function day(items){
  const hour=new Date(),pct=position(hour)
  const ids=new Set([lead()?.id,...items.map(entry=>entry.item.agent)])
  const people=[...agents().filter(a=>ids.has(a.id)),...[...ids].map(get).filter(a=>a?.archived)]
  if(items.some(i=>i.item.summary))people.push({id:'',name:'Shared plans'})
  const lanes=people.map(agent=>({agent,...arrange(items.filter(e=>e.item.agent===agent.id))}))
  const left=`<div class="axis-names"><small>Team and calendar</small>
    <div>${icon('CalendarDays',17)}Meetings</div>${lanes.map(({agent,height})=>
      agent.id?button(face(agent,18)+h(agent.name),'agent',agent.id,'clip',`style="height:${height}px"`):
      `<div style="height:${height}px">${icon('UsersRound',16)}${agent.name}</div>`).join('')}</div>`
  const ticks=Array.from({length:12},(_,i)=>`<span>${(i+7)%12+1} ${i<4?'am':'pm'}</span>`).join('')
  const right=`<div class="timeline-scale" style="--pos:${pct}%">
    <div class="times">${ticks}</div>
    <div class="time-data"><div class="time-row calendar">${button('Connect your calendar','app-detail','Google Calendar','btn')}</div>
    ${lanes.map(({agent,height,blocks})=>`<div class="time-row" role="group" aria-label="${h(agent.name)}" style="height:${height}px">${blocks.map(badge).join('')}</div>`).join('')}
    ${pct>0&&pct<100?`<div class="now${pct<5?' near-start':pct>95?' near-end':''}"><span>${clock(hour)}</span></div>`:''}</div></div>`
  return `<div class="scroller" data-scroll="timeline"><div class="timeline">${left}${right}</div></div>`
}
export function todayTimeline(title,ticket){
  const items=entries()
  const toggle=button(mode()+icon('ChevronDown',14),'timeline','','quiet','aria-haspopup="menu"')
  return title('Today',toggle)+(mode()==='Day'?day(items):
    `<div class="tickets" data-scroll="agenda">${items.map(({item,stamp})=>item.kind==='job'?ticket(item,stamp):
      row('Repeat',item.name,'schedule',item.id,clock(stamp),`data-focus="agenda-${item.id}-${stamp}"`)).join('')||'<small>Nothing on today’s list.</small>'}</div>`)
}
on('timeline',(_,el)=>menu(el,['Day','Agenda'].map(v=>row('',v,'day-view',v,v===mode()?icon('Check'):'')).join(''),
  {width:145,align:'end'}))
on('day-view',value=>{s.filters.timeline=value;draw();document.querySelector('[data-cmd=timeline]')?.focus()})
