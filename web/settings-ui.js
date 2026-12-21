import {ApiError} from './api.js'
import {s,preference,action} from './state.js'
import {on,guard,h,button,segment,choices,toast} from './ui.js'
import {icon} from './icons.js'

export const block=(heading,body,detail='',extra='',cls='',intro='')=>
  `<section class="setting-block ${cls}">${heading?`<div class="block-title"><h3>${h(heading)}</h3>${detail?`<small>${h(detail)}</small>`:''}<div class="fill"></div>${extra}</div>`:''}
    ${intro?`<p class="section-intro">${h(intro)}</p>`:''}<div class="setting-box">${body}</div></section>`
export const setting=(label,desc,control='',cls='',glyph='')=>
  `<div class="setting-row ${cls}">${glyph?`<span class="symbol">${icon(glyph)}</span>`:''}<div class="fill"><h4>${h(label)}</h4>${desc?`<p>${h(desc)}</p>`:''}</div>${control}</div>`
export const muted=(value)=>`<span class="setting-value">${h(value)}</span>`
export const open=(text,cmd,key='',arrow=false)=>button(h(text)+(arrow?icon('ChevronRight',14):''),cmd,key,'quiet')
export const inactiveSwitch=label=>
  `<button type="button" class="switch" role="switch" disabled aria-label="${h(label)}" aria-checked="false"><i></i></button>`
export const toggle=(key,label,group='personal')=>{
  const current=s.ws[group][key]
  return button('<i></i>','setting',group+'|'+key+'|'+!current,'switch',`role="switch" data-focus="switch-${group}-${key}" aria-label="${h(label)}" aria-checked="${current}"`)
}
export function selectPref(key,label,opts,group='personal') {
  const v=s.ws[group][key]
  return `<select data-preference="${group}|${key}" aria-label="${h(label)}" data-focus="pref-${key}">${choices(opts,v)}</select>`
}
export const choicesPref=(key,label,opts,group='personal')=>{
  const v=s.ws[group][key]
  const buttons=opts.map(o=>{
    const [val,text,glyph]=Array.isArray(o)?o:[o,o]
    const labelAttr=glyph?`aria-label="${h(text)}" title="${h(text)}" `:''
    return button(h(glyph||text),'setting',group+'|'+key+'|'+val,val===v?'active':'',`${labelAttr}aria-pressed="${val===v}" data-focus="choice-${group}-${key}-${h(val)}"`)
  })
  return `<div class="segment" role="group" aria-label="${h(label)}">${buttons.join('')}</div>`
}
export const range=(key,label,min,max,step=1)=>{
  const val=s.ws.personal[key]
  return `<label class="flex"><input type="range" aria-label="${h(label)}" value="${val}" min="${min}" max="${max}" step="${step}" data-preference="personal|${key}" data-focus="pref-${key}"><span class="range-value">${val}%</span></label>`
}
let last
function clearUndo(){
  last=null
  document.querySelector('#saved-toast')?.remove()
}
window.addEventListener('workspace-changing',clearUndo)
export async function change(group,values,expected){
  const wid=s.ws.id
  const {previous,saved}=expected?
    await action('settings',{group,values,previous:expected},{session:group==='personal'}):
    await preference(group,values)
  if(wid!==s.ws?.id)return
  if(group==='personal' || group==='workspace' || 'notifyAgents' in saved){
    const fields=Object.keys(saved)
    const labels={notchKey:'Notch shortcut',look:'Look',icon:'App icon',tinted:'Agent colours',scale:'Text size',parallel:'Local jobs',notify:'Notifications',notifyAgents:'Agent notifications',pause:'Notification pause',dock:'Agent dock',zone:'Time zone',links:'Link preference'}
    const label=fields.length===1 ? labels[fields[0]] || fields[0].replace(/[A-Z]/g,c=>' '+c.toLowerCase()) : fields.includes('name')?'Profile':'Settings'
    last={group,previous,saved,wid}
    const item=document.createElement('div')
    item.className='toast flex'
    item.innerHTML=`${h(label[0].toUpperCase()+label.slice(1))} saved ${button('Undo','undo-setting','','link')}`
    document.querySelector('#saved-toast')?.remove()
    item.id='saved-toast'
    document.querySelector('#alerts').append(item)
    setTimeout(()=>{if(item.isConnected)clearUndo()},4000)
  }
}
on('undo-setting',async()=>{
  const undo=last
  clearUndo()
  if(undo && undo.wid===s.ws?.id)await action('settings',{
    group:undo.group,values:undo.previous,previous:undo.saved
  },{session:undo.group==='personal'})
})
function update(group,key,raw) {
  const value=typeof s.ws[group][key]==='string'?raw:JSON.parse(raw)
  return change(group,{[key]:value})
}
on('setting',key=>update(...key.split('|')))
document.addEventListener('change',guard(event=>{
  const el=event.target
  if(el.matches('[data-preference]')){
    const [group,name]=el.dataset.preference.split('|')
    if(!el.value&&el.type==='time'){
      el.value=s.ws[group][name]
      return toast('Enter a time.',true)
    }
    return update(group,name,el.value)
  }
}))
document.addEventListener('input',event=>{
  const el=event.target
  if(el.matches('[type=range][data-preference]'))el.nextElementSibling.textContent=el.value+'%'
})
export function imageInput(key,group='personal'){
  const wid=s.ws.id,expected={[key]:s.ws[group][key]}
  const input=document.createElement('input')
  input.type='file'
  input.accept='image/png,image/jpeg,image/webp'
  input.onchange=guard(async()=>{
    const f=input.files[0]
    if(!f)return
    if(f.size>215000 || !input.accept.split(',').includes(f.type))
      throw new ApiError('Use a PNG, JPEG or WebP file up to 215 KB.',422)
    const data=await new Promise((resolve,reject)=>{
      const r=new FileReader()
      r.onerror=()=>reject(new ApiError('The image couldn’t be read.',422))
      r.onload=()=>resolve(r.result)
      r.readAsDataURL(f)
    })
    const image=new Image()
    image.src=data
    try{await image.decode()}catch{throw new ApiError('Choose a valid image.',422)}
    if(s.ws?.id===wid)await change(group,{[key]:data},expected)
  })
  input.click()
}
