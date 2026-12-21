import {s,preference,action} from './state.js'
import {on,guard,h,button,ib,segment,choices,toast} from './ui.js'
import {icon} from './icons.js'

export const block=(heading,body,detail='',extra='',cls='')=>
  `<section class="setting-block ${cls}"><div class="block-title"><h3>${h(heading)}</h3>${detail?`<small>${h(detail)}</small>`:''}<div class="fill"></div>${extra}</div>
    <div class="setting-box">${body}</div></section>`
export const setting=(label,desc,control='',cls='')=>
  `<div class="setting-row ${cls}"><div class="fill"><h4>${h(label)}</h4>${desc?`<p>${h(desc)}</p>`:''}</div>${control}</div>`
export const muted=(value)=>`<span class="setting-value">${h(value)}</span>`
export const open=(text,cmd,key='',arrow=false)=>button(h(text)+(arrow?icon('ChevronRight',14):''),cmd,key,'quiet')
export const toggle=(key,label,group='personal')=>{
  const current=s.ws[group][key]
  return button('<i></i>','setting',group+'|'+key+'|'+!current,'switch',`role="switch" aria-label="${h(label)}" aria-checked="${current}"`)
}
export function selectPref(key,label,opts,group='personal') {
  const v=s.ws[group][key]
  return `<select data-preference="${group}|${key}" aria-label="${h(label)}" data-focus="pref-${key}">${choices(opts,v)}</select>`
}
export const choicesPref=(key,label,opts,group='personal')=>{
  const v=s.ws[group][key]
  const buttons=opts.map(o=>{
    const [val,text]=Array.isArray(o)?o:[o,o]
    return button(h(text),'setting',group+'|'+key+'|'+val,val===v?'active':'',`aria-pressed="${val===v}"`)
  })
  return `<div class="segment" role="group" aria-label="${h(label)}">${buttons.join('')}</div>`
}
export const range=(key,label,min,max,step=1)=>{
  const val=s.ws.personal[key]
  return `<label class="flex"><input type="range" aria-label="${h(label)}" value="${val}" min="${min}" max="${max}" step="${step}" data-preference="personal|${key}" data-focus="pref-${key}"><span class="range-value">${val}%</span></label>`
}
let last
export async function change(group,values){
  const previous=(await preference(group,values)).previous
  if(group==='personal' || group==='workspace'){
    last={group,previous,wid:s.ws.id}
    const item=document.createElement('div')
    item.className='toast flex'
    item.innerHTML=`Saved ${button('Undo','undo-setting','','link')}`
    document.querySelector('#saved-toast')?.remove()
    item.id='saved-toast'
    document.querySelector('#alerts').append(item)
    setTimeout(()=>item.remove(),3300)
  }
}
on('undo-setting',async()=>{
  document.querySelector('#saved-toast')?.remove()
  if(last && last.wid===s.ws.id) await preference(last.group,last.previous)
  last=null
})
function update(group,key,raw) {
  const value=typeof s.ws[group][key]==='string'?raw:JSON.parse(raw)
  return change(group,{[key]:value})
}
on('setting',key=>update(...key.split('|')))
document.addEventListener('change',guard(event=>{
  const el=event.target
  if(el.matches('[data-preference]')) return update(...el.dataset.preference.split('|'),el.value)
}))
document.addEventListener('input',event=>{
  const el=event.target
  if(el.matches('[type=range][data-preference]'))el.nextElementSibling.textContent=el.value+'%'
})
export function imageInput(key,group='personal'){
  const input=document.createElement('input')
  input.type='file'
  input.accept='image/png,image/jpeg,image/webp'
  input.onchange=guard(async()=>{
    const f=input.files[0]
    if(!f)return
    if(f.size>215000)throw new Error('Use a PNG, JPEG or WebP file up to 215 KB.')
    const data=await new Promise((resolve,reject)=>{
      const r=new FileReader()
      r.onerror=()=>reject(new Error('The image couldn’t be read.'))
      r.onload=()=>resolve(r.result)
      r.readAsDataURL(f)
    })
    const image=new Image()
    image.src=data
    await image.decode()
    await change(group,{[key]:data})
  })
  input.click()
}
