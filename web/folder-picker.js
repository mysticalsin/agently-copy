import {api} from './api.js'
import {s,get,action,path,navigate,afterDraw} from './state.js'
import {$,$$,h,rev,dialog,dismiss,searchField,button,footer,on,toast} from './ui.js'
import {ValidationError} from './validation.js'
import {icon} from './icons.js'

function applies(rules,name){
  if(rules.has(name))return rules.get(name)
  let key=name.replace(/\/$/,'')
  while(key.includes('/')){
    key=key.slice(0,key.lastIndexOf('/'))
    if(rules.has(key+'/'))return rules.get(key+'/')
  }
  return rules.get('/')||false
}
export function skipped({skipped,omitted}){
  const entries=Object.entries(skipped)
  if(!entries.length&&!omitted)return ''
  return `<details class="folder-skips"><summary>View reasons · ${entries.length+omitted} skipped</summary>
    ${omitted?`<p>${omitted} hidden or potentially sensitive items omitted.</p>`:''}
    ${entries.map(([name,why])=>`<div><span>${h(name)}</span><small>${h(why)}</small></div>`).join('')}</details>`
}
function buildPicker(name,listing,plan){
  const rules=new Map(Object.entries(plan?.rules||{'/':true}))
  const files=listing.files
  const keys=['/',...listing.directories,...files.map(f=>f.path)].sort((a,b)=>a==='/'?-1:b==='/'?1:a.localeCompare(b))
  const byKey=new Map(files.map(file=>[file.path,file.size]))
  const checked=key=>applies(rules,key)
  const option=(key,i)=>{
    const directory=key.endsWith('/')
    const detail=directory?'Include new files':Math.max(1,Math.round(byKey.get(key)/1000))+' KB'
    return `<label class="folder-choice"><input type="checkbox" value="${i}">
      ${icon(directory?'Folder':'FileText',15)}<span>${h(key==='/'?name+'/':key)}</span>
      <small>${detail}</small></label>`
  }
  const form=dialog('Choose files',`<p class="dialog-hint">Only you can see these copies. A checked folder includes new files. Changes here never edit your originals. Files you uncheck leave the synced collection on its next scan.</p>
    ${searchField('Find a file…','autofocus')}
    <div class="flex wrap"><button type="button" class="quiet" name="all">Select all</button>
      <button type="button" class="quiet" name="none">Deselect all</button>
      <div class="fill"></div><small class="folder-total" role="status"></small></div>
    <div class="folder-checks" role="group" aria-label="Folder contents">${keys.map(option).join('')}</div>
    ${skipped(listing)}
    <small>Choose up to 256 files and 100 MB in total. Use a dedicated folder with no private keys or passwords. Automatic filters can miss sensitive information.</small>
    ${footer(plan?'Save selection':'Connect folder') }`,{width:652,cls:'choose-folder',submit:async()=>{
      const wid=s.ws.id
      const data={rules:Object.fromEntries(rules)}
      const result=plan?await action('folder.choose',{...rev(plan),...data}):
        await action('folder.connect',{name,binding:listing.binding,...data})
      if(wid===s.ws?.id&&form.isConnected)navigate('brain/folder/'+result.id)
    }})
  if(plan)form.dataset.plan=plan.id
  const boxes=$$('.folder-choice input',form)
  function update(){
    let count=0,size=0
    const mixed=new Set()
    for(const f of files){
      const value=checked(f.path)
      if(value){count++;size+=f.size}
      if(checked('/')!==value)mixed.add('/')
      let path=f.path
      while(path.includes('/')){
        path=path.slice(0,path.lastIndexOf('/'))
        if(checked(path+'/')!==value)mixed.add(path+'/')
      }
    }
    boxes.forEach((box,i)=>{
      box.checked=checked(keys[i])
      box.indeterminate=mixed.has(keys[i])
    })
    const total=$('.folder-total',form)
    const over=count>256||size>100000000
    total.textContent=count+' of '+files.length+' files · '+(size/1000000).toFixed(2)+' MB'
    total.classList.toggle('danger',over)
    $('[type=submit]',form).disabled=over||![...rules.values()].some(Boolean)
  }
  $('.folder-checks',form).onchange=event=>{
    const key=keys[+event.target.value]
    if(key==='/')rules.clear()
    else if(key.endsWith('/'))for(const other of rules.keys())if(other.startsWith(key))rules.delete(other)
    rules.set(key,event.target.checked)
    update()
  }
  const reset=check=>{rules.clear();rules.set('/',check);update()}
  form.elements.all.onclick=()=>reset(true)
  form.elements.none.onclick=()=>reset(false)
  $('input[type=search]',form).oninput=event=>{
    const q=event.target.value.trim().toLowerCase()
    boxes.forEach((box,i)=>box.closest('label').hidden=!keys[i].toLowerCase().includes(q))
  }
  update()
}
async function choose(name,plan){
  const wid=s.ws.id
  const box=dialog('Choose files','<p role="status">Checking names and sizes…</p>',{form:false})
  try{
    const listing=await api(path()+'/folder-files',{name})
    if(!box.isConnected||s.ws?.id!==wid)return
    if(plan&&(plan.binding!==listing.binding||!get(plan.id)))throw new ValidationError('Folder unavailable or replaced.')
    buildPicker(name,listing,plan)
  }catch(error){
    if(!box.isConnected)return
    dialog('Couldn’t open folder',`<p role="alert">${h(error.message)}</p><div class="form-end">
      ${button('Close','dismiss','','quiet')}${button('Retry',plan?'folder-choose':'folder-preview',plan?.id||name,'btn')}</div>`,{form:false,showClose:false})
  }
}
on('folder-preview',name=>choose(name))
on('folder-choose',id=>{
  const plan=get(id)
  if(!plan)throw new ValidationError('This folder has been disconnected.')
  return choose(plan.name,plan)
})
afterDraw(()=>{
  const key=$('#dialog[open] [data-plan]')?.dataset.plan
  if(key&&!get(key)){
    dismiss()
    toast('This folder has been disconnected.',true)
  }
})
