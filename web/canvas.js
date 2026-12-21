import {s,all,runs,waiting,get,agents,lead,draw,preference,active} from './state.js'
import {dayKey,local,minutes} from './time.js'
import {health} from './websites.js'
import {scheduleState,when} from './schedules.js'
import {working,frame} from './shell.js'
import {face,icon} from './icons.js'
import {$,on,guard,h,button,ib,row,empty,menu,dialog,disabled,clock,clamp} from './ui.js'

const defaults=[
  ['Needs you',5,2],['Working now',4,2],['Handled',3,1],['Site health',3,1],['Today',12,1],['Schedules',5,1],['Brain',7,1]
].map(([name,width,height])=>({name,width,height}))
const timeline=()=>s.filters.timeline||'Day'
const layout=()=>s.ws.member.layout
const editing=()=>!!s.filters.customize
const currentDay=ms=>dayKey(ms)===dayKey()
const handled=()=>runs().filter(j=>!active(j)&&currentDay(j.ended)).reverse()
function greetings(){
  const {hour}=local()
  const nickname=s.ws.personal.nickname||s.ws.personal.name.split(' ')[0]
  const n=waiting().length,w=working().length,t=handled().length
  return `<section class="greetings">
    <h1>Good ${hour<12?'morning':hour<18?'afternoon':'evening'}${nickname==='You'?'':', '+h(nickname)}. <span>${n?'You have decisions.':w?'Work is underway.':t?'Here’s what changed.':'Quiet so far.'}</span></h1>
    <div class="flex counters">${button(`<i></i><span>${n}</span> need you`,'canvas-focus','Needs you')}
      ${button(`<i></i><span>${w}</span> working`,'canvas-focus','Working now')}
      ${button(`<span>${t}</span> handled today`,'canvas-focus','Handled')}</div></section>`
}
function title(name,extra=''){
  return `<div class="widget-title"><h4>${name==='Brain'?icon('Brain',16):''}${name}</h4>${extra}</div>`
}
function ticket(j) {
  if(j.kind==='workflowProposal')return button(face(get(j.lead),24)+`<span class="fill"><strong>${h(get(j.room)?.name)} · Workflows</strong>
    <span class="clip">${h(j.intent)} · ${h(j.spec.name)}</span></span>`+icon('ChevronRight',14),'flow-plan',j.id,'ticket')
  if(j.wait==='draft'){
    return `<div class="ticket draft-ticket">${face(get(j.agent),24)}
      <div class="fill"><strong class="clip">${h(j.proposal.name)}</strong><span class="clip">${h(j.agentName)} · ${h(j.proposal.to.join(', '))}</span></div>
      ${button('Review','review-draft',j.id,'btn')}
      ${ib('Ellipsis','Draft options','draft-options',j.id,'',15,'aria-haspopup="menu"')}</div>`
  }
  const review=!!j.schedule&&j.status==='waiting'
  return button(`${face(get(j.agent),24)}<span class="fill"><strong class="clip">${h(j.agentName)} · ${h(j.wait||j.status)}</strong><span class="clip">${h(j.question&&j.status==='waiting'?j.question:j.prompt)}</span></span>
     <small>${review?'Review':clock(j.updated)}</small>${icon('ChevronRight',14)}`,review?'review-scheduled':active(j)?'job':'receipt',j.id,'ticket')
}
on('draft-options',(id,el)=>menu(el,row('Clock3','Not now','draft-later',id)+row('MessageCircle','Open chat','job',id),
  {align:'end',label:'Draft options'}))
