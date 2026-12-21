import {s,lead,get,runs,waiting,draw,preference,needsAction} from './state.js'
import {icon,face,mark} from './icons.js'
import {$,on,fire,guard,h,ib,button,disabled} from './ui.js'
import {block,setting,open,toggle,range,choicesPref,change,muted} from './settings-ui.js'
import {describeKey,matchesNotch} from './shortcuts.js'
import {paused,shouldNotify} from './notifications.js'

function illustration(p){
  const screens=['A Mac with a notch','A Mac without one'].map((text,i)=>`<div>
    <div class="screen" aria-hidden="true">
      <div class="line"><span>Agently</span>9:41 AM</div><span class="capsule"><i></i><i>2</i></span>
    </div><small>${text}</small>
  </div>`)
  return `<div class="notch-previews" style="--width:${p.notchWidth/100};--height:${p.notchHeight/100}">${screens.join('')}</div>`
}
export function notchSettings(){
  const p=s.ws.personal
  const hotkey=p.notchShortcut?(p.notchKey==='Alt+Space'?'Option-Space':describeKey(p.notchKey)):''
  const settings=block('',illustration(p)+
    setting('Width','',range('notchWidth','Width',80,130,5))+setting('Height','',range('notchHeight','Height',100,125,5))+
    `<div class="flex end">${open('Reset','reset-notch')}</div>`,'','','notch-size')+
    block('Behaviour',setting('Live in the notch','Show work in progress. Questions and approval requests still appear when this is off.',toggle('live','Live in the notch'))+
      setting('Show answers as cards','Include recent local results in the activity list. Spoken answers require a voice integration, which is unavailable.',toggle('cards','Show answers as cards'))+
      setting('At rest','Choose what to show when nothing is running. In this build the notch stays at the top of the app window.',choicesPref('rest','At rest',['Agently','Linus']))+
      setting('On displays without a notch',`Keep the capsule visible at rest. Off, it appears only when there is activity${hotkey?' or you press '+hotkey+' in this window':''}.`,toggle('showIdle','On displays without a notch'))+
      setting('Haptic feedback','Requires a Mac trackpad and a native host.',muted('Unavailable')))+
    block('Cards',setting('Cards in the notch','Open an activity card while this window is in the background.',
      `<div class="flex">${open('Send a test','notch-preview')}${toggle('dropCards','Cards in the notch')}</div>`)+
      setting('Hide details','Hide the count, names and content in the notch before you share your screen. This build can’t detect system screen sharing.',toggle('discreet','Hide details')),'while Agently isn’t in front')
  return block('',setting('Show the notch',`Within this window. Hover${hotkey?' or press '+hotkey:''} to see activity. With the notch off, requests still appear in chat and on Canvas.`,toggle('notch','Show the notch')))+
    `<fieldset class="notch-adjust" aria-label="Notch options" ${disabled(!p.notch)}>${settings}</fieldset>`
}
on('reset-notch',()=>change('personal',{notchWidth:100,notchHeight:100}))
document.addEventListener('input',event=>{
  const key=event.target.dataset.preference
  if(key==='personal|notchWidth'||key==='personal|notchHeight')
    $('.notch-previews')?.style.setProperty(key.endsWith('Width')?'--width':'--height',event.target.value/100)
})

