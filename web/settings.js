import {registerSettings} from './settings-search.js'
import './account-removal.js'
import {exportSetting} from './export-data.js'
import {s,lead,get,all,agents,path,mine} from './state.js'
import {working,frame,settingsMap,accents,appIcons} from './shell.js'
import {supported as canDetach} from './companion.js'
import {pins} from './dock.js'
import {icon,face,mark} from './icons.js'
import {$,on,h,ib,button,menu,row,dialog,field,footer,disabled,toast,selected,select} from './ui.js'
import {block,setting,open,toggle,inactiveSwitch,range,selectPref,choicesPref,change,imageInput,muted} from './settings-ui.js'
import {workspaceSettings} from './people.js'
import {plans} from './providers.js'
import {connected,connections,billing} from './connections.js'

import {browserData} from './reader.js'
import {devices} from './devices.js'
import {notificationSettings} from './notifications.js'
import {activityBlock} from './activity.js'
import {shortcutSettings} from './shortcuts.js'
import {notchSettings} from './notch.js'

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
  dock:'Your agents along the edge of the screen, one click away, with a floating chat.',
  workspace:'Manage this workspace, teams and people.',
  billing:'Plans, usage, credits and invoices.',
  connections:'The apps your agents work in, and the AI tools that read your Brain.'
}
const hints={
  profile:'name timezone account photo title sign out tokens streak active days keyboard shortcuts', appearance:'look graphite harbor umber dusk light colour accent text icon language size',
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
    <div class="setting-results" hidden></div></div>`
}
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
    activityBlock()+
    block('Account',setting('Local identity',s.ws.actor,muted('Set by the server'))+
      setting('Access','Only the current host identity can use this local session.',open('Privacy','go','settings/privacy',true))+
      setting('Sign out','End this session on the local server.',open('Sign out','end-here')))+
    shortcutSettings()
}
on('photo',()=>imageInput('photo'))
on('profile-form',()=>{
  const p=s.ws.personal
  dialog('Edit profile',field('name','Name',p.name,'required maxlength="80"')+
    field('nickname','What to call you',p.nickname,'maxlength="60"')+field('title','Role',p.title,'maxlength="80"')+
    select('zone','Time zone',['Automatic','UTC',...(Intl.supportedValuesOf?.('timeZone')||[])],p.zone)+footer(),{
      submit:values=>change('personal',values,Object.fromEntries(Object.keys(values).map(key=>[key,p[key]])))
    })
})
function dockSettings(){
  const p=s.ws.personal
  const list=pins()
  const sizes=Array.from({length:21},(_,i)=>60+5*i)
  if(!sizes.includes(p.dockSize))sizes.push(p.dockSize)
  const position=p.dock&&canDetach?
    button((s.detached?'In the app window':'Above other apps')+icon('SquareArrowOutUpRight',14),s.detached?'attach-dock':'detach','','btn'):
    muted(p.dock?'Picture-in-Picture unavailable':'Dock off')
  return block('',
    setting('Show the agent dock','',toggle('dock','Show the agent dock'))+
    setting('Position','',position)+
    setting('Display','The dock stays in the app window. A floating chat can move to another display.',muted(s.detached?'Floating chat open':'With the Agently window'))+
    setting('Screen edge','',choicesPref('edge','Screen edge',['Left','Right']))+
    setting('Dock size','60 to 160%',selectPref('dockSize','Dock size',sizes.sort((a,b)=>a-b).map(v=>[v,v+'%'])))+
    setting('Hide when not in use','Move the pointer to the edge to show it.',toggle('hideDock','Hide when not in use'))+
    setting('Show a strip at the edge','It warms while an agent waits for you.',p.hideDock?toggle('strip','Show a strip at the edge'):
      '<button type="button" role="switch" aria-label="Show a strip at the edge" aria-checked="false" class="switch" disabled><i></i></button>',p.hideDock?'':'dimmed')+
    setting('Mark new replies','',toggle('dots','Mark new replies'))+
    setting('Show agents with new messages','',toggle('transient','Show agents with new messages')),'','','dock-controls')+
    block('Agents on the dock',`<div class="setting-row">${face(lead(),16)}<div class="fill"><h4>Linus</h4><p>Always first</p></div>${muted('Pinned')}</div>`+
      (list.length?list.map((key,i)=>`<div class="setting-row">${face(get(key),26)}<div class="fill">${h(get(key).name)}</div>
        ${ib('ArrowUp','Move up','dock-up',key,'',16,disabled(!i))}${ib('ArrowDown','Move down','dock-down',key,'',16,disabled(i===list.length-1))}
        ${ib('PinOff','Remove from dock','dock-pin',key)}</div>`).join(''):setting('No other agents yet','Press + on the dock to add one.')),'each workspace has its own',ib('Plus','Add an agent to dock','dock-add'))+
    block('Position on edge',setting('Vertical position','Drag the dock or adjust with the arrow keys.',range('dockY','Position on edge',0,100)))
}
function runDefaults(){
  const w=s.ws.workspace, admin=s.ws.admin
  return block('Every new agent',
    setting('Thinks with','New agents start with this model. Change it for an individual agent in its own settings, or choose one just for a chat.',admin?selectPref('model','Thinks with',s.session.capabilities.models,'workspace'):muted(w.model))+
    setting('Works','New agents start on this computer. Hosted and Mac runners are unavailable.',muted('Local'))+
    setting('Effort','Auto uses the default limit. High considers more passages and allows longer local model replies.',admin?choicesPref('effort','Effort',['Auto','Low','Medium','High'],'workspace'):muted(w.effort)),
    'agents you have keep theirs')+
    block('How many at once',setting('In Agently’s cloud','No cloud runner is connected. Cloud run limits and controls require a hosted account.',muted('Disconnected'))+
      setting('On this computer','Three local tasks per person across the workspaces on this server.',muted('3'))+
      (w.parallel<3?setting('Earlier workspace limit','This workspace uses at most '+w.parallel+' of those slots.',
        admin?button('Restore default','pref','workspace|parallel|3','btn'):muted(w.parallel)):''),
      '','','','Chats, schedules and work cards share these slots. Each local chat answers one message at a time. The oldest ready task starts when a slot opens.')+
    block('In chats',setting('Send with',s.ws.personal.send==='Enter'?'Shift-Return starts a new line.':'Return starts a new line.',choicesPref('send','Send with',[['Enter','Enter','↵'],['Mod+Enter','⌘ Enter','⌘↵']]))+
      setting('Show steps','Open each answer’s steps by default.',toggle('steps','Show steps'))+
      setting('Open links in','The agent’s reader beside the chat, or your browser.',choicesPref('links','Open links in',['Agently','Your browser'])))+
    block('Schedules',setting('In your calendar','Download a read-only copy of the next 60 days.',
      `<a class="quiet" href="/api/${path()}/schedules.ics" download>Export .ics</a>`,'','Clock3'))
}
function browserSettings(){
  return [...agents(),...all('room')].map(item=>{
    const used=browserData(item.id)
    if(!item.lead&&!used)return ''
    const prefix=item.kind==='room'?'Room · ':''
    const status=used?.count?`${used.count} ${used.count===1?'page':'pages'} · ${used.hosts.join(', ')}`:'No cookies kept'
    return setting(item.name,prefix+status,
      button('Clear history','browser-clear',item.id,'quiet',disabled(!used?.canClear)),'','Globe')
  }).join('')
}
function privacy(){
  const policies=agents().filter(a=>a.permission==='Just do it'&&mine(a))
  return block('Always allowed',
    (policies.length?policies.map(a=>setting(a.name,'Private local writes',open('Ask me first','agent-permission',a.id+'|Ask me first'))).join(''):
      setting('Nothing yet','No automatic local saves are enabled. Review each proposal to save a page, a file, a draft or a suggested memory. If you allow automatic saves for a private agent, you can return to Ask me first here. Local permission changes affect future runs. Connected tools require a separate review for each call. Website checks follow the settings you choose.')),
    'local writes in private chats')+
    block('Agent browsers',browserSettings(),'each agent and room has separate history here, with no sign-ins')+
    block('Your data',exportSetting()+
      setting('Analytics cookies','No tracking cookies in this build.',inactiveSwitch('Analytics cookies'))+
      setting('Usage analytics','No analytics service is connected. Local records and the activity visible in your workspace stay on this server.',inactiveSwitch('Usage analytics')))+
    block('Danger zone',setting('Delete your account','Delete this local account, its private work and workspaces where you’re the only member.',button('Delete account…','delete-account','','quiet danger')))
}
window.addEventListener('beforeunload',e=>{
  if(!s.closed && s.ws?.personal.quitWarning && working().some(mine)){e.preventDefault();e.returnValue=true}
})
function linus(){
  return block('Linus',setting('Chief of staff','Your personal lead for this workspace.',open('Open','agent',lead().id,true))+
    setting('How Linus works','Instructions, rules, effort and permissions.',open('Edit','agent-edit',lead().id))+
    setting('Hey Linus','Voice and system-wide listening require a Mac integration.',muted('Unavailable')))+
    block('Quick access',setting('At the edge of your screen','Keep Linus in reach.',open('Agent dock','go','settings/dock',true))+
      setting('Work and decisions','See activity in the notch.',open('Notch','go','settings/notch',true)))
}
const pages={profile,appearance,notifications:notificationSettings,privacy,run:runDefaults,devices,linus,notch:notchSettings,dock:dockSettings,workspace:workspaceSettings,plans,connected,connections,billing}
registerSettings(pages)
export function settingsPage(){
  const id=Object.hasOwn(pages,s.id)?s.id:'profile'
  const title=Object.values(settingsMap).find(group=>group[id])[id]
  const content=pages[id]()
  const matches=[...content.matchAll(/<section class="setting-block [^"]*">(?:<div class="block-title"><h3>(.*?)<\/h3>)?/g)]
  const anchors=(matches.length>=4 && id!=='notch') || ['connected','connections'].includes(id)?
    `<nav aria-label="Sections" class="flex jump"><strong class="jump-title" aria-hidden="true">${h(title)}</strong>${matches.map(([,heading],i)=>heading?button(heading,'jump',i,'quiet'):'').join('')}</nav>`:''
  const action=id==='connected'?button('Add an outside agent','outside-form','','primary'):
    id==='connections'?button('Add an app','go','marketplace/apps','primary'):''
  return frame(sidebar(id),`<div class="setting-scroll" data-scroll="settings-${id}"><article class="settings-page" data-section="${id}">
    <header><div class="line"><h1>${title}</h1>${action}</div><p>${h(description[id])}</p></header>${anchors}${content}</article></div>`,'settings')
}
