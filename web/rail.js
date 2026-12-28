import './model-picker.js'
import {showThread} from './panes.js'
import {panelLoading} from './panel-loading.js'
import './resize.js'
import {browser} from './reader.js'
import {scheduleRow} from './schedule-details.js'
import {draftRail} from './mail.js'
import {toolRail} from './local-tools.js'
import {skillRail} from './skills.js'
import {s,all,get,mine,needsAction,agents,current,action,refresh,mainThread,draft,draw,afterDraw,navigate,path} from './state.js'
import {api} from './api.js'
import {$,$$,on,h,ib,button,menu,row,dialog,dismiss,field,area,footer,date,disabled,rev,guard,toast,relative,selected,empty,confirmAction,fields,segment} from './ui.js'
import {icon,face} from './icons.js'
import {signalDraft} from './companion.js'
import {targetAgent,messages,composer,focusComposer,syncComposers} from './conversation.js'

const topTools={Browser:'Globe',Computer:'Monitor',Files:'Folder',Drafts:'Mail','Side chat':'MessageCircle'}
const lowerTools={Schedules:'Repeat',Memory:'Brain',Skills:'WandSparkles',Apps:'LayoutGrid'}
const footTools={Usage:'Gauge','Agent settings':'SlidersHorizontal'}
const glyphs={...topTools,...lowerTools,...footTools}
let checkSequence=0
const dynamicPanels=new Set(['Side chat','Computer','Drafts','Memory','Skills','Apps','Files','Schedules','Usage'])
// On narrow windows the tool panel overlays chat. Keep covered controls
// out of keyboard navigation, including when resizing an open panel.
function syncOverlay(){
  const panes=$('.chat>.panes')
  if(!panes)return
  const panel=$('.chat>.panel')
  const overlay=!!panel && getComputedStyle(panel).position==='absolute'
  if(overlay && panes.contains(document.activeElement)){
    $('.tool-rail .active')?.focus()
  }
  panes.inert=overlay
}
afterDraw(syncOverlay)
window.addEventListener('resize',syncOverlay)
document.addEventListener('click',e=>{
  // Click the portion of the chat still visible beside a narrow panel.
  if(e.target.matches('.chat:has(>.panes[inert])'))openPanel('')
})
function toolButtons(list){
  return Object.keys(list).map(label=>ib(glyphs[label],label,'panel',label,'tool'+selected(s.rail===label),20,
    `aria-pressed="${s.rail===label}"`)).join('')
}
export function rail(target,thread) {
  const a=targetAgent(target)
  if (!a || !thread) return ''
  const key=s.rail==='Browser'?'browserWidth':'panelWidth'
  const body=s.rail?`<aside class="panel ${s.rail==='Browser'?'browser-panel':''}" aria-label="${s.rail}" style="--width:${s.ws.member[key]}px">
    <div class="resize-panel" data-focus="resize-${key}" data-resize="${key}" tabindex="0" role="separator" aria-label="Resize panel" aria-orientation="vertical" aria-valuemin="280" aria-valuemax="1200" aria-valuenow="${s.ws.member[key]}"></div>
    <div class="panel-heading">${s.rail==='Browser'?button(icon('ChevronLeft',14)+'Back to chat'+(all('job').some(j=>j.thread===thread.id && needsAction(j))?' ('+all('job').filter(j=>j.thread===thread.id && needsAction(j)).length+')':''),'panel','','back-chat quiet'):''}<h3>${s.rail}</h3>${ib('X','Close panel','panel','')}</div>
    <div data-panel-target="${h(target.id)}" data-panel-thread="${h(thread.id)}" class="panel-body" data-scroll="panel-${s.rail}-${s.pane||''}">${panelBody(target,thread,a)}</div></aside>`:''
  return body+`<nav class="tool-rail" data-scroll="tool-rail" aria-label="Agent tools">
    ${button(face(a,18),'panel','Agent','tool'+selected(s.rail==='Agent'),`data-tip="Agent" aria-label="Agent" aria-pressed="${s.rail==='Agent'}"`)}
    <hr>${toolButtons(topTools)}<hr>${toolButtons(lowerTools)}
    <div class="fill"></div>${toolButtons(footTools)}</nav>`
}
export function openPanel(panel,sub=null,loading=false) {
  const previous=s.rail
  const fromPanel=document.activeElement.closest('.panel')
  if(panel) s.previousPanel=panel
  s.rail=panel
  s.pane=sub
  s.panelCheck=loading?{loading:true}:null
  checkSequence++
  draw()
  if(panel===previous)return
  // Animate only the actual switch. Refreshing jobs also rebuilds the rail.
  $('.panel')?.classList.add('entering')
  const tool=$('.tool-rail [data-key="'+(panel||previous)+'"]')
  if(fromPanel)tool?.focus({preventScroll:true})
  tool?.scrollIntoView({block:'nearest'})
}
async function inspectPanel(panel){
  const check=dynamicPanels.has(panel)
  openPanel(panel,null,check)
  if(!check)return
  const sequence=checkSequence, wid=s.ws.id, id=s.id
  const stillOpen=()=>sequence===checkSequence && s.ws?.id===wid && s.id===id && s.rail===panel
  try {
    const info=await api(path()+'/revision?panel='+encodeURIComponent(panel))
    if(!stillOpen())return
    if(s.ws.revision!==info.workspace || info.user!==s.session.user.revision)await refresh(true)
    if(stillOpen())s.panelCheck=null
  } catch (error) {
    if(stillOpen())s.panelCheck={error:error.message}
  }
  if(!stillOpen())return
  // The content has arrived. Preserve the separator, animation, scroll owner
  // and any in-progress interaction elsewhere in the workspace.
  const body=$('.panel-body[data-panel-target]')
  if(!body)return
  const target=get(body.dataset.panelTarget), thread=get(body.dataset.panelThread)
  const agent=target && targetAgent(target)
  if(!agent || !thread)return draw()
  const focused=body.contains(document.activeElement)
  body.innerHTML=panelBody(target,thread,agent)
  syncComposers(body)
  for(const log of $$('[data-bottom]',body))log.scrollTop=log.scrollHeight
  if(focused)($('button:not(:disabled)',body)||$('.panel-heading button',body.parentElement))?.focus({preventScroll:true})
}
on('panel',panel=>inspectPanel(s.rail===panel?'':panel))
on('retry-panel',()=>inspectPanel(s.rail))
on('toggle-panel',()=>inspectPanel(s.rail?'':s.previousPanel))
on('subpanel',key=>{
  const prior=s.pane
  openPanel(s.rail,key||null)
  const backButton=$('.panel-back')
  if(backButton)backButton.focus()
  else $$('.panel [data-cmd="subpanel"]').find(el=>el.dataset.key===(key||prior))?.focus()
})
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
  if(s.panelCheck?.loading)return panelLoading(s.rail)+
    (s.rail==='Schedules'?add('New schedule','schedule-prefill',t.id):'')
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
    case 'Browser': return browser(target)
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
      return draftRail(a,room,files)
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
    case 'Apps': return toolRail(t,a)||empty('LayoutGrid','No apps yet','Connect an app and '+a.name+' can work in it.')+
      add('Connect an app','go','marketplace/apps')+'<p class="small-copy muted">No connected apps or permissions. Review availability in Marketplace.</p>'
    case 'Schedules': {
      const schedules=items('schedule')
      return (schedules.length?schedules.map(scheduleRow).join(''):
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
  if(thread.workspace!==s.ws?.id)return
  if(s.extra.includes(id))return showThread(thread)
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
  signalDraft(parent)
  if(s.extra.includes(get(parent).target))return showThread(get(parent))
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
    '<hr>'+row('MessageCircle','Back to main chat','back-main',t.target),{align:'end'})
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
document.addEventListener('keydown',e=>{
  if(e.key==='Escape' && s.rail && !e.defaultPrevented && !$('#dialog[open]') && !s.float && !s.notch) {
    const prior=s.rail
    openPanel('')
    $('.tool-rail [aria-label="'+prior+'"]')?.focus()
  }
})
