import {s,afterDraw,agents,all,get,mine,action,draw,path} from './state.js'
import {api} from './api.js'
import {icon,face} from './icons.js'
import {summary} from './brain-data.js'
import {h,$,on,button,dialog,ib,footer,select,searchField,choices,rev} from './ui.js'

const nameOf=period=>new Date(Math.floor(period/12),period%12,1).toLocaleDateString('en-US',{month:'long',year:'numeric'})
const controls=()=>s.filters.org??={q:'',room:'',member:'',period:0,revision:0,busy:false,error:'',past:[]}
function chartData(){
  const {period,past,revision}=controls()
  const old=revision===s.ws.revision&&past.find(c=>c.month===period)
  return old||{agents:[...agents(),...all('outside')],members:s.ws.members}
}
afterDraw(async()=>{
  if(!s.ws || s.page!=='brain'||s.id!=='org') return
  const state=controls(),rev=s.ws.revision,wid=s.ws.id
  if(state.busy||state.revision===rev||state.error) return
  state.busy=true
  try{
    const res=await api(path()+'/org')
    state.past=res.past
    state.revision=rev
  }catch(err){state.error=err.message}
  finally{
    state.busy=false
    if(s.ws?.id===wid&&s.page==='brain'&&s.id==='org') draw()
  }
})
function chartTools(){
  const state=controls()
  const rooms=[['','All rooms'],...all('room').map(r=>[r.id,r.name])]
  const stages=state.past.map(k=>k.month).concat([0])
  const i=Math.max(0,stages.indexOf(state.period))
  return `<div class="org-controls flex wrap">
    ${searchField('Search people or agents',`data-focus="org-search" value="${h(state.q)}"`)}
    <label class="flex muted">Rooms<select data-focus="org-room">${choices(rooms,state.room)}</select></label>
    </div>
    <label class="flex wrap org-time"><small>The company over time</small>
    <input type="range" min="0" max="${stages.length-1}" value="${i}" data-focus="org-time" ${stages.length<2?'disabled':''} aria-valuetext="${state.period?nameOf(state.period):'Now'}">
    <small>${state.period?nameOf(state.period):'Now'}</small>
    ${state.error?button('Retry history','org-retry','','btn'):state.past.length?'':'<small>No previous months yet</small>'}</label>`
}
on('org-retry',()=>{controls().error='';draw()})
document.addEventListener('input',e=>{
  const key=e.target.dataset.focus
  if(!key?.startsWith('org-')) return
  const state=controls()
  if(key==='org-search') state.q=e.target.value
  if(key==='org-room') state.room=e.target.value
  if(key==='org-time') state.period=state.past[e.target.value]?.month||0
  draw()
})
export function organization(){
  const chart=chartData(),state=controls(),room=get(state.room)
  const members=new Map(chart.members.map(m=>[m.address,m]))
  const chain=new Set()
  for(let m=members.get(state.member);m&&!chain.has(m.address);m=members.get(m.manager)) chain.add(m.address)
  const q=state.q.trim().toLowerCase()
  const selected=room?[room.owner,...room.members]:[]
  const matches=o=>[o.name,o.title].some(value=>value?.toLowerCase().includes(q))
  const row=(m)=>{
    const picked=chain.has(m.address)
    const own=chart.agents.filter(a=>(a.reports||a.owner)===m.address)
    const muted=!!room&&!selected.includes(m.address)&&!own.some(a=>room.agents.includes(a.id))
    const matched=!q||matches(m)||own.some(matches)
    const reports=chart.members.filter(p=>p.manager===m.address)
    const tools=s.ws.admin&&!chart.month?ib('Pencil','Change who '+m.name+' reports to','org-manager',m.address):''
    const waiting=!chart.month&&all('job').filter(j=>j.owner===m.address&&j.status==='waiting').length
    return `<li><article class="card org-card ${muted||!matched?'dim':''} ${picked?'chosen':''}">
      <div class="line">
        ${button(`<span class="avatar">${h(m.name[0]?.toUpperCase())}</span><span><b>${h(m.name)}</b>
        <small>${h(m.title||m.role)}</small></span>`,'org-member',m.address,'org-person',`aria-pressed="${state.member===m.address}"`)}
        ${waiting?`<span class="pill">${waiting} waiting</span>`:''}${tools}
      </div>
      ${own.map(a=>{
        const dim=(room&&!room.agents.includes(a.id))||(q&&!matches(a)&&!matches(m))
        const label=`${face(a.face||'bubble',20)}${h(a.name)}`
        return `<div class="line org-agent ${dim?'dim':''}">${!chart.month?
          button(label,a.kind==='outside'?'outside':'agent',a.id,'link'):`<span>${label}</span>`}
          ${!chart.month&&mine(a)&&a.kind==='agent'?ib('ArrowLeftRight','Move '+a.name+' to someone else','org-move',a.id):''}</div>`
      }).join('')}
    </article>${reports.length?`<ul>${reports.map(row).join('')}</ul>`:''}</li>`
  }
  const roots=chart.members.filter(m=>!members.has(m.manager))
  const trail=[...chain].reverse().map(key=>h(members.get(key).name)).join(' › ')
  return `<div class="brain-organization">${summary('Org chart','Reporting lines and the agents each person works with.')}
    ${chartTools()}<p class="org-chain" aria-live="polite">${trail}</p>
    <div class="org-tree" tabindex="0" data-scroll="org-chart"><ul>${roots.map(row).join('')}</ul></div>
    </div>`
}
on('org-member',key=>{
  const state=controls()
  state.member=key===state.member?'':key
  draw()
})
on('org-manager',address=>{
  const m=s.ws.members.find(person=>person.address===address)
  const options=[['','No one'],...s.ws.members.filter(person=>person.address!==address).map(person=>[person.address,person.name])]
  dialog('Change who '+m.name+' reports to',select('manager','Reports to',options,m.manager)+footer(),{
    submit:({manager})=>action('people.report',{address,manager:manager||null})
  })
})
on('org-move',key=>{
  const a=get(key)
  const options=[['','Owner'],...s.ws.members.filter(m=>m.address!==a.owner).map(m=>[m.address,m.name])]
  dialog('Move '+a.name+' to someone else',select('reports','Reports to',options,a.reports)+
    '<p class="dialog-hint">Ownership and permissions stay the same.</p>'+footer('Move'),{
    submit:({reports})=>action('agent.change',{...rev(a),changes:{reports}})
  })
})
