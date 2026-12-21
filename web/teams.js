import {ValidationError} from './validation.js'
import {s,all,agents,get,mine,action,navigate,lead,mainThread} from './state.js'
import {icon,face} from './icons.js'
import {$,$$,h,on,button,field,select,area,checkbox,choices,dialog,dismiss,footer,toast,rev,disabled} from './ui.js'
import {appMeta} from './apps.js'
import {scheduleEditor} from './schedules.js'
import {firstJobCard,offerFirstJob} from './first-job.js'

const tools=['Brain','Attachments','Artifacts','Drafts','Memory','Delegation']
export const existing=template=>agents().find(a=>a.template===template)
export const appIcons=names=>names.map(name=>{
  const app=s.catalog.apps.find(a=>a.name===name)
  const {glyph,tint}=app?appMeta(app):{glyph:'Plug',tint:'#aaa'}
  return `<span aria-label="${h(name)}" data-tip="${h(name)}" role="img" style="color:${tint}">${icon(glyph,16,2.5)}</span>`
}).join('')
export const teamFaces=(team,size=40)=>`<span class="team-faces">${team.agents.map(a=>face(a,size)).join('')}</span>`
const getTeam=name=>s.catalog.teams.find(t=>t.name===name)
const planText=team=>team.schedules.map(plan=>h(plan.name)+' · '+plan.at+' · '+(plan.days.length===1?'Monday':'Weekdays')).join('<br>')
function appsList(apps){
  return apps.map(name=>button(appIcons([name])+h(name)+'<small>Disconnected</small>','app-detail',name,'btn')).join('')
}
export function proposalCard(job){
  const team=getTeam(job.teamProposal)
  if(!team) return ''
  const hired=all('hire').find(k=>k.job===job.id)
  const room=get(hired?.target)
  return `<div class="team-proposal request">
    <div class="line"><h3>${h(team.name)}</h3><span class="flex">${appIcons(team.apps)}</span></div>
    ${teamFaces(team,30)}
    ${team.agents.map(role=>`<div class="line"><span>${h(role.name)}</span><small>${existing(role.name)?'Yours':'New'}</small></div>`).join('')}
    ${team.schedules.length?`<small>${planText(team)}</small>`:''}
    <p class="dialog-hint">${hired?'Hired':'Local tools · Ask me first · Apps disconnected'}</p>
    <div class="flex end">
    ${button('See the team','team-detail',team.name,'btn')}
    ${hired?room?button('Open '+h(room.name),'agent',room.id,'primary'):'<small>Room unavailable</small>':button('Hire team','team-start',job.id,'primary')}
    </div></div>`
}
on('team-propose',async name=>{
  const a=lead()
  const thread=mainThread(a.id)
  await action('job.send',{thread:thread.id,prompt:'/team '+name},{nonce:crypto.randomUUID()})
  navigate('agents/'+a.id)
})
on('team-detail',name=>{
  const team=getTeam(name)
  const count=team.agents.filter(a=>existing(a.name)).length
  dialog(team.name,`<div class="line">${teamFaces(team)}<small>${team.agents.length} agents</small></div>
    <h3>What it manages</h3><p class="dialog-hint">${h(team.purpose)}</p>
    <div class="line"><h3>Who’s on it</h3><small>${count} in ${h(s.ws.name)}</small></div>
    ${team.agents.map(a=>`<div class="flex">
      ${face(a,34)}<span class="fill"><b>${h(a.name)}</b><small class="block-copy">${h(a.purpose)}</small></span>
      ${existing(a.name)?`<span class="pill">In ${h(s.ws.name)}</span>`:''}</div>`).join('')}
    <h3>Apps</h3><div class="flex wrap">${appsList(team.apps)}</div>
    <h3>Schedules</h3>
    <p class="dialog-hint">${planText(team)||'No preset schedules configured.'}</p>
    ${button('Build with Linus '+icon('ArrowRight'),'team-propose',name,'primary')}`,
    {width:576,form:false,cls:'side-sheet team-detail'})
})
function roleStep(team,state){
  return `${field('team','Room name',state.name,'required maxlength="100" autofocus')}
    ${team.agents.map((a,i)=>{
      const list=[['new','Hire new'],['skip','Leave out'],...agents().filter(v=>!v.lead).map(v=>[v.id,'Use '+v.name])]
      return `<fieldset class="team-role card stack">
        <legend>${face(a,22)} ${h(a.name)} ${i?'':' · Lead'}</legend>
        <small>${h(a.purpose)}</small>
        <div class="field-row">${i?select('choice'+i,'Fill role',list,state.choices[i]):'<p class="muted">New lead</p>'}
          ${field('name'+i,'Agent name',state.names[i],'required maxlength="64"')}</div>
      </fieldset>`
    }).join('')}`
}
function permissionStep(team,state){
  return `<p class="dialog-hint">Choose the local tools for each new agent. Existing agents keep their permissions. External apps are disconnected.</p>
    ${team.agents.map((a,i)=>state.choices[i]!=='new'?'':`<fieldset class="team-role card stack">
      <legend>${face(a,22)} ${h(state.names[i])}</legend>
      ${a.apps.length?`<small>${h(a.apps.join(', '))} · Disconnected</small>`:''}
      <div class="field-row">${tools.map(t=>checkbox('tool'+i,h(t),state.tools[i].includes(t),t)).join('')}</div>
    </fieldset>`).join('')}`
}
function locationStep(team,state){
  const plans=team.schedules.filter(k=>state.choices[team.agents.findIndex(a=>a.name===k.role)]!=='skip')
  return `<div class="line">${icon('Laptop')}<b class="fill">This computer</b>${icon('Check')}</div>
    <small>Cloud computers and hosted execution require a connected provider.</small>
    ${s.ws.admin?select('scope','Agent visibility',[['private','Just me'],['workspace','Workspace']],state.shared?'workspace':'private'):''}
    <small>Shared agents can join a room with other people. Only the people you add to the room see its conversation.</small>
    ${plans.length?`<h3>Schedules</h3>
      <p class="dialog-hint">These local alternatives search approved knowledge. Each is saved paused. Review and enable it in the agent’s Schedules panel.</p>
      ${plans.map(a=>checkbox('plan',h(a.name+' · '+a.role+' · '+a.at+' '+(a.days.length===1?'Mondays':'Weekdays')),state.plans.includes(a.name),a.name)).join('')}
      ${field('zone','Time zone',state.zone,'required')}`:''}`
}
function finalStep(team,state){
  return `<h3>${h(state.name)}</h3><p>${h(team.purpose)}</p>
    ${team.agents.map((role,i)=>{
      const id=state.choices[i]
      if(id==='skip') return ''
      const a=get(id)
      return `<div class="flex">
        ${face(a||role,26)}<span class="fill">${h(a?.name||state.names[i])}
          <small class="block-copy">${h(role.name)} · ${a?'Existing':state.shared?'New workspace agent':'New private agent'}</small></span>
        <small>${h(a?.permission||'Ask me first')}</small></div>`
    }).join('')}
    <p class="dialog-hint">This computer · ${state.shared?'Shared agents, room participants by invitation':'Private room'} · No app connections</p>
    ${state.plans.length?`<h3>Paused schedules</h3><p>${h(state.plans.join(', '))}</p>`:''}`
}
function hireWizard(team,proposal=''){
  const state={
    name:team.name.replace(/ team$/,''),
    names:team.agents.map(a=>a.name),choices:team.agents.map((a,i)=>i&&existing(a.name)?.id||'new'),
    tools:team.agents.map(()=>[...tools]),shared:false,plans:team.schedules.map(k=>k.name),
    zone:s.ws.personal.zone==='Automatic'?Intl.DateTimeFormat().resolvedOptions().timeZone:s.ws.personal.zone
  }
  const steps=[roleStep,permissionStep,locationStep,finalStep]
  const titles=['Who fills each role','What your team may do','Where it works','One last look']
  function step(i){
    const form=dialog(titles[i],`<small>${h(team.name)} · ${i+1} of 4</small>${steps[i](team,state)}
      <footer class="form-end"><button type="button" class="quiet" data-back>${i?'Back':'Cancel'}</button>
        <button type="submit" class="primary">${i===3?'Hire the team':'Continue'}</button></footer>`,{
      cls:'side-sheet hire-team',width:576,submit:async (values,box)=>{
        const list=new FormData(box)
        if(i===0){
          state.name=values.team
          state.names=team.agents.map((a,n)=>values['name'+n]||state.names[n])
          state.choices=team.agents.map((a,n)=>values['choice'+n]||'new')
          const reusable=state.choices.filter(v=>get(v))
          if(reusable.length!==new Set(reusable).size) throw new ValidationError('Choose a different agent for each role.')
        }else if(i===1){
          state.tools=team.agents.map((a,n)=>state.choices[n]==='new'?list.getAll('tool'+n):state.tools[n])
        }else if(i===2){
          state.shared=values.scope==='workspace'
          if(state.shared&&state.choices.some(id=>get(id)?.scope==='private')) throw new ValidationError('Use shared agents only, or keep the team private.')
          state.plans=list.getAll('plan')
          state.zone=values.zone||state.zone
        }else{
          const byName=arr=>Object.fromEntries(team.agents.map((a,n)=>[a.name,arr[n]]))
          const result=await action('team.hire',{
            name:state.name,template:team.custom?'':team.name,proposal,shared:state.shared,
            names:byName(state.names),choices:byName(state.choices),tools:byName(state.tools),
            zone:state.zone,schedules:state.plans,
            ...(team.custom?{custom:team.agents.map(({name,purpose,face})=>({name,purpose,face})),goal:team.purpose}:{})
          })
          navigate('agents/'+result.room.id)
          return
        }
        step(i+1)
      }})
    $('[data-back]',form).onclick=()=>i?step(i-1):dismiss()
    if(i===0){
      const sync=()=>team.agents.forEach((a,n)=>{
        if(!n) return
        const input=form.elements['name'+n]
        input.disabled=form.elements['choice'+n].value!=='new'
        input.parentElement.hidden=input.disabled
      })
      form.onchange=sync
      sync()
    }
  }
  step(0)
}
on('team-start',key=>{
  const job=get(key)
  hireWizard(getTeam(job.teamProposal),job.id)
})
on('team-custom',()=>{
  dialog('Build a team',`${field('name','Team name','','maxlength="90" required autofocus')}
    ${area('purpose','What does the team do?','','maxlength="1800" rows="3" required')}
    ${area('roles','Roles, one per line','','placeholder="Lead — coordinate the work&#10;Writer — edit the brief" rows="7" required')}
    <small>The first role becomes lead. Use an em dash to add each job. You can review and change roles before hiring.</small>
    ${footer('Review roles')}`,{width:520,submit:({name,purpose,roles})=>{
      const members=roles.split('\n').map(r=>r.trim()).filter(Boolean).map((line,i)=>{
        const [title,...parts]=line.split('—')
        return {name:title.trim(),purpose:parts.join('—').trim()||purpose,face:s.catalog.faces[i+1],apps:[]}
      })
      if(!members.length||members.length>12||members.some(r=>!r.name||r.name.length>64)) throw new ValidationError('Enter 1 to 12 roles with names up to 64 characters.')
      if(new Set(members.map(m=>m.name.toLowerCase())).size!==members.length) throw new ValidationError('Choose distinct role names.')
      hireWizard({name,purpose,agents:members,schedules:[],custom:true})
    }})
})

