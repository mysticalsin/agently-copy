import {noteTicket} from './note-checks.js'
import {s,waiting,get,runs,afterDraw,draw,refresh,active} from './state.js'
import {$,on,h,button,ib,row,empty,menu,dialog,clock,segment,toast,announce} from './ui.js'
import {face,icon} from './icons.js'

export function ticket(j,stamp) {
  if(j.kind==='noteCheck')return noteTicket(j)
  if(j.kind==='workflowProposal')return button(face(get(j.lead),24)+`<span class="fill"><strong>${h(get(j.room)?.name)} · Workflows</strong>
    <span class="clip">${h(j.intent)} · ${h(j.spec.name)}</span></span>`+icon('ChevronRight',14),'flow-plan',j.id,'ticket')
  if(j.wait==='draft'){
    return `<div class="ticket draft-ticket">${face(get(j.agent),24)}
      <div class="fill"><strong class="clip">${h(j.proposal.name)}</strong><span class="clip">${h(j.agentName)} · ${h(j.proposal.to.join(', '))}</span></div>
      ${button('Review','review-draft',j.id,'btn')}
      ${ib('Ellipsis','Draft options','draft-options',j.id,'',15,'aria-haspopup="menu"')}</div>`
  }
  const review=!!j.schedule&&j.status==='waiting'
  return button(`${face(get(j.agent),24)}<span class="fill"><strong class="clip">${h(j.agentName)} · ${h(j.wait||j.status)}</strong><span class="clip">${h(j.question&&j.status==='waiting'?j.question:j.prompt)}</span></span>
     <small>${review?'Review':clock(stamp??j.updated)}</small>${icon('ChevronRight',14)}`,review?'review-scheduled':active(j)?'job':'receipt',j.id,'ticket')
}
on('draft-options',(id,el)=>menu(el,row('Clock3','Not now','draft-later',id)+row('MessageCircle','Open chat','job',id),
  {align:'end',label:'Draft options'}))
on('draft-later',id=>{
  const item=get(id)
  if(!item||item.wait!=='draft')return
  s.filters.later ||= {}
  s.filters.later[id]=item.version
  draw()
  if($('#dialog[open] .attention-list'))show('later')
  else $('[data-cmd="show-later"]')?.focus()
})
on('show-later',()=>{
  delete s.filters.later
  draw()
  $('.draft-ticket button')?.focus()
})
function rankedDecisions(){
  const since=Date.now()-86400000
  const urgent=j=>!j.schedule&&j.created>=since?1:0
  return waiting().sort((a,b)=>urgent(b)-urgent(a)||b.updated-a.updated)
}

const deferred=j=>j.wait==='draft'&&Number.isInteger(j.version)&&s.filters.later?.[j.id]===j.version
export function attention(title){
  const pending=rankedDecisions(),list=pending.filter(j=>!deferred(j))
  const hidden=pending.length-list.length
  const extras=`<div class="flex attention-controls">
    ${hidden?button('Show '+hidden+' deferred','show-later','','quiet'):''}
    ${list.length?`<small>${list.length}</small>`:''}
    ${list.length>4?button('All','attention-list','all','quiet all-needs'):''}
    ${ib('Ellipsis','Needs you options','attention-menu','','needs-menu',16,'aria-haspopup="menu"')}
  </div>`
  return title('Needs you',extras)+(list.length?
    `<div class="tickets attention-tickets" data-scroll="tickets-Needs you">${list.map(j=>ticket(j)).join('')}</div>`:
    hidden?empty('Mail','Drafts set aside','Show deferred drafts to review them here. They also stay in Drafts.'):
      empty('Inbox','Nothing needs you yet','When an agent wants a yes from you, it lands here first.'))
}
on('attention-menu',(_,el)=>menu(el,
  row('RefreshCw','Check now','check-attention')+
  row('Inbox','All','attention-list','all')+
  row('ListFilter','How it ranks','attention-rank')+
  '<hr><small>Review each decision or draft on its own card. None can be cleared in bulk.</small>',
  {label:'Needs you options',align:'end',width:255}))
on('check-attention',async()=>{
  await refresh(true)
  toast('Updated from this workspace. Connected apps are unavailable.')
  $('[data-cmd="attention-menu"]')?.focus()
})
on('attention-rank',()=>dialog('How it ranks',`
  <p>Recent decisions asked of you come first. Scheduled requests and older items follow. Each group sorts by the last update.</p>
  <p>Approvals stay until you decide or the request closes. Choosing Not now on a draft sets it aside on this Canvas until you restore it, the draft changes or the window reloads.</p>
  <small>Only your decisions in this workspace appear. No inbox or external activity is connected.</small>
  ${button('Filtered, snoozed and handled'+icon('ChevronRight',15),'attention-list','later','btn')}`,{form:false}))

const views=[['all','All'],['by-agent','By agent'],['later','Deferred'],['handled','Handled']]
function body(mode){
  const pending=rankedDecisions()
  const list=mode==='later'?pending.filter(deferred):
    mode==='handled'?runs().filter(j=>!active(j)).sort((a,b)=>b.ended-a.ended).slice(0,60):pending
  if(!list.length)return `<p class="dialog-hint">${mode==='later'?'No drafts set aside.':mode==='handled'?'Nothing handled yet.':'Nothing needs you yet.'}</p>`
  if(mode==='by-agent'){
    const groups=new Map()
    for(const item of list){
      const id=item.agent||item.lead
      if(!groups.has(id))groups.set(id,[])
      groups.get(id).push(item)
    }
    return [...groups].map(([id,jobs])=>`<section class="stack">
      <h3 class="flex">${face(get(id),22)}${h(get(id)?.name||'Workspace')}<small>${jobs.length}</small></h3>
      ${jobs.map(j=>ticket(j)).join('')}</section>`).join('')
  }
  if(mode==='later')return list.map(j=>`<div class="line">
    <div class="fill">${ticket(j)}</div>${button('Restore','restore-decision',j.id,'quiet')}</div>`).join('')
  return (mode==='handled'?'<small>Most recent runs · up to 60</small>':'')+list.map(j=>ticket(j)).join('')
}
function show(mode='all'){
  const box=dialog('Needs you',`${segment(views,mode,'attention-mode','Show')}
    <div class="stack attention-list" data-inbox="${mode}">${body(mode)}</div>`,
    {form:false,width:600,cls:'attention-dialog'})
  $('[data-key="'+mode+'"]',box).focus({preventScroll:true})
}
on('attention-list',show)
on('attention-mode',show)
on('restore-decision',id=>{
  if(s.filters.later)delete s.filters.later[id]
  draw()
  announce('Draft restored to Needs you')
})
afterDraw(()=>{
  const list=$('#dialog[open] [data-inbox]')
  if(!list)return
  const html=body(list.dataset.inbox)
  const previous=$('[data-cmd]:focus',list)
  const scroll=list.scrollTop
  if(html===list.rendered)return
  list.innerHTML=html
  list.rendered=html
  list.scrollTop=scroll
  if(previous){
    const next=$('[data-cmd="'+previous.dataset.cmd+'"][data-key="'+CSS.escape(previous.dataset.key)+'"]',list)
    const target=next||$('button',list)||$('#dialog [aria-pressed=true]')
    target?.focus({preventScroll:true})
  }
})