on('draft-later',id=>{
  const item=get(id)
  if(!item||item.wait!=='draft')return
  s.filters.later ||= {}
  s.filters.later[id]=item.version
  draw()
  $('[data-cmd="show-later"]')?.focus()
})
on('show-later',()=>{
  delete s.filters.later
  draw()
  $('.draft-ticket button')?.focus()
})
function rankedDecisions(){
  const since=Date.now()-86400000
  const urgent=j=>!j.schedule&&j.created>=since?1:0
  return waiting().sort((a,b)=>urgent(b)-urgent(a)||b.updated-a.updated)
}
function jobWidget(name,list,glyph,label,body) {
  const before=list.length
  if(name==='Needs you'&&s.filters.later)list=list.filter(j=>s.filters.later[j.id]!==j.version)
  const hidden=before-list.length
  const later=hidden?button('Show '+hidden+' deferred','show-later','','quiet'):''
  return title(name,later+(list.length?`<small>${list.length}</small>`:''))+(list.length?
    `<div class="tickets" data-scroll="tickets-${name}">${list.map(ticket).join('')}</div>`:
    hidden?empty('Mail','Drafts set aside','Show deferred drafts to review them here. They also stay in Drafts.'):empty(glyph,label,body))
}
function site(){
  const site=s.ws.workspace.website
  if(!site) return title('Site health')+button(empty('Activity','No website yet','Check your company website for response time, accessibility signals and the basics search engines look for.'),'site-url','','empty-target')
  return health(title)
}
function today(){
  const hour=new Date()
  const pct=clamp((minutes(hour)-480)/720*100,0,100)
  const day=timeline()==='Day'
  const list=runs().filter(j=>currentDay(j.created))
  const scheduled=all('schedule').filter(q=>q.enabled&&currentDay(q.next))
  const items=[...list,...scheduled]
  const people=agents().filter(a=>a.lead||items.some(i=>i.agent===a.id))
  function badge(item){
    const when=new Date(item.next||item.started||item.created)
    const pos=clamp((minutes(when)-480)/720*100,0,94)
    return button(h((item.name||item.prompt).slice(0,24)),item.kind==='schedule'?'schedule':'job',item.id,'timeline-item',`style="left:${pos}%" data-tip="${h(item.name||item.prompt)}"`)
  }
  const left=`<div class="axis-names"><small>Team and calendar</small>
    <div>${icon('CalendarDays',17)}Meetings</div>${people.map(a=>button(face(a,18)+h(a.name),'agent',a.id,'clip')).join('')}</div>`
  const ticks=Array.from({length:12},(_,i)=>`<span>${(i+7)%12+1} ${i<4?'am':'pm'}</span>`).join('')
  const right=`<div class="timeline-scale" style="--pos:${pct}%">
    <div class="times">${ticks}</div>
    <div class="time-data"><div class="time-row calendar">${button('Connect your calendar','app-detail','Google Calendar','btn')}</div>
    ${people.map(a=>`<div class="time-row">${items.filter(i=>i.agent===a.id).map(badge).join('')}</div>`).join('')}
    ${pct>0&&pct<100?`<div class="now"><span>${clock(hour)}</span></div>`:''}</div></div>`
  return title('Today',button(timeline()+icon('ChevronDown',14),'timeline','','quiet'))+
    (day?`<div class="scroller" data-scroll="timeline"><div class="timeline">${left}${right}</div></div>`:
    `<div class="tickets">${items.map(i=>i.kind==='job'?ticket(i):row('Repeat',i.name,'schedule',i.id,when(i.next))).join('')||'<small>Nothing on today’s list.</small>'}</div>`)
}
function schedules(){
  const list=all('schedule')
  const suggestion=`<div class="schedule-suggest"><span class="symbol">${icon('Plus')}</span>
    <div class="fill"><p>Brief me every morning at 7 AM</p><small>local activity · decisions · schedules</small></div>
    ${button('Add','daily-brief','','btn')}</div>`
  return title('Schedules',list.length?ib('Plus','New schedule','schedule-new'):'')+
    `<div class="tickets">${list.length?list.map(i=>button(`${face(get(i.agent),24)}<span class="fill"><strong>${h(i.name)}</strong><small>${h(scheduleState(i))} · ${when(i.next)}</small></span>${icon('ChevronRight')}`,'schedule',i.id,'ticket')).join(''):suggestion}</div>`
}
function brain(){
  const known=all('knowledge').filter(k=>k.state==='approved'&&get(k.source)?.enabled)
  return title('Brain',button('Open','go','brain','quiet'))+
    `<div class="known-count"><h1>${known.length}</h1><p>things known</p></div>${known.length?
      `<div class="tickets">${known.reverse().map(item=>row('Brain',item.title,'knowledge',item.id)).join('')}</div>`:
      empty('Brain','Nothing saved yet','Add files and notes to the Brain.')}`
}
function widgetContent(name){
  switch(name) {
    case 'Needs you': return jobWidget(name,rankedDecisions(),'Inbox','Nothing needs you yet','When an agent wants a yes from you, it lands here first.')
    case 'Working now': return jobWidget(name,working(),'Sparkles','Nobody is working right now','When an agent starts on something, it shows here with what it’s doing.')
    case 'Handled': return jobWidget(name,handled(),'ListChecks','Nothing handled yet','Finished work lands here, with receipts.')
    case 'Site health': return site()
    case 'Today':return today()
    case 'Schedules':return schedules()
    case 'Brain':return brain()
  }
}
function widget(w,index){
  const key=w.name
  const control=(glyph,label,cmd,blocked=false)=>ib(glyph,label+' '+key,'widget',cmd+'|'+index,'',15,disabled(blocked))
  const controls=editing()?`<div class="edit-widget">
    ${icon('GripVertical')}<span class="fill clip">${key}</span>
    ${control('ArrowLeft','Move earlier','prev',!index)}${control('ArrowRight','Move later','next',index===layout().length-1)}
    ${control('Minus','Narrow','narrow',w.width<=2)}${control('Plus','Widen','wide',w.width>=12)}
    ${control('ChevronDown','Taller','tall',w.height>=4)}${control('ChevronUp','Shorter','short',w.height<=1)}
    ${control('X','Remove','remove')}</div>`:''
  return `<section class="widget ${editing()?'editing':''}" aria-label="${key}" data-widget="${key}" data-index="${index}" draggable="${editing()}" style="--cols:${w.width};--rows:${w.height}" tabindex="-1">
  ${controls}${widgetContent(key)}</section>`
}
function customize(){
  const hidden=defaults.filter(w=>!layout().some(i=>i.name===w.name))
  return `<section class="customize flex wrap"><strong>Add widget</strong>
    ${hidden.map(w=>button(icon('Plus',14)+w.name,'widget-add',w.name,'btn')).join('')||'<small>All widgets added</small>'}
    <span class="fill"></span>${button('Reset layout','layout-reset','','btn')}
    ${button('Undo','layout-undo','','btn',disabled(!s.filters.undo?.length))}</section>`
}
export function canvasPage(){
  return frame('',`<header class="page-title"><h4>Canvas</h4>
    <span class="fill"></span><span class="quieter">Layout</span>
    ${button('Overview '+icon('ChevronDown',14),'layout-menu','','quiet')}
    ${button(icon('SlidersHorizontal')+(editing()?'Done':'Customize'),'customize','',editing()?'primary':'btn')}</header>
    <div class="canvas-body" data-scroll="canvas">
      ${greetings()}${editing()?customize():''}
      <div class="dash-grid">${layout().map(widget).join('')}</div>
      ${!layout().length?empty('LayoutDashboard','No widgets','Customize your Canvas to add widgets.'):''}
    </div>`,'canvas')
}
on('canvas-focus',name=>{
  const el=$('[data-widget="'+name+'"]')
  if(!el){s.filters.customize=true;draw();return}
  el.focus()
  el.scrollIntoView({behavior:'smooth',block:'center'})
})
on('customize',()=>{s.filters.customize=!editing();draw()})
on('timeline',(_,el)=>menu(el,['Day','Agenda'].map(v=>row('',v,'day-view',v,v===timeline()?icon('Check'):'')).join(''),{width:145,align:'end'}))
on('day-view',value=>{s.filters.timeline=value;draw()})
on('layout-menu',(_,el)=>menu(el,row('LayoutDashboard','Overview','layout-top','',icon('Check'))+row('SlidersHorizontal','Customize','customize')+row('Undo2','Reset layout','layout-reset'),{align:'end'}))
on('layout-top',()=>$('.canvas-body').scrollTo({top:0,behavior:'smooth'}))
async function saveLayout(next,undo=false){
  const before=layout()
  const queue=s.filters.undo ||= []
  if(!undo) queue.push(before)
  if(queue.length>30) queue.shift()
  try {await preference('member',{layout:next})}
  catch(err){if(!undo)queue.pop();throw err}
}
on('layout-reset',()=>saveLayout(defaults))
on('layout-undo',()=>saveLayout(s.filters.undo.pop(),true))
on('widget-add',name=>saveLayout([...layout(),defaults.find(w=>w.name===name)]))
function move(index,to){
  const list=[...layout()]
  list.splice(to,0,...list.splice(index,1))
  return saveLayout(list)
}
on('widget',async key=>{
  const [cmd,n]=key.split('|'), index=+n
  const list=structuredClone(layout()), w=list[index]
  if (cmd==='prev'||cmd==='next') await move(index,index+(cmd==='prev'?-1:1))
  else {
    if(cmd==='remove') list.splice(index,1)
    if(cmd==='narrow') w.width--
    if(cmd==='wide') w.width++
    if(cmd==='tall') w.height++
    if(cmd==='short') w.height--
    await saveLayout(list)
  }
  const next=layout().findIndex(i=>i.name===w.name)
  const btn=$('[data-cmd="widget"][data-key="'+cmd+'|'+next+'"]')
  if(btn && !btn.disabled)btn.focus()
  else ($('[data-widget="'+w.name+'"]')||$('[data-cmd="customize"]'))?.focus()
})
document.addEventListener('dragstart',e=>{
  const w=e.target.closest('.editing[data-widget]')
  if(w)e.dataTransfer.setData('application/widget',w.dataset.index)
})
document.addEventListener('dragover',e=>{
  if(e.target.closest('.editing[data-widget]'))e.preventDefault()
})
document.addEventListener('drop',e=>{
  const w=e.target.closest('.editing[data-widget]'), from=e.dataTransfer.getData('application/widget')
  if(w && /^\d+$/.test(from) && layout()[+from]){
    e.preventDefault()
    guard(move)(+from,+w.dataset.index)
  }
})
setInterval(()=>{
  if(s.page==='canvas' && s.ws && !editing() && !$('#dialog[open]'))draw()
},60000)
