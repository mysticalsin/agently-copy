import {icon} from './icons.js'

export const $ = (selector,base=document)=>base.querySelector(selector)
export const $$ = (selector,base=document)=>[...base.querySelectorAll(selector)]
export const h = value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const clamp = (n,lo,hi)=>Math.max(lo, Math.min(n,hi))
export const fields = form=>Object.fromEntries(new FormData(form))
export const rev = item=>({id:item.id,version:item.version})
export const selected = truth=>truth?' active':''
export const disabled = truth=>truth?'disabled':''
export const checked = truth=>truth?'checked':''
export const date = (stamp,opts={month:'long',day:'numeric'})=> new Date(stamp).toLocaleDateString('en-US',opts)
export const clock = stamp=>new Date(stamp).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'}).toLowerCase()
export function relative(stamp) {
  const min=Math.floor((Date.now()-stamp)/60000)
  if (min<1) return 'now'
  if (min<60) return min+'m'
  if (min<1440) return Math.floor(min/60)+'h'
  return Math.floor(min/1440)+'d'
}
export function button(body,cmd,key='',cls='',attrs='') {
  return `<button type="button" class="${cls}" data-cmd="${cmd}" data-key="${h(key)}" ${attrs}>${body}</button>`
}
export function ib(glyph,label,cmd,key='',cls='',size=16,attrs='') {
  return button(icon(glyph,size),cmd,key,'ib '+cls,`aria-label="${h(label)}" data-tip="${h(label)}" ${attrs}`)
}
export function option(value,label,sel) {
  return `<option value="${h(value)}" ${String(value)===String(sel)?'selected':''}>${h(label)}</option>`
}
export function choices(values,sel) {
  return values.map(v=>Array.isArray(v)?option(v[0],v[1],sel):option(v,v,sel)).join('')
}
export const select=(name,label,values,sel,attrs='')=>
  `<label class="field">${h(label)}<select name="${name}" ${attrs}>${choices(values,sel)}</select></label>`
export const field=(name,label,value='',attrs='')=>
  `<label class="field">${h(label)}<input name="${name}" value="${h(value)}" ${attrs}></label>`
export const area=(name,label,value='',attrs='')=>
  `<label class="field">${h(label)}<textarea name="${name}" ${attrs}>${h(value)}</textarea></label>`
export const checkbox=(name,label,truth,value='on',attrs='')=>
  `<label class="check"><input type="checkbox" name="${h(name)}" value="${h(value)}" ${checked(truth)} ${attrs}>${label}</label>`
export const row=(glyph,label,cmd,key='',right='',attrs='')=>
  button(`${glyph?icon(glyph):''}<span>${h(label)}</span>${right}`,cmd,key,'menu-item',attrs)
export const empty=(glyph,title,body,extra='')=>
  `<div class="empty"><span class="symbol">${icon(glyph,19)}</span><strong>${h(title)}</strong><p>${h(body)}</p>${extra}</div>`
export const footer=(label='Save',cancelLabel='Cancel',attrs='')=>
  `<footer class="form-end">${button(h(cancelLabel),'dismiss','','quiet')}<button class="primary" type="submit" ${attrs}>${h(label)}</button></footer>`
export const searchField=(label,attrs='')=>
  `<label class="search-field">${icon('Search',16)}<input type="search" aria-label="${h(label)}" placeholder="${h(label)}" autocomplete="off" ${attrs}></label>`
export function segment(values,current,cmd,label,cls='') {
  return `<div class="segment ${cls}" role="group" aria-label="${h(label)}">${values.map(v=>{
    const [key,text]=Array.isArray(v)?v:[v,h(v)]
    return button(text,cmd,key,selected(key===current),`aria-pressed="${key===current}"`)
  }).join('')}</div>`
}

const commands=new Map()
export function on(name,fn) {
  if (commands.has(name)) throw new Error('Duplicate command '+name)
  commands.set(name,fn)
}
export async function fire(cmd,key,el,event) {
  const handler=commands.get(cmd)
  if (!handler) throw new Error('Missing command '+cmd)
  return await handler(key,el,event)
}
export function toast(text,error=false) {
  const item=document.createElement('div')
  item.className='toast'+(error?' error':'')
  item.textContent=text
  if (error) item.setAttribute('role','alert')
  $('#alerts').append(item)
  setTimeout(()=>item.remove(),error?6500:3200)
}
export function fail(err) {
  const output=$('#dialog[open] .form-error')
  if (output) {
    output.textContent=err.message
    output.hidden=false
    output.scrollIntoView({block:'nearest'})
  } else toast(err.message,true)
  if (!('status' in err)) console.error(err)
}
export function guard(fn) { return (...args)=>Promise.resolve().then(()=>fn(...args)).catch(fail) }
export const announce=message=>$('#announcer').textContent=message

