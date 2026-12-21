import {ValidationError} from './validation.js'
import {s,agents,all,get,refresh,action,path,navigate} from './state.js'
import {api,upload} from './api.js'
import {areas} from './brain-data.js'
import {button,h,on,fire,field,area,select,dialog,dismiss,footer,toast,$,$$,choices,fields} from './ui.js'
import {icon} from './icons.js'

const tabs={
  Memory:['Brain','Save context, preferences, and things worth remembering.'],
  Webpage:['Globe','Read a public page or linked pages from an enabled website.'],
  Document:['FileText','Upload PDFs and docs.'],
  Image:['Image','Upload an image and add a description for search.']
}
const imageTypes='.png,.jpg,.jpeg,.gif,.webp'
const docTypes='.pdf,.docx,.xlsx,.pptx,.csv,.tsv,.md,.txt,.json,.yaml,.yml,.html,.htm,.pages'
const noteLimit=250000
function dropZone(images){
  const detail=images?'PNG, JPEG, GIF, WebP · up to 3.75 MB each':
    'PDF, DOCX, XLSX, PPTX, CSV, TSV, MD, TXT, JSON, YAML, HTML, Pages · up to 50 MB each'
  return `<div class="add-drop" data-type="${images?'Image':'Document'}">
    ${icon('Upload',20)}
    <p>Drop ${images?'images':'documents'} here</p>
    <small>${detail}</small>
    <input type="file" aria-label="Select ${images?'images':'documents'}" accept="${images?imageTypes:docTypes}" multiple hidden>
    ${button('Browse files','browse-source','','btn')}
    <div class="pending-files"></div>
  </div>`
}
const fixedArea=(name,slot)=>{
  if(!name) return select('area','Area',s.catalog.areas,'Business')
  if(!slot) return `<p class="knowledge-context">${h(name)}</p>`
  const text=areas[name].slots[slot]||slot
  return `<p class="knowledge-context">${h(text)}</p>`
}
function audienceOptions(){
  const room=all('room').map(r=>[r.id,'Room · '+r.name])
  const agent=agents().map(a=>[a.id,'Only '+a.name])
  return `<div class="audience-brain">
    <label class="line">Who can use this?
      <select name="access">${choices([['workspace','Visible to your workspace'],['private','Only you'],...agent,...room],'workspace')}</select>
    </label>
    <small></small>
  </div>`
}
function scope(id){
  const item=get(id)
  if(item?.kind==='agent') return {scope:'private',agent:id}
  if(item?.kind==='room') return {scope:'room',room:id}
  return {scope:id}
}
function details(){
  return `<details class="optional-info">
    <summary>Title and description <span>Optional</span>${icon('ChevronDown',13)}</summary>
    ${field('title','Title','','maxlength="180"')}${area('description','Description','','maxlength="1200" rows="3"')}
  </details>`
}
function siteForm(){
  return `${field('url','Website URL','','type="url" maxlength="2048" placeholder="https://example.com"')}
    <div class="line"><span>What to read</span><div class="segment" role="group" aria-label="What to read">
    <button type="button" data-extent="page" class="active" aria-pressed="true">Just this page</button><button type="button" data-extent="site" aria-pressed="false">The whole site</button></div></div>
    <label class="line">Keep it up to date<select name="cadence" ${s.session.capabilities.sites.length?'':'disabled'}>${choices(['By hand','Daily','Weekly'])}</select></label>
    <small class="site-limit" hidden>Reads up to 20 linked public pages on this site. Website rules may limit results. Each new or changed page waits for review. Workspace imports require an owner or admin.</small>
    <small class="source-availability">${s.session.capabilities.sites.length?'Public websites only. No sign-in. Updates wait for review.':'Website access is off. Enable a public site on the local server before importing.'}</small>`
}
function account(){
  dialog('Add account',`${field('title','Company','','required maxlength="180" autofocus')}
    ${field('description','Plan','','required maxlength="1200"')}
    ${field('text','A year','','required maxlength="150"')}
    <details class="stack account-facts">
      <summary>Account facts · Optional</summary>
      <p class="dialog-hint">The Brain can compare approved workspace facts with older notes that name this company.</p>
      <div class="field-row">${field('discount','Discount (%)','','type="number" min="0" max="100" step=".001"')}
      ${field('renewal','Renewal date','','type="date"')}</div>
      <div class="field-row">${field('budget','Budget','','maxlength="32" placeholder="$1,500"')}
      ${field('deal','Deal value','','maxlength="32" placeholder="$1,200"')}</div>
      ${field('stage','Deal stage','','maxlength="80"')}
    </details>
    ${audienceOptions()}${footer('Add account')}`,{init:explain,submit:async({title,text,access,description,discount,renewal,budget,deal,stage})=>{
      const facts=[['Renewal date',renewal],['Discount',discount?discount+'%':''],['Budget',budget],['Deal value',deal],['Deal stage',stage]]
      const record=[text,...facts.filter(([,v])=>v.trim()).map(([key,value])=>key+': '+value.trim())].join('\n')
      const k=await action('brain.add',{title,description,text:record,slot:'Accounts',area:'Customers',...scope(access)})
      navigate(k.state==='pending'?'brain/review':'brain/customers')
    }})
}
function explain(form){
  const input=form.elements.access
  input.onchange=()=>{
    const kind=scope(input.value)
    $('.audience-brain small',form).textContent=kind.scope==='workspace'?
      (s.ws.admin?'Every member, schedule and shared chat in the workspace can use this.':'Everyone can see it. An owner or admin reviews it before agent use.'):
      kind.scope==='room'?'Only members of this room can see it.':
      kind.agent?'Only this agent can use the knowledge in your private conversations.':'Available in your personal chats and private work.'
  }
  input.onchange()
}
function selectedFiles(form,tab,files){
  const zone=$(`.add-drop[data-type="${tab}"]`,form)
  $('.pending-files',zone).innerHTML=files.map(f=>`<div class="line"><span class="clip">${h(f.name)}</span> <small>${(f.size/1000000).toFixed(2)} MB</small></div>`).join('')
}
function validateFiles(files,tab){
  const image=tab==='Image'
  const types=(image?imageTypes:docTypes).split(',')
  for(const f of files){
    if(!types.some(ext=>f.name.toLowerCase().endsWith(ext))) throw new ValidationError('Unsupported '+tab.toLowerCase()+' · '+f.name)
    if(f.size===0||f.size>(image?3750000:50000000)) throw new ValidationError('Check the size of '+f.name+'.')
  }
}
on('browse-source',(_,el)=>$('input[type=file]',el.closest('.add-drop')).click())
on('brain-new',key=>{
  const [name,slot='',initial='Memory']=(key||'').split('|')
  if(slot==='Accounts') return account()
  const wid=s.ws.id
  let current=initial, whole=false
  const pending={Document:[],Image:[]}
  const buttons=Object.entries(tabs).map(([label,[glyph]])=>
    `<button type="button" data-tab="${label}">${icon(glyph,15)}${label}</button>`).join('')
  const html=`<p class="knowledge-lead">Give Linus context to work with.</p>
    <div><div class="segment" role="group" aria-label="Type of knowledge">${buttons}</div>
      <small class="type-hint"></small></div>
    ${fixedArea(name,slot)}
    <fieldset data-tab-panel="Memory">${area('text','What should Linus know?','',`maxlength="${noteLimit}" placeholder="Add useful context, brand details, or a preference..."`)}</fieldset>
    <fieldset data-tab-panel="Webpage">${siteForm()}</fieldset>
    <fieldset data-tab-panel="Document">${dropZone(false)}</fieldset>
    <fieldset data-tab-panel="Image">${dropZone(true)}</fieldset>
    ${details()}${audienceOptions()}<small role="status" class="upload-progress"></small>
    ${footer('Add memory','Cancel','disabled')}`
  const form=dialog('Add knowledge',html,{cls:'side-sheet add-knowledge',width:576,
    submit:async vals=>{
      const tab=current
      const opts={area:name||vals.area,slot,title:vals.title,description:vals.description,...scope(vals.access)}
      if(tab==='Memory'){
        const item=await action('brain.add',{...opts,text:vals.text})
        if(item.state==='pending')navigate('brain/review')
        else if(!name)navigate('brain/'+opts.area.toLowerCase())
        toast(item.state==='pending'?'Waiting for an owner or admin to review':'Memory added')
      }else if(tab==='Webpage'){
        const request={...opts,url:vals.url,cadence:vals.cadence||'By hand'}
        if(whole){
          const plan=await action('website.add',request)
          if(s.ws?.id===wid && form.isConnected)navigate('brain/website/'+plan.id)
          return
        }
        await api(path()+'/webpage',{...request,sourceType:'Webpage'})
        if(s.ws?.id===wid){await refresh();navigate('brain/review')}
      }else{
        const list=pending[tab]
        if(!list.length) throw new ValidationError('Select at least one file.')
        validateFiles(list,tab)
        try{
          while(list.length && form.isConnected && s.ws?.id===wid){
            $('.upload-progress',form).textContent='Adding '+list[0].name+'…'
            await upload(wid,list[0],{...opts,purpose:'brain',text:tab==='Image'?opts.description:''})
            list.shift()
            selectedFiles(form,tab,list)
          }
        }finally{
          $('.upload-progress',form).textContent=''
          if(s.ws?.id===wid) await refresh()
        }
        if(form.isConnected) navigate('brain/review')
      }
    }})
  const submit=$('[type=submit]',form)
  function validate(){
    const ready=current==='Memory'?form.elements.text.value.trim():
      current==='Webpage'?form.elements.url.value.trim() && form.elements.url.validity.valid:pending[current]?.length
    submit.disabled=!ready
  }
  function showTab(tab){
    current=tab
    for(const b of $$('[data-tab]',form)){
      b.classList.toggle('active',b.dataset.tab===tab)
      b.setAttribute('aria-pressed',b.dataset.tab===tab)
    }
    for(const f of $$('fieldset',form)) f.disabled=f.hidden=f.dataset.tabPanel!==tab
    $('.type-hint',form).textContent=tabs[tab][1]
    $('.form-error',form).hidden=true
    submit.textContent=tab==='Webpage'&&whole?'Add website':'Add '+tab.toLowerCase()
    validate()
  }
  for(const b of $$('[data-tab]',form)){
    b.onclick=()=>{if(!form.hasAttribute('aria-busy')) showTab(b.dataset.tab)}
  }
  const selection=$$('[data-extent]',form)
  for(const b of selection)b.onclick=()=>{
    if(form.hasAttribute('aria-busy'))return
    whole=b.dataset.extent==='site'
    for(const choice of selection){
      choice.classList.toggle('active',choice===b)
      choice.setAttribute('aria-pressed',choice===b)
    }
    $('.site-limit',form).hidden=!whole
    showTab(current)
  }
  for(const zone of $$('.add-drop',form)){
    const input=$('input',zone)
    const choose=files=>{
      pending[zone.dataset.type]=[...files]
      selectedFiles(form,zone.dataset.type,pending[zone.dataset.type])
      validate()
    }
    input.onchange=()=>choose(input.files)
    zone.ondragover=e=>{e.preventDefault();zone.classList.add('dragging')}
    zone.ondragleave=()=>zone.classList.remove('dragging')
    zone.ondrop=e=>{
      e.preventDefault()
      zone.classList.remove('dragging')
      choose(e.dataTransfer.files)
    }
  }
  form.oninput=validate
  explain(form)
  showTab(current)
})

