// Keep the insertion point in the textarea. Suggestions only update a draft.
// A fully typed request still submits normally until an option is highlighted.
import {s,who,agents,afterDraw,get,draft} from './state.js'
import {activeSkill,selectedSkill,slug} from './skills.js'
import {icon,face} from './icons.js'
import {$,$$,h,announce} from './ui.js'

export function localCommands(a,thread){
  if(!a)return []
  const d=thread&&draft(thread.id)
  return [
    ...(a.template==='Meeting prep'&&thread&&!thread.room&&thread.type!=='page'&&!d.handoff&&!d.skill?
      [['CalendarDays','Prepare a meeting brief','meeting-prep']]:[]),
    ...(a.tools.includes('Attachments')&&['Collections','Ledger'].includes(a.template)&&a.owner===s.ws.actor&&thread?.target===a.id?
      [['ReceiptText','Review overdue invoices from a private CSV','collections']]:[]),
    ...(a.tools.includes('Attachments')&&a.template==='Bookkeeper'?[['Calculator','Close a month from a ledger CSV','month-close']]:[]),
    ...(a.tools.includes('Attachments')&&a.template==='Weekly numbers'?[['ChartColumn','Compare two weeks of transactions','weekly-numbers']]:[]),
    ['Search','Search Brain','search'],
    ['FileText','Prepare a page','page'],
    ['Mail','Write a draft','draft'],
    ['File','Create text file','file'],
    ['Shield','Plan a file in chat','check-file'],
    ...(a.lead?[['UsersRound','Plan a room','room'],['UsersRound','Open a room','open-room'],
      ['Pencil','Change a room','change-room'],['Inbox','What needs me?','needs']]:[]),
    ['Brain','Suggest a memory','remember'],
    ['BookOpen','Sourced brief','brief'],
    ['List','Summarize','summary'],
    ['ListChecks','Extract action items','actions'],
    ['CalendarDays','Brief me on today','today'],
    ['CircleHelp','List commands','help']
  ]
}

export function availableRecipients(thread){
  const room=get(thread.room)
  const origin=get(room?.lead||thread.target)
  if(!origin?.tools.includes('Delegation'))return []
  return agents().filter(a=>!room||room.agents.includes(a.id))
}

function options(input) {
  const thread=get(input.form.dataset.thread)
  const text=input.value
  if(!thread||thread.type==='page'||!/^([/@])[^,\n]{0,80}$/u.test(text))return []
  const d=draft(thread.id)
  if(d.sending)return []
  const q=text.slice(1).toLowerCase()
  const match=term=>term.toLowerCase().includes(q)
  if(text[0]==='@'){
    if(d.handoff)return []
    const room=get(thread.room)
    const people=room&&thread.type==='main'&&!d.attachments.length&&!d.skill&&!d.delegate?
      [room.owner,...room.members].filter(id=>id!==s.ws.actor&&(match(who(id))||match(id))).map(id=>
        ({id,name:who(id),info:'Assign task · '+id,type:'person',symbol:icon('UserRound',17)})):[]
    const recipients=availableRecipients(thread).filter(a=>match(a.name)||a.title&&match(a.title))
      .map(a=>({id:a.id,name:a.name,info:a.title||'Agent',type:'delegate',symbol:face(a,22)}))
    return [...recipients,...people]
  }
  const a=get(d.delegate||get(thread.room)?.lead||thread.target)
  if(!a||a.archived||d.skill||/\s/.test(q))return []
  // The Meeting prep agent reserves this slash command for the local brief.
  // A similarly named custom skill stays available under Add to message.
  const items=a.skills.filter(activeSkill).map(selectedSkill).filter(x=>x?.name&&
    !(a.template==='Meeting prep'&&slug(x.name)==='meeting-prep'))
  const skills=items.filter(x=>match(slug(x.name))).map(x=>({
    id:x.id,name:x.name,info:'/'+slug(x.name),type:'skill',symbol:icon('WandSparkles',17)
  }))
  const base=localCommands(a,thread).filter(([,name,key])=>match(key)||match(name))
    .filter(([, ,key])=>!items.some(x=>slug(x.name)===key))
    .map(([glyph,name,key])=>({id:key,name,info:'/'+key,type:'local',symbol:icon(glyph,17)}))
  return [...skills,...base]
}