let anchor
export function closeMenu(focus=false) {
  const pop=$('#popover')
  if (!pop) return
  pop.remove()
  anchor?.setAttribute('aria-expanded','false')
  if (focus) anchor?.focus({preventScroll:true})
  anchor=null
}
export function menu(el,html,{align='start',width=220,above=false,side=false,at=null,label='Actions'}={}) {
  closeMenu()
  $('#tip').hidden=true
  anchor=el
  anchor?.setAttribute('aria-expanded','true')
  const pop=document.createElement('div')
  pop.id='popover'
  pop.className='popover'
  pop.setAttribute('role','menu')
  pop.setAttribute('aria-label',label)
  pop.style.width=width+'px'
  pop.innerHTML=html
  for (const btn of $$('button',pop)) btn.setAttribute('role','menuitem')
  const host=$('#dialog[open]') || document.body
  host.append(pop)
  const r=at || el.getBoundingClientRect()
  const {width:w,height:q}=pop.getBoundingClientRect()
  let x=align==='end'?r.right-w:r.left
  let y=(above || (r.bottom+q>innerHeight-10 && r.top>q)) ? r.top-q-6 : r.bottom+6
  if (side) {
    x=r.left-w-6>0?r.left-w-6:r.right+6
    y=r.top
  }
  pop.style.left=clamp(x,8,innerWidth-w-8)+'px'
  pop.style.top=clamp(y,8,innerHeight-q-8)+'px'
  $('input,button:not(:disabled)',pop)?.focus({preventScroll:true})
  return pop
}
let modalSequence=0
let opener
export function dialog(title,html,{cls='',width=460,submit,init,form=true,close=true,header=true}={}) {
  closeMenu()
  const dlg=$('#dialog')
  const sequence=++modalSequence
  if (!dlg.open) opener=document.activeElement
  const tag=form?'form':'div'
  dlg.className=cls
  dlg.style.width=width+'px'
  dlg.innerHTML=`<${tag} class="dialog-body">
    <div class="${header?'dialog-title':'sr'}"><h2 id="dialog-title">${h(title)}</h2>
    ${close && header ? ib('X','Close','dismiss'):''}</div>
    <div class="form-error" role="alert" hidden></div>${html}</${tag}>`
  const box=dlg.firstElementChild
  if (form) box.onsubmit=guard(async event=>{
    event.preventDefault()
    if (!submit || box.matches('[aria-busy=true]')) return
    box.setAttribute('aria-busy','true')
    const primary=$('[type="submit"]',box)
    if (primary) primary.disabled=true
    try {
      const stay=await submit(fields(box),box)
      if (stay!==false && sequence===modalSequence) dismiss()
    } finally {
      box.removeAttribute('aria-busy')
      if (primary) primary.disabled=false
    }
  })
  dlg.oncancel=event=>{
    event.preventDefault()
    if ($('#popover')) closeMenu(true)
    else if (close) dismiss()
  }
  if (!dlg.open) dlg.showModal()
  dlg.scrollTop=0
  init?.(box)
  const focus=$('[autofocus]',box)||$('input:not([type=hidden]),textarea,select,button',box)
  focus?.focus({preventScroll:true})
  return box
}
export function dismiss() {
  closeMenu()
  const dlg=$('#dialog')
  modalSequence++
  if (!dlg.open) return
  dlg.close()
  dlg.replaceChildren()
  if (opener?.isConnected) opener.focus({preventScroll:true})
}
on('dismiss',dismiss)
export function confirmAction(title,message,label,fn,danger=false) {
  dialog(title,`<p class="dialog-hint">${h(message)}</p>${footer(label)}`,{
    submit:fn,init:form=>{ if(danger) $('[type="submit"]',form).classList.add('destructive') }
  })
}

document.addEventListener('click',event=>{
  const el=event.target.closest('[data-cmd]')
  if (el && !el.disabled) {
    if (el.closest('#popover') && !el.hasAttribute('data-keep')) closeMenu()
    guard(fire)(el.dataset.cmd,el.dataset.key,el,event)
  }
})
document.addEventListener('pointerdown',event=>{
  if (!event.target.closest('#popover')) closeMenu()
  $('#tip').hidden=true
})
document.addEventListener('submit',event=>event.preventDefault())
document.addEventListener('keydown',event=>{
  if (event.key==='Escape' && $('#popover')) {
    event.preventDefault()
    event.stopImmediatePropagation()
    closeMenu(true)
    return
  }
  if (event.key==='Tab' && $('#popover')) closeMenu(true)
  if ((event.metaKey || event.ctrlKey) && event.key==='Enter' && $('#dialog[open] form')) {
    event.preventDefault()
    $('#dialog form').requestSubmit()
  }
  if (event.target.closest('#popover') && ['ArrowDown','ArrowUp','Home','End'].includes(event.key)) {
    event.preventDefault()
    const targets=$$('#popover button:not(:disabled)')
    const key=event.key
    const next=key==='Home'?0:key==='End'?targets.length-1:targets.indexOf(event.target)+(key==='ArrowUp'?-1:1)
    targets[(next+targets.length)%targets.length]?.focus()
  }
})
let tipTimer
function showTip(el) {
  clearTimeout(tipTimer)
  const tip=$('#tip')
  tip.hidden=true
  if (!el || $('#popover') || $('#dialog[open]')) return
  tipTimer=setTimeout(()=>{
    if (!el.isConnected) return
    tip.textContent=el.dataset.tip
    tip.hidden=false
    const b=el.getBoundingClientRect(), w=tip.offsetWidth
    const left=el.closest('.nav-rail')
    const right=el.closest('.tool-rail')
    const x=left?b.right+9:right?b.left-w-10:b.left+(b.width-w)/2
    const y=left||right?b.top+b.height/2-15:b.top>44?b.top-36:b.bottom+6
    tip.style.left=clamp(x,6,innerWidth-w-6)+'px'
    tip.style.top=clamp(y,4,innerHeight-35)+'px'
  },350)
}
document.addEventListener('pointerover',e=>showTip(e.target.closest('[data-tip]')))
document.addEventListener('pointerout',e=>{ if (!e.relatedTarget?.closest?.('[data-tip]')) showTip(null) })
document.addEventListener('focusin',e=>{if (e.target.matches(':focus-visible')) showTip(e.target.closest('[data-tip]'))})
window.addEventListener('resize',()=>{closeMenu();showTip(null)})
