import {days} from './schedule-language.js'
import {api} from './api.js'
import {observeRequests,requestCard} from './decisions.js'
import {action,get,mine,all,afterDraw,path,needsAction} from './state.js'
import {icon,face} from './icons.js'
import {$,on,fire,h,ib,button,row,dialog,dismiss,date,clock,disabled,rev,toast,confirmAction} from './ui.js'

export const when=stamp=>stamp?date(stamp,{month:'short',day:'numeric'})+' · '+clock(stamp):'—'
const busy=run=>run.status==='queued'||run.status==='running'
const history=id=>all('job').filter(j=>j.schedule===id&&!j.parentJob).reverse()
function latestState(item,runs){
  if(!item.enabled)return 'Off'
  if(runs.some(busy))return 'Working'
  if(runs.some(needsAction))return 'Needs you'
  if(item.reason)return 'Skipped'
  const last=get(item.last)
  return ({failed:'Stuck',waiting:'Waiting'})[last?.status]||'Scheduled'
}
export const scheduleState=item=>latestState(item,history(item.id))

export function cadence(item) {
  let label=item.frequency
  if(label==='Once')label=item.onDate
  if(label==='Monthly')label='Monthly on day '+item.monthDay
  if(label==='Weekdays')label=item.days.map(day=>days[day].slice(0,3)).join(', ')
  if(label==='Hourly')label=item.interval===1?'Every hour':'Every '+item.interval+' hours'
  const until=item.frequency==='Hourly'?'–'+String(item.endHour).padStart(2,'0')+item.at.slice(2):''
  return label+' · '+item.at+until+' · '+item.zone+(item.skipWeekends?' · Skip weekends':'')
}
function toggle(label,id,cmd,enabled){
  return button('<i></i>',cmd,id,'switch',`role="switch" aria-checked="${enabled}" aria-label="${h(label)}" data-focus="${cmd}-${id}"`)
}
export function scheduleRow(item){
  const recent=get(item.last)
  const agent=item.room?(get(item.agent)?.name||'Unavailable agent')+' · ':''
  const last=recent?' · Last '+recent.status:''
  const body=`<span class="symbol">${icon('Repeat',16)}</span><span class="fill">
    <strong class="clip">${h(item.name)}</strong><small>${h(cadence(item))}</small>
    <small>${h(agent+scheduleState(item)+last)}</small>${item.reason?`<small>${h(item.reason)}</small>`:''}</span>`
  const owned=mine(item)
  return `<div class="schedule-row">${button(body,'schedule',item.id,'fill')}
    ${owned&&recent?.status==='failed'?button('Retry','retry-scheduled',recent.id,'btn'):''}
    ${owned&&!item.room?toggle('Enable '+item.name,item.id,'rail-toggle',item.enabled):''}</div>`
}

