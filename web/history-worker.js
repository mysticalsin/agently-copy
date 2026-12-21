import {directory} from './archives.js'
import {safePath} from './import-reader.js'
// Optional offline export reader. It only returns counts and catalogue labels.
// No prompt text leaves this worker and nothing is scanned on disk.
const cap=50_000_000
const check=(ok,reason='Choose a standard ZIP or JSON export with conversations.')=>{
  if(!ok) throw new Error(reason)
}
async function readZip(file){
  const files=await directory(file)
  const data=files.find(entry=>safePath(entry.path)&&/(^|\/)conversations\.json$/i.test(entry.path))
  check(data,'No conversations.json found in this archive.')
  return data.text(cap)
}
function texts(chat){
  if(chat?.mapping) return Object.values(chat.mapping).flatMap(node=>{
    const m=node?.message
    return m?.author?.role==='user'&&Array.isArray(m.content?.parts)?m.content.parts.filter(x=>typeof x==='string'):[]
  })
  const parts=chat?.chat_messages||chat?.messages
  if(!Array.isArray(parts)) return []
  return parts.filter(m=>m?.sender==='human'||m?.role==='user').map(m=>m.text||m.content).filter(x=>typeof x==='string')
}
const recurring={
  'Meeting prep':/meeting (?:prep|notes|agenda)|prep(?:are)? for (?:a |the )?call/i,
  'Research partner':/research|investigate|compare|find sources/i,
  'Company writer':/draft|rewrite|write (?:a |the )?(?:blog|article|letter|document|copy)/i,
  'Security review':/questionnaire|compliance/i,
  'Launch desk':/release notes|launch/i,
  'Pricing desk':/pricing|price|discount/i,
  Collections:/overdue|late payment|invoice reminder/i,
  Bookkeeper:/bookkeep|payment ledger|reconcile payments/i,
  'Ops runner':/action items|follow[ -]?ups|next steps/i,
  Recruiter:/applicant|recruit|candidate|interview/i,
  'Customer success':/renewal|retention|churn/i,
  'Inbox triage':/triage|inbox|sort (?:my )?(?:email|mail)/i,
  'Weekly numbers':/weekly numbers|revenue|weekly report/i,
  'Bug triage':/bug report|prioriti[sz]e (?:the )?issues/i,
  Social:/instagram|linkedin|post|social media/i
}
function visit(chats){
  const counts={}
  for(const [index,chat] of chats.entries()){
    const input=texts(chat).join('\n')
    for(const [name,pattern] of Object.entries(recurring)){
      if(pattern.test(input)) counts[name]=(counts[name]||0)+1
    }
    if(index%40===0) postMessage({progress:index+1,total:chats.length})
  }
  const results=Object.entries(counts).filter(([,n])=>n>1).sort((a,b)=>b[1]-a[1])
  postMessage({results,total:chats.length})
}
let chats
self.onmessage=async ({data})=>{
  try{
    if(data.file){
      check(safePath(data.file.name),'Select a conversation export without sign-in data.')
      check(data.file.size<=cap,'Choose an export up to 50 MB.')
      const text=/\.zip$/i.test(data.file.name)?await readZip(data.file):await data.file.text()
      const input=JSON.parse(text)
      chats=Array.isArray(input)?input:input?.conversations
      check(Array.isArray(chats)&&chats.length,'The export has no supported conversations.')
      const stamp=c=>Number(c?.create_time)||Date.parse(c?.created_at||'')/1000||0
      chats.sort((a,b)=>stamp(b)-stamp(a))
      postMessage({ready:chats.length})
    }else if(chats) visit(data.recent?chats.slice(0,100):chats)
  }catch(e){
    postMessage({error:e.constructor===Error?e.message:'Could not read this export. Try a smaller conversations.json file.'})
  }
}
