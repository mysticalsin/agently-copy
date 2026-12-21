import {reading,discoveryStatus} from './discovery.js'
import {atPosition} from './roster.js'
import {api,download} from './api.js'
import {s,action,all,runs,waiting,afterDraw,agents,lead,get,mainThread,navigate,switchWorkspace} from './state.js'
import {$,$$,dialog,dismiss,footer,h,button,ib,field,area,row,menu,guard,on,fire,searchField,selected,empty} from './ui.js'
import {icon,mark,face} from './icons.js'

export const accents={Default:'#f5f5f4',Iris:'#b4aaf9',Sky:'#98c1fa',Lagoon:'#88cae5',Orchid:'#d3a6ea',Rose:'#e7a9c1',Steel:'#b1bdd4'}
export const appIcons={Graphite:'#1f1f1e',Paper:'#f5f5f4',Harbor:'#a4c2ec',Umber:'#c3a483',Dusk:'#c0b7f2',Sage:'#99bea2'}
const nav=[['Bot','Agents'],['LayoutDashboard','Canvas'],['Brain','Brain'],['Shapes','Artifacts'],['Store','Marketplace']]
export const destinations=nav.map(([,name])=>name)
export const settingsMap={
  'You':{profile:'Profile',appearance:'Appearance',notifications:'Notifications',devices:'Devices',privacy:'Privacy'},
  'Agents':{linus:'Linus',notch:'Notch',plans:'Plans and keys',run:'How agents run',connected:'Connected agents',dock:'Agent dock'},
  'Workspace':{workspace:'Workspace',billing:'Billing',connections:'Connections'}
}
const defaultAccent={Graphite:'#f5f5f4',Dusk:'#c0b7f2',Light:'#242424',Harbor:'#a4c2ec',Umber:'#ece0d0'}
export function applyTheme(prefs) {
  const html=document.documentElement
  html.dataset.look=prefs.look
  html.dataset.tint=prefs.tinted
  const css=html.style
  css.setProperty('--scale',prefs.scale/100)
  css.setProperty('--accent',prefs.accent==='Default'?defaultAccent[prefs.look]:accents[prefs.accent])
  css.setProperty('--on-accent',prefs.look==='Light'&&prefs.accent==='Default'?'white':'#171717')
  css.setProperty('--dock-space',prefs.dock && !prefs.hideDock?56*prefs.dockSize/100+'px':'0px')
  css.setProperty('--notch-space',prefs.notch?33*prefs.notchHeight/100+'px':'0px')
  css.setProperty('--list',s.ws.member.listWidth+'px')
  css.setProperty('--icon-bg',appIcons[prefs.icon])
  css.setProperty('--icon-fg',prefs.icon==='Graphite'?'white':'#161616')
}
function profile() {
  const {photo,name}=s.ws.personal
  return photo?`<img class="avatar" alt="" src="${h(photo)}">`:`<span class="avatar">${h(name[0].toUpperCase())}</span>`
}
function workspaceButton() {
  const logo=s.ws.workspace.logo
  return button(`${logo?`<img src="${h(logo)}" class="logo" alt="">`:mark()}<span class="clip">${h(s.ws.name)}</span>${icon('ChevronDown',13)}`,'switcher','','workspace','aria-haspopup="menu"')
}
function top() {
  return `<header class="top">${workspaceButton()}${button(`${icon('Search',14)}<span>Search or ask Linus</span><kbd>⌘K</kbd>`,'search','','omni','aria-keyshortcuts="Meta+k Control+k"')}${s.offline?button(icon('WifiOff')+' Offline · Retry','retry','','btn danger'):''}</header>`
}
function navigation() {
  return `<nav class="nav-rail" aria-label="Main">
    ${nav.map(([glyph,name])=>{
      const key=name.toLowerCase()
      const chosen=s.page===key || (key==='artifacts'&&s.page==='pages') || (key==='agents' && s.page==='rooms')
      return ib(glyph,name,'go',key,selected(chosen),18,chosen?'aria-current="page"':'')
    }).join('')}
    <div class="fill"></div>
    ${ib('Bug','Report a bug','support','','',17)}
    ${ib('Settings','Settings','go','settings/profile',selected(s.page==='settings'),17)}
    ${button(profile(),'profile','','ib','aria-label="Your profile" data-tip="Your profile" aria-haspopup="menu"')}
  </nav>`
}
export function working() {
  return runs().filter(j=>['running','queued'].includes(j.status))
}
function statusBar() {
  const work=working(), wait=waiting(), count=work.length+Number(!!reading())
  return `<footer class="statusbar">${button(`<i class="dot ${count?'busy':''}"></i>${count} working`,'status','','quiet')}${wait.length?button(wait.length+' need you','go','canvas','quiet'):''}<span class="fill"></span>${s.detached?button('Return dock','attach-dock','','quiet'):''}</footer>`
}
export const frame=(list,main,cls='')=>`${list?`<aside class="side-list ${cls}-list">${list}</aside>`:''}<main class="frame ${cls}" tabindex="-1" id="page">${main}</main>`
export function shell(page,dock='') {
  const p=s.ws.personal
  applyTheme(p)
  return `<button class="skip" data-cmd="skip">Skip to content</button>${top()}<div class="work-area">${navigation()}${page}</div>${statusBar()}${dock}`
}
on('skip',()=>$('#page')?.focus())

