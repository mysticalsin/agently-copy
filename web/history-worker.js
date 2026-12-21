import {directory} from './archives.js'
import {safePath} from './import-reader.js'
// This worker returns counts and IDs from a closed vocabulary.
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
  return parts.filter(m=>m?.sender==='human'||m?.role==='user').flatMap(m=>{
    if(typeof m.text==='string')return [m.text]
    if(Array.isArray(m.content))return m.content.filter(x=>x?.type==='text').map(x=>x.text)
    return [m.content]
  }).filter(x=>typeof x==='string')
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
  Social:/instagram|linkedin|\bposts?\b|social media/i
}
const rules={
  short:/\b(concise|briefly|short answer|keep it short)\b/i,
  sources:/\b(cite|include|link|list|give|show) (?:your |the |all )?sources\b|with citations/i,
  bullets:/bullet[ -]?points|bulleted list|\bas a list\b/i,
  plain:/plain (?:language|english)|no jargon|avoid jargon/i,
  summary:/start with (?:a |an )?(?:brief |short )?summary|summary first/i,
  table:/\b(in|as) a table\b|tabular format/i,
  draft:/\b(?:do not|don't|don’t|never) (?:send|publish)|draft only/i,
  questions:/ask (?:me |any )?(?:first|questions|before)|clarify (?:first|before)/i
}
const recurrence={
  weekdays:/every weekday|each weekday|monday (?:through|to) friday|weekdays/i,
  daily:/\bdaily\b|(?:every|each) (?:day|morning|afternoon|evening)/i,
  weekly:/\bweekly\b|(?:every|each) (?:week|monday|tuesday|wednesday|thursday|friday|saturday|sunday)/i
}
// These are topic associations, not a model or a claim of semantic certainty.
const collaborations=[
  ['Finance team',['Collections','Bookkeeper','Weekly numbers']],
  ['Content studio',['Company writer','Launch desk','Social']],
  ['Sales team',['Pricing desk','Meeting prep','Research partner']],
  ['Customer support',['Customer success','Inbox triage','Bug triage']],
  ['Recruiting',['Recruiter','Meeting prep']]
]
function terms(chat){
  return texts(chat).join('\n').replace(/\S+/g,part=>
    /@|:\/\/|www\.|\.[a-z]{2,16}\//i.test(part)?' ':part.replace(/\d+/g,' '))
}
const hits=(patterns,text)=>Object.keys(patterns).filter(key=>patterns[key].test(text))
const add=(counts,keys)=>{for(const key of keys)counts[key]=(counts[key]||0)+1}
function classify(chat,counts){
  const input=terms(chat)
  const matches=hits(recurring,input)
  if(!matches.length)return
  const labels=hits(rules,input)
  const cadence=hits(recurrence,input).slice(0,1)
  const teams=/\b(then|handoff|hand off|pass to|before|after|next)\b/i.test(input)?
    collaborations.filter(([,group])=>group.filter(key=>matches.includes(key)).length>=2):[]
  const covered=new Set(teams.flatMap(([,group])=>group))
  const jobs=[...teams.map(([team])=>team),...matches.filter(name=>!covered.has(name))]
  for(const name of jobs){
    const row=counts[name]??={count:0,rules:{},cadence:{}}
    row.count++
    if(name in recurring){add(row.rules,labels);add(row.cadence,cadence)}
  }
}
function conclusions(counts){
  return Object.entries(counts).filter(([,v])=>v.count>=3).sort((a,b)=>b[1].count-a[1].count)
    .map(([template,v])=>({template,count:v.count,
      rules:Object.keys(v.rules).filter(key=>v.rules[key]>=3),
      cadence:Object.keys(v.cadence).find(key=>v.cadence[key]>v.count/2)||''}))
}
let chats,paused=false,waiting
async function visit(items){
  const counts={}
  const total=items.length
  let last=performance.now()
  for(let i=0;i<total;i++){
    if(i%100===0||performance.now()-last>=45){
      postMessage({progress:i,total})
      await new Promise(resolve=>setTimeout(resolve,0))
      if(paused)await new Promise(resolve=>waiting=resolve)
      last=performance.now()
    }
    classify(items[i],counts)
    items[i]=null
  }
  postMessage({results:conclusions(counts),total})
}
self.onmessage=async ({data})=>{
  try{
    if('pause' in data){
      paused=data.pause
      if(!paused&&waiting){waiting();waiting=null}
    }else if(data.file){
      check(safePath(data.file.name),'Select a conversation export without sign-in data.')
      check(data.file.size<=cap,'Choose an export up to 50 MB.')
      const text=/\.zip$/i.test(data.file.name)?await readZip(data.file):await data.file.text()
      const input=JSON.parse(text)
      chats=Array.isArray(input)?input:input?.conversations
      check(Array.isArray(chats)&&chats.length,'The export has no supported conversations.')
      check(chats.length<=500000,'Choose a smaller export.')
      chats=chats.filter(c=>c&&(c.mapping&&typeof c.mapping==='object'||Array.isArray(c.chat_messages)||Array.isArray(c.messages)))
      check(chats.length,'Choose a ChatGPT or Claude conversations export.')
      const stamp=c=>Number(c.create_time)||Date.parse(c.created_at||'')/1000||0
      chats.sort((a,b)=>stamp(b)-stamp(a))
      postMessage({ready:chats.length})
    }else if(chats){
      const items=data.recent?chats.slice(0,1000):chats
      chats=null
      await visit(items)
    }
  }catch(e){
    postMessage({error:e.constructor===Error?e.message:'Could not read this export. Try a smaller conversations.json file.'})
  }
}
