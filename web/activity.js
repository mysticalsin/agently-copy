import {s,all,get,mine,afterDraw,draw} from './state.js'
import {dayKey,clock,date} from './time.js'
import {summarize,day} from './activity-data.js'
import {$,$$,button,h,on,dialog,dismiss} from './ui.js'
import {block} from './settings-ui.js'

const snapshot=()=>summarize(all('job'),s.ws.actor)
const format=(key,opts={month:'short',day:'numeric',year:'numeric'})=>date(key,{...opts,timeZone:'UTC'})
const amount=n=>n.toLocaleString('en-US')
const daySummary=item=>[
  format(item.key),
  amount(item.messages)+(item.messages===1?' message':' messages'),
  item.counts?amount(item.tokens)+' recorded tokens':''
].filter(Boolean).join(' · ')
const statistic=(label,value)=>`<div><strong>${h(value)}</strong><small>${h(label)}</small></div>`
const level=count=>count>=10?4:count>=5?3:count>=2?2:count
let selected
function calendar(report){
  const {days,first,today,peak}=report
  const offset=(new Date(first).getUTCDay()+6)%7
  const chosen=days[(selected-first)/day]||days.at(-1)
  const marks=days.map((item,i)=>{
    const label=daySummary(item)
    return button('','activity-day',item.key,'day-dot',
      `aria-label="${label}" data-tip="${label}" data-level="${level(item.messages)}" tabindex="${chosen===item?0:-1}"
      data-focus="activity-${item.key}" ${item.key===today?'aria-current="date"':''}
      style="grid-row:${(offset+i)%7+1};grid-column:${Math.floor((offset+i)/7)+1}"`)
  }).join('')
  const columns=Math.ceil((offset+days.length)/7)
  const monthLabels=days.map((d,i)=>{
    const col=Math.floor((offset+i)/7)+1
    return new Date(d.key).getUTCDate()===1&&col<columns-1?`<span style="grid-column:${col}">${format(d.key,{month:'short'})}</span>`:''
  }).join('')
  return `<div class="activity-summary">
    ${statistic('Messages sent',amount(report.messages))}
    ${statistic('Active days',report.active)}
    ${statistic('Current streak',report.streak+(report.streak===1?' day':' days'))}
    ${statistic('Peak day',peak?format(peak.key,{month:'short',day:'numeric'}):'—')}
    ${statistic('Recorded tokens',report.counts?amount(report.tokens):'—')}
  </div>
  <div class="activity-scroll" data-scroll="profile-days">
    <div class="calendar-days" style="--weeks:${columns}">
      <div class="month-labels" aria-hidden="true">${monthLabels}</div>
      <div class="activity-dots" role="group" aria-label="Messages by day" aria-describedby="calendar-help">${marks}</div>
    </div>
  </div>
  <div class="line activity-legend">
    <small>${format(first)} – ${format(today)}</small>
    <small class="flex" aria-label="Colour scale from no messages to ten or more">Less ${[0,1,2,3,4].map(n=>`<i class="day-dot" data-level="${n}"></i>`).join('')} More</small>
  </div>
  <small id="calendar-help" class="sr">Up and down move one day. Left and right move a week. Home and End jump to the first and last day. Press Enter to open a day.</small>
  <div class="activity-note">
    <p>${report.active?'Your chat messages and answers in this workspace. Scheduled prompts, retries and delegated steps are excluded.':'Your activity starts with a message to an agent in this workspace.'}</p>
    <p>${report.counts?'Tokens include your local model runs, including scheduled work.':'No complete token reports from a local model.'}
      ${report.incomplete?amount(report.incomplete)+' incomplete reports excluded. ':''}Local tools don’t use model tokens.</p>
  </div>`
}
export function activityBlock(){
  // Search indexes block titles while other settings are shown.
  const show=s.page==='settings'&&(!s.id||s.id==='profile')
  const report=show?snapshot():null
  return block('Activity in this workspace',show?calendar(report):'','Last 365 days','','profile-activity')
}
document.addEventListener('focusin',event=>{
  if(!event.target.matches('button.day-dot'))return
  const old=$('.activity-dots button[tabindex="0"]')
  if(old)old.tabIndex=-1
  selected=Number(event.target.dataset.key)
  event.target.tabIndex=0
  event.target.scrollIntoView({block:'nearest',inline:'nearest'})
})
document.addEventListener('keydown',event=>{
  if(!event.target.matches('button.day-dot')||event.altKey||event.ctrlKey||event.metaKey)return
  const dots=$$('.activity-dots button'),index=dots.indexOf(event.target)
  const next={ArrowUp:index-1,ArrowDown:index+1,ArrowRight:index+7,ArrowLeft:index-7,Home:0,End:dots.length-1}
  if(!Object.hasOwn(next,event.key))return
  event.preventDefault()
  dots[Math.max(0,Math.min(dots.length-1,next[event.key]))].focus()
})
on('activity-day',key=>{
  const item=snapshot().days.find(d=>d.key===Number(key))
  if(!item)return
  const rows=item.events.map(e=>button(`<span class="fill"><strong>${h(e.agent)}</strong>
    <small>${e.type} · ${clock(e.stamp)}</small><span>${h(e.text.slice(0,180))}${e.text.length>180?'…':''}</span></span>`,
    'job',e.id,'activity-event')).join('')
  dialog(format(item.key),`<p class="dialog-hint">${daySummary(item).split(' · ').slice(1).join(' · ')}</p>
    <div class="activity-events">${rows||'<small>No recorded activity on this day.</small>'}</div>`,{form:false,width:480})
})
afterDraw(()=>{
  const scroll=$('.activity-scroll')
  if(scroll&&!selected)scroll.scrollLeft=scroll.scrollWidth
  const entries=$$('#dialog .activity-event')
  if(entries.some(el=>!mine(get(el.dataset.key))))dismiss()
})
window.addEventListener('workspace-changing',()=>{selected=undefined})
setInterval(()=>{
  const last=$('.activity-dots button:last-child')
  if(last&&Number(last.dataset.key)!==dayKey()&&!$('#dialog[open]'))draw()
},30_000)
