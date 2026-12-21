import {ValidationError} from './validation.js'
import {s,get,all,who,mine,draw,path,navigate,action,preference,refresh} from './state.js'
import {api,upload,resource} from './api.js'
import {$,$$,on,fire,h,ib,button,menu,row,dialog,dismiss,field,footer,guard,toast,relative,selected,empty,segment,searchField} from './ui.js'
import {icon,face} from './icons.js'
import {frame} from './shell.js'
import {audience,wireAudience,readAudience,scopeLabel} from './records.js'
import './preview.js'

export const fileIcons={'All':'Shapes','Pages':'CodeXml','Images':'Image','Video':'Video','Audio':'AudioLines','Documents':'FileText','Text and code':'Braces','Drafts':'Mail'}
const filters=()=>s.filters.library??={kind:'All',maker:'Anyone',target:'',q:'',found:null,search:false}
const makers=()=>{
  const list=all('agent').filter(a=>!a.archived || all('artifact').some(f=>f.maker===a.id))
  list.sort((a,b)=>Number(b.lead)-Number(a.lead)||b.created-a.created)
  list.splice(1,0,{id:'support',name:'Agently Support',face:'support'})
  return list
}
const filterLabel=key=>key==='support'?'Agently Support':get(key)?.name||key
export const makerName=f=>get(f.maker)?.name||get(f.job)?.agentName||(f.maker?'Agent':mine(f)?'Me':who(f.owner))
export function libraryFiles(){
  const {kind,maker,target,q,found}=filters(),scope=get(target)
  return all('artifact').filter(f=>{
    if(f.working&&!s.ws.member.workingFiles) return false
    if(scope && !(scope.kind==='room'?f.room===scope.id:!f.room && f.agent===scope.id)) return false
    if(f.type==='Drafts'?kind!=='Drafts':kind!=='All' && kind!==f.type) return false
    if(q.trim() && !found?.includes(f.id)) return false
    if(maker==='Me') return !f.maker && mine(f)
    if(maker==='Any agent') return !!f.maker
    return maker==='Anyone' || f.maker===maker
  }).sort((a,b)=>b.updated-a.updated||b.created-a.created)
}
function categories(){
  const {kind,maker}=filters()
  const link=(icon,label,cmd,value,current)=>button(icon+`<span class="clip">${h(label)}</span>`,cmd,value,'file-category'+selected(value===current),`aria-pressed="${value===current}"`)
  return `<nav aria-label="File categories" class="library-nav" data-scroll="library-nav">
    ${['All',...s.catalog.kinds].map(k=>link(icon(fileIcons[k]),k==='All'?'All files':k,'file-kind',k,kind)).join('')}
    <h4>Made by</h4>${makers().map(a=>link(face(a,14),a.name,'file-maker',a.id,maker)).join('')}
    </nav>`
}
function bar(){
  const {kind,maker,target,q,search}=filters()
  const control=(name,cmd,key,value)=>button(`<span>${name}</span><b class="clip">${h(value)}</b>${icon('ChevronDown',13)}`,cmd,key,'file-filter','aria-haspopup="menu"')
  return `<div class="library-bar flex wrap">
    ${control('Kind','file-menu','kind',kind)}
    ${control('Made by','file-menu','maker',filterLabel(maker))}
    ${get(target)?button(h(get(target).name)+icon('X',13),'agent-files','','file-filter'):''}
    <div class="fill"></div>
    ${segment(['Grid','List'],s.ws.member.fileView,'library-view','View')}
    ${ib('Ellipsis','More','file-menu','more','','16','aria-haspopup="menu"')}
    </div>
    ${search?`<div class="flex find-files">${searchField('Search names and contents',`data-focus="find-file" maxlength="200" value="${h(q)}"`)}${ib('X','Close search','find-file','close')}</div>`:''}`
}
function tile(f){
  const maker=makerName(f)
  const art=f.type==='Images'?`<img src="${resource(s.ws.id,f.id)}" loading="lazy" alt="">`:icon(fileIcons[f.type],32)
  const meta=`<span class="file-meta"><b class="clip">${h(f.name)}</b>
    <small class="clip">${h(f.type)} · ${h(maker)} · ${relative(f.updated)}${f.working?' · Working file':''}</small>
    <small class="clip file-audience">${h(scopeLabel(f))}</small></span>`
  const origin=get(f.job)?ib('MessageCircle','From '+maker,'job',f.job):''
  return `<article class="file-tile">${button(`<span class="file-art">${art}</span>${meta}`,'preview',f.id,'file-open')}${origin}</article>`
}
function content(){
  const f=filters(),files=libraryFiles()
  if(f.error) return empty('CircleAlert','Search unavailable',f.error,button('Retry','find-file','retry','btn'))
  if(f.q.trim()&&!f.found) return '<div role="status" class="load">Searching…</div>'
  if(files.length) return `<div class="file-results ${s.ws.member.fileView.toLowerCase()}">${files.map(tile).join('')}</div>`
  if(f.maker==='support') return empty('Headphones','Agently Support is disconnected','No support files are available in this local workspace.',button('Clear filters','file-reset','','btn'))
  const filtered=f.q.trim()||f.kind!=='All'||f.maker!=='Anyone'||f.target
  return filtered ? empty('FileSearch','No matching files','Try a different search or clear your filters.',button('Clear filters','file-reset','','btn')) :
    empty('Shapes','Nothing here yet','Files you upload, documents you write and everything your agents make land here.')
}
export function artifactPage(){
  const head=`<header class="library-title"><h1>Artifacts</h1></header>`
  return frame(categories(),head+`<div class="library-body" data-scroll="library">
    <div class="file-region">${bar()}<div aria-live="polite" class="file-contents">${content()}</div></div>
    <div class="drop-hint" hidden>Drop files to upload</div></div>`,'library')
}
on('file-kind',kind=>{
  Object.assign(filters(),{kind,target:''})
  draw(true)
})
on('file-maker',maker=>{
  const f=filters()
  Object.assign(f,{maker:maker===f.maker?'Anyone':maker,target:''})
  draw(true)
})
on('agent-files',target=>{
  delete s.filters.library
  filters().target=target
  navigate('artifacts')
})
on('file-reset',()=>{delete s.filters.library;draw(true)})
on('library-view',fileView=>preference('member',{fileView}))
on('file-menu',(key,el)=>{
  const f=filters(),working=s.ws.member.workingFiles
  if(key==='more') return menu(el,[
    row('Search','Search files','find-file'),
    row('Upload','Upload files…','upload-files'),
    row('FilePlus','New page','file-editor'),
    row('SquarePen','New text file','file-editor','Text and code'),
    row('Mail','Drafts','file-kind','Drafts'),
    '<hr>',row('FileCode','Show working files','pref','member|workingFiles|'+!working,working?icon('Check'):'')
  ].join(''),{align:'end',width:228,label:'File actions'})
  const kinds=key==='kind'
  const opts=kinds?['All',...s.catalog.kinds]:['Anyone','Me','Any agent',...makers().map(a=>a.id)]
  const html=opts.map(v=>row('',filterLabel(v),'file-'+key,v,f[key]===v?icon('Check'):'')).join('')
  const pop=menu(el,html,{width:202,label:kinds?'Kind':'Made by'})
  pop.classList.add('file-options')
  const active=$$('button',pop).find(b=>b.dataset.key===f[key])
  active?.classList.add('active')
  active?.focus()
})
let findTimer
async function find(){
  const f=filters(),q=f.q.trim()
  f.error=''
  f.found=null
  draw()
  if(!q) return
  try{
    const ids=await api(path()+'/library-search',{query:q})
    if(filters()===f && f.q.trim()===q){f.found=ids;draw()}
  }catch(e){
    if(filters()===f && f.q.trim()===q){f.error=e.message;draw()}
  }
}
on('find-file',key=>{
  const f=filters()
  if(key==='close') {
    Object.assign(f,{q:'',search:false,found:null,error:''})
    clearTimeout(findTimer)
    draw()
  } else if(key==='retry') return find()
  else {f.search=true;draw();$('[data-focus=find-file]').focus()}
})
document.addEventListener('input',e=>{
  if(e.target.dataset.focus!=='find-file') return
  filters().q=e.target.value
  clearTimeout(findTimer)
  findTimer=setTimeout(guard(find),180)
})