on('catalog-hire',async(name,el)=>{
  el.disabled=true
  try{
    const agent=await action('catalog.hire',{template:name})
    toast(agent.name+' · This computer')
    navigate('agents/'+agent.id)
  }finally{el.disabled=false}
})
export function setupCard(a){
  if(a.kind!=='agent'||!mine(a)||a.archived)return ''
  if(!a.setup)return firstJobCard(a)
  const agent=s.catalog.agents.find(t=>t.name===a.template)
  if(!agent) return ''
  const next=(label,cls='btn')=>button(label,'setup-next',a.id,cls)
  const checks=s.filters.tools?.[a.id]
  const selected=checks?.version===a.version?checks.tools:a.tools
  const inner={
    apps:()=>`<h3>Apps</h3><p class="dialog-hint">These providers are disconnected. You can continue with local files and knowledge.</p>
      <div class="flex wrap">${appsList(agent.apps)}</div>
      <div class="flex end">${next('Later')}</div>`,
    schedule:()=>`<h3>When should I work?</h3>
      <p class="dialog-hint">Set up a local schedule or start with a message.</p>
      <div class="flex end">${next('Not now','quiet')}${button('New schedule','setup-schedule',a.id,'btn')}</div>`,
    checks:()=>`<h3>What can I use?</h3><p class="dialog-hint">${h(a.permission)} · You can change these tools in agent settings.</p>
      <div class="field-row">${a.tools.map(t=>checkbox('tools',h(t),selected.includes(t),t)).join('')}</div>
      <div class="flex end">${next('Finish setup','primary')}</div>`
  }
  return `<div class="setup-card request" data-setup="${a.id}">${inner[a.setup]()}</div>`
}
on('setup-schedule',key=>{
  const a=get(key)
  scheduleEditor({thread:mainThread(key).id,name:a.name+' briefing',prompt:'/today',
    finish:()=>action('agent.setup',{...rev(a),stage:'schedule'})})
})
document.addEventListener('change',e=>{
  const card=e.target.closest('.setup-card')
  if(!card||e.target.name!=='tools')return
  const id=card.dataset.setup
  s.filters.tools ||= {}
  s.filters.tools[id]={version:get(id).version,tools:$$('input:checked',card).map(i=>i.value)}
})
on('setup-next',async(key,el)=>{
  const a=get(key)
  const values=a.setup==='checks'?{tools:$$('input:checked',el.closest('.setup-card')).map(i=>i.value)}:{}
  const wid=s.ws.id
  el.disabled=true
  try{
    await action('agent.setup',{...rev(a),stage:a.setup,...values})
    if(s.ws?.id!==wid)return
    if(s.filters.tools)delete s.filters.tools[key]
    if(a.setup==='checks'&&s.page==='agents'&&s.id===key)offerFirstJob(key)
  }finally{el.disabled=false}
})
