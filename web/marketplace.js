import {s,get,all,agents,mine,draw,navigate} from './state.js'
import {icon,face} from './icons.js'
import {$,h,on,button,ib,dialog,field,footer,toast,segment,empty,choices,searchField,disabled} from './ui.js'
import {frame} from './shell.js'
import {teamFaces,existing,appIcons} from './teams.js'
import {catalogSkills,skillCard,activeSkill} from './skills.js'
import {appMeta} from './apps.js'
import {discoveryStatus} from './discovery.js'

const tags={
  'Meeting prep':'Walk into every conversation prepared.',
  'Research partner':'Turn open questions into useful answers.',
  'Company writer':'A consistent voice, in every first draft.',
  'Security review':'Security questionnaires answered from what you already said.',
  'Launch desk':'Every launch planned, drafted and announced.',
  'Pricing desk':'The same prices and discounts on every quote.',
  'Collections':'Overdue invoices chased until they are paid.',
  'Bookkeeper':'Every Stripe payment sorted, and the month closed with you.',
  'Ops runner':'What was agreed in the meeting gets done.',
  'Recruiter':'Applicants screened and interviews booked.',
  'Customer success':'Quiet accounts noticed before they churn.',
  'Inbox triage':'Your inbox sorted before you open it.',
  'Weekly numbers':'Revenue, customers and what moved, every Monday at 8.',
  'Bug triage':'New bugs sorted, deduplicated and owned.',
  'Social':'Plan, write and illustrate a week of posts.'
}
const tabs={browse:'Browse',teams:'Teams',agents:'Agents',skills:'Skills',apps:'Apps',yours:'Yours'}
const tab=()=>Object.hasOwn(tabs,s.id)?s.id:'browse'
const settings=()=>s.filters.market??={q:'',offset:0,sections:{}}
const arrow=(title,cmd,key='')=>button(h(title)+icon('ArrowRight',15,2),cmd,key,'link')
const link=(title,cmd,key='')=>button(h(title),cmd,key,'link muted')
const section=(title,body,actions='',cls='')=>`<section class="market-section ${cls}">
  <header class="line"><h2>${h(title)}</h2><div class="flex wrap">${actions}</div></header>
  ${body?`<div class="market-grid">${body}</div>`:empty('Search','No results','Try a different name or category.',button('Clear filters','market-clear','','btn'))}
</section>`
function agentButton(spec){
  const hired=existing(spec.name)
  return hired?arrow('Open '+hired.name,'agent',hired.id):arrow('Add agent','catalog-hire',spec.name)
}
function title(symbol,category,name,cmd,key=''){
  return button(`${symbol}<span><small ${cmd==='find-agents'?'data-discovery-status':''}>${h(cmd==='find-agents'&&discoveryStatus()||category)}</small><b>${h(name)}</b></span>`,cmd,key,'market-title')
}
function specialist(spec){
  const hired=existing(spec.name)
  const footer=hired?icon('Check',14,2)+' In '+h(s.ws.name)+' as '+h(hired.name):
    spec.apps.length?'Works with '+appIcons(spec.apps):''
  return `<article class="market-card specialist">
    ${title(face(spec,48),spec.group,spec.name,'specialist',spec.name)}
    <p>${h(tags[spec.name]||spec.purpose)}</p>
    <div class="market-use flex">${footer}</div>
    <footer>${agentButton(spec)}</footer>
    </article>`
}
function teamCard(team){
  return `<article class="market-card ready-team">
    <div class="line">${button(teamFaces(team),'team-detail',team.name,'summary-team',`aria-label="${h(team.name)}"`)}
      <div class="flex">${appIcons(team.apps)}</div>
    </div>
    <small>${team.agents.length} agents</small><h3>${h(team.name)}</h3>
    <p>${h(team.purpose)}</p>
    <footer class="line">${arrow('Build with Linus','team-propose',team.name)}${link('See the team','team-detail',team.name)}</footer>
    </article>`
}
function browseCards(){
  return `<article class="market-card specialist">
    ${title(`<span class="symbol">${icon('Sparkles',18)}</span>`,'From your chats','Agents from your AI history','find-agents')}
    <p>Find the agents hiding in your ChatGPT and Claude chats, with what they already know.</p>
    <footer>${arrow('Find my agents','find-agents')}</footer>
    </article>
    <article class="market-card specialist">
    ${title(`<span class="symbol">${face('orbit',18)}</span>`,'Your own','Build your own','hire')}
    <p>Describe the work. Review your agents, their tools and when they run before adding them.</p>
    <footer class="line">${arrow('Build an agent','hire')}${link('Build a team with Linus','team-custom')}</footer>
    </article>`
}
function appCard(app){
  const meta=appMeta(app)
  return `<article class="market-card app-card">
    ${title(meta.badge,app.category,app.name,'app-detail',app.name)}
    <p>${h(meta.summary)}</p><footer class="line">
    ${link('Details','app-detail',app.name)}<small>${app.status==='listed'?'Disconnected':'Docs only'}</small></footer>
    </article>`
}
function yoursCard(a){
  return `<article class="market-card yours-card">${title(face(a,40),a.archived?'Archived':mine(a)?'Yours':'Workspace',a.name,'agent-details',a.id)}
    <p>${h(a.purpose)}</p>
    <footer class="line">${a.archived?mine(a)?arrow('Restore','archive',a.id):'':arrow('Open','agent',a.id)}
    ${mine(a)&&!a.archived?link('Edit','agent-edit',a.id):''}
    ${mine(a)&&!a.lead&&!a.archived?link('Archive…','archive',a.id):''}</footer></article>`
}
function matching(item){
  const text=settings().q.toLowerCase().trim()
  return !text||[item.name,item.purpose,item.title,item.category,item.description,item.group,item.instructions,item.apps?.join(' '),item.agents?.map(a=>a.name).join(' ')]
    .some(v=>v?.toLowerCase().includes(text))
}
function filters(type){
  if(type==='agents') return [...new Set(s.catalog.agents.map(a=>a.group))]
  if(type==='skills') return ['On','Off','Built-in','Personal','Workspace']
  if(type==='apps') return [...new Set(s.catalog.apps.map(a=>a.category))].sort()
  if(type==='yours') return ['Private','Workspace','Archived']
  return []
}
function toolbar(type){
  const filter=filters(type)
  const options=filter.length?`<select aria-label="Filter" data-focus="market-category">${choices(['All',...filter],settings().sections[type])}</select>`:''
  const buttons=type==='skills'?button(icon('Plus',14)+'New skill','new-skill','','btn')+button('Import','import-skill','','btn'):
    ['agents','yours','browse'].includes(type)?button(icon('FileUp')+'Import an agent','agent-import','','btn'):type==='teams'?button('Build a team','team-custom','','btn'):''
  return `<div class="market-toolbar flex wrap">
    ${segment(Object.entries(tabs),type,'market-nav','Marketplace sections')}
    <div class="fill"></div>${searchField('Search Marketplace',`data-focus="market-query" value="${h(settings().q)}"`)}
    ${options}${buttons}</div>`
}
function build(type){
  const state=settings()
  const selected=state.sections[type]
  const allFilter=!selected||selected==='All'
  const specialists=s.catalog.agents.filter(v=>matching(v)&&(type!=='agents'||allFilter||v.group===selected))
  const teams=s.catalog.teams.filter(matching)
  const apps=s.catalog.apps.filter(v=>matching(v)&&(type!=='apps'||allFilter||v.category===selected))
  const skills=catalogSkills().filter(k=>{
    if(!matching(k)) return false
    if(type!=='skills'||allFilter) return true
    return ({On:activeSkill(k.id),Off:!activeSkill(k.id),'Built-in':k.builtin,
      Personal:k.scope==='private',Workspace:!k.builtin&&k.scope==='workspace'})[selected]
  })
  const search=!!state.q.trim()
  if(type==='browse'){
    const offset=search?0:state.offset
    const arrows=teams.length>3&&!search?
      ib('ChevronLeft','Previous teams','market-offset','-3','',15,disabled(!offset))+
      ib('ChevronRight','Next teams','market-offset','3','',15,disabled(offset+3>=teams.length)):''
    const go=(key,list)=>link('All '+list.length,'market-nav',key)
    const collections=[
      teams.length?section('Ready-made teams',teams.slice(offset,search?teams.length:offset+3).map(teamCard).join(''),go('teams',teams)+arrows):'',
      specialists.length||!search?section('Ready-made agents',(search?'':browseCards())+specialists.map(specialist).join(''),go('agents',specialists)):'',
      skills.length?section('Skills',skills.slice(0,6).map(skillCard).join(''),go('skills',skills)):'',
      apps.length?section('Apps',apps.slice(0,6).map(appCard).join(''),go('apps',apps)):''
    ]
    return collections.join('')||section('Search Marketplace','')
  }
  if(type==='agents') return section('Ready-made agents',specialists.map(specialist).join(''),link('Build an agent','hire'))
  if(type==='teams') return section('Ready-made teams',teams.map(teamCard).join(''))
  if(type==='skills'){
    const a=get(s.filters.skillTarget)
    const info=a?button(face(a,20)+'Assign to '+h(a.name)+icon('X',13),'skill-market','','btn'):''
    return section('Skills',skills.map(skillCard).join(''),info+`<small>${catalogSkills().filter(k=>activeSkill(k.id)).length} on · limit 25</small>`)
  }
  if(type==='apps') return section('Apps',apps.map(appCard).join(''),link('Connections','go','settings/connections'))
  const list=all('agent').filter(a=>matching(a)&&(allFilter||(
    selected==='Archived'?a.archived:!a.archived&&a.scope===selected.toLowerCase())))
  return section('Your agents',list.map(yoursCard).join(''),link('Hire an agent','hire'))
}
export function marketplacePage(){
  const type=tab()
  return frame('',`<header class="library-title"><h1>Marketplace</h1></header>
    <div class="market-scroll" data-scroll="market-${type}">
      <div class="market-body">${toolbar(type)}${build(type)}</div>
    </div>`,'marketplace')
}
on('market-clear',()=>{delete s.filters.market;draw()})
on('market-nav',key=>navigate('marketplace'+(key==='browse'?'':'/'+key)))
on('market-offset',key=>{
  settings().offset=Math.max(0,Math.min(settings().offset+Number(key),s.catalog.teams.length-3))
  draw()
  const dest=$('[data-cmd=market-offset]:not(:disabled)')
  dest?.focus({preventScroll:true})
})
document.addEventListener('input',e=>{
  const key=e.target.dataset.focus
  if(key==='market-query'){settings().q=e.target.value;draw()}
  if(key==='market-category'){settings().sections[tab()]=e.target.value;draw()}
})
on('specialist',name=>{
  const spec=s.catalog.agents.find(a=>a.name===name)
  dialog(name,`<div class="flex">${face(spec,58)}<div><b>${h(spec.title)}</b><small class="block-copy">${h(spec.group)}</small></div></div>
    <p>${h(spec.purpose)}</p>
    ${spec.apps.length?`<h3>Works with</h3>${spec.apps.map(name=>button(appIcons([name])+h(name)+'<small>Disconnected</small>','app-detail',name,'btn')).join('')}`:''}
    <p class="dialog-hint">This computer · ${h(s.ws.workspace.model)}. Local tools use your files and approved Brain knowledge. External services and open-ended model work require separate setup.</p>
    <div class="line">${button('Customize','agent-template',name,'btn')}${agentButton(spec)}</div>`,{width:480,form:false})
})
