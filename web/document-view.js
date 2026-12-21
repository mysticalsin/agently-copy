import {s,get,path} from './state.js'
import {api} from './api.js'
import {icon} from './icons.js'
import {$,$$,h,searchField} from './ui.js'

const unit={pdf:'Page',pages:'Page',pptx:'Slide',xlsx:'Sheet',docx:'Document',csv:'Table',tsv:'Table'}
const format=file=>file.fileFormat||(file.mime==='application/pdf'?'pdf':file.name.split('.').at(-1).toLowerCase())
export const hasPreview=file=>file.uploaded&&Object.hasOwn(unit,format(file))&&['Documents','Text and code'].includes(file.type)
const control=(id,name,body,off=false)=>`<button type="button" class="${body?'ib':'quiet'}"
    aria-label="${h(name)}" data-preview-action="${h(id)}" ${off?'disabled':''}>${body||h(name)}</button>`
const columns=width=>Array.from({length:width},(_,i)=>
  (i>=26?String.fromCharCode(64+Math.floor(i/26)):'')+String.fromCharCode(65+i%26))
const table=({rows,width})=>`<table class="sheet-grid">
  <thead><tr><th scope="col" aria-label="Row"></th>${columns(width).map(label=>`<th scope="col">${label}</th>`).join('')}</tr></thead>
  <tbody>${rows.map(([n,values])=>`<tr><th scope="row">${n}</th>${columns(width).map((_,i)=>`<td>${h(values[i])}</td>`).join('')}</tr>`).join('')}</tbody>
  </table>`
