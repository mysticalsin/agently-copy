import {s,get,runs,active,action,draft,mine} from './state.js'
import {icon} from './icons.js'
import {$,on,fire,h,row,button,field,area,dialog,footer,confirmAction,toast} from './ui.js'
import {ValidationError} from './validation.js'
import {focusComposer} from './conversation.js'

// Manual history stays window-local. A run stores only the prompt, control
// state and short excerpts needed for the chat and its receipt.
export const usingBrowser=target=>runs().find(j=>active(j)&&j.browser?.target===target)
const address=j=>j.browser.urls[j.browser.pages.length]
const key=(j,cmd)=>[j.id,j.version,j.browser.generation,cmd].join('|')
// A new page changes the action version while Take over stays available.
// Keep its focus identity only for this uninterrupted period of agent control.
const controls=(j,cmd,label,cls='btn')=>button(label,'reader-control',key(j,cmd),cls,
  cmd==='take'?`data-focus="take-${h(j.id)}-${j.browser.generation}"`:'')
const next=j=>`<span class="source-url">${h(address(j))}</span>`
const open=j=>button(icon('Globe',14)+'Open Browser','run-browser',j.id,'btn')
const send=(id,version,generation,command,url='')=>action('browser.control',
  {id,version:Number(version),generation:Number(generation),command,url})

function eligible(threadId){
  const t=get(threadId)
  if(!t||t.closed||t.type==='page')return false
  const d=draft(threadId),target=get(t.target)
  return target && mine(target) && (target.kind==='room'||target.scope==='private') &&
    !d.delegate && !d.handoff && !d.skill && !d.attachments.length
}

export function browseChoice(id){
  return eligible(id)?row('Globe','Read public pages…','request-pages',id):''
}