export function installOptions(insert){
  let picker=null
  const clear=()=>{
    if(!picker)return
    const {input,box}=picker
    for(const name of ['controls','activedescendant','autocomplete','haspopup'])input.removeAttribute('aria-'+name)
    box.remove()
    picker=null
  }
  const select=index=>{
    const {input,box,items}=picker
    picker.active=(index+items.length)%items.length
    const choices=$$('[role=option]',box)
    choices.forEach((el,i)=>el.setAttribute('aria-selected',String(i===picker.active)))
    const target=choices[picker.active]
    input.setAttribute('aria-activedescendant',target.id)
    if(target.offsetTop<box.scrollTop)box.scrollTop=target.offsetTop
    if(target.offsetTop+target.offsetHeight>box.scrollTop+box.clientHeight)
      box.scrollTop=target.offsetTop+target.offsetHeight-box.clientHeight
  }
  const pick=index=>{
    const {input,items}=picker,item=items[index]
    clear()
    if(!input.isConnected||!item)return
    const current=options(input).find(o=>o.id===item.id&&o.type===item.type)
    if(!current)return announce('The option changed. Type again to see available choices.')
    const {thread,context}=input.form.dataset
    insert(current,thread,context)
  }
  const render=(input,keep=null)=>{
    clear()
    if(!input?.matches('.composer textarea')||document.activeElement!==input||
       input.selectionStart!==input.value.length||input.selectionStart!==input.selectionEnd)return
    const items=options(input)
    if(!items.length)return
    const box=document.createElement('div')
    const label=input.value.startsWith('@')?'Choose a recipient':'Skills and commands'
    box.className='composer-options'
    box.id='chat-suggestions'
    box.setAttribute('role','listbox')
    box.setAttribute('aria-label',label)
    const top=input.form.getBoundingClientRect().top
    const pane=input.closest('.float-chat,.side-branch,.conversation')
    const bound=Math.max(0,pane?.getBoundingClientRect().top||0)
    box.style.maxHeight=Math.max(74,Math.min(300,top-bound-18))+'px'
    box.innerHTML=items.map((item,i)=>`<div role="option" id="chat-option-${i}" aria-selected="false" data-index="${i}">
      ${item.symbol}<span class="clip fill">${h(item.name)}</span><small class="clip">${h(item.info)}</small></div>`).join('')
    input.setAttribute('aria-autocomplete','list')
    input.setAttribute('aria-controls',box.id)
    input.setAttribute('aria-haspopup','listbox')
    input.form.parentElement.append(box)
    picker={input,box,items,active:-1,key:input.dataset.focus}
    box.onpointerdown=e=>{if(e.target.closest('[role=option]'))e.preventDefault()}
    box.onclick=e=>{
      const item=e.target.closest('[role=option]')
      if(picker?.box===box&&item)pick(Number(item.dataset.index))
    }
    const prior=keep?items.findIndex(i=>i.id===keep.id&&i.type===keep.type):-1
    if(prior!==-1)select(prior)
  }
  document.addEventListener('input',e=>{
    if(!e.isComposing&&e.target.matches('.composer textarea'))render(e.target)
  })
  document.addEventListener('compositionstart',clear)
  document.addEventListener('compositionend',e=>render(e.target))
  document.addEventListener('pointerdown',e=>{
    if(picker&&!picker.box.contains(e.target))clear()
  },true)
  document.addEventListener('focusout',e=>{
    if(picker?.input===e.target)queueMicrotask(()=>{
      if(picker&&document.activeElement!==picker.input)clear()
    })
  })
  document.addEventListener('keydown',e=>{
    if(e.isComposing||e.defaultPrevented||e.altKey||e.shiftKey||e.ctrlKey||e.metaKey||e.target!==picker?.input)return
    const {active}=picker
    if(['ArrowDown','ArrowUp'].includes(e.key))
      select(e.key==='ArrowDown'?active+1:active<0?-1:active-1)
    else if(e.key==='Escape')clear()
    else if(['Enter','Tab'].includes(e.key)&&active>=0)pick(active)
    else {
      if(['Tab','ArrowLeft','ArrowRight','Home','End','Enter'].includes(e.key))clear()
      return
    }
    e.preventDefault()
    e.stopImmediatePropagation()
  },true)
  afterDraw(()=>{
    if(picker&&document.activeElement?.dataset.focus===picker.key)
      render(document.activeElement,picker.items[picker.active])
    else clear()
  })
  window.addEventListener('workspace-changing',clear)
  window.addEventListener('resize',clear)
}