export function welcome() {
  if (s.error) return `<div class="load">${empty('WifiOff','Couldn’t open the workspace',s.error,button('Retry','retry','','btn'))}</div>`
  if (s.busy || !s.session) return '<div class="load" role="status">Opening your workspace…</div>'
  return `<main class="welcome"><section>${face('orbit',56)}<h1>Welcome to Agently</h1>
    <p>Start with Linus in your own local workspace.</p>${button('Create a workspace','new-workspace','','primary')}
    ${s.session.invitations.length?button('View invitations','invites','','btn'):''}
    <small>This copy stores data on this computer.</small>
    ${s.session.user.prefs.setup?button('Delete account…','delete-account','','quiet'):''}</section></main>`
}
on('new-workspace',()=>{
  dialog('Create a workspace',`${field('name','Workspace name','My Workspace','required maxlength="80" autofocus')}<p class="dialog-hint">Your agents, conversations, files and Brain stay separate from other workspaces.</p>${footer('Create workspace')}`,{
    submit:async ({name})=>{
      const {id}=await api('workspaces',{name})
      await switchWorkspace(id)
    }
  })
})
on('switcher',async (_,el)=>{
  const session=await api('session')
  if (!el.isConnected) return
  s.session=session
  menu(el,`<small>Workspaces</small>${session.workspaces.map(w=>row('Building2',w.name,'workspace',w.id,w.id===s.ws.id?icon('Check'):'' )).join('')}<hr>
    ${row('Plus','New workspace','new-workspace')}${row('Mail','Invitations','invites','',String(session.invitations.length))}
    ${row('Settings','Workspace settings','go','settings/workspace')}`,{width:256})
})
on('invites',async ()=>{
  const {invitations}=await api('session')
  dialog('Invitations',invitations.map(i=>`<div class="card stack"><div><h3>${h(i.name)}</h3><small>${h(i.inviter)} · ${h(i.role)}</small></div><div class="flex end">${button('Decline','respond-invite','no|'+i.id,'quiet')}${button('Join workspace','respond-invite','yes|'+i.id,'primary')}</div></div>`).join('')||empty('Mail','No invitations','Invitations for this local identity will appear here.'),{form:false})
})
on('respond-invite',async key=>{
  const [answer,id]=key.split('|')
  await api('invitations/'+id,{accept:answer==='yes'})
  if(answer==='yes') await switchWorkspace(id)
  else await fire('invites')
})
on('status',(_,el)=>{
  const jobs=working().map(j=>row('Activity',j.agentName+' · '+j.status,'job',j.id)).join('')
  const history=reading()?row('Search',discoveryStatus(),'find-agents'):''
  menu(el,jobs+history||'<small>No agents working right now</small>'+row('LayoutDashboard','Open Canvas','go','canvas'),{above:true,width:250})
})
on('profile',(_,el)=>menu(el,`<small>${h(s.ws.actor)}</small>${row('UserRound','Profile','go','settings/profile')}${row('Palette','Appearance','go','settings/appearance')}${row('Laptop','Agent dock','go','settings/dock')}${row('CircleHelp','Keyboard shortcuts','shortcuts')}`,{above:true}))
on('support',()=>{
  dialog('Report a bug',`<p class="dialog-hint">Support is disconnected. Download a local report for review. No files or diagnostics will be sent.</p>${field('subject','What went wrong?','','required')}${area('summary','Steps to reproduce','','required rows="5"')}${footer('Download report')}`,{submit:({subject,summary})=>download('local-report.txt',subject+'\n\n'+summary)})
})
function searchable() {
  const targets=[
    ...destinations.map((v,i)=>[v,'go',v.toLowerCase(),nav[i][0]]),
    ...Object.values(settingsMap).flatMap(group=>Object.entries(group).map(([k,v])=>[v,'go','settings/'+k,'Settings'])),
    ['New room','room-form','','Plus'],['New agent','hire','','Plus','Hire an agent'],
    ...(s.ws.admin?[['Invite people','invite','','UserPlus','Invite a teammate']]:[]),
    ['Talk to Linus','go','settings/linus','Mic','Voice input','Voice unavailable'],
    ['Add knowledge','brain-new','','Brain'],['New workspace','new-workspace','','Plus'],
    ['Keyboard shortcuts','shortcuts','','Command'],['Needs you','attention-list','all','Inbox'],
    ...agents().map(a=>[a.name,'agent',a.id,'Bot',a.title]),
    ...all('room').map(r=>[r.name,'agent',r.id,'UsersRound']),
    ...all('thread').filter(t=>t.type!=='main').map(t=>[t.type==='page'?'Page chat · '+(get(t.page)?.name||t.name):t.name,'show-thread',t.id,'MessageCircle']),
    ...all('artifact').map(a=>[a.name,'preview',a.id,'File',a.type]),
    ...all('knowledge').filter(k=>k.state==='approved' && get(k.source)?.enabled).map(k=>[k.title,'knowledge',k.id,'Brain',k.text]),
    ...all('roomTask').map(t=>[t.title,'room-task',t.id,'ListChecks',t.text]),
    ...all('todo').map(t=>[t.title,'task-chat',t.id,'ListChecks',t.text]),
    ...all('schedule').map(a=>[a.name,'schedule',a.id,'Repeat',a.prompt]),
    ...runs().reverse().map(j=>[j.prompt.slice(0,80),'job',j.id,'MessageCircle',j.prompt+' '+j.result])
  ]
  return targets
}
on('search',()=>{
  const box=dialog('Search or ask Linus',searchField('Search or ask Linus','autofocus name="term" maxlength="32000" aria-controls="search-matches" aria-describedby="match-count"')+
    '<div id="match-count" class="sr" role="status"></div><div id="search-matches" role="group" aria-label="Results and actions" class="matches"></div>',{
    cls:'palette',header:false,width:590,form:false
  })
  const input=$('input',box), list=$('.matches',box)
  function match(keep=false){
    const targets=searchable()
    const q=input.value.toLocaleLowerCase().trim()
    const matches=targets.filter(([name,,,,context])=>(name+' '+(context||'')).toLocaleLowerCase().includes(q))
    const html=(q?row('Sparkles','Ask Linus about “'+input.value.slice(0,100)+'”','ask-search'):'')+
      matches.slice(0,40).map(([label,cmd,id,glyph,,hint])=>row(glyph,label,cmd,id,hint?'<small>'+h(hint)+'</small>':'')).join('')
    const status=$('#match-count',box)
    const message=(matches.length>40?'First 40 of ':'')+matches.length+(matches.length===1?' result':' results')+
      (q?'. Enter asks Linus. Arrow Down moves into results.':'. Use arrow keys to select an action.')
    if(status.textContent!==message)status.textContent=message
    if(keep&&list.rendered===html)return
    const active=keep&&$('button:focus',list)
    const top=list.scrollTop
    list.innerHTML=html
    list.rendered=html
    list.scrollTop=keep?top:0
    if(active){
      const next=$$('button',list).find(el=>el.dataset.cmd===active.dataset.cmd&&el.dataset.key===active.dataset.key)
      ;(next||input).focus()
    }
  }
  input.oninput=()=>{box.requestID=null;match()}
  list.updateMatches=()=>match(true)
  box.addEventListener('keydown',e=>{
    if(e.isComposing)return
    if(e.key==='Escape'){
      e.preventDefault()
      e.stopPropagation()
      dismiss()
      return
    }
    const options=$$('button',list), i=options.indexOf(document.activeElement)
    if(e.key==='Enter' && i===-1){e.preventDefault();options[0]?.click()}
    if(['ArrowDown','ArrowUp'].includes(e.key)){
      e.preventDefault()
      const index=i+(e.key==='ArrowDown'?1:-1)
      if(index<0) input.focus()
      else options[index%options.length]?.focus()
    }
  })
  match()
})
afterDraw(() => $('#dialog[open] .matches')?.updateMatches?.())
on('ask-search',async ()=>{
  const box=$('#dialog.palette[open] .dialog-body')
  if(!box)return
  const input=$('[name=term]',box)
  if(box.getAttribute('aria-busy')==='true'||!input.value.trim())return
  const agent=lead(), target=mainThread(agent.id), wid=s.ws.id
  box.setAttribute('aria-busy','true')
  input.readOnly=true
  try{
    box.requestID ||= crypto.randomUUID()
    const job=await action('job.send',{thread:target.id,prompt:input.value.trim()},{nonce:box.requestID})
    if(box.isConnected&&s.ws?.id===wid){
      dismiss()
      await fire('job',job.id)
    }
  }finally{
    box.removeAttribute('aria-busy')
    input.readOnly=false
  }
})
document.addEventListener('keydown',e=>{
  if (!s.ws || s.busy || $('#dialog[open]') || e.defaultPrevented) return
  const mod=e.metaKey || e.ctrlKey
  if (!mod || e.altKey || e.shiftKey || (e.metaKey && e.ctrlKey) || e.isComposing) return
  const key=e.key.toLowerCase()
  const match={k:['search'],n:['hire'],',':['go','settings/profile'],'/':['shortcuts'],'\\':['toggle-list']}[key]
  const agent=/^[1-9]$/.test(key) && atPosition(Number(key))
  if (match || agent) {
    e.preventDefault()
    guard(fire)(...(match || ['agent',agent.id]))
  }
})
