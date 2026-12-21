import {s,get,mine,lead,action,navigate} from './state.js'
import {byActivity} from './roster.js'
import {face} from './icons.js'
import {$,$$,h,rev,on,dialog,area,footer,select,choices,checkbox,checked} from './ui.js'

on('room-form',key=>{
  const plan=key?.startsWith('plan|')?get(key.slice(5)):null
  const r=get(key), initial=r?.agents||[lead().id]
  const agentsList=byActivity()
  const roster=new Map(agentsList.map(a=>[a.id,a]))
  let order=initial.filter(key=>roster.has(key))
  const list=agentsList.map(a=>`<label class="participant">${face(a,28)}<span class="fill">${h(a.name)}<small>Agent</small></span><input type="checkbox" name="agents" value="${a.id}" ${checked(initial.includes(a.id))}></label>`).join('')
  const team=s.ws.members.filter(m=>m.address!==s.ws.actor)
  dialog(r?'Room settings':'New room',`<input type="text" name="name" required maxlength="100" value="${h(r?.name||plan?.roomPlan)}" aria-label="Room name" placeholder="What’s it for? e.g. Larkspur deal" autofocus>
    <div><small>Who’s in it</small><div class="participant-list">${list}</div></div>
    <small class="room-capacity" role="status" hidden></small>
    ${r||plan?`${select('lead','Lead',order.map(key=>[key,roster.get(key).name]),r?.lead||order[0])}
      <div class="field-row">
        ${select('location','Where it works',['Agent default','Local'],r?.location)}
        ${select('permission','Room access',r?.shared?['Ask me first','Read only']:['Ask me first','Read only','Just do it'],r?.permission)}
      </div>
      <small>Local runs on this computer. When selected, other members need your approval for each run. Agent default uses each agent’s configured location.</small>
      ${area('goal','Goal',r?.goal,'maxlength="4000"')}${area('rules','Rules',r?.rules,'maxlength="10000"')}
      ${select('reports','Reports to',[['','No manager'],...s.ws.members.map(m=>[m.address,m.name])],r?.reports)}
      ${checkbox('shared','People in the workspace you add',r?.shared)}
      <p class="dialog-hint">People you add can read the room’s history and files. Changes to the roster or access settings stop pending work.</p>
      <div class="room-checks stack" hidden>
        <strong>Private agents</strong>
        <p class="dialog-hint">Take out private agents before sharing, or review a specialist’s settings to share it with your entire workspace.</p>
        ${agentsList.filter(a=>a.scope==='private').map(review).join('')}
      </div>
      ${team.map(m=>checkbox('members',h(m.name+' · '+m.address),r?.members.includes(m.address),m.address)).join('')}`:''}
    ${footer(r?'Save':'Create room')}`,{
    cls:'room-form',width:522,init:box=>{
      const shared=box.elements.shared, moderator=box.elements.lead
      const options=$$('input[name=agents]',box)
      const people=$$('input[name=members]',box)
      const update=()=>{
        // A checked participant moves to the end, including a re-checked lead.
        const selected=options.filter(el=>el.checked).map(el=>el.value)
        const next=order.filter(id=>selected.includes(id)).concat(selected.filter(id=>!order.includes(id)))
        if(moderator&&next.join()!==order.join()){
          const key=next.includes(moderator.value)?moderator.value:next[0]
          moderator.innerHTML=choices(next.map(id=>[id,roster.get(id).name]),key)
        }
        order=next
        const total=1+order.length+people.filter(el=>el.checked).length
        const limit=order.length>=12 || total>=50
        for(const el of options)el.disabled=limit&&!el.checked
        for(const el of people)el.disabled=total>=50&&!el.checked
        const status=$('.room-capacity',box)
        status.hidden=!limit
        if(limit)status.textContent=order.length>=12?'A room can have up to 12 agents.':'A room can have up to 50 people and agents, including you.'
        let blocked=false
        if(shared){
          const list=$('.room-checks',box)
          const access=box.elements.permission
          const automatic=$('option[value="Just do it"]',access)
          if(automatic){
            automatic.disabled=shared.checked
            if(shared.checked&&access.value===automatic.value)access.value='Ask me first'
          }
          list.hidden=true
          for(const item of $$('[data-private]',list)){
            const visible=shared.checked&&order.includes(item.dataset.private)
            const allow=$('input',item)
            item.hidden=!visible
            if(visible){
              list.hidden=false
              if(!allow?.checked)blocked=true
            }else if(allow)allow.checked=false
          }
        }
        $('[type=submit]',box).disabled=blocked||!box.elements.name.value.trim()||!order.length||total>50
      }
      box.oninput=event=>{
        const el=event.target
        if(el.name==='members'&&el.checked)shared.checked=true
        if(el===shared&&!shared.checked)people.forEach(person=>person.checked=false)
        update()
      }
      box.onclick=event=>{
        const remove=event.target.closest('[data-take-out]')
        if(!remove)return
        const el=options.find(item=>item.value===remove.dataset.takeOut)
        el.checked=false
        update()
        el.focus()
      }
      update()
    },submit:async (data,box)=>{
      const input=new FormData(box)
      const shareAgents=input.getAll('shareAgents').map(key=>rev(roster.get(key)))
      const saved=await action('room.save',{...data,agents:order,shareAgents,members:input.getAll('members'),shared:!!data.shared,plan:plan?.id||'',
        lead:order.includes(data.lead)?data.lead:order[0],...(r?rev(r):{})})
      navigate('agents/'+saved.id)
    }
  })
})

function review(a){
  const eligible=s.ws.admin&&mine(a)&&!a.lead&&a.permission!=='Just do it'
    &&!a.skills.some(key=>get(key)?.scope==='private')
  const reason=a.lead?'Personal Linus stays private.':!s.ws.admin||!mine(a)?'Ask the owner to share this agent.':
    'Change automatic access or private skills in Agent settings before sharing.'
  return `<section class="room-review stack" data-private="${a.id}" hidden>
    <div class="line">
      <span class="flex">${face(a,24)}<strong>${h(a.name)}</strong></span>
      <button type="button" class="btn" data-take-out="${a.id}" aria-label="Take out ${h(a.name)}">Take out</button>
    </div>
    <details><summary>Settings</summary>
      <p class="dialog-hint">${h(a.permission)} · ${h(a.model)}</p>
      ${[['Purpose',a.purpose],['Instructions',a.instructions],['Rules',a.rules],['Tools',a.tools.join(', ')]].filter(([,v])=>v)
        .map(([label,value])=>`<strong>${label}</strong><p class="prewrap">${h(value)}</p>`).join('')}
      ${eligible?`<p class="dialog-hint">Everyone in the workspace will be able to use this agent and read these settings. Existing private conversations stay private.</p>
        ${checkbox('shareAgents','Share '+h(a.name)+' with the workspace when I save',false,a.id)}`:''}
    </details>
    ${eligible?'':`<small>${h(reason)}</small>`}
  </section>`
}
