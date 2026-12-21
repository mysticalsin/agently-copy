import {s,action,active,all,get,mine,lead,waiting,openJob,afterDraw} from './state.js'
import {$,on,h,button,ib,menu,row,dialog,field,select,area,rev,footer,clock,date,relative,toast,announce,dismiss} from './ui.js'
import {icon,face} from './icons.js'

const zone=()=>s.ws.personal.zone==='Automatic'?Intl.DateTimeFormat().resolvedOptions().timeZone:s.ws.personal.zone
const stamp=item=>item.id+'|'+item.version
const overdue=item=>item.type==='mine'?'A promise is past due':'A promise to you is past due'
const resume=item=>item.available&&!['open','upcoming'].includes(item.state)&&!active(get(item.work))
const clearable=()=>waiting().filter(t=>t.kind==='todo'&&t.type==='todo')
export const canClear=()=>!!clearable().length
export const hiddenTasks=()=>all('todo').filter(t=>!t.available||t.state!=='open').sort((a,b)=>b.updated-a.updated)
const keyFor=(item,choice)=>stamp(item)+'|'+choice
const decide=(item,choice,label,cls='quiet')=>button(label,'decide-task',keyFor(item,choice),cls)
const options=item=>ib('Ellipsis','To-do options','task-options',stamp(item),'',15,'aria-haspopup="menu"')
const label=item=>item.type==='todo'?'To-do':item.state==='open'?overdue(item):item.type==='mine'?'My promise':'Promise to me'
const stateName=item=>!item.available?'Source changed':({
  open:'Needs you',upcoming:'Upcoming',snoozed:'Snoozed until '+date(item.wake)+' at '+clock(item.wake),
  delegated:'Delegated to Linus',done:'Done',dismissed:'Dismissed','not-promise':'Not a promise'
})[item.state]
function latest(key){
  const [id,version]=key.split('|')
  const item=get(id)
  if(item?.kind==='todo'&&item.version===Number(version))return item
  toast('This item changed. Open the latest version.',true)
}

export function taskTicket(item,archived=false){
  return `<div class="ticket todo-ticket">
    ${button(face(get(item.agent),24)+`<span class="fill">
      <strong class="clip">${h(item.title)}</strong>
      <span class="clip">${h(archived?stateName(item):label(item))} · ${relative(item.updated)}</span></span>`,
      'task-chat',item.id,'task-open')}
    ${archived&&resume(item)?decide(item,'restore','Restore'):''}
    ${!archived&&item.type==='todo'?options(item):''}
  </div>`
}
export function taskCard(item,kind){
  const work=get(item.work),source=get(item.note),draft=get(item.followup)
  const editable=item.available&&['open','snoozed','upcoming'].includes(item.state)
  const outcome=item.state==='open'?'':stateName(item)
  const link=source?button(icon('Brain',14)+h(source.title),'knowledge',source.id,'link'):''
  return `<article class="todo-card" tabindex="-1" data-todo="${item.id}" data-focus="todo-${kind}-${item.id}" aria-label="${h(label(item))}">
    <div class="line"><small>${h(label(item))}</small>
      ${editable&&item.type==='todo'?options(item):''}</div>
    <h3>${h(item.title)}</h3>${item.text?`<p>${h(item.text)}</p>`:''}
    ${item.due?`<small>Due ${h(item.due)} · ${h(item.zone)}</small>`:''}
    ${link}
    ${outcome||!item.available?`<small>${h(stateName(item))}</small>`:''}
    <div class="flex wrap">
      ${item.available&&item.state==='open'&&item.type!=='theirs'?decide(item,'done','Mark done','btn'):''}
      ${item.available&&item.state==='open'&&item.type==='theirs'&&!active(draft)?
        button('Follow up','followup-promise',stamp(item),'btn'):''}
      ${draft?button(active(draft)?'Review draft':'Open draft request','job',draft.id,'btn'):''}
      ${work?button('Linus · '+work.status,'job',work.id,'btn'):''}
      ${editable&&item.note?button('Edit','edit-task',stamp(item),'quiet')+decide(item,'not-promise','Not a promise'):''}
      ${item.note&&['open','snoozed','upcoming'].includes(item.state)?decide(item,'dismiss','Dismiss'):''}
      ${resume(item)?decide(item,'restore','Restore','btn'):''}
    </div>
  </article>`
}
export function promiseStatus(k){
  const linus=lead()
  if(!mine(k)||k.scope!=='private'||k.agent&&k.agent!==linus?.id||!linus?.tools.includes('Brain')||
     k.state!=='approved'||!get(k.source)?.enabled||get(k.source)?.folder)return ''
  const records=all('todo').filter(t=>t.note===k.id&&t.available)
  const pending=records.some(t=>!['done','dismissed','not-promise'].includes(t.state))
  return `<div class="promise-record">
    ${records.map(t=>button(`<span class="clip">${h(t.title)}</span><small>${h(stateName(t))}</small>`,'task-chat',t.id,'line')).join('')}
    ${pending?'':button('Track a promise','track-promise',stamp(k),'quiet')}
  </div>`
}

