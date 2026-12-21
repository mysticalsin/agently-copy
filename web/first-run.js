import {s,action,agents,lead,all,get,navigate,afterDraw} from './state.js'
import {icon,face} from './icons.js'
import {appMeta} from './apps.js'
import {enabledSite} from './websites.js'
import {$,$$,button,h,on,dialog,dismiss,field,checkbox,disabled,checked,guard,searchField} from './ui.js'

const stages={
  model:['How agents think',modelChoices],
  website:['Your workspace',website],
  apps:['Apps',apps],
  device:['This computer',permissions],
  agents:['Your first agents',recommendations]
}
let visit
function begin(){
  const initial=lead()
  visit={workspace:s.ws.id,leadVersion:initial.version,model:initial.model,
    previousSite:s.ws.workspace.website,website:'',readSite:false,apps:new Set(),templates:new Set(),
    steps:Object.keys(stages).filter(k=>k!=='website'||s.ws.admin),index:0}
  show()
}
window.addEventListener('workspace-changing',()=>{visit=null})
afterDraw(()=>{
  if(!s.ws||s.busy||window.agentlyCompanion)return
  if(s.ws.personal.setup){
    if($('#dialog.first-run[open]'))dismiss()
    visit=null
    return
  }
  if(visit&&!s.ws.admin&&visit.steps.includes('website')&&!visit.saving){
    if($('#dialog.first-run[open]'))dismiss()
    visit=null
  }
  if(!$('#dialog[open]')&&!visit?.saving){
    if(visit?.workspace===s.ws.id)show()
    else begin()
  }
})
function modelChoices(){
  const models=s.session.capabilities.models
  const pick=models.includes(visit.model)?visit.model:models[0]
  const choice=(name,desc,blocked=false)=>`<label class="first-choice ${blocked?'muted':''}">
    <input type="radio" name="model" value="${h(name)}" aria-label="${h(name)}" ${checked(name===pick)} ${disabled(blocked)}>
    <span>${h(name)}<small>${h(desc)}</small></span></label>`
  return `<p>Choose what Linus and your first agents use. You can change this for each agent later.</p>
    <div class="first-scroll" role="radiogroup" aria-label="Thinking provider">
    ${models.map(name=>choice(name,name==='Local tools'?'Search your knowledge, prepare drafts and save files with local commands.':'Configured on this host. Availability depends on your running Ollama service.')).join('')}
    ${['OpenCode free models','Your Claude plan','Your ChatGPT plan'].map(n=>choice(n,'Disconnected on this host',true)).join('')}</div>
    <small>See Settings → Plans and keys for connection status. Nothing will be downloaded.</small>`
}
function website(){
  return `<p>Give your team a link to your public website. Everyone in ${h(s.ws.name)} can see the address.</p>
    ${field('website','Company website',visit.website||visit.previousSite,'type="url" autofocus maxlength="1024" autocomplete="off" placeholder="https://example.org"')}
    <div class="first-site">
      ${checkbox('readSite','Read up to 20 public pages once and add them to this workspace for review',visit.readSite)}
      <small role="status"></small>
    </div>
    <small>You can also set your website later in Workspace settings.</small>`
}
function apps(){
  return `<p>Which apps do you use? I’ll use your choices to suggest agents. No account will be connected.</p>
    ${searchField('Find an app','autofocus')}
    <div class="first-scroll first-apps">
    ${s.catalog.apps.map(app=>`<label class="first-choice" data-app="${h(app.name.toLowerCase())}">
      ${appMeta(app).badge}<span>${h(app.name)}</span>
      <input type="checkbox" name="apps" value="${h(app.name)}" ${checked(visit.apps.has(app.name))}></label>`).join('')}
      <p hidden>No matching apps</p>
    </div><small role="status" data-count></small>`
}
function permissions(){
  const controls=[['MousePointerClick','Accessibility','Only the workspace is available.'],
    ['Mic','Microphone','Use the keyboard to write to Linus.'],
    ['Monitor','Screen Recording','Other windows stay private.'],
    ['HardDrive','Files','Agents can use the files you choose to upload.']]
  return `<p>The browser version runs without Mac permissions.</p>
    <div class="first-scroll">${controls.map(([glyph,label,detail])=>`<div class="first-choice">
      <span class="symbol">${icon(glyph,17)}</span><span>${label}<small>${detail}</small></span></div>`).join('')}</div>
    <small>Open Settings → Devices to review access at any time.</small>`
}
function recommendations(){
  // Use declared catalog associations. Do not infer anything from device data.
  const available=s.catalog.agents.filter(a=>!agents().some(b=>b.template===a.name||b.name.toLowerCase()===a.name.toLowerCase()))
  const choices=available.map(spec=>({spec,uses:spec.apps.filter(app=>visit.apps.has(app))}))
    .sort((a,b)=>b.uses.length-a.uses.length)
  return `<p>${choices.some(x=>x.uses.length)?'Agents that work with your apps appear first.':'These are starting points from Marketplace.'}
    Choose up to five private agents to join you. They can use your local files and Brain. Apps stay disconnected.</p>
    <div class="first-scroll" role="group" aria-label="Suggested agents">${choices.map(({spec,uses})=>`
      <label class="first-choice">
        ${face(spec,28)}<span>${h(spec.name)}<small>${h(spec.purpose)}</small>
          ${uses.length?`<small class="app-match">Uses ${h(uses.join(', '))}</small>`:''}</span>
        <input type="checkbox" aria-label="${h(spec.name)}" name="templates" value="${h(spec.name)}" ${checked(visit.templates.has(spec.name))}>
      </label>`).join('')||'<p>All listed agents are already here.</p>'}</div>
    <small role="status" data-count></small>
    ${visit.website?`<small>${visit.readSite?'Read for review':'Save address only'} · ${h(visit.website)}</small>`:''}`
}