function eligible(file){
  const path=file.webkitRelativePath||file.name
  return (docTypes+','+imageTypes).split(',').some(ext=>file.name.toLowerCase().endsWith(ext)) &&
    !path.split('/').some(p=>p.startsWith('.') || /secret|credential|password|api[-_]?key|auth[-_]?token|^node_modules$/i.test(p))
}
on('folder-snapshot',()=>{
  const records=all('source').filter(src=>src.folder&&!src.folderId)
  const existing=records.map(src=>button(icon('File')+h(src.folder+' / '+src.title),'source',src.id,'menu-item')).join('')
  const wid=s.ws.id
  let files=[]
  const form=dialog('Folders on this computer',`
    <p class="dialog-hint">Import selected files into your private Brain. This browser reads a snapshot when you choose a folder. It does not watch for later changes.</p>
    <label class="field">Choose a folder<input type="file" multiple webkitdirectory></label>
    <p class="dialog-hint">Review every file before importing. Hidden folders, common credential filenames and unsupported types are skipped.</p>
    <div class="folder-list"></div><small class="folder-progress" role="status"></small>
    ${footer('Import selected','Cancel','disabled')}
    ${existing?'<h3>Previously imported</h3>'+existing:''}`,{width:624,submit:async()=>{
      const selected=$$('.folder-list input:checked',form)
      if(!selected.length) throw new ValidationError('Choose files to import.')
      try{
        for(const [i,entry] of selected.entries()){
          if(!form.isConnected||s.ws?.id!==wid) return
          const file=files[+entry.value]
          $('.folder-progress',form).textContent=`${i+1} of ${selected.length} · ${file.name}`
          const folder=file.webkitRelativePath?.split('/')[0]||'Imported files'
          await upload(wid,file,{purpose:'brain',scope:'private',folder})
          entry.checked=false
          entry.disabled=true
        }
      }finally{
        if(s.ws?.id===wid) await refresh()
      }
      if(form.isConnected) navigate('brain/review')
    }})
  const input=$('input[type=file]',form)
  input.onchange=()=>{
    files=[...input.files].filter(eligible)
    $('.folder-list',form).innerHTML=files.map((f,i)=>`<label class="check"><input type="checkbox" value="${i}">${h(f.webkitRelativePath||f.name)}</label>`).join('')
    $('.folder-progress',form).textContent=`${files.length} available · ${input.files.length-files.length} skipped`
  }
  form.onchange=()=>{$('[type=submit]',form).disabled=!$('.folder-list input:checked',form)}
})
