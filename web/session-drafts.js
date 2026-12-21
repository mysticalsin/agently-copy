// Session storage keeps unsent text in this tab across a reload. Never send a
// draft in the background. Only opaque request IDs are used for reconciliation.
import {api,root} from './api.js'
import {toast} from './ui.js'

const prefix='agently.sessionDraft.v1/'
const keyFor=(workspace,thread)=>prefix+workspace+'/'+thread
const idPattern=/^[0-9a-f]{32}$/
const pendingChecks=new Set()
let warning=false

function storageWarning(){
  if(warning)return
  warning=true
  toast('Browser storage unavailable. Keep this window open to retain unsent messages.',true)
}
function writable(state,thread){
  const item=state.objects.get(thread)
  return item?.kind==='thread'&&state.objects.has(item.target)
}
function valid(data){
  return data&&typeof data.text==='string'&&data.text.length<=32000&&
    Array.isArray(data.attachments)&&data.attachments.length<=20&&
    data.attachments.every(v=>typeof v==='string'&&idPattern.test(v))&&
    [data.delegate,data.handoff].every(v=>v===''||typeof v==='string'&&idPattern.test(v))&&
    typeof data.skill==='string'&&data.skill.length<=100&&
    (data.nonce==null||typeof data.nonce==='string'&&/^[a-zA-Z0-9-]{10,80}$/.test(data.nonce))
}
function serialize(draft){
  const {text,attachments,delegate,skill,handoff,nonce}=draft
  return {text,attachments,delegate,skill,handoff,nonce}
}
export function rememberDraft(state,thread){
  if(!state.ws||!idPattern.test(thread)||window.agentlyCompanion)return
  const key=keyFor(state.ws.id,thread),d=state.drafts.get(thread)
  try{
    if(!d||!(d.text||d.attachments.length||d.delegate||d.skill||d.handoff)||!writable(state,thread)){
      sessionStorage.removeItem(key)
      return
    }
    sessionStorage.setItem(key,JSON.stringify({actor:state.ws.actor,instance:state.session.user.instance,epoch:state.session.local.epoch,...serialize(d)}))
  }catch{
    // An older value would be misleading on reload if the latest save failed.
    try{sessionStorage.removeItem(key)}catch{}
    storageWarning()
  }
}
export function pruneDrafts(session){
  if(window.agentlyCompanion)return
  try{
    for(const key of Object.keys(sessionStorage).filter(k=>k.startsWith(prefix))){
      const [wid,id]=key.slice(prefix.length).split('/')
      let data
      try{data=JSON.parse(sessionStorage.getItem(key))}catch{}
      if(!session.workspaces.some(w=>w.id===wid)||!idPattern.test(id)||data?.instance!==session.user.instance||
         (data?.epoch??0)!==session.local.epoch)sessionStorage.removeItem(key)
    }
  }catch{storageWarning()}
}
export function restoreDrafts(state){
  if(window.agentlyCompanion)return
  const actor=state.ws.actor,base=keyFor(state.ws.id,'')
  try{
    for(const key of Object.keys(sessionStorage).filter(k=>k.startsWith(base))){
      const id=key.slice(base.length)
      let d
      try{d=JSON.parse(sessionStorage.getItem(key))}catch{}
      if(!writable(state,id)||!valid(d)||d.actor!==actor||d.instance!==state.session.user.instance||(d.epoch??0)!==state.session.local.epoch){
        sessionStorage.removeItem(key)
        continue
      }
      state.drafts.set(id,serialize(d))
    }
  }catch{storageWarning()}
}
export function reconcileDrafts(state,render){
  if(!state.ws||window.agentlyCompanion)return
  const current=state.drafts,workspace=state.ws.id
  const outstanding=new Map()
  for(const [id,d] of current){
    if(!writable(state,id)){
      current.delete(id)
      rememberDraft(state,id)
    }else if(d.nonce&&!d.sending&&!pendingChecks.has(d.nonce)&&outstanding.size<100){
      outstanding.set(d.nonce,id)
    }
  }
  if(!outstanding.size)return
  const requests=[...outstanding.keys()]
  requests.forEach(k=>pendingChecks.add(k))
  api(root(workspace)+'/confirmations',{requests}).then(({accepted})=>{
    if(state.drafts!==current||state.ws?.id!==workspace)return
    let changed=false
    for(const nonce of accepted){
      const thread=outstanding.get(nonce), d=current.get(thread)
      if(!d||d.nonce!==nonce||d.sending)continue
      current.delete(thread)
      rememberDraft(state,thread)
      window.dispatchEvent(new CustomEvent('draft-delivered',{detail:thread}))
      changed=true
    }
    if(changed){
      render()
      toast('Your earlier message reached the conversation.')
    }
  }).catch(()=>{
    // No acknowledgement means the text and retry ID must stay together.
  }).finally(()=>requests.forEach(k=>pendingChecks.delete(k)))
}
