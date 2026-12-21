import {skillRail} from './skills.js'
import {s,all,get,mine,agents,current,action,refresh,mainThread,draft,draw,preference,afterDraw,navigate,path} from './state.js'
import {api} from './api.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,dismiss,field,area,footer,date,clock,checked,disabled,rev,guard,toast,relative,selected,empty,confirmAction,clamp,fields,segment} from './ui.js'
import {icon,face} from './icons.js'
import {targetAgent,messages,composer,focusComposer} from './conversation.js'

const topTools={Browser:'Globe',Computer:'Monitor',Files:'Folder',Drafts:'Mail','Side chat':'MessageCircle'}
const lowerTools={Schedules:'Repeat',Memory:'Brain',Skills:'WandSparkles',Apps:'LayoutGrid'}
const footTools={Usage:'Gauge','Agent settings':'SlidersHorizontal'}
const glyphs={...topTools,...lowerTools,...footTools}
let changed=0, checkSequence=0
const dynamicPanels=new Set(['Drafts','Memory','Skills','Apps','Files','Schedules','Usage'])
function toolButtons(list){
  return Object.keys(list).map(label=>ib(glyphs[label],label,'panel',label,'tool'+selected(s.rail===label),20,
    `aria-pressed="${s.rail===label}"`)).join('')
}
export function rail(target,thread) {
  const a=targetAgent(target)
  if (!a || !thread) return ''
  const key=s.rail==='Browser'?'browserWidth':'panelWidth'
  const body=s.rail?`<aside class="panel ${s.rail==='Browser'?'browser-panel':''}" aria-label="${s.rail}" style="--width:${s.ws.member[key]}px">
    <div class="resize-panel" data-resize="${key}" tabindex="0" role="separator" aria-label="Resize panel" aria-orientation="vertical" aria-valuemin="280" aria-valuemax="1200" aria-valuenow="${s.ws.member[key]}"></div>
    <div class="panel-heading"><h3>${s.rail}</h3>${ib('X','Close panel','panel','')}</div>
    <div class="panel-body ${performance.now()-changed<150?'entering':''}" data-scroll="panel-${s.rail}-${s.pane||''}">${panelBody(target,thread,a)}</div></aside>`:''
  return body+`<nav class="tool-rail" aria-label="Agent tools">
    ${button(face(a,18),'panel','Agent','tool'+selected(s.rail==='Agent'),`data-tip="Agent" aria-label="Agent" aria-pressed="${s.rail==='Agent'}"`)}
    <hr>${toolButtons(topTools)}<hr>${toolButtons(lowerTools)}
    <div class="fill"></div>${toolButtons(footTools)}</nav>`
}
export function openPanel(panel,sub=null) {
  if(panel) s.previousPanel=panel
  s.rail=panel
  s.pane=sub
  s.panelCheck=null
  checkSequence++
  changed=performance.now()
  draw()
}
async function inspectPanel(panel){
  openPanel(panel)
  if(!dynamicPanels.has(panel))return
  const sequence=checkSequence, wid=s.ws.id, id=s.id
  const stillOpen=()=>sequence===checkSequence && s.ws?.id===wid && s.id===id && s.rail===panel
  s.panelCheck={loading:true}
  draw()
  try {
    const info=await api(path()+'/revision?panel='+encodeURIComponent(panel))
    if(!stillOpen())return
    if(s.ws.revision!==info.workspace || info.user!==s.session.user.revision)await refresh(true)
    if(stillOpen())s.panelCheck=null
  } catch (error) {
    if(stillOpen())s.panelCheck={error:error.message}
  }
  if(stillOpen())draw()
}
on('panel',panel=>inspectPanel(s.rail===panel?'':panel))
on('retry-panel',()=>inspectPanel(s.rail))
on('toggle-panel',()=>inspectPanel(s.rail?'':s.previousPanel))
on('subpanel',key=>openPanel(s.rail,key||null))
function back(name) {
  return button(icon('ChevronLeft',14)+h(name),'subpanel','','panel-back')
}
function add(title,cmd,key='') {return button(icon('Plus',14)+h(title),cmd,key,'quiet panel-add')}
function unavailable(title,body) {
  return dialog(title,`<p class="dialog-hint">${h(body)}</p>${button('Close','dismiss','','btn')}`,{form:false})
}
on('computer-info',()=>unavailable('Computer control is disconnected','This build has no permission to read your screen, interact with applications, or run a shell. Local tools work with files you explicitly add.'))
function panelBody(target,t,a){
  if(s.panelCheck?.error)return empty('WifiOff','Couldn’t refresh '+s.rail,s.panelCheck.error,button('Retry','retry-panel','','btn'))
  if(s.panelCheck?.loading)return `<div class="skeleton" role="status" aria-label="Loading ${h(s.rail)}">${'<div><i></i><span></span></div>'.repeat(3)}</div>`
  const room=target.kind==='room'?target.id:''
  const scoped=item=>room?item.room===room:!item.room && item.agent===a.id
  const items=kind=>all(kind).filter(scoped).sort((i,j)=>j.updated-i.updated)
  switch (s.rail){
    case 'Agent': return `<div class="stack agent-info">${face(a,64)}<h2>${h(a.name)}</h2><small>${h(a.title)}</small>
      <p>${h(a.purpose)}</p>${mine(a)?button('Change look','agent-edit',a.id,'btn'):''}
      ${row('BookOpen','How it works','agent-details',a.id,icon('ChevronRight'))}
      ${row('SlidersHorizontal','Agent settings','panel','Agent settings',icon('ChevronRight'))}
      ${row('Brain','Memory','panel','Memory',icon('ChevronRight'))}
      ${room?row('UsersRound','Room members','room-details',room):row('Pin','Agent dock','dock-menu',a.id)}</div>`
    case 'Browser': return browser(a)
    case 'Computer': return empty('Monitor',a.name+' isn’t using this computer','Apps and clicks would appear here.')+
      button(`<span class="symbol">${icon('MousePointerClick')}</span><span class="fill">Use this computer<small>Screen access and computer control are unavailable.</small></span><span class="switch"></span>`,'computer-info','','control-row')
    case 'Files': {
      const files=items('artifact').filter(i=>i.type!=='Drafts')
      const types=[...new Set(files.map(f=>f.type))]
      const filter=types.includes(s.pane)?s.pane:'All'
      return button('Open in Artifacts','agent-files',target.id,'quiet')+
      (files.length?`<div class="flex wrap panel-files">${['All',...types].map(type=>button(h(type),'subpanel',type,'quiet'+selected(filter===type))).join('')}</div>`+
        files.filter(i=>filter==='All'||i.type===filter).map(f=>row('File',f.name,'preview',f.id,'<small>'+relative(f.updated)+'</small>')).join(''):
        empty('Folder','No files yet','What '+a.name+' makes or reads for you lands here.'))
    }
    case 'Drafts': {
      const files=items('artifact').filter(i=>i.type==='Drafts')
      return files.length?files.map(f=>row('Mail',f.name,'preview',f.id)).join(''):
        `<p class="muted small-copy">Nothing waiting. ${h(a.name)} never sends on its own.</p>`
    }
    case 'Side chat': return side(target)
    case 'Memory':{
      if (s.pane==='new') return memoryForm(target)
      const memories=items('knowledge')
      const rules=room && target.rules?`<div class="card stack"><h4>Room rules</h4><p class="prewrap">${h(target.rules)}</p>
        ${mine(target)?button('Edit rules','room-form',room,'quiet'):''}</div>`:''
      return rules+(memories.length?memories.map(k=>row('Brain',k.title,'knowledge',k.id,`<small>${h(k.state)}</small>`)).join(''):
        empty('Brain','Nothing learned yet','What '+a.name+' learns about the work lands here.'))+add('Tell it something','subpanel','new')
    }
    case 'Skills':
      return (skillRail(a)||
        empty('WandSparkles','No skills on yet','Turn one on in the Marketplace, or write one, and '+a.name+' can use it.'))+
        add('Add from Marketplace','skill-market',a.id)
    case 'Apps': return empty('LayoutGrid','No apps yet','Connect an app and '+a.name+' can work in it.')+
      add('Connect an app','go','marketplace/apps')+'<p class="small-copy muted">No connected apps or permissions. Review availability in Marketplace.</p>'
    case 'Schedules': {
      const schedules=items('schedule')
      return (schedules.length?schedules.map(i=>row('Repeat',i.name,'schedule',i.id,`<small>${!i.enabled?'Off':get(i.last)?.status||'Scheduled'}</small>`)).join(''):
        empty('Repeat','No schedules yet','Ask in the chat, and it runs on its own.'))+
        add('New schedule','schedule-prefill',t.id)
    }
    case 'Usage':return usage(a)
    case 'Agent settings':return settings(a)
    default:return ''
  }
}
function side(target){
  const t=get(s.branch)
  if(t && !t.closed && t.target===target.id) return `<div class="side-branch">
    <div class="line">${button(icon('ChevronLeft',14)+' Side chats','side-branch','','quiet')}${ib('Ellipsis','Side chat menu','side-menu',t.id)}</div>
    ${messages(t,'side')}
    <p class="muted small-copy">Picks up from ${h(target.name)}’s chat as of ${new Date(t.cutoff).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})}. Nothing here changes the main chat.${target.shared?' Room members can read this branch.':''}</p>
    ${composer(t,'side')}</div>`
  const list=all('thread').filter(t=>t.target===target.id && t.type==='side' && !t.closed)
  return `<div class="line"><small>Side chats</small>${add('New','new-side',target.id)}</div>`+
    (list.length?list.map(i=>row('MessageCircle',i.name,'side-branch',i.id,`<small>${relative(i.updated)}</small>`)).join(''):
      empty('MessageCircle','No side chats yet','A throwaway branch of '+target.name+'’s chat for tangents. Nothing in it touches the main chat until you add it.',
          button('Start a side chat','new-side',target.id,'btn round')))
}
on('new-side',async id=>{
  const thread=await action('thread.new',{parent:mainThread(id).id})
  s.branch=thread.id
  openPanel('Side chat')
  focusComposer(thread.id,'side')
})
on('side-branch',id=>{s.branch=id;draw();if(id)focusComposer(id,'side')})
on('side-menu',(id,el)=>{
  const t=get(id)
  menu(el,row('Maximize2','Open as a page','side-page',id)+row('Copy','Add reply to main chat','side-add',id)+
    (canEditThread(t)?'<hr>'+row('Pencil','Rename','rename-thread',id)+row('X','Close','close-branch',id):''),{align:'end',width:210})
})
on('side-page',id=>{
  s.rail=''
  navigate('agents/'+get(id).target+'/'+id)
})
on('side-add',id=>{
  const result=all('job').findLast(j=>!j.parentJob && j.thread===id && j.status==='completed')?.result
  if(!result) return toast('Finish a run in this side chat first.')
  const parent=get(id).parent
  const d=draft(parent)
  const combined=[d.text,result].filter(Boolean).join('\n')
  if(combined.length>32000)return toast('Space is limited to 32,000 characters. Copy the part you need.',true)
  d.nonce=null
  d.text=combined
  if(s.sub && s.sub!==parent)navigate('agents/'+get(parent).target)
  draw()
  focusComposer(parent)
})
export function canEditThread(t){
  return t && t.type!=='main' && (mine(t) || mine(get(t.room)))
}
on('rename-thread',id=>{
  const t=get(id)
  dialog('Rename chat',field('name','Name',t.name,'autofocus required maxlength="120"')+footer(),{
    submit:({name})=>action('thread.change',{...rev(t),changes:{name}})
  })
})
on('thread-actions',(id,el)=>{
  const t=get(id)
  menu(el,(t.type==='side'?row('Copy','Add reply to main chat','side-add',id):'')+
    (canEditThread(t)?row('Pencil','Rename','rename-thread',id)+
      (t.closed?row('RefreshCw','Reopen','reopen',id):row('X','Close','close-branch',id)):'')+
    '<hr>'+row('MessageCircle','Back to main chat','agent',t.target),{align:'end'})
})
on('close-branch',async id=>{
  await action('thread.change',{...rev(get(id)),changes:{closed:true}})
  s.branch=''
  draw()
})
function memoryForm(target) {
  const key='memory-'+target.id
  const values=s.filters[key]||{}
  return `${back('Tell it something')}<form class="memory-form stack" data-id="${target.id}">
    ${field('title','Title',values.title,'placeholder="How pricing calls go" maxlength="180" data-focus="memory-title"')}
    ${area('text','Text',values.text,'required rows="9" data-focus="memory-text"')}
    <div class="flex"><button class="primary round" type="submit" ${disabled(!values.text?.trim())}>Save</button>${button('Cancel','subpanel','','quiet')}</div></form>`
}
document.addEventListener('input',e=>{
  const form=e.target.closest('.memory-form')
  if(!form) return
  const values=fields(form)
  s.filters['memory-'+form.dataset.id]=values
  $('[type=submit]',form).disabled=!values.text.trim()
})
document.addEventListener('submit',guard(async e=>{
  if(!e.target.matches('.memory-form')) return
  const target=get(e.target.dataset.id), room=target.kind==='room'
  await action('brain.add',{...fields(e.target),area:'Learnings',scope:room?'room':'private',room:room?target.id:'',agent:room?'':target.id})
  delete s.filters['memory-'+target.id]
  openPanel('Memory')
}))
function usage(a){
  const day=86400000, today=Math.floor(Date.now()/day)
  const runs=all('job').filter(j=>j.agent===a.id && mine(j)&&j.started && Math.floor(j.started/day)>today-7)
  const bars=Array.from({length:7},(_,i)=>{
    const n=today-6+i
    return [date(n*day,{weekday:'narrow',timeZone:'UTC'}),runs.filter(j=>Math.floor(j.started/day)===n).length]
  })
  const max=Math.max(1,...bars.map(([,n])=>n))
  const groups=[['MessageCircle','Chats',runs.filter(j=>!j.schedule)],['Repeat','Schedules',runs.filter(j=>j.schedule)],['Laptop','Local tools',runs.filter(j=>j.model==='Local tools')],['Bot','Your local model',runs.filter(j=>j.model!=='Local tools')]]
  function items(start) {return groups.slice(start,start+2).map(([glyph,title,rows],index)=>rows.length?
    button(`<span class="symbol">${icon(glyph)}</span><span class="fill">${title}<small>${rows.length} run${rows.length===1?'':'s'}</small></span><small>0 credits</small>`,'usage-group',rows.map(j=>j.id).join(','),'control-row'):'').join('')}
  return `<div class="usage"><div class="line"><div><h1>0</h1><small>credits this week</small></div><div class="bars">${bars.map(([letter,count])=>`<span data-tip="${count} runs"><i style="height:${Math.max(2,26*count/max)}px"></i>${letter}</span>`).join('')}</div></div>
    <small>Your runs with ${h(a.name)}, by day over the last 7 days (UTC)</small>
    ${runs.length?`<h4>Where it went</h4>${items(0)}<h4>Who paid</h4>${items(2)}`:'<p>No local runs this week.</p>'}</div>`
}
on('usage-group',ids=>dialog('Recent runs',ids.split(',').reverse().map(key=>row('ReceiptText',get(key).prompt.slice(0,100),'receipt',key)).join(''),{form:false}))

