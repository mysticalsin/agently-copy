import {icon} from './icons.js'
import {mainThread,draft,s,get,action,mine,draw} from './state.js'
import {$,h,on,button,rev,toast,announce} from './ui.js'

// Suggestions are original starting points for the available local tools.
// No provider access is inferred from the name or role of a specialist.
const examples={
  'Meeting prep':['meeting-prep','','Add a topic for a read-only brief. Participants and a goal are optional.'],
  'Research partner':['search','current project decisions','Name the question or topic to look up in approved knowledge.'],
  'Company writer':['draft','First article','Add your own text or attach a writing sample. You can review the draft here.'],
  'Security review':['search','published policies and controls','Search approved company answers. Check each source before using it.'],
  'Launch desk':['actions','launch milestones','Attach release notes to identify the steps still open.'],
  'Pricing desk':['search','price list discounts','Find approved prices and discount rules.'],
  'Collections':['collections','','Attach a private invoice CSV. You can filter by age with /collections over 30 days.'],
  'Bookkeeper':['month-close','','Attach a ledger CSV for the previous month, or add YYYY-MM to choose one.'],
  'Ops runner':['actions','meeting actions owners due dates','Attach meeting notes to find action items.'],
  'Recruiter':['actions','interview next steps','Attach interview notes to review follow-ups.'],
  'Customer success':['summary','renewal risks questions','Attach an account update to look for renewal risks.'],
  'Inbox triage':['actions','reply follow up','Attach a text copy of a message to identify requests.'],
  'Weekly numbers':['weekly-numbers','','Attach a ledger CSV to compare the last two complete weeks, or add the Monday date as YYYY-MM-DD.'],
  'Bug triage':['actions','issues next steps','Attach a list of issues to extract requested fixes.'],
  'Social':['draft','Weekly posts','Add copy or attach a draft before reviewing it here.']
}

function starter(agent){
  if(!agent||agent.archived||!mine(agent))return
  const thread=mainThread(agent.id)
  if(!thread?.firstJob||thread.closed||thread.firstJob!==agent.template||!mine(thread))return
  const spec=s.catalog.agents.find(a=>a.name===thread.firstJob)
  const example=examples[spec?.name]
  if(!spec||!example)return
  let [command,topic,detail]=example
  const can=tool=>agent.tools.includes(tool)
  if(command==='draft'&&(!can('Drafts')||agent.permission==='Read only')){
    command='summary'
    topic='voice examples'
    detail='Drafts are off. Review passages from writing samples instead.'
  }
  if(command==='search'&&!can('Brain')){
    command='summary'
    detail='Brain access is off. Attach files to read relevant passages.'
  }
  if(!can('Attachments')&&['weekly-numbers','month-close','collections'].includes(command)){
    command='search'
    topic='financial reports'
    detail='Attachments are off. Find approved notes or enable Attachments to read a ledger.'
  }
  if(!can('Attachments')&&!can('Brain')&&!['draft','meeting-prep'].includes(command)){
    command='help'
    topic=''
    detail='Brain and attachments are off. Review local commands or change the tools in agent settings.'
  }
  if(!can('Attachments')&&command==='draft')detail='Add your text after the title or send the title first to be asked for the text.'
  if(!can('Attachments')&&['summary','actions'].includes(command))detail='Use keywords to find passages in approved knowledge.'
  return {thread,spec,detail,request:('/'+command+' '+topic).trim()}
}

function commandDetails(request,agent){
  if(request==='/meeting-prep'){
    const sources=[]
    if(agent.tools.includes('Brain'))sources.push('matching approved notes')
    if(agent.tools.includes('Attachments'))sources.push('text files you attach')
    return `<details><summary>Example and sources</summary>
      <p><code>/meeting-prep Juniper | Ada and Bo | Agree on a renewal date</code></p>
      <p>${sources.length?'The brief uses '+sources.join(' and ')+'.':'Only your message is available. Brain and attachments are off.'}</p></details>`
  }
  if(request!=='/collections')return ''
  return `<details><summary>Invoice columns</summary><p>id, account, email, due, amount, currency, status</p>
    <p>Use a unique ID, a due date in YYYY-MM-DD, the outstanding amount and one of open, paid, void or disputed. New reports withdraw pending reminders from the previous snapshot.</p></details>`
}

export function firstJobCard(agent){
  const job=starter(agent)
  if(!job)return ''
  const {thread,spec,request,detail}=job
  const split=s.extra.length>0
  const expanded=!split||!!s.filters.firstJobOpen?.[thread.id]
  const title=split?button('Try a first task'+icon(expanded?'ChevronUp':'ChevronDown',14),
    'toggle-first-job',thread.id,'quiet',`aria-expanded="${expanded}" aria-controls="first-${thread.id}"`):
    '<h3>Try a first task</h3>'
  return `<section class="request first-job ${split?'condensed':''}" aria-label="First task">
    <div class="line">${title}${button('Dismiss','dismiss-first-job',thread.id,'quiet')}</div>
    <div class="first-job-body" id="first-${thread.id}" ${expanded?'':'hidden'}>
    ${spec.apps.length?`<p>Disconnected · ${spec.apps.map(h).join(', ')}. You can work with local data.</p>`:''}
    <p>${h(detail)}</p>
    ${commandDetails(request,agent)}
    ${['Bookkeeper','Weekly numbers'].includes(agent.template)&&agent.tools.includes('Attachments')?
      `<details><summary>Ledger columns</summary><p>id, date, type, status, amount, currency, account, category</p>
        <p>Use a unique ID and YYYY-MM-DD for each payment, payout or refund. Set status to settled, pending or failed.</p></details>`:''}
    <div class="line"><code>${h(request)}</code>${button('Use prompt','first-job',agent.id,'btn')}</div>
    </div>
  </section>`
}

on('toggle-first-job',thread=>{
  s.filters.firstJobOpen||={}
  s.filters.firstJobOpen[thread]=!s.filters.firstJobOpen[thread]
  draw()
  $(`[data-cmd="toggle-first-job"][data-key="${thread}"]`)?.scrollIntoView({block:'nearest'})
})

export function offerFirstJob(id,automatic=true){
  const job=starter(get(id))
  if(!job||(automatic&&job.spec.apps.length))return
  const input=$(`.composer[data-thread="${job.thread.id}"][data-context="main"] textarea`)
  if(!input)return
  const d=draft(job.thread.id)
  if(input.value||d.text||d.sending||d.delegate||d.handoff||(automatic&&d.attachments.length)||d.skill){
    if(!automatic)toast('Your draft is still here. Clear it before using this prompt.')
    input.focus()
    return
  }
  input.value=job.request
  input.dispatchEvent(new Event('input',{bubbles:true}))
  input.focus()
  input.setSelectionRange(job.request.length,job.request.length)
  announce('First task added to your draft. Edit it before sending.')
}

on('first-job',id=>offerFirstJob(id,false))
on('dismiss-first-job',async id=>{
  const item=get(id)
  if(!item?.firstJob)return
  await action('thread.dismiss-first-job',rev(item))
  $(`.composer[data-thread="${id}"] textarea`)?.focus()
})