function recentRuns(item,runs){
  const links=runs.slice(0,30).map(j=>{
    const stamp=j.scheduledFor||j.created
    const cmd=busy(j)?'job':j.status==='waiting'&&needsAction(j)?'review-scheduled':'receipt'
    return {stamp,html:row('ReceiptText',when(stamp),cmd,j.id,`<small>${h(j.trigger==='Run now'?'Manual':j.trigger||'Scheduled')} · ${h(j.status)}</small>`)}
  })
  for(const gap of item.gaps||[]){
    const name='Didn’t run'+(gap.count>1?' '+gap.count+' times':'')
    const body=`${icon('Clock3',16)}<span class="fill"><strong>${name}</strong><small>${h(gap.reason)}</small></span>
      <small>${when(gap.last)}</small>${icon('ChevronRight',14)}`
    links.push({stamp:gap.last,html:button(body,'schedule-gap',item.id+'|'+gap.id,'menu-item skip-group')})
  }
  return links.sort((a,b)=>b.stamp-a.stamp).slice(0,30).map(link=>link.html).join('')||'<small>No runs yet</small>'
}
const detail=(name,value)=>`<div class="line"><span>${name}</span><span>${h(value)}</span></div>`
function attributes(item,agent){
  const options=mine(item)&&!item.room
  const audience=item.room?'Participants in '+(get(item.room)?.name||'this room'):
    item.scope==='workspace'?'Everyone in this workspace':'Only you'
  const next=item.enabled?when(item.next):item.next?'Paused':'No more times'
  const rule=item.ask?'Ask me first':agent?.permission||'Agent settings'
  return `<div class="schedule-facts">
    ${detail('When',cadence(item))}${detail('Next run',next)}
    ${detail('Where','Local server')}${detail('Owner',item.owner)}
    ${detail('Who sees it',audience)}
    ${item.leadJob?detail('Each time','Starts a job in the room for its lead, on your behalf') : ''}
    ${detail('While away',item.away==='Skip'?'Skip missed runs':'Wait until the next time is due')}
    ${item.summary?'':detail('Before saving',rule+' · room and tool restrictions apply')}
    ${detail('Daily credit limit','No credits on this server')}
    ${options?`<div class="line">Notify me ${toggle('Notify me',item.id,'schedule-notify',item.notify!==false)}</div>
      <div class="line">Share with workspace members ${toggle('Share with workspace members',item.id,'share-schedule',item.scope==='workspace')}</div>`:''}
  </div>`
}
function controls(item,runs){
  const id=item.id, last=get(item.last)
  const retry=last?.status==='failed'&&!runs.some(busy)
  return `<div class="flex wrap">
    ${button(icon('Play')+' Run now','schedule-run',id,'primary',disabled(runs.some(busy)))}
    ${retry?button('Retry','retry-scheduled',last.id,'btn'):''}
    ${button(item.enabled?'Pause':'Resume','schedule-toggle',id,'btn')}
    ${button('Edit','schedule-edit',id,'btn')}${button('Change','schedule-change',id,'quiet')}
    <span class="fill"></span>${ib('Trash2','Delete schedule','schedule-delete',id,'danger')}</div>`
}
const stamp=(item,runs)=>item.version+'|'+runs.map(j=>j.id+'-'+j.version).join(',')
function show(id,focus){
  const item=get(id)
  if(!item)return toast('This schedule is unavailable.',true)
  const agent=get(item.agent),runs=history(id)
  const pending=runs.filter(j=>j.status==='waiting')
  const panel=dialog(item.name,`<div class="line" data-schedule="${id}"><span class="flex">
      ${agent?face(agent,24)+h(agent.name):item.summary?'Shared schedule':'Unavailable agent'}</span>
      <span class="pill">${latestState(item,runs)}</span></div>
    <p class="prewrap">${h(item.prompt)}</p>
    ${item.reason?`<p class="dialog-hint">${h(item.reason)}</p>`:''}
    ${mine(item)?controls(item,runs):''}
    ${pending.map(j=>requestCard(j)).join('')}
    ${attributes(item,agent)}
    ${item.summary?'<p class="dialog-hint">The chat, results and run history are private to the owner.</p>':
      `<hr><h3>Recent runs</h3><div>${recentRuns(item,runs)}</div>`}`,
    {width:550,form:false,cls:'schedule-detail'})
  panel.signature=stamp(item,runs)
  observeRequests(panel)
  if(focus)$('[data-cmd="'+focus+'"]',panel)?.focus({preventScroll:true})
}
on('schedule',id=>show(id))
afterDraw(()=>{
  const open=$('#dialog[open] [data-schedule]')
  if(!open)return
  const item=get(open.dataset.schedule)
  if(!item){dismiss();return}
  const panel=open.closest('.dialog-body')
  if(panel.signature===stamp(item,history(item.id)))return
  const scroll=$('#dialog').scrollTop
  const cmd=$('[data-cmd]:focus',panel)?.dataset.cmd
  // Preserve the position for simple switches. A changed decision always
  // gets a fresh request card and requires reviewing its new contents.
  show(item.id,['schedule-toggle','share-schedule','schedule-notify','schedule-run'].includes(cmd)?cmd:null)
  $('#dialog').scrollTop=scroll
})

