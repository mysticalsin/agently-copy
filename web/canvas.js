import {ticket,attention} from './attention.js'
import {todayTimeline} from './timeline.js'
import {s,all,runs,waiting,get,draw,preference,active,deferred} from './state.js'
import {dayKey,local} from './time.js'
import {health} from './websites.js'
import {scheduleState,when} from './schedules.js'
import {working,frame} from './shell.js'
import {face,icon} from './icons.js'
import {$,on,guard,h,button,ib,row,empty,menu,dialog,disabled} from './ui.js'

const defaults=[
  ['Needs you',5,2],['Working now',4,2],['Handled',3,1],['Site health',3,1],['Today',12,1],['Schedules',5,1],['Brain',7,1]
].map(([name,width,height])=>({name,width,height}))
const layout=()=>s.ws.member.layout
const editing=()=>!!s.filters.customize
const currentDay=ms=>dayKey(ms)===dayKey()
const handled=()=>runs().filter(j=>!active(j)&&!deferred(j)&&currentDay(j.ended)).reverse()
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
function jobWidget(name,list,glyph,label,body) {
  return title(name,list.length?'<small>'+list.length+'</small>':'')+(list.length?
    `<div class="tickets" data-scroll="tickets-${name}">${list.map(j=>ticket(j)).join('')}</div>`:
    empty(glyph,label,body))
}
function site(){
  const site=s.ws.workspace.website
  if(!site) return title('Site health')+button(empty('Activity','No website yet','Check your company website for response time, accessibility signals and the basics search engines look for.'),'site-url','','empty-target')
  return health(title)
}
function schedules(){
  const list=all('schedule')
  const suggestion=`<div class="schedule-suggest"><span class="symbol">${icon('Plus')}</span>
    <div class="fill"><p>Brief me every morning at 7 AM</p><small>local activity · decisions · schedules</small></div>
    ${button('Add','daily-brief','','btn')}</div>`
  return title('Schedules',list.length?ib('Plus','New schedule','schedule-new'):'')+
    `<div class="tickets">${list.length?list.map(i=>button(`${i.summary?icon('UsersRound',20):face(get(i.agent),24)}<span class="fill"><strong>${h(i.name)}</strong><small>${h(scheduleState(i))} · ${when(i.next)}</small></span>${icon('ChevronRight')}`,'schedule',i.id,'ticket')).join(''):suggestion}</div>`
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
    case 'Needs you':return attention(title)
    case 'Working now': return jobWidget(name,working(),'Sparkles','Nobody is working right now','When an agent starts on something, it shows here with what it’s doing.')
    case 'Handled': return jobWidget(name,handled(),'ListChecks','Nothing handled yet','Finished work lands here, with receipts.')
    case 'Site health': return site()
    case 'Today':return todayTimeline(title,ticket)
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