function settings(a) {
  if(s.pane==='Runs on') return `${back(s.pane)}<div class="stack runner-settings"><div class="card">Local</div>
    <p>Local tools and models you configure here run on this computer. Cloud runtimes are disconnected.</p>
    <p>The composer can select a model for one conversation. Schedules use the main chat.</p></div>`
  if(s.pane==='Thinking') return `${back(s.pane)}<div class="stack runner-settings">
    ${segment(['Auto','Low','Medium','High'],a.effort,'thinking','Thinking')}
    <p>${a.effort==='Auto'?'Auto lets the local runner choose a limit.':'Limits passages in summaries and the length of local model replies.'} Applies from the next run.</p></div>`
  if(s.pane==='Permission') return `${back(s.pane)}<div class="stack runner-settings">
    <div>${button(h(a.permission)+icon('ChevronDown',13),'permission',a.id,'btn',disabled(!mine(a)))}</div>
    <p>Read only keeps results in chat. Ask me first waits for your approval to save a file, draft or memory.</p>
    <p>Just do it can save new local items in your private conversation. Inferred memories still need review. Existing files stay intact.</p></div>`
  function setting(key,value,cmd='subpanel',id=key) {
    return button(`<span>${key}</span><span class="fill">${h(value)}</span>${cmd?icon('ChevronRight',14):'<small class="pill">Soon</small>'}`,cmd||'',''+id,'agent-setting',disabled(!cmd))
  }
  return `<div class="agent-settings">${setting('Runs on',a.location)}${setting('Model',a.model,'model','agent|'+a.id)}
    ${setting('Thinking',a.effort)}${setting('Permission',a.permission)}
    ${setting('Tell me','Only when it needs me',null)}${setting('While it works','Queue my messages',null)}
    ${mine(a)&&!a.lead?`<div class="agent-setting share-line"><span>Share</span><span class="fill">Export a separate copy of this agent.</span>${button('Share…','agent-share',a.id,'btn round')}</div>`:''}
    ${setting('Plan','The workspace’s plans','go','settings/plans')}
    ${mine(a)&&!a.lead?button('Archive '+h(a.name)+'…','archive',a.id,'quiet archive-agent'):''}</div>`
}
on('permission',(id,el)=>{
  const agent=get(id)
  const settings=s.rail==='Agent settings' && s.pane==='Permission'
  const options=[['Ask me first','Review writes one at a time.'],['Read only','Keep results in chat.'],['Just do it','Save new private items automatically.']]
  menu(el,(settings?'':`<small>How ${h(agent.name)} works</small>`)+options.map(([opt,desc])=>
    button(`<span class="fill">${opt}${settings?'':'<small>'+desc+'</small>'}</span>${opt===agent.permission?icon('Check',14):''}`,
      'agent-permission',id+'|'+opt,'menu-item',disabled(opt==='Just do it' && agent.scope==='workspace'))).join(''),{width:settings?200:285})
})
on('agent-permission',key=>{
  const [id,permission]=key.split('|')
  const apply=()=>action('agent.change',{...rev(get(id)),changes:{permission}})
  if(permission==='Just do it') return confirmAction('Allow local writes?','New files, drafts and proposed memories can be saved automatically in private chats.','Just do it',apply)
  return apply()
})
on('thinking',effort=>{
  const agent=targetAgent(current())
  if(!mine(agent)) return toast('Only the agent owner can change this setting.')
  return action('agent.change',{...rev(agent),changes:{effort}})
})
on('model',key=>{
  const [type,id]=key.split('|')
  const obj=get(id), thread=type==='thread'
  const title=thread?'Model for this chat':'Model for '+obj.name
  const can=mine(obj)||(thread && mine(get(obj.room)))
  const available=s.session.capabilities.models
  let value=obj.model,expanded=false
  const form=dialog(title,`<p class="dialog-hint">${thread?'A chat selection takes priority over the agent’s default.':'Choose a local runner. A chat’s own pick still wins. Applies from its next run.'}</p>
    <label class="search-field">${icon('Search',14)}<input autofocus placeholder="Search models" aria-label="Search models" type="search"></label>
    <div class="models"></div>${footer('Save','Cancel','disabled')}`,{
      width:386,cls:'model-picker',submit:()=>action(type+'.change',{...rev(obj),changes:{model:value}})
    })
  const area=$('.models',form), input=$('input',form)
  function display(){
    const matches=available.filter(item=>item.toLowerCase().includes(input.value.trim().toLowerCase()))
    const showAll=expanded || input.value.trim()
    const choice=(key,label)=>`<button type="button" data-model="${h(key)}" aria-pressed="${value===key}" class="menu-item" ${disabled(!can)}><span>${h(label)}</span>${value===key?icon('Check',14):''}</button>`
    area.innerHTML=`<div class="line"><small>On this computer</small><small>${available.length} available</small></div>
      ${thread&&!input.value?choice('','Agent default'):''}
      ${matches.slice(0,showAll?matches.length:3).map(name=>choice(name,name)).join('') || '<small>No matching models</small>'}
      ${!input.value&&available.length>3?`<button type="button" class="quiet" data-expand>${expanded?'Show fewer':'Show all '+available.length}</button>`:''}
      <hr>${button('Plans and keys','go','settings/plans','quiet')}`
    $('[type=submit]',form).disabled=!can || value===obj.model
  }
  area.onclick=e=>{
    const model=e.target.closest('[data-model]')
    if (model) value=model.dataset.model
    else if (e.target.closest('[data-expand]')) expanded=!expanded
    else return
    display()
    $$('[data-model]',area).find(b=>b.dataset.model===value)?.focus()
  }
  input.oninput=display
  display()
})
function sessionKey(a){return 'browser-'+s.ws.id+'-'+a.id}
function browserState(a) {
  const key=sessionKey(a)
  return s.filters[key] ||= {url:'',entries:[],index:-1,busy:false}
}
function browser(a) {
  const state=browserState(a)
  const page=state.entries[state.index]
  return `<div class="browser">
    <form class="address" data-agent="${a.id}">
      ${ib('ChevronLeft','Back','browser-back',a.id,'',16,disabled(state.index<=0))}
      ${ib('ChevronRight','Forward','browser-forward',a.id,'',16,disabled(state.index+1>=state.entries.length))}
      ${ib('RotateCw','Refresh','browser-refresh',a.id,'',16)}
      <label>${icon('Lock',14)}<input name="url" aria-label="Website address" data-focus="url-${a.id}" placeholder="Enter a website address" autocomplete="off" value="${h(state.url)}"></label>
    </form>
    ${state.busy?'<div class="load">Loading webpage…</div>':page?`<div class="web-reader" data-scroll="page-${state.index}"><strong>Read-only text</strong><p>${h(page.text)}</p></div>`:
      `<div class="browser-empty">${icon('Globe',28,2)}<strong>${h(a.name)}’s browser</strong>
        <p>Read public pages enabled on this computer. Each agent keeps a separate history in this window.</p>
        <p class="muted">Website sign-ins require an isolated native browser.</p></div>`}
    ${state.error?`<div class="form-error" role="alert">${h(state.error)}</div>`:''}
    <div class="browser-foot"><small>On this computer</small>${button('Clear browser data','browser-clear',a.id,'quiet')}</div>
  </div>`
}
async function readPage(a,url,replace=false) {
  const b=browserState(a)
  if(!url.trim()) return $('.address input')?.focus()
  b.busy=true
  b.error=''
  b.url=url
  draw()
  try {
    const data=await api(path()+'/read-page',{agent:a.id,url})
    if(!replace) {b.index++;b.entries.length=b.index}
    b.entries[b.index]=data
  } catch(error){ b.error=error.message }
  finally {b.busy=false;draw()}
}
document.addEventListener('input',e=>{
  const form=e.target.closest('.address')
  if(form) browserState(get(form.dataset.agent)).url=e.target.value
})
document.addEventListener('submit',guard(e=>{
  if(e.target.matches('.address')) return readPage(get(e.target.dataset.agent),fields(e.target).url)
}))
on('browser-back',id=>{const b=browserState(get(id));b.url=b.entries[--b.index].url;draw()})
on('browser-forward',id=>{const b=browserState(get(id));b.url=b.entries[++b.index].url;draw()})
on('browser-refresh',id=>{const b=browserState(get(id));return readPage(get(id),b.url,b.index>=0)})
on('browser-clear',id=>confirmAction('Clear browser data?','This removes this agent’s page history from this window.','Clear',()=>{delete s.filters[sessionKey(get(id))];draw()}))
function resize(el,value,save=false) {
  const name=el.dataset.resize
  const n=clamp(value, +el.ariaValueMin || Number(el.getAttribute('aria-valuemin')), +el.ariaValueMax || Number(el.getAttribute('aria-valuemax')))
  el.parentElement.style.setProperty(name==='listWidth'?'--list':'--width',n+'px')
  el.setAttribute('aria-valuenow',n)
  if(save) return guard(preference)('member',{[name]:n})
}
document.addEventListener('pointerdown',e=>{
  const el=e.target.closest('[data-resize]')
  if(!el || e.button!==0) return
  const factor=el.dataset.resize==='listWidth'?1:-1
  const initial=s.ws.member[el.dataset.resize], point=e.clientX
  el.setPointerCapture(e.pointerId)
  const delta=ev=>Math.round(initial+factor*(ev.clientX-point))
  el.onpointermove=ev=>resize(el,delta(ev))
  el.onpointerup=ev=>{el.onpointermove=null;resize(el,delta(ev),true)}
  el.onpointercancel=()=>{el.onpointermove=null;resize(el,initial)}
})
document.addEventListener('keydown',e=>{
  const el=e.target.closest('[data-resize]')
  if(el && ['ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault()
    resize(el, s.ws.member[el.dataset.resize]+(e.key==='ArrowRight'?16:-16)*(el.dataset.resize==='listWidth'?1:-1),true)
  }
  if(e.key==='Escape' && s.rail && !e.defaultPrevented && !$('#dialog[open]') && !s.float && !s.notch) {
    const prior=s.rail
    openPanel('')
    $('.tool-rail [aria-label="'+prior+'"]')?.focus()
  }
})