on('schedule-run',async id=>{
  const record=await action('schedule.run',rev(get(id)))
  if(get(record.last))await fire('job',record.last)
})
on('retry-scheduled',async id=>{
  const attempt=await action('job.retry',{id})
  if(get(attempt.id))await fire('job',attempt.id)
})
async function toggleEnabled(id){
  const item=get(id)
  await action('schedule.enable',{...rev(item),enabled:!item.enabled})
}
on('rail-toggle',toggleEnabled)
on('schedule-toggle',toggleEnabled)
on('schedule-notify',id=>{
  const item=get(id)
  return action('schedule.options',{...rev(item),notify:item.notify===false})
})
on('share-schedule',id=>{
  const item=get(id), shared=item.scope!=='workspace'
  if(!shared)return action('schedule.options',{...rev(item),shared:false})
  dialog('Share with workspace members?',`<p>Everyone in this workspace will see the name, instructions and timing. Your conversation, results and run history will stay private.</p>
    <div class="card stack"><strong>${h(item.name)}</strong><p class="prewrap">${h(item.prompt)}</p><small>${h(cadence(item))}</small></div>
    <footer class="form-end">${button('Cancel','schedule',id,'quiet')}<button type="submit" class="primary">Share schedule</button></footer>`,{
    submit:async (data,box)=>{
      await action('schedule.options',{...rev(item),shared:true})
      if(box.isConnected)show(id,'share-schedule')
    }
  })
})
on('schedule-delete',id=>{
  const item=get(id)
  confirmAction('Delete schedule?','This stops future occurrences. Previous receipts stay in chat.','Delete',()=>action('schedule.delete',rev(item)),true)
})

function gapPanel(id,key){
  const item=get(id)
  const gap=item?.gaps?.find(group=>group.id===Number(key))
  if(!gap)return toast('This group is no longer available.')
  const box=dialog('Didn’t run'+(gap.count>1?' '+gap.count+' times':''),`
    <p>${h(item.name)} · ${h(gap.reason)}</p>
    <small>These times use your profile time zone. The schedule runs in ${h(item.zone)}.</small>
    <div data-gap="${id}" class="gap-list"></div>
    <div class="line">${button('Back to schedule','schedule',id,'quiet')}
      ${button('Load times','more-skips',id+'|'+key+'|0','btn')}</div>`,{form:false})
  return readTimes($('[data-cmd="more-skips"]',box))
}
async function readTimes(el){
  const [id,key,before]=el.dataset.key.split('|')
  const container=el.closest('.dialog-body'),list=$('.gap-list',container)
  const notice=$('.form-error',container)
  notice.hidden=true
  el.disabled=true
  el.textContent='Loading…'
  try{
    const page=await api(path()+'/schedules/'+id+'/gaps/'+key+'?before='+before)
    if(!el.isConnected||!get(id))return
    list.insertAdjacentHTML('beforeend',page.times.map(stamp=>`<div class="line">${date(stamp,{year:'numeric',month:'long',day:'numeric'})}<span>${clock(stamp)}</span></div>`).join(''))
    el.hidden=!page.before
    el.dataset.key=id+'|'+key+'|'+page.before
    el.textContent='Show earlier times'
    if(before!=='0')list.children[list.children.length-page.times.length]?.scrollIntoView({block:'nearest'})
  }catch(err){
    if(el.isConnected){notice.hidden=false;notice.textContent=err.message;el.textContent='Retry'}
  }finally{el.disabled=false}
}
on('schedule-gap',ref=>gapPanel(...ref.split('|')))
on('more-skips',(_,el)=>readTimes(el))
afterDraw(()=>{
  const key=$('#dialog [data-gap]')?.dataset.gap
  if(key&&!get(key))dismiss()
})
