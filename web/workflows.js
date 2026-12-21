import {signalDraft} from './companion.js'
import {action,all,get,mine,mainThread,draft,navigate} from './state.js'
import {face,icon} from './icons.js'
import {$,h,row,button,on,fire,dialog,area,field,select,footer,checked,rev,date,clock,toast} from './ui.js'

const flowOf=room=>all('workflow').find(f=>f.room===room)
const openPlan=room=>all('workflowProposal').find(p=>p.room===room && p.state==='pending')
const label=key=>get(key)?.name || 'Unavailable agent'
const badge=key=>`<span class="flex">${face(get(key),18)}${h(label(key))}</span>`
const open=(name,cmd,key)=>button(h(name),'flow-'+cmd,key,'btn')
const delivery=['Return to chat','Review a page']
const tasks=['Find passages','Action items','Summarize']

function outline(spec,leader){
  return `<ol class="procedure">
    <li>${badge(leader)}<small>Separate each line of a request into a card.</small></li>
    <li><div class="flex wrap">${spec.workers.map(badge).join('')}</div>
      <small>${h(spec.task)} · up to ${spec.parallel} active cards, subject to workspace limits.</small></li>
    <li>${badge(spec.reviewer)}<small>Check each returned card. Local tools verify direct quotations only.</small></li>
    <li>${badge(leader)}<small>${spec.delivery===delivery[1]?'Wait for you before saving the new page.':'Return a combined report here in chat.'}</small></li>
  </ol>`
}

on('flows',roomId=>{
  const room=get(roomId), manager=mine(room)
  const active=flowOf(roomId), pending=openPlan(roomId)
  const versions=all('workflowVersion').filter(x=>x.room===roomId).reverse()
  const status=active?.paused?`<p class="dialog-hint">Paused ${date(active.paused)} at ${clock(active.paused)} by ${h(active.pausedBy)}. Active runs can finish. Automatic room schedules skip occurrences until resumed.</p>`:''
  const canChange=manager && !pending
  dialog('Workflows',`<div class="line"><h3>${h(room.name)}</h3><small>${active?'v'+active.number:'No standing work'}</small></div>
    ${pending?row('Shield','Review '+pending.intent.toLowerCase()+' proposal','flow-plan',pending.id,icon('ChevronRight')):''}
    ${status}
    ${active?`<div class="card stack">
      <div class="line"><h3>${h(active.spec.name)}</h3><span class="pill">${active.paused?'Paused':'Active'}</span></div>
      <small>When someone asks with /work or a room schedule uses /work</small>
      ${outline(active.spec,active.lead)}
      ${active.lead!==room.lead?'<p class="danger">Review the workflow to update its lead.</p>':''}
      <div class="flex wrap">
        ${!active.paused?open('Prepare request','request',roomId):''}
        ${canChange?open('Edit','edit',roomId):''}
        ${manager && !active.paused?open('Pause all work','pause',active.id):canChange?open('Start again','resume',roomId):''}
      </div></div>
      <h3>Versions</h3>
      ${versions.map(v=>`<details class="revision"><summary>v${v.number} · ${h(v.intent)} · ${date(v.created)} ${clock(v.created)}</summary>
        ${outline(v.spec,v.lead)}
        ${canChange && active.revision!==v.id?open('Bring back','restore',v.id):''}</details>`).join('')}`:
    `<div class="card stack"><h3>Department</h3><p>Split an ask into cards, let specialists work on them and have a second agent check each response. The lead hands back a report.</p>
      <small>At least two agents are needed. Only the room owner can start this workflow.</small>
      ${canChange?(room.agents.length<2?button('Choose members','room-form',roomId,'btn'):open('Set up','edit',roomId)):''}</div>`}
    <p class="dialog-hint">Local workflow steps are read-only. A final page always waits for review. No external actions, paid credits or spending budgets are available.</p>`,{width:520,cls:'side-sheet',form:false})
})