function form({note,item}={}){
  const promise=note||item?.note, wid=s.ws.id,nonce=crypto.randomUUID()
  const title=item?'Edit '+(promise?'promise':'to-do'):promise?'Track a promise':'Add a to-do'
  const copy=promise?'Choose a due date. Linus shows the promise in Needs you after that day ends. The card keeps a link to this version of your note.':
    'Private to you. Appears in Linus’s chat and Needs you. A dated to-do appears in Needs you two days before it is due.'
  const box=dialog(title,`<p class="dialog-hint">${copy}</p>
    ${note?`<small>${h(note.title)}</small>${select('type','Who made the promise?',[['mine','I did'],['theirs','Someone promised me']],'mine')}`:''}
    ${field('title','Title',item?.title,'required maxlength="160" autofocus')}
    ${area('text','Details',item?.text,'rows="4" maxlength="4000"')}
    ${field('due','Due date',item?.due,'type="date" min="1970-01-01" max="9998-12-31" '+(promise?'required':''))}
    <small>${h(zone())}${item?.state==='snoozed'?' · Saving replaces the snooze with this due date.':''}</small>
    ${footer(item?'Save':promise?'Track promise':'Add to-do')}`,{
    submit:async values=>{
      const spec={...values,zone:zone()}
      if(note)spec.note=rev(note)
      const saved=item?await action('todo.edit',{...rev(item),...spec}):await action('todo.create',spec,{nonce})
      if(!box.isConnected||wid!==s.ws?.id)return
      if(note)openJob(saved)
      else {
        toast(saved.state==='upcoming'?'Saved for later in Linus’s chat':'Saved in Needs you')
        dismiss()
        $('.todo-ticket [data-key="'+saved.id+'"]')?.focus()
      }
    }
  })
  if(note)box.dataset.promiseNote=note.id
}
on('add-task',()=>form())
on('edit-task',key=>{
  const item=latest(key)
  if(item)form({item})
})
on('track-promise',key=>{
  const [id,version]=key.split('|'),note=get(id)
  if(note?.kind!=='knowledge'||note.version!==Number(version))return toast('Open the latest version of this note.',true)
  form({note})
})
afterDraw(()=>{
  const box=$('#dialog [data-promise-note]')
  if(box&&!get(box.dataset.promiseNote))dismiss()
})
on('task-chat',id=>openJob(get(id)))
on('task-options',(key,el)=>{
  const item=latest(key)
  if(!item)return
  const choice=(glyph,title,action)=>row(glyph,title,'decide-task',keyFor(item,action))
  menu(el,choice('Check','Mark done','done')+choice('Clock3','Remind me tomorrow','tomorrow')+
    choice('CalendarDays','Next week','week')+choice('X','Dismiss','dismiss')+
    (item.state==='open'?row('Bot','Delegate with instructions','delegate-task',key):'')+
    '<hr>'+row('Pencil','Edit to-do','edit-task',key)+row('MessageCircle','Open in chat','task-chat',item.id),
    {align:'end',label:'To-do options',width:256})
})
on('decide-task',async key=>{
  const item=latest(key)
  if(!item)return
  const wid=s.ws.id
  const result=await action('todo.decide',{...rev(item),choice:key.split('|')[2],zone:zone()})
  if(s.ws?.id!==wid)return
  announce(stateName(result))
  if($('#dialog[open]'))return
  const card=$('[data-todo="'+item.id+'"]')
  const target=card||$('.attention-tickets button')||$('[data-cmd=attention-menu]')
  target?.focus({preventScroll:true})
})
on('delegate-task',key=>{
  const item=latest(key)
  if(!item)return
  const wid=s.ws.id,nonce=crypto.randomUUID()
  const box=dialog('Delegate to Linus',`<div class="stack"><strong>${h(item.title)}</strong>
    <p>${h(item.text)}</p></div>
    ${area('instructions','Instructions','','required rows="4" autofocus maxlength="8000" placeholder="For example, /page Project checklist"')}
    <p class="dialog-hint">Linus receives this to-do and your instructions. Use /summary to pull out the main points or /page with a title to prepare a document. Other requests depend on your configured model and tools.</p>
    ${footer('Delegate')}`,{
    submit:async values=>{
      const job=await action('todo.delegate',{...rev(item),...values},{nonce})
      if(box.isConnected&&wid===s.ws?.id)openJob(job)
    }
  })
})
on('clear-tasks',()=>{
  const list=clearable()
  if(!list.length)return toast('No to-dos to clear.')
  dialog('Clear all to-dos?',`<p>Dismiss these ${list.length} to-dos? You can restore them later. Promises, questions, drafts and approvals stay in Needs you.</p>
    <div class="stack">${list.map(t=>`<div>${h(t.title)}</div>`).join('')}</div>
    ${footer('Clear all')}`,{
    submit:async()=>{
      await action('todo.clear',{items:list.map(rev)})
      toast('Moved to Deferred')
    }
  })
})
