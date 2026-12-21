// Optional offline export reader. It only returns counts and catalogue labels.
// No prompt text leaves this worker and nothing is scanned on disk.
const cap=50_000_000
const decoder=new TextDecoder('utf-8',{fatal:true})
const check=(ok,reason='Choose a standard ZIP or JSON export with conversations.')=>{
  if(!ok) throw new Error(reason)
}
async function readZip(file){
  const bytes=await file.arrayBuffer(), view=new DataView(bytes)
  const short=at=>view.getUint16(at,true), long=at=>view.getUint32(at,true)
  let end=view.byteLength-22
  const earliest=Math.max(0,end-65535)
  while(end>=earliest&&long(end)!==0x06054b50) end--
  check(end>=earliest)
  let i=long(end+16)
  const count=short(end+10)
  check(!short(end+4)&&!short(end+6)&&count<=20000)
  for(let n=0;n<count;n++){
    check(i+46<=end&&long(i)===0x02014b50)
    const size=short(i+28),name=decoder.decode(bytes.slice(i+46,i+46+size))
    if(/(^|\/)conversations\.json$/i.test(name)){
      const method=short(i+10),len=long(i+20),raw=long(i+24),start=long(i+42)
      check(!(short(i+8)&1)&&[0,8].includes(method)&&raw<=cap,'Use an unencrypted conversations.json up to 50 MB.')
      check(start+30<view.byteLength&&long(start)===0x04034b50)
      const from=start+30+short(start+26)+short(start+28)
      check(from+len<=view.byteLength)
      let stream=file.slice(from,from+len).stream()
      if(method===8) stream=stream.pipeThrough(new DecompressionStream('deflate-raw'))
      const reader=stream.getReader(),parts=[]
      let total=0
      try{
        for(;;){
          const {done,value}=await reader.read()
          if(done) break
          total+=value.length
          check(total<=cap && total<=raw)
          parts.push(value)
        }
        check(total===raw)
        return new Blob(parts).text()
      }finally{await reader.cancel()}
    }
    i+=46+size+short(i+30)+short(i+32)
  }
  throw new Error('No conversations.json found in this archive.')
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