async function propose(room,opts){
  const plan=await action('workflow.propose',{room,revision:flowOf(room)?.version||0,...opts})
  await fire('flow-plan',plan.id)
}
on('flow-restore',id=>propose(get(id).room,{restore:id}))
on('flow-resume',id=>propose(id,{resume:true}))
on('flow-pause',async id=>{
  const room=get(id).room
  await action('workflow.pause',rev(get(id)))
  await fire('flows',room)
})
on('flow-edit',id=>{
  const room=get(id), active=flowOf(id)
  const available=room.agents.map(get).filter(a=>a&&!a.archived)
  const spec=active?.spec || {name:'Department',workers:[available.find(a=>a.id!==room.lead)?.id],reviewer:room.lead,parallel:1}
  const version=active?.version||0
  dialog(active?'Change standing work':'Start standing work',`<div class="line"><span>${h(room.name)} · Lead</span>${badge(room.lead)}</div>
    ${field('name','Workflow name',spec.name,'required maxlength="90" autofocus')}
    ${select('task','For each card',tasks,spec.task)}
    <fieldset class="flow-people"><legend>Who does the work?</legend>
      ${available.map(a=>`<label class="check"><input type="checkbox" name="workers" value="${a.id}" ${checked(spec.workers.includes(a.id))}>${badge(a.id)}</label>`).join('')}
    </fieldset>
    ${select('reviewer','A different agent checks the work',available.map(a=>[a.id,a.name]),spec.reviewer)}
    <div class="field-row">
      ${select('parallel','Parallel cards',[1,2,3],spec.parallel)}
      ${select('delivery','Result',delivery,spec.delivery)}
    </div>
    <p class="dialog-hint">Use only files available to every role. The lead assigns cards in the order listed. No changes take effect until you accept the proposal.</p>
    ${footer('Review changes')}`,{width:520,submit:async(data,form)=>{
      const workers=new FormData(form).getAll('workers')
      const plan=await action('workflow.propose',{room:id,revision:version,spec:{...data,workers,parallel:+data.parallel}})
      await fire('flow-plan',plan.id)
    }})
})

function diff(room,next){
  const previous=flowOf(room)?.spec
  if(!previous) return ''
  const labels={name:'Name',workers:'Workers',parallel:'Parallel cards',reviewer:'Reviewer',task:'Card task',delivery:'Delivery'}
  const value=(k,spec)=>k==='workers'?spec[k].map(label).join(', '):k==='reviewer'?label(spec[k]):spec[k]
  const changes=Object.keys(labels).filter(k=>JSON.stringify(previous[k])!==JSON.stringify(next[k]))
  return changes.map(k=>`<div><small>${labels[k]}</small><p>${h(value(k,previous))} → ${h(value(k,next))}</p></div>`).join('')
}
on('flow-plan',key=>{
  const p=get(key), room=get(p.room)
  const buttons=mine(room)&&p.state==='pending'?`<div class="line">
    ${open('No','decline',p.id)}${button('Yes, '+h(p.intent.toLowerCase()),'flow-accept',p.id,'primary')}</div>`:'<small>Only the owner can decide.</small>'
  dialog(p.intent+' · '+room.name,`<h3>${h(p.spec.name)}</h3>${outline(p.spec,p.lead)}
    ${diff(p.room,p.spec)}
    <p class="dialog-hint">Everyone in the room will see the workflow and its results. Existing runs keep their original steps.</p>
    ${buttons}`,{form:false,width:490})
})
for(const accept of [true,false])on(accept?'flow-accept':'flow-decline',async id=>{
  const p=get(id)
  await action('workflow.decide',{...rev(p),accept})
  if(accept) document.dispatchEvent(new CustomEvent('sent'))
  await fire('flows',p.room)
})
on('flow-request',room=>{
  const t=mainThread(room), d=draft(t.id)
  if(d.text.trim()||d.delegate||d.handoff||d.skill||d.sending){
    navigate('agents/'+room)
    toast('Finish or clear the current message before preparing a workflow request.')
    return
  }
  dialog('Prepare request',`<p class="dialog-hint">Write one card per line. You can add files before sending in the room.</p>
    ${area('topic','Work for the team','','required rows="6" autofocus maxlength="16000"')}
    ${footer('Add to message')}`,{submit:({topic})=>{
      d.nonce=null
      d.text='/work '+topic
      signalDraft(t.id)
      navigate('agents/'+room)
      requestAnimationFrame(()=>$('.conversation textarea')?.focus())
    }})
})
export function workCards(job){
  if(!job.cards)return ''
  const turn=(key,agent,stage)=>{
    const j=get(key)
    return j?button(`${badge(agent)}<span class="fill"></span><small>${stage} · ${h(j.status)}</small>${icon('ChevronRight',14)}`,'receipt',j.id,'menu-item'):
      `<div class="flex">${badge(agent)}<span class="fill"></span><small>${stage} · ${job.ended?'Skipped':'Next'}</small></div>`
  }
  return `<section class="work-cards stack" aria-label="Work cards">${job.cards.map((card,n)=>
    `<div class="card"><h4>${n+1} · ${h(card.topic)}</h4>${turn(card.work,card.worker,'Work')}${turn(card.review,card.reviewer,'Review')}</div>`).join('')}</section>`
}
