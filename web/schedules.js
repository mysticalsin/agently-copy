import {signalDraft} from './companion.js'
import {observeRequests,requestCard} from './decisions.js'
import {s,action,get,lead,mine,all,agents,draft,draw} from './state.js'
import {icon,face} from './icons.js'
import {focusComposer,targetAgent} from './conversation.js'
import {$,$$,on,fire,h,ib,button,row,dialog,field,area,footer,date,clock,disabled,rev,toast,checkbox,select,confirmAction} from './ui.js'

export const when=stamp=>stamp?date(stamp,{month:'short',day:'numeric'})+' · '+clock(stamp):'—'
const days=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
export const scheduleState=item=>!item.enabled?'Off':item.reason?'Skipped':({queued:'Queued',running:'Working',failed:'Stuck',waiting:'Needs you'})[get(item.last)?.status]||'Scheduled'
export function scheduleEditor({existing,thread,prompt,name,finish}={}) {
  const t=thread&&get(thread)
  const target=t && get(t.target)
  const agent=existing?get(existing.agent):target?targetAgent(target):lead()
  const schedule=existing || {
    prompt:prompt||'',name:name||'',agent:agent.id,room:t?.room||'',
    frequency:'Daily',at:'07:00',zone:s.ws.personal.zone==='Automatic'?Intl.DateTimeFormat().resolvedOptions().timeZone:s.ws.personal.zone,
    interval:1,endHour:20,monthDay:1,days:[0,1,2,3,4],enabled:true
  }
  const room=get(schedule.room)
  const list=(room?room.agents.map(get):agents()).filter(a=>a&&!a.archived)
  const fixed=!!existing||!!thread&&!room
  const options=['Once','Hourly','Daily','Weekdays','Monthly']
  const form=dialog(existing?'Edit schedule':'New schedule',`
    ${field('name','Name',schedule.name,'required maxlength="120" placeholder="Daily briefing" autofocus')}
    ${area('prompt','What should happen?',schedule.prompt,'required maxlength="12000" rows="4" placeholder="/today"')}
    <div class="field-row">${select('agent','Agent',list.map(a=>[a.id,a.name]),agent.id,disabled(fixed))}
    ${select('frequency','Repeat',options,schedule.frequency)}</div>
    <div class="field-row">${field('at','Time',schedule.at,'type="time" required')}${field('zone','Time zone',schedule.zone,'required list="zone-names"')}</div>
    <datalist id="zone-names">${(Intl.supportedValuesOf?.('timeZone')||[]).map(z=>`<option value="${h(z)}"></option>`).join('')}</datalist>
    <section data-for="Once">${field('onDate','Date',schedule.onDate,'type="date"')}</section>
    <section class="field-row" data-for="Hourly">${select('interval','Every (hours)',[1,2,3,4,6,12],schedule.interval)}${field('endHour','Last hour',schedule.endHour,'type="number" min="0" max="23"')}</section>
    <section class="field-row" data-for="Weekdays">${days.map((label,i)=>checkbox('days',label,schedule.days.includes(i),i)).join('')}</section>
    <section data-for="Monthly">${field('monthDay','Day of the month',schedule.monthDay,'type="number" min="1" max="31"')}</section>
    ${checkbox('enabled','Enabled',schedule.enabled)}
    <p class="dialog-hint">${room?'Everyone in '+h(room.name)+' sees this schedule.':'Private to you.'} Runs while the local server is available. Missed occurrences resume once on restart. The same chat permissions apply.</p>
    ${footer(existing?'Save':'Create schedule')}`,{
    width:490,
    submit:async (data,box)=>{
      const values={...data,agent:fixed?agent.id:data.agent,room:schedule.room,enabled:!!data.enabled,
        interval:+data.interval,days:new FormData(box).getAll('days').map(Number)}
      await action('schedule.save',{...values,...(existing?rev(existing):{})})
      if (thread && !finish) {s.drafts.delete(thread);signalDraft(thread);draw()}
      if(finish) await finish()
      toast(existing?'Schedule updated':'Schedule created')
    }
  })
  function update(){
    $$('[data-for]',form).forEach(el=>el.hidden=form.elements.frequency.value!==el.dataset.for)
    form.elements.onDate.required=form.elements.frequency.value==='Once'
  }
  form.elements.frequency.onchange=update
  update()
}
on('schedule-prefill',id=>{
  const text='Set up a schedule to '
  if (draft(id).text.trim()) return scheduleEditor({thread:id,prompt:draft(id).text})
  focusComposer(id,'main',text)
})
on('schedule-prompt',key=>scheduleEditor({thread:key,prompt:draft(key).text.replace(/^Set up a schedule to /i,'')}))
on('daily-brief',()=>scheduleEditor({name:'Brief me every morning at 7 AM',prompt:'/today'}))
on('schedule-new',()=>scheduleEditor())
on('schedule-edit',id=>scheduleEditor({existing:get(id)}))
on('schedule',id=>{
  const item=get(id), agent=get(item.agent)
  const runs=all('job').filter(j=>j.schedule===id).reverse()
  const pending=runs.filter(j=>j.status==='waiting')
  const panel=dialog(item.name,`<div class="line"><span class="flex">${face(agent,24)}${h(agent?.name||'Unavailable agent')}</span><span class="pill">${scheduleState(item)}</span></div>
    <p class="prewrap">${h(item.prompt)}</p>
    <div class="stack">
      <div class="line">When <span>${h(item.frequency)} · ${item.at} · ${h(item.zone)}</span></div>
      <div class="line">Next run <span>${item.enabled?when(item.next):'Paused'}</span></div>
      <div class="line">Owner <span>${h(item.owner)}</span></div>
      <div class="line">Who sees it <span>${item.room?'Room participants':'Only you'}</span></div>
      ${item.reason?`<p class="dialog-hint">${h(item.reason)}</p>`:''}
    </div>
    ${pending.map(j=>requestCard(j)).join('')}
    ${mine(item)?`<div class="flex wrap">${button(icon('Play')+' Run now','schedule-run',id,'primary',disabled(['queued','running','waiting'].includes(get(item.last)?.status)))}
      ${button(item.enabled?'Pause':'Resume','schedule-toggle',id,'btn')}
      ${button('Edit','schedule-edit',id,'btn')}<span class="fill"></span>${ib('Trash2','Delete schedule','schedule-delete',id,'danger')}</div>`:''}
    <hr><h3>Recent runs</h3>
    <div>${runs.slice(0,30).map(j=>row('ReceiptText',when(j.created),j.status==='waiting'?'review-scheduled':'receipt',j.id,`<small>${j.status}</small>`)).join('')||'<small>No runs yet</small>'}</div>`,{width:490,form:false})
  observeRequests(panel)
})
on('schedule-run',async id=>{
  const record=await action('schedule.run',rev(get(id)))
  await fire('job',record.last)
})
on('schedule-toggle',async id=>{
  const item=get(id)
  await action('schedule.enable',{...rev(item),enabled:!item.enabled})
  await fire('schedule',id)
})
on('schedule-delete',id=>confirmAction('Delete schedule?','This stops future occurrences. Previous receipts stay in chat.','Delete',()=>action('schedule.delete',rev(get(id))),true))
