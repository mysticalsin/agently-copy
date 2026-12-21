import {mayManage} from './brain-data.js'
import {s,get,path,action,afterDraw,refresh,who} from './state.js'
import {api} from './api.js'
import {ValidationError} from './validation.js'
import {$,h,rev,dialog,dismiss,on,toast,footer,area,button} from './ui.js'

const limit=250000
export function readingButton(k,file){
  if(!file?.uploaded||k.state!=='pending'||(file.type!=='Images'&&file.mime!=='application/pdf'))return ''
  return button('Read text…','read-text',k.id,'btn')
}
export const byline=src=>src.transcribed?
  `<small>Transcription supplied by ${h(who(src.transcriber))}</small>`:''
const fresh=items=>items.every(item=>item?.id&&get(item.id)?.version===item.version)&&mayManage(items[0])
afterDraw(()=>{
  const form=$('#dialog[open].transcription form')
  if(form?.reading&&!fresh(form.reading)){
    dismiss()
    toast('The source, file or access changed. Open the latest version.',true)
  }
})
on('read-text',key=>{
  const k=get(key),src=get(k?.source),file=get(src?.artifact),workspace=s.ws.id
  const pinned=[k,src,file]
  if(!fresh(pinned))throw new ValidationError('Reopen this source to read it.')
  const requested={...rev(k),sourceVersion:src.version,fileVersion:file.version}
  const pages=new Map()
  const pdf=file.mime==='application/pdf'
  let current=0,total=1,loading=false
  const body=`<div class="line wrap"><span class="clip">${h(file.name)}</span>
    <div class="flex scan-navigation" hidden>
      <button type="button" class="btn" name="prev">Previous page</button>
      <span class="scan-count" aria-live="polite"></span>
      <button type="button" class="btn" name="next">Next page</button>
    </div></div>
    <div class="scan-content">
      <div class="scan-source" tabindex="0" role="region" aria-label="Original">
        <button type="button" name="zoom" hidden aria-pressed="false" aria-label="Enlarge original"><img alt=""></button>
        <span role="status" class="muted"></span>
        <button type="button" class="btn" name="retry" hidden>Retry</button>
      </div>
      ${area('text','Text or description','','rows="10" maxlength="250000" placeholder="Add a description or correct the text here."')}
    </div>
    <p class="dialog-hint">Read on this computer in English. Check for missing words or mistakes. ${pdf?'Open each page you want to include. ':''}Only the text you save goes to review. The file stays unchanged.</p>
    <div class="line wrap"><small class="scan-summary" aria-live="polite"></small>
    ${footer('Save for review','Cancel','disabled')}</div>`
  const combined=()=>Array.from(pages.keys()).sort((a,b)=>a-b)
    .filter(i=>pages.get(i).trim()).map(i=>(total>1?'Page '+(i+1)+'\n':'')+pages.get(i).trim()).join('\n\n')
  const form=dialog('Read text',body,{width:886,cls:'transcription',submit:async()=>{
    if(loading)return false
    if(!fresh(pinned)||s.ws.id!==workspace)throw new ValidationError('This source changed. Open it again.')
    const text=combined()
    if(!text||text.length>limit)throw new ValidationError('Use 1 to 250,000 characters.')
    await action('brain.transcribe',{...requested,text},{reload:false})
    if(s.ws?.id!==workspace)return
    if(form.isConnected)dismiss()
    await refresh()
    toast('Text saved. Check the entry in To review before using it.')
  }})
  form.reading=pinned
  const {prev,next,retry,text,zoom}=form.elements
  const image=$('img',form),status=$('.scan-source [role=status]',form)
  const submit=$('[type=submit]',form)
  zoom.onclick=()=>{
    const expanded=zoom.getAttribute('aria-pressed')==='false'
    zoom.setAttribute('aria-pressed',String(expanded))
    zoom.setAttribute('aria-label',expanded?'Fit original':'Enlarge original')
  }
  function update(){
    const size=combined().length
    prev.disabled=loading||current===0
    next.disabled=loading||current+1===total
    submit.disabled=loading||!size||size>limit
    text.disabled=loading
    $('.scan-count',form).textContent=(current+1)+' of '+total
    $('.scan-navigation',form).hidden=total<=1
    $('.scan-summary',form).textContent=[total>1?Array.from(pages.values()).filter(v=>v.trim()).length+' of '+total+' pages':'',
      size.toLocaleString()+' / 250,000 characters'].filter(Boolean).join(' · ')
  }
  async function load(index){
    if(loading||!fresh(pinned))return
    current=index
    loading=true
    zoom.hidden=true
    retry.hidden=true
    status.textContent=pdf?'Reading page '+(current+1)+'…':'Reading image…'
    text.value=pages.get(index)??''
    update()
    try{
      const result=await api(path()+'/read-text',{...requested,index})
      if(!form.isConnected||!fresh(pinned))return
      total=result.count
      image.src='data:image/png;base64,'+result.image
      image.alt=pdf?'Page '+(index+1):file.name
      zoom.hidden=false
      status.textContent=[result.animated?'First frame only.':'',result.clipped?'Text shortened.':'',
        result.text?'':'No text found. Type a description.'].filter(Boolean).join(' ')
      if(!pages.has(index))pages.set(index,result.text)
      text.value=pages.get(index)
    }catch(err){
      if(!form.isConnected)return
      status.textContent=err.message
      retry.hidden=false
    }finally{
      loading=false
      if(form.isConnected)update()
    }
  }
  text.oninput=()=>{pages.set(current,text.value);update()}
  prev.onclick=()=>load(current-1)
  next.onclick=()=>load(current+1)
  retry.onclick=()=>load(current)
  load(0)
})