function updateList(box,field,limit){
  const selected=visit[field]
  for(const input of $$('input[type=checkbox]',box)){
    input.checked=selected.has(input.value)
    input.disabled=!input.checked&&selected.size>=limit
  }
  $('[data-count]',box).textContent=selected.size+' of '+limit+' selected'
  if(field==='templates') $('button[type=submit]',box).textContent=selected.size?'Hire '+selected.size+' and finish':'Finish'
}
function bind(box,key){
  if(key==='website'){
    const url=box.elements.website
    const read=box.elements.readSite
    const check=()=>{
      let valid=true
      if(url.value){
        try{
          const link=new URL(url.value)
          valid=!link.username&&!link.password&&!link.hash&&!link.search&&
            (link.protocol==='https:'||link.protocol==='http:'&&['localhost','127.0.0.1'].includes(link.hostname))
        }catch{valid=false}
      }
      url.setCustomValidity(valid?'':'Choose a public HTTPS address without sign-in details or parameters.')
      read.disabled=!valid||!enabledSite(url.value)
      if(read.disabled)read.checked=false
      $('[role=status]',box).textContent=read.disabled?'Website reading is disabled for this address. Only the link can be saved.':
        read.checked?'Your agents can use each page after review.':'Only the link will be saved.'
    }
    url.oninput=()=>{read.checked=false;check()}
    read.onchange=check
    check()
  }
  if(key==='apps'){
    const search=$('input[type=search]',box)
    search.oninput=()=>{
      const term=search.value.toLowerCase().trim()
      const list=$('.first-apps',box)
      list.scrollTop=0
      for(const option of $$('[data-app]',list))option.hidden=!option.dataset.app.includes(term)
      $('p',list).hidden=!!$('[data-app]:not([hidden])',list)
    }
  }
  if(key==='apps'||key==='agents'){
    const [field,max]=key==='apps'?['apps',12]:['templates',5]
    box.onchange=e=>{
      const x=e.target
      if(x.name===field){
        if(x.checked)visit[field].add(x.value)
        else visit[field].delete(x.value)
        updateList(box,field,max)
      }
    }
    updateList(box,field,max)
  }
}
function show(){
  const {index,steps}=visit
  const step=steps[index]
  const [title,view]=stages[step]
  const body=dialog(title,`<header class="line">
    ${face('orbit',22)}<strong>Linus</strong><span class="fill"></span>
    <small>${index+1} of ${steps.length}</small>${button('Skip setup','setup-skip','','quiet')}</header>
    ${view()}
    <footer class="line wrap">
      ${index?button(icon('ChevronLeft',15)+' Back','setup-back','','quiet'):''}
      <span class="fill"></span>
      ${step!=='agents'?button('Skip for now','setup-skip-step','','quiet'):''}
      <button class="primary" type="submit">Continue</button>
    </footer>`,{cls:'first-run',width:480,close:false,
      submit:async values=>{
        if(step==='model')visit.model=values.model
        if(step==='website'){
          visit.website=values.website.trim()
          visit.readSite=!!values.readSite
        }
        if(step==='agents')await finish(false)
        else {visit.index++;show()}
        return false
      }})
  bind(body,step)
  const cancel=guard(()=>finish(true))
  body.parentElement.oncancel=e=>{e.preventDefault();cancel()}
  body.onkeydown=e=>{
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel()}
  }
  if(!$('[autofocus]',body))($('input:checked',body)||$('input:enabled',body)||$('[type=submit]',body))?.focus({preventScroll:true})
}
async function finish(skip){
  const active=visit
  if(!active||active.saving||active.workspace!==s.ws.id)return
  active.saving=true
  const data=skip?{}:{model:active.model,linusVersion:active.leadVersion,apps:[...active.apps],
    website:active.website,previousSite:active.previousSite,readSite:active.readSite,templates:[...active.templates]}
  const form=$('#dialog.first-run form')
  form.inert=true
  try{
    await action('setup.finish',data,{session:true})
    if(s.ws?.id===active.workspace){
      if(form.isConnected)dismiss()
      if(!skip)navigate('agents/'+lead().id)
    }
  }finally{
    form.inert=false
    active.saving=false
    if(form.isConnected)$('[type=submit]',form)?.focus({preventScroll:true})
  }
}
on('setup-skip',()=>finish(true))
on('setup-back',()=>{
  if(!visit?.index||visit.saving)return
  visit.index--
  if(visit.steps[visit.index]==='model')visit.leadVersion=lead().version
  if(visit.steps[visit.index]==='website')visit.previousSite=s.ws.workspace.website
  show()
})
on('setup-skip-step',()=>{
  const step=visit.steps[visit.index]
  if(step==='website'){visit.website='';visit.readSite=false}
  if(step==='model')visit.model=''
  if(step==='apps')visit.apps.clear()
  visit.index++
  show()
})

