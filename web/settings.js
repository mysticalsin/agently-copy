import {api,download} from './api.js'
import {s,lead,get,all,agents,action,refresh,draw,afterDraw,preference,path,mine} from './state.js'
import {working,frame,settingsMap,accents,appIcons} from './shell.js'
import {supported as canDetach} from './companion.js'
import {pins} from './dock.js'
import {icon,face,mark} from './icons.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,dismiss,field,area,footer,date,clock,checked,disabled,rev,guard,toast,selected,empty,confirmAction,select,checkbox,searchField,choices} from './ui.js'
import {block,setting,open,toggle,range,selectPref,choicesPref,change,imageInput,muted} from './settings-ui.js'
import {workspaceSettings} from './people.js'
import {plans,connected,connections,billing} from './connections.js'

const settingIcons={profile:'UserRound',appearance:'Palette',notifications:'Bell',devices:'Monitor',privacy:'Shield',linus:'Mic',notch:'Monitor',plans:'Sparkles',run:'SlidersHorizontal',connected:'Plug',dock:'Laptop',workspace:'Building2',billing:'CreditCard',connections:'Plug'}
const description={
  profile:'Your details on this computer.',
  appearance:'How Agently looks to you, wherever you sign in.',
  notifications:'When Agently tells you something, and where. Agents keep working whatever you pick.',
  devices:'How your device starts, stays awake and updates.',
  privacy:'What your agents may do without asking, and your data.',
  linus:'Your chief of staff, voice and shortcuts.',
  notch:'Linus at the top of your screen, what it shows, on which displays, and how big.',
  plans:'What your agents think with. Available plans, keys and local models.',
  run:'Defaults for new agents, how many work at once, and how chats behave.',
  connected:'Other companies’ agents and your own AI apps. They only read and post where you add them.',
  dock:'Your agents along the edge of the screen, one click away.',
  workspace:'Manage this workspace, teams and people.',
  billing:'Plans, usage, credits and invoices.',
  connections:'The apps your agents work in, and the AI tools that read your Brain.'
}
const hints={
  profile:'name timezone account photo title', appearance:'look graphite harbor umber dusk light colour accent text icon language size',
  notifications:'sounds quiet pause banner count', devices:'permissions storage accessibility microphone screen recording startup update',
  privacy:'cookies analytics export browser delete account', notch:'width height cards feedback', linus:'voice chief',
  plans:'api key claude codex opencode ollama google grok', run:'concurrency thinking effort chat enter steps links schedules calendar models',
  dock:'edge pins strip reply above', connected:'outside access code AI', workspace:'invite roles team people member admin delete logo',
  billing:'invoice plan payments',connections:'mcp custom server import tools brain apps'
}
function sidebar(id) {
  return `<div class="settings-menu" data-scroll="settings-menu">
    <label class="search-field">${icon('Search',16)}<input type="search" aria-label="Search settings" placeholder="Search settings" data-focus="settings-search" value="${h(s.filters.settingQuery)}"><kbd>/</kbd></label>
    ${Object.entries(settingsMap).map(([group,items])=>`<section><small>${group}</small>${Object.entries(items).map(([key,label])=>
       button(icon(settingIcons[key],16)+h(label),'go','settings/'+key,'setting-link'+selected(key===id),`data-search="${h((label+' '+hints[key]).toLowerCase())}" ${key===id?'aria-current="page"':''}`)).join('')}</section>`).join('')}
    <p class="muted" hidden>No matching settings.</p></div>`
}
function filter(text){
  const needle=text.trim().toLowerCase()
  s.filters.settingQuery=text
  for(const btn of $$('.setting-link'))btn.hidden=!btn.dataset.search.includes(needle)
  for(const group of $$('.settings-menu section'))group.hidden=!$('.setting-link:not([hidden])',group)
  $('.settings-menu p').hidden=!!$('.setting-link:not([hidden])')
}
document.addEventListener('input',e=>{if(e.target.dataset.focus==='settings-search')filter(e.target.value)})
document.addEventListener('keydown',e=>{
  if(s.page!=='settings'||$('#dialog[open]'))return
  if(e.key==='/' && !e.target.matches('input,textarea,select')){e.preventDefault();$('.settings-menu input').focus()}
  if(e.target.dataset.focus==='settings-search' && e.key==='Enter'){
    e.preventDefault()
    $('.setting-link:not([hidden])')?.click()
  }
})
afterDraw(()=>{if($('.settings-menu'))filter(s.filters.settingQuery||'')})
function appearance(){
  const p=s.ws.personal
  const looks=[['Graphite','Neutral greys','#101010','#1a1a1a','#cecece'],['Harbor','Cool slate','#0e131a','#171b23','#c7cedb'],['Umber','Warm greys','#14110e','#1c1815','#d2c9bc'],['Dusk','Violet dark','#100f16','#1b1821','#cec8d8'],['Light','Soft whites','#ebeae9','#fafaf9','#353535']]
  const themes=looks.map(([name,subtitle,bg,paper,ink])=>button(`<span class="preview-look" style="--paper:${paper};--frame:${bg};--ink:${ink};--sample:${appIcons[name]||'#333'}"><i></i><i></i><i></i><i></i></span><span>${name}</span><small>${subtitle}</small>`,
    'setting','personal|look|'+name,'look'+selected(p.look===name),`aria-label="${name}" aria-pressed="${name===p.look}"`)).join('')
  const colors=Object.entries(accents).map(([name,color])=>button(`<i style="background:${color}"></i>`,'setting','personal|accent|'+name,'accent-swatch'+selected(p.accent===name),`aria-label="${name} accent" aria-pressed="${p.accent===name}"`)).join('')
  const icons=Object.entries(appIcons).map(([name,color])=>button(mark(35),'setting','personal|icon|'+name,'icon-swatch'+selected(p.icon===name),`aria-label="${name} app icon" aria-pressed="${p.icon===name}" style="--icon-bg:${color};--icon-fg:${name==='Graphite'?'white':'#111'}"`)).join('')
  return block('Look',`<div class="look-row">${themes}</div>`,'','','looks')+
    block('Colour and text',
      setting('Accent','Switches that are on, focus, and what’s live.',`<div class="swatches">${colors}</div>`)+
      setting('App icon','In the local app while it runs.',`<div class="swatches">${icons}</div>`,'app-icon-row')+
      setting('Agent colours','Each agent in its own colour, or tinted to the Look.',choicesPref('tinted','Agent colours',[[false,'Their own'],[true,'Tinted']]))+
      setting('Text size','Text and spacing across the app.',choicesPref('scale','Text size',[[90,'Smaller'],[100,'Default'],[110,'Larger'],[125,'Largest']]))+
      setting('Language','Menus, buttons and what Agently writes to you.',button('Automatic · English '+icon('ChevronDown',12),'language','','btn'),'last')+
      '<div class="type-sample">Ledger prepared 4 reminders this morning. Example Co. paid $1,200 at 9:30 AM.</div>','','','colours')
}
on('language',(_,el)=>menu(el,row('Check','Automatic · English','language-info'),{align:'end'}))
on('language-info',()=>toast('English is the only installed interface language.'))
function profile(){
  const p=s.ws.personal
  const name=p.name
  return block('About you',
    setting('Photo','PNG, JPEG or WebP up to 215 KB.',`<div class="flex">${p.photo?`<img class="avatar" src="${h(p.photo)}" alt="">${ib('Trash2','Remove photo','setting','personal|photo|')}`:''}${button('Choose photo','photo','','btn')}</div>`)+
    setting('Name',name,open('Edit','profile-form'))+setting('What to call you',p.nickname||'Use your first name',open('Edit','profile-form'))+
    setting('Role',p.title||'Add a title',open('Edit','profile-form'))+setting('Time zone',p.zone,open('Edit','profile-form')))+
    block('Account',setting('Local identity',s.ws.actor,muted('Set by the server'))+
      setting('Access','Only the current host identity can use this local session.',open('Privacy','go','settings/privacy',true)))+
    block('Shortcuts',setting('Keyboard shortcuts','Get around without a mouse.',open('View','shortcuts')))
}
on('photo',()=>imageInput('photo'))
on('profile-form',()=>{
  const p=s.ws.personal
  dialog('Edit profile',field('name','Name',p.name,'required maxlength="80"')+
    field('nickname','What to call you',p.nickname,'maxlength="60"')+field('title','Role',p.title,'maxlength="80"')+
    select('zone','Time zone',['Automatic','UTC',...(Intl.supportedValuesOf?.('timeZone')||[])],p.zone)+footer(),{
      submit:values=>change('personal',values)
    })
})
function dockSettings(){
  const p=s.ws.personal
  const list=pins()
  return block('Position',
    setting('Show the agent dock','',toggle('dock','Show the agent dock'))+
    setting('Position',s.detached?'In a Picture-in-Picture window.':'Inside the app window.',
      p.dock&&canDetach?(s.detached?open('In the app window','attach-dock'):open('Above other apps','detach')):muted(p.dock?'Picture-in-Picture unavailable':'Dock off'))+
    setting('Display','',muted(s.detached?'Move the floating window to a display.':'With the Agently window'))+
    setting('Screen edge','',choicesPref('edge','Screen edge',['Left','Right']))+
    setting('Dock size','60 to 160%',range('dockSize','Dock size',60,160,5))+
    setting('Position on edge','You can also drag the dock.',range('dockY','Position on edge',0,100))+
    setting('Hide when not in use','Move the pointer to the edge to show it.',toggle('hideDock','Hide when not in use'))+
    setting('Show a strip at the edge','',toggle('strip','Show a strip at the edge'))+
    setting('Mark new replies','',toggle('dots','Mark new replies'))+
    setting('Show agents with new messages','',toggle('transient','Show agents with new messages')))+
    block('Agents on the dock',`<div class="setting-row">${face(lead(),28)}<div class="fill"><h4>Linus</h4><p>Always first</p></div>${muted('Pinned')}</div>`+
      (list.length?list.map((key,i)=>`<div class="setting-row">${face(get(key),26)}<div class="fill">${h(get(key).name)}</div>
        ${ib('ArrowUp','Move up','dock-up',key,'',16,disabled(!i))}${ib('ArrowDown','Move down','dock-down',key,'',16,disabled(i===list.length-1))}
        ${ib('PinOff','Remove from dock','dock-pin',key)}</div>`).join(''):setting('No other agents yet','Press + on the dock to add one.')),'each workspace has its own',ib('Plus','Add an agent to dock','dock-add'))
}
function notchSettings(){
  const p=s.ws.personal
  const preview=`<div class="notch-previews">${['A Mac with a notch','A Mac without one'].map((text,i)=>`<div><span class="screen"><span class="capsule" style="width:${p.notchWidth}%;height:${22*p.notchHeight/100}px;border-radius:${i?'20px':'0 0 9px 9px'}">${face(lead(),14)}${icon('Ellipsis',16)}</span></span><small>${text}</small></div>`).join('')}</div>`
  return block('Notch',setting('Show the notch','Within this window. Hover or use Option-Space.',toggle('notch','Show the notch'))+preview+
    setting('Width','',range('notchWidth','Width',80,130,5))+setting('Height','',range('notchHeight','Height',100,125,5))+
    setting('Reset size','',open('Reset','reset-notch')))+
    block('Behaviour',setting('Live in the notch','Show work in progress.',toggle('live','Live in the notch'))+
      setting('Show answers as cards','Include recent results and waiting questions.',toggle('cards','Show answers as cards'))+
      setting('At rest','When nothing is running.',choicesPref('rest','At rest',['Agently','Linus']))+
      setting('Haptic feedback','Requires a Mac trackpad and a native host.',muted('Unavailable')))+
    block('Cards',setting('Activity','Open to review current local work.',open('Preview','notch-preview')))
}
on('reset-notch',()=>change('personal',{notchWidth:100,notchHeight:100}))
on('notch-preview',async()=>{
  if(!s.ws.personal.notch)await preference('personal',{notch:true})
  s.notch=true
  draw()
})

