import {invoiceCard,invoiceReference,invoiceCanRetry} from './invoices.js'
import {roomLink} from './room-review.js'
import {assign,roomTaskCard} from './room-tasks.js'
import {taskCard} from './todos.js'
import {browseChoice,browseProgress,browserReceipt} from './browser-run.js'
import {saveChoice} from './save-file.js'
import {isScheduledAsk} from './schedule-language.js'
import {showThread} from './panes.js'
import {requestCard} from './decisions.js'
import {dayKey} from './time.js'
import {chatLink} from './reader.js'
import {signalDraft} from './companion.js'
import {workCards} from './workflows.js'
import {suggestion} from './discovery-view.js'
import {firstCard} from './first-run.js'
import {proposalCard,setupCard} from './teams.js'
import {activeSkill,slug,selectedSkill} from './skills.js'
import {installOptions,availableRecipients,localCommands} from './composer-options.js'
import {icon,face} from './icons.js'
import {s,all,action,get,mine,jobs,draft,draw,deferred,afterDraw,refresh} from './state.js'
import {api,upload} from './api.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,dismiss,field,date,clock,disabled,rev,guard,toast} from './ui.js'

export function targetAgent(target) {
  return target?.kind==='room'?get(target.lead):target
}
export const actorFor=thread=>targetAgent(get(thread?.target))
const expanded=new Map()
function dayLabel(stamp) {
  const diff=dayKey()-dayKey(stamp)
  return diff===0?'Today':diff===86400000?'Yesterday':date(stamp,{month:'long',day:'numeric',year:'numeric'})
}
function inline(text) {
  // Escape prose and markup separately. URLs in code spans stay inert.
  const tokens=/\x60([^\x60\n]+)\x60|\*\*([^*\n]+)\*\*|https?:\/\/[^\s<>"\x60]+/gi
  let html='',start=0
  for(const m of text.matchAll(tokens)){
    html+=h(text.slice(start,m.index))
    if(m[1])html+='<code>'+h(m[1])+'</code>'
    else if(m[2])html+='<strong>'+h(m[2])+'</strong>'
    else{
      const url=m[0].replace(/[.,?!;:)\]]+$/,'')
      html+=chatLink(url)+h(m[0].slice(url.length))
    }
    start=m.index+m[0].length
  }
  return html+h(text.slice(start))
}
export function prose(text) {
  const groups=[]
  let list='',code=false,lines=[]
  function close(){
    if(!lines.length) return
    const tag=code?'pre':list||'p'
    groups.push(`<${tag}>${lines.join(list?'':'\n')}</${tag}>`)
    lines=[]
  }
  for(const line of String(text).split('\n')) {
    if (line.startsWith('\x60\x60\x60')) {close();code=!code;list='';continue}
    if (code) {lines.push(h(line));continue}
    if(!line.trim()){close();list='';continue}
    const marker=line.match(/^\s*(\d+\.|[-*•])\s+(.+)/)
    const type=marker?(/^\d/.test(marker[1])?'ol':'ul'):''
    if(list!==type){close();list=type}
    if (marker) lines.push('<li>'+inline(marker[2])+'</li>')
    else if(/^#{1,4} /.test(line)){close();groups.push('<strong>'+inline(line.replace(/^#+ /,''))+'</strong>')}
    else lines.push(inline(line))
  }
  close()
  return groups.join('')
}
function greeting(a) {
  if (a.lead) return 'I’m Linus, your chief of staff. I can brief you on today, search your Brain or delegate work to your agents. What would you like to start with?'
  if(a.template==='Research partner') return 'Hi, I’m Research partner. Ask me an open question and I’ll look through your approved knowledge and the files you share. I can prepare a sourced brief for your review. What should I look into first?'
  if(a.template==='Company writer') return 'Hi, I’m Company writer. I can prepare drafts from your notes, examples and approved company knowledge. What are we writing first, and who is it for?'
  return `Hi, I’m ${a.name}. What would you like to work on first?`
}
function intro(target,thread) {
  if (thread.type==='page') {
    const page=get(thread.page), origin=get(thread.fork?.[0])
    return `<div class="intro branch-intro">${icon('FileText',28)}<h2>${h(page?.name||'Page removed')}</h2>
      <p>${page?'This chat is private. Review each change before saving.':'This earlier chat remains available to read.'}</p>
      ${page?button('Open page chat','open-page',page.id,'link'):''}</div>
      ${origin?`<div class="bubble sent">${h(origin.prompt)}</div>`:''}`
  }
  if (thread.type!=='main') {
    const prior=get(thread.job)
    return `<div class="intro branch-intro">${icon('MessagesSquare',32)}<h2>${h(thread.name)}</h2>
      <p>${prior?h(prior.prompt):'With context from the main chat as of '+h(clock(thread.cutoff))}</p>
      ${button('Back to main chat','back-main',target.id,'link')}</div>`
  }
  const isRoom=target.kind==='room'
  return `<div class="intro">${isRoom?icon('UsersRound',44):face(target,48)}
    <h2>${h(target.name)}</h2><p>${h((isRoom?target.goal:target.purpose)||'A room for your agents and team.')}</p>
    <small>Made by ${mine(target)?'You':h(target.owner)}, ${date(target.created)}</small></div>
    <div class="day">${dayLabel(target.created)}</div>
    ${isRoom?`<div class="bubble">${h(target.name)} was created with ${target.agents.map(id=>h(get(id)?.name||'a former agent')).join(', ')}.</div>`:
      `<div class="bubble">${h(greeting(target))}</div>`}`
}
function steps(j) {
  const open=expanded.get(j.id)??s.ws.personal.steps
  return `<div class="steps">${button(`${j.steps.length} ${j.steps.length===1?'step':'steps'} ${icon('ChevronRight',14)}`,'steps',j.id,'quiet',`aria-expanded="${open}"`)}
    ${open?`<ol>${j.steps.map(st=>`<li><small>${clock(st.at)}</small> ${st.tool?'· '+h(st.tool)+' · ':''}${h(st.text)}</li>`).join('')}</ol>`:''}</div>`
}
function planLink(j,compact){
  if(!mine(j))return ''
  if(j.filePlan){
    const review=all('job').findLast(item=>item.plan===j.id)
    if(review)return button('Open review','job',review.id,'btn')
    const agent=get(j.agent), sender=j.delegatedBy?get(j.delegatedBy):agent
    if(!agent||!sender||agent.archived||sender.archived||get(j.thread)?.closed||
       agent.version!==j.configVersion||sender.version!==j.senderVersion)
      return '<small class="plan-status">This plan is out of date. Ask again to start a new review.</small>'
    if(j.permission==='Read only'||!agent.tools.includes('Artifacts'))return ''
    return button('Review file','review-file',j.id,'btn')
  }
  if(j.roomPlan!==undefined && !compact){
    const setup=all('roomSetup').find(item=>item.job===j.id)
    if(setup)return get(setup.target)?button('Open room','agent',setup.target,'btn'):'<small>Room removed</small>'
    return button('Review room','room-form','plan|'+j.id,'btn')
  }
  return ''
}
on('review-file',async id=>{
  const review=await action('job.review-file',{id})
  await fire('job',review.id)
})
function outputLink(j) {
  if(j.roomLink)return roomLink(j)
  const item=get(j.output)
  if(j.fileResult){
    const folder=get(j.folderTarget.id)
    const go=folder?button(icon('Folder',15)+h(folder.name),'go','brain/folder/'+folder.id,'btn'):''
    if(!item)return go+'<small>File saved · synced copy unavailable</small>'
    return go+button(icon('FileText',16)+h(item.name)+(item.job!==j.id?' · updated':''),'preview',item.id,'btn document-chip')
  }
  if(!j.output) return ''
  if(!item) return '<small>Output removed or unavailable</small>'
  return button(icon(item.kind==='knowledge'?'Brain':'FileText',16)+h(item.name||item.title),item.kind==='knowledge'?'knowledge':'preview',item.id,'btn document-chip')
}
function links(j) {
  return j.citations.map((c,index)=>get(c.id)?
    button(`[${index+1}] ${h(c.title)}${get(c.id).version===c.version?'':' · updated'}`,'knowledge',c.id,'link source-link')
    :`<small>[${index+1}] Source unavailable</small>`).join('')
}
function responseText(j){
  const c=j.proposal
  if(j.filePlan){
    // The proposed bytes are plain text, even when they contain Markdown or URLs.
    const name='**'+j.filePlan.name+'**'
    return '<p>'+h(j.result).replace(h(name),()=>'<strong>'+h(j.filePlan.name)+'</strong>')+'</p>'
  }
  if(j.toolCall)return `<span class="prewrap">${h(j.result)}</span>`
  if(j.meetingBrief){
    // Quote notes literally. Only the first line in each section is a heading.
    const sections=j.result.split('\n\n').map(section=>{
      const [heading,...lines]=section.split('\n')
      return `<p class="prewrap"><strong>${h(heading)}</strong>\n${h(lines.join('\n'))}</p>`
    }).join('')
    return `<div class="stack">${sections}</div>`
  }
  if(c?.tool==='email'&&['replaced','denied','deferred'].includes(j.decision)){
    return `<details class="closed-draft"><summary>${h(c.name)} · ${h(j.result)}</summary>
      <p>To · ${h(c.to.join(', '))}</p>${c.cc.length?`<p>Cc · ${h(c.cc.join(', '))}</p>`:''}
      <p class="prewrap">${h(c.text)}</p></details>`
  }
  return prose(j.result)
}
function progress(j){
  if(j.status==='running')return 'Thinking…'
  return ({
    chat:'Waiting for the previous reply in this chat.',
    room:'Waiting for the room to finish its current work.',
    capacity:'Waiting for a local task to finish.'
  })[j.queuedFor]||'Queued…'
}
function runCard(j,kind) {
  const compact=kind!=='main'&&kind!=='page'
  const running=['queued','running'].includes(j.status)
  const failed=j.status==='failed'
  const plan=!!(j.filePlan && j.status==='completed' && !compact)
  const showSteps=j.steps.length>0 && (expanded.has(j.id) || s.ws.personal.steps || !plan && (!running || j.steps.length>2))
  const thread=get(j.thread)
  const canReply=thread?.type==='main' && !get(thread.target)?.archived
  const response=j.result?`<div class="bubble response ${failed?'danger':''}">${responseText(j)}${plan?planLink(j,compact):''}</div>`:''
  return `<article class="turn${plan?' file-plan':''}" data-job="${j.id}" data-focus="turn-${kind}-${j.id}" tabindex="-1" aria-label="${h(j.agentName)} · ${j.status}">
    ${j.todo&&get(j.todo)?button(icon('ListChecks',14)+h(get(j.todo).title),'task-chat',j.todo,'link'):''}
    ${j.inboxReport?button('Open Needs you','attention-list','all','link'):''}
    ${j.schedule?`<small>${icon('Repeat',13)} ${h(get(j.schedule)?.name||'Scheduled run')}</small>`:''}
    ${j.room?`<small class="sender">${h(mine(j)?'You':j.owner)}</small>`:''}
    <div class="bubble sent" title="${h(clock(j.created))}">${h(j.prompt)}</div>
    ${j.attachments.length?`<div class="flex wrap end">${j.attachments.map(key=>get(key)?button(icon('Paperclip')+h(get(key).name),'preview',key,'btn document-chip'):'<small>File unavailable</small>').join('')}</div>`:''}
    ${j.delegatedBy || j.room?`<div class="handoff flex">${face(get(j.agent),18)}${j.delegatedBy?'Delegated to ':''}${h(j.agentName)}</div>`:''}
    ${j.answer?`<div class="bubble">${h(j.asked||j.question)}</div><div class="bubble sent">${h(j.answer)}</div>`:''}
    ${showSteps?steps(j):''}
    ${running?`<div class="thinking flex" role="status">${face(get(j.agent),18)}<span>${progress(j)}</span>
      ${mine(j)?ib('Square','Stop','stop',j.id,'',13):''}</div>`:''}
    ${workCards(j)}
    ${browseProgress(j)}
    ${j.status==='waiting'?requestCard(j):''}
    ${response}
    ${invoiceCard(j,compact)}${invoiceReference(j)}
    ${deferred(j)?button('Restore draft','restore-decision',j.id+'|'+j.version,'btn'):''}
    ${plan?'':planLink(j,compact)}
    ${j.teamProposal?proposalCard(j):''}
    ${j.roomLink||j.fileResult||j.output||j.citations.length?`<div class="flex wrap result-links">${outputLink(j)}${links(j)}</div>`:''}
    ${!running && !compact ?`<div class="run-actions flex">
      ${button(icon('ReceiptText',13)+' Receipt','receipt',j.id,'quiet')}
      ${canReply?button('Thread','job-thread',j.id,'quiet'):''}
      ${j.status==='completed' && canReply && !j.todo && !j.inboxReport && !j.roomRequest && !j.roomLink && !j.toolCall && !j.pageTarget && !j.folderTarget && !['remember','email','correct','forget'].includes(j.proposal?.tool)?button('Hand off','handoff',j.id,'quiet'):''}
      ${j.status==='waiting' && mine(j)?button('Stop','stop',j.id,'quiet'):''}
      ${!deferred(j) && !j.unconfirmed && !j.replacedBy && invoiceCanRetry(j) && ['failed','denied','cancelled'].includes(j.status) && mine(j)?
        (j.toolCall&&get(j.toolCall.id)?.version!==j.toolCall.version?button('Review connections','go','settings/connections','quiet'):
          button(icon('RefreshCw',13)+' Retry','retry-job',j.id,'btn')):''}
      ${j.replacedBy && get(j.replacedBy)?button(j.invoiceRequest&&get(j.replacedBy).invoiceReport?'Latest invoice review':'Replacement request','job',j.replacedBy,'btn'):''}
      ${j.room && mine(j) && j.decision==='denied' && !j.lesson?button('Tell the room why','room-lesson',j.id,'quiet'):''}
      ${get(j.lesson)?button('Room feedback','knowledge',j.lesson,'quiet'):''}
      ${j.result?ib('Copy','Copy response','copy-reply',j.id,'',13):''}
    </div>`:''}
  </article>`
}
export function messages(thread,kind='main') {
  const target=get(thread.target)
  let last=dayLabel(target.created)
  const records=[...all('todo'),...all('roomTask')].filter(t=>t.thread===thread.id)
  const turns=jobs(thread.id)
  if(records.length)turns.push(...records)
  if(records.length)turns.sort((a,b)=>a.created-b.created)
  const history=turns.map(j=>{
    const now=dayLabel(j.created)
    const separator=last!==now?`<div class="day">${now}</div>`:''
    last=now
    return separator+(j.kind==='roomTask'?roomTaskCard(j,kind):j.kind==='todo'?taskCard(j,kind):runCard(j,kind))
  }).join('')
  const partial=kind!=='main'
  const source=kind==='page'&&get(thread.fork?.[0])
  const first=source?`<div class="page-origin"><small>From your original request</small><p>${h(source.prompt)}</p>${button('Open original chat','job',source.id,'link')}</div>`:''
  return `<div class="transcript" role="log" aria-label="${h(target.name)} conversation" data-scroll="${kind}-${thread.id}" data-bottom>
    <div class="history">${kind==='page'?first:partial?(history?'':`<div class="bubble">${h(kind==='side'?'What would you like to explore?':greeting(target))}</div>`):intro(target,thread)}${history}${!partial&&thread.type==='main'?(target.lead?firstCard()+suggestion(true):setupCard(target)):''}</div>
  </div>`
}
function commands(thread) {
  const agent=actorFor(thread)
  const owner=mine(agent)
  return `${ib('Plus','Add to message','compose-plus',thread.id,'',16)}
    ${button(icon('Shield',14)+h(agent.permission)+icon('ChevronDown',11),'permission',agent.id,'permission-chip',disabled(!owner))}
    <div class="fill"></div>${button(icon('SquareTerminal',14)+`<span class="clip">${h(thread.model||agent.model)}</span>`+icon('ChevronDown',11),'model','thread|'+thread.id,'model-chip')}
    ${ib('Mic','Voice input requires a connected dictation service','voice',thread.id,'voice',16)}`
}
export function composer(thread,kind='main'){
  const d=draft(thread.id)
  const target=get(thread.target)
  const page=thread.type==='page'
  const running=jobs(thread.id).find(j=>mine(j) && ['running','queued'].includes(j.status))
  const hint=page?'Ask about this page or propose a change':running?`Queue a message for when ${running.agentName} finishes`:`Message ${target.name}`
  const chips=[...d.attachments.map(id=>['file',id,get(id)?.name||'Unavailable']),['delegate',d.delegate,get(d.delegate)?.name||'Unavailable agent'],
    ['handoff',d.handoff,'Previous result'],['skill',d.skill,get(d.skill)?.name||d.skill]].filter(([,id])=>id)
  return `<div class="compose-wrap">
    <form class="composer ${kind==='main'?'':'mini'}" data-thread="${thread.id}" data-context="${kind}">
      ${chips.length?`<div class="chips flex wrap">${chips.map(([type,key,name])=>button(h(name)+icon('X',12),'remove-chip',thread.id+'|'+type+'|'+key,'btn')).join('')}</div>`:''}
      <textarea rows="1" maxlength="32000" data-focus="msg-${kind}-${thread.id}" placeholder="${h(hint)}" aria-label="${h(hint)}">${h(d.text)}</textarea>
      <div class="composer-bar">${kind==='main'?commands(thread):''}
        <button type="submit" aria-label="${running&&!d.text?'Stop':'Send'}" class="send" ${disabled(d.sending||(!running && !d.text.trim()))}>${icon(running&&!d.text?'Square':'ArrowUp',16,2)}</button>
      </div>
    </form>
  </div>`
}
function resize(box) {
  box.style.height='auto'
  box.style.height=Math.min(box.scrollHeight,172)+'px'
}
function syncComposer(el) {
  const container=el.closest('.composer'), id=container.dataset.thread
  const d=draft(id)
  const running=jobs(id).some(j=>mine(j)&&['queued','running'].includes(j.status))
  if(d.text!==el.value) d.nonce=null
  d.text=el.value
  signalDraft(id)
  for (const form of $$('.composer[data-thread="'+id+'"]')) {
    const other=$('textarea',form)
    if(other!==el) other.value=el.value
    resize(other)
    const send=$('.send',form)
    send.disabled=d.sending||(!d.text.trim() && !running)
    send.innerHTML=icon(running&&!d.text?'Square':'ArrowUp',16,2)
    send.setAttribute('aria-label',running&&!d.text?'Stop':'Send')
  }
}
export function focusComposer(id,kind='main',text=null,{reveal=true}={}) {
  const selector='.composer[data-thread="'+id+'"][data-context="'+kind+'"] textarea'
  let el=$(selector)
  if(!el) return
  // New schedule and Add reply to main chat both put text in the main
  // composer. A narrow panel covers it, so dismiss that overlay first.
  const panel=kind==='main' && $('.chat>.panel')
  if(panel && getComputedStyle(panel).position==='absolute'){
    if(!reveal)return
    fire('toggle-panel')
    el=$(selector)
    if(!el)return
  }
  if(text!==null){el.value=text;syncComposer(el)}
  el.focus()
  el.setSelectionRange(el.value.length,el.value.length)
}
export function syncComposers(root=document){
  for(const el of $$('.composer textarea',root))if(el.value.includes('\n') || el.value.length>30)resize(el)
}
afterDraw(syncComposers)
document.addEventListener('input',e=>{ if(e.target.matches('.composer textarea')) syncComposer(e.target) })
document.addEventListener('keydown',e=>{
  if(!e.target.matches('.composer textarea') || e.isComposing || e.key!=='Enter' || e.shiftKey) return
  if(s.ws.personal.send==='Mod+Enter' && !(e.ctrlKey || e.metaKey)) return
  e.preventDefault()
  e.target.form.requestSubmit()
})
document.addEventListener('submit',guard(async e=>{
  const form=e.target
  if(!form.matches('.composer')) return
  const {thread:id,context}=form.dataset, d=draft(id)
  if(d.sending) return
  if(!d.text.trim()){
    const j=jobs(id).find(j=>mine(j)&&['running','queued'].includes(j.status))
    if(j) await fire('stop',j.id)
    return
  }
  if(get(id)?.type!=='page'&&isScheduledAsk(d.text)){
    if(d.attachments?.length||d.delegate||d.skill||d.handoff)
      return toast('Remove the attachments, skill or delegation before preparing a schedule.',true)
    return fire('schedule-prompt',id)
  }
  const text=d.text
  const wid=s.ws.id
  d.sending=true
  const nonce=d.nonce ||= crypto.randomUUID()
  signalDraft(id)
  $('.send',form).disabled=true
  try {
    const pageVersion=get(get(id)?.page)?.version
    await action('job.send',{thread:id,pageVersion,prompt:text,delegate:d.delegate,attachments:d.attachments,skill:d.skill,handoff:d.handoff},{nonce})
    if(s.ws?.id!==wid)return
    if(d.nonce===nonce) s.drafts.delete(id)
    d.sending=false
    signalDraft(id)
    document.dispatchEvent(new CustomEvent('sent'))
    draw()
    // A slow send must not dismiss a panel opened while it was in flight.
    focusComposer(id,context,null,{reveal:false})
    for(const log of $$('.transcript[data-scroll$="'+id+'"]')) log.scrollTop=log.scrollHeight
  } finally {
    if(d.sending && wid===s.ws?.id) {
      d.sending=false
      // A revision or an offline event can replace the DOM during a send.
      const live=$('.composer[data-thread="'+id+'"] textarea')
      if(live)syncComposer(live)
    }
  }
}))

on('steps',id=>{expanded.set(id,!(expanded.get(id)??s.ws.personal.steps));draw()})
on('receipt',id=>{
  const j=get(id)
  dialog('Run receipt',`<div class="stack receipt" data-job="${j.id}"><div class="line"><span class="flex">${face(get(j.agent),28)}${h(j.agentName)}</span><span class="pill">${j.status}</span></div>
    <p>${h(j.prompt)}</p><small>${date(j.created)} · ${clock(j.created)} · ${h(j.model)} · ${h(j.location)} · ${h(j.permission)}</small>
    ${j.answer?`<p>Answer · ${h(j.answer)}</p>`:''}
    ${j.steps.map(st=>`<div class="flex"><small>${clock(st.at)}</small> ${h(st.tool)} ${h(st.text)}</div>`).join('')}
    ${j.proposal?`<details><summary>${h(j.proposal.name)} · ${h(j.decision||'pending')}</summary>${j.proposal.to?`<p>To · ${h(j.proposal.to.join(', '))}</p>${j.proposal.cc.length?`<p>Cc · ${h(j.proposal.cc.join(', '))}</p>`:''}`:''}<pre>${h(j.proposal.text)}</pre></details>`:''}
    ${j.fileResult?`<small>Created · ${h(j.folderTarget.name)} / ${h(j.fileResult.name)} · ${j.fileResult.bytes} bytes · ${clock(j.fileResult.at)}</small>`:''}
    ${j.usage?`<small>Prompt tokens ${h(j.usage.prompt_eval_count??'unreported')} · Reply tokens ${h(j.usage.eval_count??'unreported')}</small>`:''}
    ${browserReceipt(j)}${workCards(j)}<div>${responseText(j)}</div>${invoiceReference(j)}${outputLink(j)}${links(j)}
    ${j.handoff && get(j.handoff)?button('Handed-off result','receipt',j.handoff,'btn'):''}
    ${j.historyIds?.length?`<details><summary>Earlier messages · ${j.historyIds.length}</summary>${j.historyIds.filter(get).map(key=>row('MessageCircle',get(key).prompt.slice(0,90),'receipt',key)).join('')}</details>`:''}
    ${j.replacedBy && get(j.replacedBy)?button(j.invoiceRequest&&get(j.replacedBy).invoiceReport?'Latest invoice review':'Replacement request','job',j.replacedBy,'btn'):''}
    ${(j.revises||j.supersedes) && get(j.revises||j.supersedes)?button('Previous request','receipt',j.revises||j.supersedes,'btn'):''}
    ${j.retryOf && get(j.retryOf)?button('Original attempt','receipt',j.retryOf,'btn'):''}
    ${j.schedule?`<details><summary>Details for support</summary>
      <small class="prewrap">Run ${h(j.id)}<br>Schedule ${h(j.schedule)}<br>${h(j.trigger||'Scheduled')} · ${new Date(j.scheduledFor||j.created).toISOString()}<br>Agent version ${j.configVersion}</small></details>
      ${get(j.schedule)?button('Open schedule','schedule',j.schedule,'btn'):''}`:''}
    ${button('Open conversation','job',id,'btn')}</div>`,{form:false,width:520})
})
on('job-thread',async id=>{
  const j=get(id)
  const t=await action('thread.new',{parent:j.thread,type:'job',job:id})
  showThread(t)
})
on('copy-reply',async id=>{await navigator.clipboard.writeText(get(id).result);toast('Response copied')})
on('voice',()=>toast('Voice input is disconnected. You can use system dictation in the message field.'))
on('stop',id=>action('job.stop',rev(get(id))))
on('retry-job',id=>action('job.retry',{id}))
function threadHasWorkflow(id){
  const room=get(id)?.room
  return room && all('workflow').some(f=>f.room===room&&!f.paused)
}
const recipient=id=>get(draft(id).delegate)||actorFor(get(id))
on('compose-plus',(id,el)=>{
  const a=recipient(id)
  menu(el,`${row('Paperclip','Attach files','attach',id)}${row('Folder','From Artifacts','from-library',id)}
  ${actorFor(get(id)).tools.includes('Delegation')?row('UsersRound','Delegate','delegate',id):''}${saveChoice(id,a)}${browseChoice(id)}
  ${!get(id).room && !draft(id).delegate && mine(a) && a.tools.includes('Drafts') && a.permission!=='Read only'?row('Mail','Prepare email draft','mail-new',id):''}
  ${a.skills.some(activeSkill)?row('WandSparkles','Use a skill','use-skill',id):''}
  ${threadHasWorkflow(id)?row('ListChecks','Run workflow','prefill',id+'|work'):''}
  <hr><small>Local tools</small>${localCommands(a,get(id)).map(([glyph,name,tool])=>row(glyph,name,'prefill',id+'|'+tool)).join('')}`,{above:true,width:240})
})
on('prefill',key=>{
  const [id,tool]=key.split('|')
  const rest=draft(id).text.replace(/^\/[\w-]+(?:\s+|$)/,'')
  focusComposer(id,'main','/'+tool+' '+rest)
})
on('handoff',id=>delegates(get(id).thread,id))
on('delegate',id=>delegates(id))
function delegates(id,prior=''){
  const list=availableRecipients(get(id))
  if(!list.length)return toast('Delegation is off for this agent.',true)
  const source=get(prior)
  const details=source?`<div class="card"><small>Result from ${h(source.agentName)}</small><p>${h(source.result.slice(0,280))}${source.result.length>280?'…':''}</p></div>`:''
  dialog('Delegate',`<p class="dialog-hint">Share your next message${source?', this result':''} and the files you select. The agent can use its own approved sources. The result returns here.</p>
    ${details}${list.map(a=>button(`${face(a,26)}<span>${h(a.name)}</span>${icon('ChevronRight')}`,'pick-chip',id+'|delegate|'+a.id+'|'+prior,'menu-item')).join('')}`,{form:false})
}
on('use-skill',id=>{
  const a=recipient(id)
  dialog('Use a skill',a.skills.filter(activeSkill).map(key=>row('WandSparkles',get(key)?.name||key,'pick-chip',id+'|skill|'+key)).join(''),{form:false})
})
on('from-library',id=>{
  const t=get(id)
  const files=all('artifact').filter(x=>(!x.room||x.room===t.room)&&(!t.room||x.scope!=='private')&&
    (!x.agent||x.agent===(draft(id).delegate||actorFor(t).id)))
  dialog('From Artifacts',files.map(x=>row('Paperclip',x.name,'pick-chip',id+'|file|'+x.id)).join('') || '<p class="muted">No available files in this conversation.</p>',{form:false})
})
function chip(encoded,remove=false,kindOfChat='main') {
  const [id,kind,value,prior]=encoded.split('|'), d=draft(id)
  if(kind==='file'&&!remove&&d.attachments.length>=20&&!d.attachments.includes(value))
    return toast('Attach up to 20 files to one message.',true)
  if(kind==='skill'&&remove){
    const code='/'+slug(selectedSkill(value).name)
    if(d.text.split(/\s/)[0]===code)d.text=d.text.slice(code.length).trimStart()
  }
  if(kind==='file') d.attachments=remove?d.attachments.filter(x=>x!==value):[...new Set([...d.attachments,value])]
  else d[kind]=remove?'':value
  if(kind==='delegate'){
    d.handoff=remove?'':prior||''
    if(d.skill && !recipient(id).skills.includes(d.skill))d.skill=''
  }
  d.nonce=null
  signalDraft(id)
  dismiss()
  draw()
  focusComposer(id,kindOfChat)
}
on('pick-chip',key=>chip(key))
on('remove-chip',(key,el)=>chip(key,true,el.form?.dataset.context))
installOptions((item,id,kind)=>{
  if(item.type==='person'){
    const before=draft(id).text
    return assign(get(get(id)?.room),item.id,()=>{
      if(draft(id).text===before){
        draft(id).text=''
        signalDraft(id)
      }
    })
  }
  if(item.type==='local')return focusComposer(id,kind,'/'+item.id+' ')
  draft(id).text=item.type==='skill'&&item.info!=='/'?item.info+' ':''
  chip(id+'|'+item.type+'|'+item.id,false,kind)
})
async function attach(id, files) {
  const t=get(id), wid=s.ws.id
  if(files.length+draft(id).attachments.length>20)return toast('Attach up to 20 files to one message.',true)
  for(const file of files) {
    if(s.ws.id!==wid) break
    const record=await upload(wid,file,{purpose:'chat',scope:t.scope,room:t.room})
    if(s.ws.id!==wid) break
    await refresh()
    chip(id+'|file|'+record.id)
  }
}
on('attach',id=>{
  const input=document.createElement('input')
  input.type='file'
  input.multiple=true
  input.onchange=guard(()=>attach(id,input.files))
  input.click()
})
document.addEventListener('dragover',e=>{if(e.target.closest('.conversation')) e.preventDefault()})
document.addEventListener('drop',e=>{
  const form=e.target.closest('.conversation')?.querySelector('.composer')
  if(!form || !e.dataTransfer.files.length) return
  e.preventDefault()
  guard(attach)(form.dataset.thread,e.dataTransfer.files)
})