export function firstCard(){
  const plan=all('welcome')[0]
  if(!plan)return ''
  let title,caption,control
  if(plan.site){
    const site=get(plan.site)
    const pages=all('source').filter(a=>a.site===plan.site)
    const pending=all('knowledge').filter(k=>k.state==='pending'&&pages.some(p=>p.id===k.source))
    title=site?'Your website':'Website disconnected'
    caption=site?`${site.title} · ${site.status} · ${pages.length} saved · ${pending.length} to review`:'Check Sources for any pages you kept.'
    control=button('View sources','go',site?'brain/website/'+plan.site:'brain/sources','btn')
  }else if(plan.agents.length){
    const agent=get(plan.agents[0])
    title=agent&&!agent.archived?agent.name:'Agent unavailable'
    caption=agent?.purpose||'This agent is no longer in your roster.'
    control=agent&&!agent.archived?button('Open chat','agent',agent.id,'btn'):''
  }else{
    const name=plan.apps[0]
    title=name
    caption='You chose this app during setup. It is disconnected. Your agents have no access to the account.'
    control=button('View app','app-detail',name,'btn')
  }
  return `<section aria-label="From setup" class="request setup-card welcome-card">
    <h3>${h(title)}</h3><p class="dialog-hint">${h(caption)}</p>
    <div class="flex end">${button(plan.apps.length+plan.agents.length+Number(!!plan.site)>1?'Next':'Done','welcome-next',plan.id+'|'+plan.version,'quiet')}${control}</div></section>`
}
on('welcome-next',key=>{
  const [id,v]=key.split('|')
  return action('setup.next',{id,version:Number(v)})
})