function runDefaults(){
  const w=s.ws.workspace, admin=s.ws.admin
  return block('Every new agent',
    setting('Thinks with','Existing agents keep their model.',admin?selectPref('model','Thinks with',s.session.capabilities.models,'workspace'):muted(w.model))+
    setting('Works','Where new agents run.',muted('Local'))+
    setting('Effort','High considers more passages and allows longer model replies.',admin?choicesPref('effort','Effort',['Auto','Low','Medium','High'],'workspace'):muted(w.effort)),
    'agents you have keep theirs')+
    block('How many at once',setting('In Agently’s cloud','No cloud runner is connected.',muted('Disconnected'))+
      setting('On this computer','More wait in the queue, up to 20 per person.',admin?selectPref('parallel','Concurrent local jobs',[1,2,3],'workspace'):muted(w.parallel)))+
    block('In chats',setting('Send with','Shift-Return starts a new line.',choicesPref('send','Send with',[['Enter','Enter'],['Mod+Enter','⌘ Enter']]))+
      setting('Show steps','Open each answer’s steps by default.',toggle('steps','Show steps'))+
      setting('Open links in','Only public addresses you choose.',choicesPref('links','Open links in',['Agently','Your browser'])))+
    block('Schedules',setting('In your calendar','Download a read-only copy of the next 60 days.',
      `<a class="btn" href="/api/${path()}/schedules.ics" download>Export .ics</a>`))
}
function notificationSettings(){
  const p=s.ws.personal, overrides=s.ws.member.notifyAgents
  const paused=p.pause>Date.now()
  const levels=['Everything','Needs you','Nothing']
  return block('Pause notifications',
    setting('Pause notifications','Work continues while notifications are paused.',button((paused?'Until '+clock(p.pause):'Not paused')+icon('ChevronDown',12),'pause','','btn'))+
    setting('The notch','Cards and display preferences.',open('Open','go','settings/notch',true)))+
    block('Outside the notch',
      setting('Mac banners','Use in-app notices on this computer.',muted('System banners unavailable'))+
      setting('Say what it’s about','Include a preview in an in-app notification.',toggle('detailed','Say what it’s about'))+
      setting('Quiet hours','Keep the activity count visible.',selectPref('quiet','Quiet hours',[['Off','Off'],['22-08','10 pm to 8 am'],['19-09','7 pm to 9 am'],['Custom','Custom']]))+
      (p.quiet==='Custom'?setting('Start and end','Local time.',`<div class="flex">${['quietStart','quietEnd'].map(k=>`<input type="time" value="${p[k]}" aria-label="${k==='quietStart'?'Start':'End'}" data-preference="personal|${k}">`).join('')}</div>`):'')+
      setting('Count on the app title','How many things need you.',toggle('count','Show count')))+
    block('From your agents',setting('Every agent','Unless you pick otherwise for one below.',choicesPref('notify','Every agent',levels))+
      Object.keys(overrides).filter(k=>get(k)).map(id=>setting(get(id).name,'',`<div class="flex"><select aria-label="Notifications for ${h(get(id).name)}" data-notify="${id}">${choices(levels,overrides[id])}</select>${ib('X','Remove override','drop-notify',id)}</div>`)).join('')+
      setting('Pick for another agent','',open('Pick','pick-notify')))+
    block('Sounds',setting('When an agent finishes','Use Play to hear the selected sound.',`<div class="flex">${button('Play','play','','quiet')}${selectPref('finishSound','Finish sound',['Off','Soft','Bright'])}</div>`)+
      setting('When you send or approve','A short sound when a request goes through.',toggle('sentSound','When you send or approve')))
}
on('pause',(_,el)=>menu(el,[['Resume',0],['For 30 minutes',30],['For 1 hour',60],['For 8 hours',480],['For a day',1440]].map(([label,n])=>row('',label,'setting','personal|pause|'+(n?Date.now()+60000*n:0))).join(''),{align:'end'}))
on('pick-notify',(_,el)=>menu(el,agents().map(a=>row('Bot',a.name,'add-notify',a.id)).join(''),{align:'end'}))
function override(id,level){
  const notifyAgents={...s.ws.member.notifyAgents}
  if(level)notifyAgents[id]=level
  else delete notifyAgents[id]
  return preference('member',{notifyAgents})
}
on('drop-notify',id=>override(id,null))
on('add-notify',id=>override(id,s.ws.personal.notify))
document.addEventListener('change',guard(e=>{if(e.target.dataset.notify) return override(e.target.dataset.notify,e.target.value)}))
function chime(kind){
  if(!kind||kind==='Off'||!window.AudioContext)return
  const context=new AudioContext(), wave=context.createOscillator(), volume=context.createGain()
  wave.frequency.value=kind==='Bright'?880:520
  volume.gain.setValueAtTime(.035,context.currentTime)
  volume.gain.exponentialRampToValueAtTime(.0001,context.currentTime+.32)
  wave.connect(volume).connect(context.destination)
  wave.start()
  wave.stop(context.currentTime+.33)
  wave.onended=()=>context.close()
}
on('play',()=>chime(s.ws.personal.finishSound))
document.addEventListener('sent',()=>{if(s.ws.personal.sentSound)chime('Soft')})
function mutedNow(p){
  if(p.pause>Date.now()) return true
  if(p.quiet==='Off')return false
  const [from,to]=p.quiet==='Custom'?[p.quietStart,p.quietEnd]:p.quiet.split('-').map(h=>h+':00')
  const time=new Date().toTimeString().slice(0,5)
  return from>to?(time>=from||time<to):(time>=from&&time<to)
}
document.addEventListener('job-state',event=>{
  const job=event.detail, p=s.ws.personal
  const level=s.ws.member.notifyAgents[job.agent]||p.notify
  if(mutedNow(p)||level==='Nothing'||!mine(job))return
  if(['waiting','failed'].includes(job.status)||level==='Everything'&&job.status==='completed'){
    toast(job.agentName+' · '+(job.wait||job.status)+(p.detailed?' · '+job.prompt.slice(0,64):''))
    if(job.ended)chime(p.finishSound)
  }
})
afterDraw(()=>{
  if(!s.ws)return
  const n=all('job').filter(j=>j.status==='waiting').length
  document.title=(s.ws.personal.count&&n?'('+n+') ':'')+s.ws.name+' · Agently Local'
})
function privacy(){
  const policies=agents().filter(a=>a.permission==='Just do it'&&mine(a))
  return block('Always allowed',
    (policies.length?policies.map(a=>setting(a.name,'Private local writes',open('Ask me first','agent-permission',a.id+'|Ask me first'))).join(''):
      setting('Nothing yet','No automatic local saves enabled. This build has no standing connected-app grants.')))+
    block('Agent browsers',agents().map(a=>setting(a.name,'No website cookies are kept.',open('Clear history','browser-clear',a.id))).join(''))+
    block('Your data',setting('Export data','Download your records from this workspace as JSON. Download original binaries separately from Artifacts.',open('Export','export-data'))+
      setting('Analytics cookies','No tracking cookies in this build.',muted('Off'))+setting('Usage analytics','Nothing sent to an analytics provider.',muted('Off')))+
    block('Danger zone',setting('Delete your account','There is no external account. Owners can remove a local workspace from its settings.',open('Workspace','go','settings/workspace',true)))
}
on('export-data',async()=>download('workspace.json',JSON.stringify(await api(path()+'/export'),null,2),'application/json'))
function devices(){
  const items=all('artifact').filter(mine)
  const size=items.reduce((sum,item)=>sum+item.size,0)
  return block('This computer',setting('Open when you log in','Requires a native app.',muted('Unavailable'))+
    setting('Keep this computer awake','The server cannot override sleep.',muted('Off'))+
    setting('Ask before quitting','Warn before leaving this page while jobs are active.',toggle('quitWarning','Ask before quitting')))+
    block('Permissions',['Accessibility','Microphone','Screen Recording','Use files outside uploads','System notifications'].map(key=>setting(key,'',muted('No app access'))).join('')+
      setting('Local service','Check the connection to the local workspace.',open('Check again','check-service')))+
    block('Updates',setting('Local build','Update manually from the Git project.',muted('No automatic downloads')))+
    block('Storage on this computer',setting('Your files',items.length+' items · '+(size/1000000).toFixed(2)+' MB',open('Open','go','artifacts',true)))+
    block('Your phone',setting('Pair a device','Requires a connected service.',muted('Unavailable')))+
    block('Signed in on',setting('This computer',s.ws.actor,muted('Local only')))
}
on('check-service',async()=>{await refresh(true);toast('Local server reachable')})
window.addEventListener('beforeunload',e=>{
  if(s.ws?.personal.quitWarning && working().some(mine)){e.preventDefault();e.returnValue=true}
})
function linus(){
  return block('Linus',setting('Chief of staff','Your personal lead for this workspace.',open('Open','agent',lead().id,true))+
    setting('How Linus works','Instructions, rules, effort and permissions.',open('Edit','agent-edit',lead().id))+
    setting('Hey Linus','Voice and system-wide listening require a Mac integration.',muted('Unavailable')))+
    block('Quick access',setting('At the edge of your screen','Keep Linus in reach.',open('Agent dock','go','settings/dock',true))+
      setting('Work and decisions','See activity in the notch.',open('Notch','go','settings/notch',true)))
}
const pages={profile,appearance,notifications:notificationSettings,privacy,run:runDefaults,devices,linus,notch:notchSettings,dock:dockSettings,workspace:workspaceSettings,plans,connected,connections,billing}
export function settingsPage(){
  const id=Object.hasOwn(pages,s.id)?s.id:'profile'
  const title=Object.values(settingsMap).find(group=>group[id])[id]
  const content=pages[id]()
  const matches=[...content.matchAll(/<div class="block-title"><h3>(.*?)<\/h3>/g)]
  const anchors=matches.length>=4?`<div class="flex wrap jump">${matches.map(([_,heading],i)=>button(heading,'jump',i,'quiet')).join('')}</div>`:''
  return frame(sidebar(id),`<div class="setting-scroll" data-scroll="settings-${id}"><article class="settings-page">
    <header><h1>${title}</h1><p>${h(description[id])}</p>${anchors}</header>${content}</article></div>`,'settings')
}
on('jump',index=>$$('.setting-block')[index]?.scrollIntoView({behavior:'smooth',block:'start'}))
