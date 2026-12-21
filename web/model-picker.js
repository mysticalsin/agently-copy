import {s,get,mine,action} from './state.js'
import {$,$$,on,h,dialog,footer,rev,disabled,button} from './ui.js'
import {icon} from './icons.js'

// Keep the provider in the stored value, but put the distinguishing model name first.
const display=name=>name.startsWith('Ollama · ')?name.slice('Ollama · '.length)+' · Ollama':name

// Configured choices do not imply a live connection. Availability is checked
// separately in Plans and keys, with no prompt or chat history sent.
on('model',key=>{
  const [type,id]=key.split('|')
  const obj=get(id), thread=type==='thread'
  const title=thread?'Model for this chat':'Model for '+obj.name
  const can=thread && obj.room?
    mine(get(obj.room)) || (obj.type!=='main' && mine(obj)):mine(obj)
  const choices=s.session.capabilities.models
  let value=obj.model,expanded=false
  const currentAvailable=!value || choices.includes(value)
  const detail=thread?'A chat selection takes priority over the agent’s default. Applies from the next run.':
    'Choose a model on this computer. A chat’s own pick still wins. Applies from its next run.'
  const form=dialog(title,`<p class="dialog-hint">${detail}</p>
    ${can?'':'<p class="dialog-hint">Only the owner can change this selection.</p>'}
    ${currentAvailable?'':`<p role="status" class="form-error">${h(value)} is no longer configured on this server. Select another model.</p>`}
    <label class="search-field">${icon('Search',14)}<input autofocus placeholder="Search models" aria-label="Search models" type="search" aria-controls="model-choices"></label>
    <div class="models" id="model-choices" role="group" aria-label="Configured models"></div>
    <span role="status" class="sr"></span>
    ${footer('Save','Cancel','disabled')}`,{
      width:386,cls:'model-picker',showClose:false,
      submit:()=>action(type+'.change',{...rev(obj),changes:{model:value}})
    })
  const area=$('.models',form), input=$('input',form), status=$('.sr[role=status]',form)
  const update=()=>{
    const query=input.value.trim().toLowerCase()
    const matches=choices.filter(item=>item.toLowerCase().includes(query)||display(item).toLowerCase().includes(query))
    const rows=expanded || query ? matches : matches.slice(0,3)
    // A selection made through search must still be visible after clearing it.
    if(!expanded&&!query&&matches.includes(value)&&!rows.includes(value))rows[rows.length-1]=value
    const choice=(key,label)=>`<button type="button" data-model="${h(key)}" aria-pressed="${value===key}" class="menu-item" ${disabled(!can)}><span class="clip" title="${h(label)}">${h(label)}</span>${value===key?icon('Check',14):''}</button>`
    const canExpand=!query && matches.length>3
    area.innerHTML=`<div class="line"><span>${icon('SquareTerminal',13)} On this computer</span><span>${choices.length} configured</span></div>
      ${thread&&!query?choice('','Agent default'):''}
      ${rows.map(name=>choice(name,display(name))).join('') || '<p class="no-model">No matching models</p>'}
      ${canExpand?`<button type="button" class="quiet" data-expand aria-expanded="${expanded}">${expanded?'Show fewer':'Show all '+matches.length} ${icon(expanded?'ChevronUp':'ChevronDown',12)}</button>`:''}
      ${choices.length===1 || !currentAvailable?button('Plans and keys','go','settings/plans','quiet'):''}`
    status.textContent=query?(matches.length===1?'1 model matches':matches.length+' models match'):rows.length+' of '+choices.length+' models shown'
    $('[type=submit]',form).disabled=!can || value===obj.model
  }
  area.onclick=e=>{
    const model=e.target.closest('[data-model]')
    const expand=e.target.closest('[data-expand]')
    if(model)value=model.dataset.model
    else if(expand)expanded=!expanded
    else return
    update()
    const next=expand?$('[data-expand]',area):$$('[data-model]',area).find(b=>b.dataset.model===value)
    next?.focus({preventScroll:true})
    // On expansion keep the first choices in view, even with a long catalog.
    if(expand){
      area.scrollTop=0
      if(expanded && area.scrollHeight>area.clientHeight)$('[data-model]:enabled',area)?.focus()
    }
  }
  form.onkeydown=e=>{
    if(e.metaKey||e.ctrlKey||e.altKey||e.shiftKey||e.isComposing)return
    if(e.key==='Escape' && input.value){
      e.preventDefault()
      input.value=''
      input.focus()
      update()
      return
    }
    if(!['ArrowDown','ArrowUp'].includes(e.key))return
    const targets=[input,...$$('[data-model]:enabled,[data-expand]',area)]
    const from=targets.indexOf(e.target)
    if(from<0)return
    e.preventDefault()
    targets[(from+(e.key==='ArrowUp'?-1:1)+targets.length)%targets.length].focus()
  }
  input.oninput=()=>{area.scrollTop=0;update()}
  update()
})