on('request-pages',id=>{
  const thread=get(id)
  if(!eligible(id))return toast('Start in your own chat without a delegate or attachments.')
  const agent=get(thread.room?get(thread.room).lead:thread.target)
  const sites=s.session.capabilities.sites
  if(!sites.length || !agent.tools.includes('Browser')){
    const edit=sites.length&&mine(agent)?button('Edit agent','agent-edit',agent.id,'primary'):''
    return dialog('Read public pages',`<p class="dialog-hint">${sites.length?
      'Browser is off for this agent. Its owner can choose Browser under What it can use.':
      'No websites are enabled. The local server must have a public site enabled at startup with --site-origin.'}</p>
      <small>The public reader uses text only. Signing in, sending forms and uploading files are unavailable.</small>
      <footer class="form-end">${button('Done','dismiss','','quiet')}${edit}</footer>`,{form:false})
  }
  const original=draft(id).text
  const initial=original.startsWith('/browse ')?original.slice(8):original
  const [addresses,...words]=initial.split('|')
  dialog('Read public pages',`<p class="dialog-hint">List up to six pages on the same public site. The server sends each address to that site. Your search phrase stays here.${thread.room?' Everyone in this room will see your request and the results.':''}</p>
    <small class="source-url">Enabled · ${sites.map(h).join(', ')}</small>
    ${area('addresses','Website addresses',addresses.trim().split(/\s+/).join('\n'),'required rows="5" autofocus placeholder="One public URL per line" maxlength="12293"')}
    ${field('phrase','Find a phrase (optional)',words.join('|').trim(),'maxlength="160"')}
    <small>Public text only. Keep private information out of addresses.</small>
    ${footer('Add to message')}`,{width:510,submit:({addresses,phrase})=>{
      const urls=addresses.trim().split(/\s+/)
      if(!eligible(id)||original!==draft(id).text)throw new ValidationError('Your message changed. Reopen this form.')
      if(urls.length>6||!urls.length||new Set(urls).size!==urls.length)
        throw new ValidationError('Choose one to six different addresses.')
      let origin
      for(const url of urls){
        let parsed
        try{parsed=new URL(url)}catch{throw new ValidationError('Use full website addresses.')}
        if(url.length>2048||/[|\\?#]/.test(url)||parsed.username||parsed.password||
          !sites.includes(parsed.origin)||origin&&parsed.origin!==origin)
          throw new ValidationError('Use public pages on one enabled site without sign-in details or parameters.')
        origin=parsed.origin
      }
      const text='/browse '+urls.join(' ')+(phrase.trim()?' | '+phrase.trim():'')
      requestAnimationFrame(()=>focusComposer(id,'main',text))
    }})
})

export function browseProgress(j){
  if(!j.browser||j.status==='waiting')return ''
  const pages=j.browser.pages
  if(active(j))return `<div class="flex wrap reading-progress">${open(j)}
    <small>${pages.length} of ${j.browser.urls.length} pages</small></div>`
  return `<div class="flex wrap result-links">${pages.map((page,i)=>page.skipped?'':
    button(icon('Globe',13)+h(page.title||'Page '+(i+1)),'reader-source',j.id+'|'+i,'btn source-link',
      `title="${h(page.url)}"`)).join('')}</div>`
}

export function browserReceipt(j){
  if(!j.browser)return ''
  return `<div class="stack public-pages">${j.browser.pages.map((page,i)=>
    `<div><div class="flex wrap">${page.skipped?icon('CircleMinus',14):
      button(icon('Globe',14)+h(page.title||'Page '+(i+1)),'reader-source',j.id+'|'+i,'btn source-link')}
    <small>${page.skipped?h(page.skipped):page.duration+' ms'+(page.truncated?' · Text limited':'')}</small></div>
    <small class="source-url">${h(page.url)}</small></div>`).join('')}</div>`
}

function available(j){
  return controls(j,'skip','Go on without','quiet')+(j.browser.blocked?'':controls(j,'resume','Hand back','primary'))
}

export function browserQuestion(j){
  return `<section class="request browser-request" tabindex="-1" aria-label="Browser handoff">
    <div class="flex">${icon('Globe',17)}<strong>${h(mine(j)?j.question:'Waiting for '+j.owner)}</strong></div>
    ${next(j)}
    ${mine(j)?`<div class="flex end wrap">${open(j)}${available(j)}</div>`:''}
  </section>`
}

export function controlStrip(j,page){
  const waiting=j.wait==='browser'
  const canReplace=waiting && page?.url && !j.browser.urls.includes(page.url)&&new URL(page.url).origin===j.browser.origin
  const status=waiting?mine(j)?'You have control':'Waiting for '+j.owner:j.agentName+' is using the browser'
  return `<div class="browser-control">
    <div class="line wrap"><strong role="status">${h(status)}</strong>
      ${mine(j)&&j.status==='running'?controls(j,'take','Take over'):''}</div>
    ${waiting?`<p>${h(j.browser.blocked||'Reading is paused. Hand back to continue with this page.')}</p>
      ${next(j)}${mine(j)?`<div class="flex wrap end">${canReplace?
        button('Continue here','reader-change',key(j,'replace'),'btn'):''}${available(j)}</div>`:''}`:''}
  </div>`
}

export function readProgress(j){
  const results=j.browser.pages
  const n=results.length,held=j.status==='waiting'
  return `<article class="web-reader browser-working" data-scroll="reading-${j.id}">
    <small>${n} of ${j.browser.urls.length} pages · ${held?'Paused':h(j.steps.at(-1)?.text)}</small>
    ${[...results].reverse().map((page,i)=>`<section><div class="line wrap"><strong>${h(page.title||'Public page')}</strong>
      ${held&&!page.skipped?button('Read full page','reader-source',j.id+'|'+(n-1-i),'btn'):''}</div>
      <small class="source-url">${h(page.url)}</small><p>${h(page.excerpt||page.skipped)}</p></section>`).join('')}
  </article>`
}

on('reader-control',async value=>{
  const [id,version,generation,command]=value.split('|')
  if(!['take','skip','resume'].includes(command))return
  await send(id,version,generation,command)
  if(command==='take')$('.address input')?.focus()
  else if(command==='resume')$('.browser-control [data-cmd=reader-control]')?.focus()
})

export function replaceAddress(key,page){
  const [id,version,generation]=key.split('|')
  const j=get(id)
  if(!page?.url||!j||j.version!==Number(version))return toast('Reopen the current page.',true)
  return confirmAction('Continue here?',`Replace ${address(j)} with ${page.url} and hand the browser back? The new page will be checked again and included in this chat.`,
    'Hand back',()=>send(id,version,generation,'replace',page.url))
}

function show(id,index){
  const task=get(id)
  const page=index==null?undefined:task?.browser?.pages[index]
  if(!task?.browser || index!=null&&(!page||page.skipped))return toast('This browser run is unavailable.')
  const agent=task.browser.target
  if(window.agentlyCompanion)return window.agentlyCompanion.browse(agent,page?.url)
  return fire('read-link',{agent,url:page?.url})
}
on('run-browser',id=>show(id))
on('reader-source',value=>show(...value.split('|')))
