import {s,agents,get,needsAction,waiting,mine,afterDraw,draw,action} from './state.js'
import {minutes,tomorrowAtNine,dayKey} from './time.js'
import {icon} from './icons.js'
import {on,h,ib,button,menu,row,guard,toast,choices,clock,date,fire} from './ui.js'
import {block,setting,open,toggle,selectPref,choicesPref,change} from './settings-ui.js'

const forever=9999999999999
const levels=['Everything','Needs you','Nothing']
export const paused=()=>s.ws.personal.pause>Date.now()
function pauseLabel(until){
  if(!paused())return 'Not paused'
  if(until===forever)return 'Paused'
  const day=dayKey(until)
  return 'Until '+(day===dayKey()?'':day===dayKey()+86400000?'tomorrow, ':date(until)+' ')+clock(until)
}
export function bannerStatus(){
  if(!window.Notification)return 'Unavailable'
  return {granted:'Allowed',denied:'Blocked',default:'No permission'}[Notification.permission]
}
function bannerControl(){
  if(window.Notification?.permission==='granted'||s.ws.personal.banners)return toggle('banners','Mac banners')
  return open(bannerStatus(),'banner-status')
}
on('banner-status',()=>toast(bannerStatus()+'. Local desktop banners require existing notification permission for this site.'))
export function notificationSettings(){
  const p=s.ws.personal, overrides=s.ws.member.notifyAgents
  return block('',
    setting('Pause notifications','Work continues while notifications are paused.',button(pauseLabel(p.pause)+icon('ChevronDown',12),'pause','','btn'))+
    setting('The notch','Cards and display preferences.',open('Open','go','settings/notch',true),'','Monitor'))+
    block('Outside the notch',
      setting('Mac banners','Desktop notifications require existing browser permission. Keep using in-app notices when system delivery is unavailable.',bannerControl())+
      setting('Say what it’s about','Include a preview on a banner, including on the lock screen.',toggle('detailed','Say what it’s about'))+
      setting('Quiet hours','Keep the activity count visible.',selectPref('quiet','Quiet hours',[['Off','Off'],['22-08','10 pm to 8 am'],['19-09','7 pm to 9 am'],['Custom','Custom']]))+
      (p.quiet==='Custom'?setting('Start and end','Your profile time zone.',`<div class="flex">${['quietStart','quietEnd'].map(k=>`<input type="time" value="${p[k]}" aria-label="${k==='quietStart'?'Start':'End'}" data-preference="personal|${k}">`).join('')}</div>`):'')+
      setting('Count on the app title','How many things need you.',toggle('count','Show count'))+
      setting('Banners not showing?','Check notification permissions in your browser and system settings.',open('Check access','banner-status')))+
    block('From your agents',setting('Every agent','Unless you pick otherwise for one below.',choicesPref('notify','Every agent',levels))+
      Object.keys(overrides).filter(k=>get(k)).map(id=>setting(get(id).name,'',`<div class="flex"><select aria-label="Notifications for ${h(get(id).name)}" data-notify="${id}" data-focus="override-${id}">${choices([['','Same as all'],...levels],overrides[id])}</select>${ib('X','Remove override','drop-notify',id)}</div>`)).join('')+
      setting('Pick for another agent','',open('Pick','pick-notify'),'','Plus'),'on this server')+
    block('Sounds',setting('When an agent finishes','Only while this window is behind others.',`<div class="flex">${button('Play','play','','quiet')}${selectPref('finishSound','Finish sound',['Off','Soft','Bright'])}</div>`)+
      setting('When you send or approve','A short sound when a request goes through.',toggle('sentSound','When you send or approve')))
}

on('pause',(_,el)=>{
  const modes=[['For an hour',Date.now()+3600000],['Until tomorrow, 9 AM',tomorrowAtNine()],['Until I turn them back on',forever]]
  if(paused())modes.unshift(['Resume',0])
  menu(el,modes.map(([label,n])=>row('',label,'setting','personal|pause|'+n)).join(''),{align:'end',width:234})
})
on('pick-notify',(_,el)=>{
  const options=agents().filter(a=>!Object.hasOwn(s.ws.member.notifyAgents,a.id))
  menu(el,options.map(a=>row('Bot',a.name,'add-notify',a.id)).join('')||'<small>All agents listed</small>',{align:'end'})
})
function override(id,level){
  const notifyAgents={...s.ws.member.notifyAgents}
  if(level)notifyAgents[id]=level
  else delete notifyAgents[id]
  return change('member',{notifyAgents})
}
on('drop-notify',id=>override(id,null))
on('add-notify',id=>override(id,s.ws.personal.notify))
document.addEventListener('change',guard(async e=>{
  const el=e.target
  if(!el.dataset.notify)return
  el.disabled=true
  try{await override(el.dataset.notify,el.value)}
  finally{
    el.disabled=false
    if(el.isConnected && s.ws)el.value=s.ws.member.notifyAgents[el.dataset.notify]||''
  }
}))