function grid(data){
  if(!data.rows.length)return '<p class="empty">This sheet has no visible cells.</p>'
  return `<header class="line grid-filter">${searchField('Filter visible rows')}
    <small role="status">${data.rows.length} rows</small></header>
    <div class="sheet-scroll" tabindex="0" role="region" aria-label="Spreadsheet">${table(data)}</div>`
}
function showTable(rows){
  return `<div class="word-table"><table>${rows.map((row,index)=>
      `<tr>${row.map(text=>index?`<td>${h(text)}</td>`:`<th scope="col">${h(text)}</th>`).join('')}</tr>`).join('')}</table></div>`
}
function word(data){
  const block=([tag,value])=>{
    if(tag==='table')return showTable(value)
    if(tag==='bullet')return `<p class="word-bullet">${h(value)}</p>`
    if(['h2','h3','h4','blockquote'].includes(tag))return `<${tag}>${h(value)}</${tag}>`
    return `<p>${h(value)}</p>`
  }
  return `<article class="page-text word-document">${data.blocks.map(block).join('')||'No readable text'}</article>`
}
function slides(data){
  if(data.hidden)return '<p class="empty">This slide is hidden in the original.</p>'
  const positioned=!data.tables.length&&data.shapes.length&&data.shapes.every(item=>item.box)
  const center=data.shapes.some(item=>item.center)
  const content=data.shapes.map(shape=>{
    let style=''
    if(positioned){
      const [x,y,w,ht]=shape.box
      style=`style="left:${x}%;top:${y}%;width:${w}%;height:${ht}%"`
    }
    const tag=shape.title?'h2':'p'
    return `<${tag} ${style}>${h(shape.text)}</${tag}>`
  }).join('')
  const surface=content+data.tables.map(showTable).join('')
  return `<div class="deck-frame"><article class="deck-slide ${positioned?'placed':''} ${center?'centred':''}"
    style="aspect-ratio:${data.ratio}">${surface||'<p>This slide has no readable text.</p>'}</article>
    ${data.notes?`<details class="deck-notes"><summary>Speaker notes</summary><p>${h(data.notes)}</p></details>`:''}</div>`
}
const captions={
  word:'Text and tables · original styling may differ',
  grid:'Visible rows · formulas appear as text',
  deck:'Text layout · images and animations omitted',
  pdf:'Rendered page · use Text when available'
}
export function activateDocument(box,file){
  const mount=$('.formatted-document',box)
  if(!mount)return
  const ext=format(file), label=unit[ext]
  const workspace=s.ws.id
  let index=0, view=null, busy=false, error='', zoom=100, textOnly=false
  const valid=()=>mount.isConnected&&s.ws?.id===workspace&&get(file.id)?.version===file.version
  const target=key=>$('[data-preview-action="'+key+'"]',mount)
  const moveFocus=(key)=>{
    const el=target(key)
    if(el&&!el.disabled)el.focus({preventScroll:true})
    else $('.preview-frame',box)?.focus({preventScroll:true})
  }
  function sections(){
    const formatted=view&&!busy&&!error&&!textOnly
    const count=view?.count||1
    const description=formatted&&view.label&&view.label!==label?view.label+' · ':''
    const details=formatted?description+label+(count>1?' '+(index+1)+' of '+count:''):label
    const switching=count>1&&!textOnly
    const raw=textOnly&&file.text?`<pre class="document-text">${h(file.text)}</pre>`:'<p>No extracted text is available.</p>'
    const mode=control('text',textOnly?'Preview':'Text','',!file.text||busy)
    let main=''
    if(busy)main=`<p class="reader-wait" role="status">Opening ${label.toLowerCase()} ${index+1}…</p>`
    else if(textOnly)main=raw
    else if(error)main=`<div class="reader-failed"><p role="alert">${h(error)}</p>${control('retry','Retry')}</div>`
    else if(view.kind==='grid')main=grid(view)
    else if(view.kind==='word')main=word(view)
    else if(view.kind==='deck')main=slides(view)
    else main=`<div class="pdf-view" role="region" aria-label="Rendered PDF" tabindex="0"><img alt="${h(details)} of ${h(file.name)}"
      src="data:image/png;base64,${view.image}" style="width:${zoom}%"></div>`
    mount.innerHTML=`<div class="document-tools flex wrap" role="group" aria-label="Preview controls">
      ${switching?control('prev','Previous '+label.toLowerCase(),icon('ChevronLeft',16),busy||index===0):''}
      <span class="clip" aria-live="polite">${h(textOnly?'Extracted text':details)}</span>
      ${switching?control('next','Next '+label.toLowerCase(),icon('ChevronRight',16),busy||index>=count-1):''}
      <div class="fill"></div>
      ${formatted&&view.kind==='pdf'?control('out','Zoom out',icon('Minus',15),zoom===60)+
        control('fit',zoom+'%')+control('in','Zoom in',icon('Plus',15),zoom===200):''}
      ${mode}
      </div>
      ${formatted?`<small class="reader-caption">${captions[view.kind]}${view.clipped?' · Preview shortened. Download for the full file.':''}</small>`:''}
      ${main}`
    if(formatted&&view.kind==='grid'){
      const filter=$('input',mount)
      if(filter)filter.oninput=()=>{
        const query=filter.value.trim().toLowerCase()
        let shown=0
        $$('.sheet-grid tbody tr',mount).forEach((row,i)=>{
          row.hidden=!view.rows[i][1].some(cell=>cell.toLowerCase().includes(query))
          if(!row.hidden)shown++
        })
        $('.grid-filter small',mount).textContent=shown+' of '+view.rows.length+' rows'
      }
    }
  }
  async function load(next=0,key=''){
    if(!valid()||busy)return
    index=next
    error=''
    busy=true
    sections()
    try{
      view=await api(path()+'/preview/'+file.id+'?version='+file.version+'&index='+index)
    }catch(err){error=err.message}
    if(!valid())return
    busy=false
    sections()
    if(key)moveFocus(error?'retry':key)
  }
  function change(key){
    if(busy||!valid())return
    const button=target(key)
    if(button?.disabled)return
    if(key==='retry')return load(index,'retry')
    if(key==='next'||key==='prev'){
      if(button)return load(index+(key==='next'?1:-1),key)
      return
    }
    if(key==='text'){
      textOnly=!textOnly
      sections()
    }else{
      zoom=key==='fit'?100:zoom+(key==='in'?20:-20)
      const page=$('.pdf-view img',mount)
      if(!page)return
      page.style.width=zoom+'%'
      target('fit').textContent=zoom+'%'
      target('fit').setAttribute('aria-label',zoom+'%')
      target('in').disabled=zoom>=200
      target('out').disabled=zoom<=60
    }
    moveFocus(key)
  }
  mount.onclick=event=>{
    const key=event.target.closest('[data-preview-action]')?.dataset.previewAction
    if(key)change(key)
  }
  box.onkeydown=event=>{
    if(!view||textOnly||event.target.matches('input,textarea')||event.defaultPrevented)return
    if(['PageDown','PageUp'].includes(event.key)&&view.count>1){
      event.preventDefault()
      change(event.key==='PageDown'?'next':'prev')
    }
  }
  load()
}