function uploadFiles(initial=[],target=''){
  const wid=s.ws.id
  const item=get(target)
  const preset=item?.kind==='room'?{room:target}:{agent:target}
  let pending=[...initial]
  const render=form=>{
    $('.upload-list',form).innerHTML=pending.map(f=>`<li>${h(f.name)} <small>${(f.size/1000000).toFixed(2)} MB</small></li>`).join('')
  }
  dialog('Upload files',`<label class="field">Files<input type="file" name="files" multiple></label>
    <ul class="upload-list"></ul><p class="dialog-hint">Up to 50 MB per file. Files stay on this computer.</p>
    ${audience(preset)}<p role="status" class="muted progress"></p>${footer('Upload')}`,{
    init:form=>{
      wireAudience(form)
      render(form)
      form.elements.files.onchange=e=>{pending=[...e.target.files];render(form)}
    },
    submit:async(vals,form)=>{
      const opts=readAudience(vals)
      if(!pending.length) throw new ValidationError('Choose at least one file.')
      try{
        while(pending.length && form.isConnected && wid===s.ws?.id){
          $('.progress',form).textContent='Uploading '+pending[0].name+'…'
          await upload(wid,pending[0],opts)
          pending.shift()
          render(form)
        }
      }finally{
        $('.progress',form).textContent=''
        if(wid===s.ws?.id) await refresh()
      }
      if(form.isConnected) toast('Files added to Artifacts')
    }
  })
}
on('upload-files',key=>uploadFiles([],key))
document.addEventListener('dragover',event=>{
  if(!event.target.closest('.library-body')||!event.dataTransfer.types.includes('Files')) return
  event.preventDefault()
  $('.drop-hint').hidden=false
})
document.addEventListener('dragleave',event=>{
  if(event.target.matches('.library-body')&&!event.target.contains(event.relatedTarget)) $('.drop-hint').hidden=true
})
document.addEventListener('drop',event=>{
  if(!event.target.closest('.library-body')||!event.dataTransfer.files.length) return
  event.preventDefault()
  $('.drop-hint').hidden=true
  uploadFiles(event.dataTransfer.files)
})