function chime(kind){
  if(!kind||kind==='Off'||!window.AudioContext)return
  const context=new AudioContext()
  if(context.state==='suspended'){
    // A user gesture may be required. Don't queue a burst for a later visit.
    context.close()
    return
  }
  const wave=context.createOscillator(), volume=context.createGain()
  wave.frequency.value=kind==='Bright'?880:520
  volume.gain.setValueAtTime(.035,context.currentTime)
  volume.gain.exponentialRampToValueAtTime(.0001,context.currentTime+.32)
  wave.connect(volume).connect(context.destination)
  wave.start()
  wave.stop(context.currentTime+.33)
  wave.onended=()=>context.close()
}
on('play',()=>chime(s.ws.personal.finishSound))
document.addEventListener('sent',()=>{if(s.ws.personal.sentSound && !paused())chime('Soft')})
export function quietNow(p){
  if(p.quiet==='Off')return false
  const [from,to]=(p.quiet==='Custom'?[p.quietStart,p.quietEnd]:p.quiet.split('-')).map(s=>{
    const [hour,minute=0]=s.split(':').map(Number)
    return 60*hour+minute
  })
  const time=minutes()
  return from>to?(time>=from||time<to):(time>=from&&time<to)
}
export function shouldNotify(job){
  const level=s.ws.member.notifyAgents[job.agent||job.lead] || s.ws.personal.notify
  if(job.parentJob||paused()||level==='Nothing')return false
  if(needsAction(job))return true
  if(!mine(job))return false
  if(job.schedule){
    const schedule=get(job.schedule)
    if(job.status==='failed')return true
    return !!schedule&&!job.room&&schedule.notify!==false&&job.status==='completed'&&!!job.result?.trim()
  }
  return job.status==='failed'||(job.status==='completed' && level==='Everything')
}
const noticeTarget=job=>job.kind==='roomTask'?'room-task':job.kind==='todo'?'task-chat':job.kind==='workflowProposal'?'flow-plan':job.kind==='noteCheck'?'note-check':'job'
const notices=new Map()
function closeNotice(id){
  const entry=notices.get(id)
  if(entry){entry.close();notices.delete(id)}
}
function clearAlerts(){
  for(const id of notices.keys())closeNotice(id)
  document.querySelectorAll('.agent-notice').forEach(el=>el.remove())
}
window.addEventListener('workspace-changing',clearAlerts)
window.addEventListener('pagehide',clearAlerts)