let hover, temporary=null, hideAt, returnFocus
function clearCard(){
  clearTimeout(hideAt)
  temporary=null
}
window.addEventListener('workspace-changing',clearCard)
function showCard(job){
  clearCard()
  temporary=job
  hideAt=setTimeout(()=>{clearCard();if(s.ws?.personal.notch)draw()},7200)
}
on('notch-preview',()=>{
  showCard('preview')
  s.notch=false
  draw()
})
on('notch-hide',()=>{clearCard();draw()})
on('notch-review',async id=>{
  const item=get(id)
  clearCard()
  s.notch=false
  draw()
  if(id==='preview')return fire('go','canvas')
  if(item?.kind==='todo')return fire('task-chat',id)
  if(item?.kind==='noteCheck')return fire('note-check',id)
  if(item)return fire(item.kind==='workflowProposal'?'flow-plan':'job',id)
})
function card(job,automatic=false){
  const preview=job==='preview',plan=job?.kind==='workflowProposal'
  const a=preview?lead():get(plan?job.lead:job.agent)
  const title=job?.kind==='todo'?'Needs you':job?.kind==='noteCheck'?'Out-of-date note':preview?'Test notification':plan?'Review workflow':job.agentName
  const body=job?.kind==='todo'?job.title:job?.kind==='noteCheck'?job.field:preview?'Review opens Canvas. No task has been created.':plan?job.spec.name:(job.wait||job.status)+' · '+job.prompt.slice(0,56)
  const label=preview||needsAction(job)?'Review':'Open'
  return `<div class="notch-row">${face(a,24)}<div class="fill"><strong>${h(title)}</strong><small>${h(body)}</small></div>
    ${button(label,'notch-review',preview?'preview':job.id,'btn')}
    ${automatic?ib('X','Dismiss card','notch-hide'):job.ended?ib('X','Dismiss update','dismiss-update',job.id):''}</div>`
}
export function notch(){
  const p=s.ws.personal
  if(!p.notch||window.agentlyCompanion){clearCard();return ''}
  const pending=waiting()
  const recent=runs().filter(j=>j.decision!=='deferred'&&j.ended>Date.now()-(j.status==='failed'?60000:12000)&&!s.ws.member.dismissed.includes(j.id)).reverse()
  const work=runs().filter(j=>['queued','running'].includes(j.status))
  const visible=[...pending,...(p.live?work:[]),...(p.cards?recent:[])]
  if(temporary && temporary!=='preview' && (!p.dropCards||!get(temporary.id)||!shouldNotify(get(temporary.id))))clearCard()
  if(temporary && temporary!=='preview')temporary=get(temporary.id)
  if(!s.notch&&!temporary&&!p.showIdle&&(!visible.length||paused()))return ''
  const compact=p.discreet||paused()
  const resting=p.rest==='Linus'?face(lead(),17):mark(16)
  const first=visible[0]
  const hidden=p.discreet?'Details are hidden':paused()?'Notifications paused':''
  const content=hidden?`<p>${hidden}</p>`:visible.length?visible.map(j=>card(j)).join(''):'<p>No current activity</p>'
  const drop=!s.notch && temporary && (temporary==='preview'||!compact)
  return `<div class="notch ${s.notch||drop?'open':''}" style="--nw:${284*p.notchWidth/100}px;--nh:${33*p.notchHeight/100}px">
    ${button(`${first&&!compact?face(get(first.agent||first.lead),18):resting}<span class="fill"></span>${compact?(work.length?'Working':icon('Ellipsis',18)):pending.length||icon('Ellipsis',18)}`,'notch','','notch-trigger',`aria-label="Agent activity" aria-expanded="${s.notch}" ${p.notchShortcut?'aria-keyshortcuts="'+h(p.notchKey)+'"':''}`)}
    ${s.notch?`<div class="notch-content" data-scroll="notch">${content}<div class="line">${button('Canvas','go','canvas','quiet')}${button('Notch settings','go','settings/notch','quiet')}</div></div>`:
      drop?`<div class="notch-content" role="status">${card(temporary,true)}</div>`:''}</div>`
}
on('dismiss-update',id=>preference('member',{dismissed:[...s.ws.member.dismissed,id].slice(-200)}))
on('notch',()=>{
  clearCard()
  clearTimeout(hover)
  if(!s.notch)returnFocus=document.activeElement?.dataset.focus
  s.notch=!s.notch
  draw()
  const back=returnFocus&&!s.notch?document.querySelector('[data-focus="'+CSS.escape(returnFocus)+'"]'):null
  ;(back||$('.notch-trigger'))?.focus({preventScroll:true})
})
document.addEventListener('keydown',e=>{
  if(e.defaultPrevented||$('#dialog[open]')||window.agentlyCompanion||!s.ws?.personal.notch)return
  if(matchesNotch(e,s.ws.personal)||(e.key==='Escape'&&s.notch)){
    e.preventDefault()
    guard(fire)('notch')
  }else if(e.key==='Escape'&&temporary){
    e.preventDefault()
    guard(fire)('notch-hide')
  }
})
document.addEventListener('pointerover',e=>{
  if(!e.target.closest('.notch') || s.notch || temporary)return
  clearTimeout(hover)
  hover=setTimeout(()=>{if($('.notch:hover')&&!s.notch){s.notch=true;draw()}},260)
})
document.addEventListener('pointerdown',e=>{
  if((s.notch||temporary)&&!e.target.closest('.notch,#popover,dialog')) {
    clearCard()
    s.notch=false
    // Keep the outside click's original target alive.
    $('.notch-content')?.remove()
    $('.notch')?.classList.remove('open')
    $('.notch-trigger')?.setAttribute('aria-expanded','false')
  }
})
document.addEventListener('job-state',e=>{
  const j=e.detail,p=s.ws.personal
  if(window.agentlyCompanion||!p.notch)return
  if(!document.hasFocus()&&!document.hidden&&p.dropCards&&!p.discreet&&shouldNotify(j))showCard(j)
  if(j.ended)setTimeout(()=>{if(s.ws?.personal.notch)draw()},j.status==='failed'?60100:12100)
})