function canShowBanner(){
  const p=s.ws?.personal
  return p?.banners && !p.discreet && !paused() && !quietNow(p) && window.Notification?.permission==='granted'
}
function banner(job,message){
  if(!canShowBanner())return
  const wid=s.ws.id
  try{
    const notice=new Notification('Agently Local',{body:message,tag:wid+'-'+job.id,silent:true})
    notices.set(job.id,notice)
    notice.onclick=guard(async()=>{
      if(s.ws?.id===wid&&get(job.id)){
        window.focus()
        await fire(noticeTarget(job),job.id)
      }
      notice.close()
    })
    notice.onclose=()=>{if(notices.get(job.id)===notice)notices.delete(job.id)}
    notice.onerror=()=>toast('The desktop banner could not be shown. Check Notifications.',true)
  }catch{
    toast('Desktop notifications are unavailable here.',true)
  }
}
export function dropInWindow(job){
  const p=s.ws.personal
  return p.notch&&p.dropCards&&!p.discreet&&!document.hidden&&
    (get(job.agent)?.lead||['roomTask','todo','noteCheck'].includes(job.kind))
}
function notificationText(job){
  const decision=needsAction(job)
  const plan=get(job.schedule)
  const subject=['todo','roomTask'].includes(job.kind)?job.title:job.kind==='noteCheck'?'Out-of-date note':job.kind==='workflowProposal'?job.spec.name:plan?plan.name+' · '+(job.result||job.question):job.prompt
  const title=job.kind==='roomTask'?'Room task · '+job.state:job.kind==='todo'?'A reminder is due':decision?'A decision needs your attention':job.status==='failed'?'An agent needs help':'An agent finished'
  return s.ws.personal.detailed&&!s.ws.personal.discreet?title+' · '+subject.slice(0,64):title
}
document.addEventListener('job-state',e=>{
  if(window.agentlyCompanion)return
  const job=e.detail,p=s.ws.personal
  closeNotice(job.id)
  if(!shouldNotify(job)||quietNow(p))return
  const decision=needsAction(job)
  const text=notificationText(job)
  if(!document.hasFocus()){
    if(job.ended)chime(p.finishSound)
    if(!dropInWindow(job))banner(job,text)
  }
  const item=document.createElement('div')
  item.className='toast flex agent-notice'
  item.dataset.notice=job.id
  item.dataset.outcome=decision?'waiting':job.status
  item.innerHTML=h(text)+' '+button(decision?'Review':'Open',noticeTarget(job),job.id,'link')
  item.onclick=()=>item.remove()
  document.querySelector('#alerts').append(item)
  setTimeout(()=>item.remove(),4200)
})

let expiry
afterDraw(()=>{
  clearTimeout(expiry)
  if(!s.ws||window.agentlyCompanion)return
  const n=waiting().length,p=s.ws.personal
  document.title=(p.count&&n?'('+n+') ':'')+s.ws.name+' · Agently Local'
  for(const id of notices.keys())if(!get(id)||!shouldNotify(get(id))||!canShowBanner())closeNotice(id)
  scheduleQuestion()
  // An action may advance to queued, completed, or revoked before 4.2s.
  // A stale Review link must not obscure the current outcome.
  for(const el of document.querySelectorAll('.agent-notice')){
    const item=get(el.dataset.notice)
    if(!item||!shouldNotify(item)||el.dataset.outcome!==(needsAction(item)?'waiting':item.status))el.remove()
  }
  if(paused() && p.pause!==forever)expiry=setTimeout(()=>draw(),Math.min(2147483647,p.pause-Date.now()+1))
})

let questionTimer,claiming=false
function candidate(item){
  return item?.kind==='job'&&item.wait==='question'&&needsAction(item)&&
    !s.ws.notch.reminded.includes(item.id)&&shouldNotify(item)
}
// This only schedules a delivery attempt on a host where desktop banners are
// already allowed. Claiming the job revision first prevents a second tab, or a
// restart, from repeating an alert. There are no retries after a browser error.
function scheduleQuestion(){
  clearTimeout(questionTimer)
  if(claiming||window.agentlyCompanion||s.offline||!s.ws?.personal.notch||!canShowBanner())return
  const question=waiting().filter(candidate).sort((a,b)=>a.updated-b.updated)[0]
  if(!question)return
  const {id,version,updated}=question,wid=s.ws.id
  const attempt=async()=>{
    const current=()=>s.ws?.id===wid&&s.ws.personal.notch&&!s.offline&&get(id)?.version===version&&
      candidate(get(id))&&canShowBanner()
    if(!current())return
    claiming=true
    let wait=0
    try{
      const result=await action('notch.remind',{id,version})
      if(result.claimed&&s.ws?.id===wid&&get(id)?.version===version&&
         needsAction(get(id))&&shouldNotify(get(id))&&s.ws.personal.notch){
        banner(get(id),notificationText(get(id)))
      }else if(current())wait=Math.max(1000,result.remaining)
    }catch(error){
      // A question can be answered or access withdrawn in any window.
      if(![403,404,409,422].includes(error.status))wait=30000
      else wait=1000
    }finally{
      claiming=false
      if(wait&&current())questionTimer=setTimeout(attempt,wait)
      else scheduleQuestion()
    }
  }
  questionTimer=setTimeout(attempt,Math.max(0,updated+120000-Date.now()))
}
window.addEventListener('workspace-changing',()=>clearTimeout(questionTimer))
window.addEventListener('pagehide',()=>clearTimeout(questionTimer))
document.addEventListener('visibilitychange',scheduleQuestion)
