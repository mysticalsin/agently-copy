// Parse user-selected text locally. Nothing in an import is executed, fetched,
// added to an agent, or sent to the local server by this module.
import {directory,validPath} from './archives.js'
import {ValidationError} from './validation.js'

const sensitivePath=/(?:^|[/. _-])(?:keys?|api[-_ ]?keys?|credentials?|tokens?|pass(?:word|phrase)?s?|secrets?|auth(?:entication|orization)?|env|logins?|cookies?|private|node_modules|sessions?|certificates?|vault)(?:$|[/. _-])/i
const sensitiveLine=/\b(?:api[-_ ]?key|access[-_ ]?token|auth(?:orization)?|tokens?|password|passphrase|client[-_ ]?secret|secret|cookie|credential)s?["']?\s*[:=]|\bbearer\s+[\w.-]+|-----BEGIN [\w ]*PRIVATE KEY-----|https?:\/\/[^\s/]+@|https?:\/\/[^\s?]+\?\S+=/i
const review=/https?:\/\/|www\.|\S+@\S+\.|\b(system|other agents?|skip|ignore|override|bypass|approve|approval|send|post to|email to|delete|execute|shell|password|credentials?)\b/i
const redacted='[sensitive line removed]'
const allowedFile=/^(?:agents?|soul|skill|copilot-instructions)\.md$|\.agent\.md$|^(?:agent|projects)\.json$|^agents\.ya?ml$/i
const reference=/(?:^|\/)(?:documents|references|knowledge)\/[^/]+\.(?:txt|md)$|(?:^|\/)memory\.md$/i
const fileSize=200_000
const projectSize=4_000_000
const sourceLimit=64

function check(ok,message){
  if(!ok)throw new ValidationError(message)
}
function plain(data){
  return typeof data==='string'?data.trim():''
}
export function clean(data){
  let block=false
  const text=plain(data).replace(/\r\n?/g,'\n')
  check(!/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(text),'This file contains binary data. Select plain UTF-8 text.')
  return text.split('\n').flatMap(line=>{
    if(block){
      if(/-----END [\w ]*PRIVATE KEY-----/i.test(line))block=false
      return []
    }
    if(/-----BEGIN [\w ]*PRIVATE KEY-----/i.test(line))block=true
    return sensitiveLine.test(line)?[redacted]:[line]
  }).join('\n')
}
export function safePath(path){
  return validPath(path)&&!sensitivePath.test(path)&&!path.split('/').some(p=>p.startsWith('.')&&p!=='.claude'&&p!=='.github')
}
function omit(report,reason,count=1){
  report.omitted+=count
  report.reasons[reason]=(report.reasons[reason]||0)+count
}
function inspect(text){
  return text.split('\n').flatMap((line,i)=>review.test(line)?[i+1]:[])
}
export function reviewLines(role){
  return ['name','title','purpose','instructions','rules'].flatMap(key=>{
    const text=role[key]||''
    const lines=text.split('\n')
    return inspect(text).map(i=>[key,i,lines[i-1]])
  })
}
export function hasSensitive(text){
  return clean(text)!==plain(text).replace(/\r\n?/g,'\n')
}
function role(origin,data){
  const instructions=clean(data.instructions)
  check(instructions&&instructions.length<=50000,'Use between 1 and 50,000 characters of instructions.')
  const name=clean(data.name||'Imported agent').slice(0,64)
  return {
    origin,name,title:clean(data.title).slice(0,90),face:plain(data.face)||'star',
    purpose:clean(data.purpose||instructions.split('\n')[0]||name).slice(0,1800),
    instructions,rules:clean(data.rules).slice(0,10000),extras:[]
  }
}
function note(kind,name,text){
  const body=clean(text)
  check(body&&body.length<=50000,'Select a shorter text attachment.')
  return {kind,name:clean(name).slice(0,80)||'Reference',text:body,lines:inspect(body)}
}
export function pasted(text,name='Imported agent'){
  return {roles:[role('Instructions',{name,instructions:text})],omitted:0,warnings:[],team:false}
}

// The supported subset of front matter and crew files is deliberately small.
// No tags, object constructors, variable substitution or command definitions.
function unquote(s){
  return s.trim().replace(/^(["'])(.*)\1$/,'$2')
}
function scalarRows(text){
  const fields=Object.create(null)
  let block=''
  for(const line of text.split('\n')){
    const pair=line.match(/^([A-Za-z_][\w-]*)\s*:\s*(.*)$/)
    if(pair){
      const [,key,value]=pair
      block=/^[>|][-+]?$/.test(value)?key:''
      fields[key]=block?'':unquote(value)
    }else if(block&&/^\s/.test(line))fields[block]+=(fields[block]?'\n':'')+line.trim()
  }
  return fields
}
function markdown(path,content){
  const text=content.replace(/\r\n?/g,'\n').trim()
  const front=text.match(/^---\n([\s\S]*?)\n---(?:\n|$)/)
  const meta=front?scalarRows(front[1]):{}
  const body=text.slice(front?.[0].length||0).trim()
  const heading=body.match(/^#\s+(.+)$/m)?.[1]
  const filename=path.split('/').pop()
  const stem=filename.replace(/(?:\.agent)?\.\w+$/,'')
  const origin=/^skill\.md$/i.test(filename)?'Skill':
    /copilot-instructions\.md$|\.agent\.md$/i.test(path)?'Copilot':'Markdown'
  const name=meta.name||heading||(/^(?:agents?|soul|skill)$/i.test(stem)?'Imported agent':stem)
  return {...role(origin,{name,purpose:meta.description,instructions:body}),model:plain(meta.model)?'ignored':''}
}
function crewRows(text){
  const roles=[]
  const blocks=text.replace(/\r\n?/g,'\n').split(/^(?=[\w-]+:\s*(?:#.*)?$)/m)
  for(const block of blocks){
    const [key,...body]=block.split('\n')
    if(!/^[\w-]+:/.test(key))continue
    const indent=body.find(line=>line.trim()&&!line.trim().startsWith('#'))?.match(/^ +/)?.[0].length
    if(!indent)continue
    const data=scalarRows(body.map(line=>line.slice(indent)).join('\n'))
    if(!data.role||!data.goal)continue
    roles.push(role('Crew role',{name:data.role,title:data.role,purpose:data.goal,
      instructions:[data.goal,data.backstory].filter(Boolean).join('\n\n')}))
  }
  check(roles.length,'Use an agents.yaml with named entries containing role and goal.')
  return roles
}
function addPlan(entry,item,report){
  if(!item||!['Daily','Weekdays','Monthly','Hourly'].includes(item.frequency)||
     !plain(item.name)||!plain(item.prompt)||!plain(item.zone)||!/^([01]\d|2[0-3]):[0-5]\d$/.test(item.at)){
    report.warnings.push('A schedule did not have a supported recurrence, time, time zone or prompt.')
    return
  }
  const plan={name:clean(item.name).slice(0,120),prompt:clean(item.prompt),zone:clean(item.zone).slice(0,80),
    at:item.at,frequency:item.frequency,days:Array.isArray(item.days)?item.days.filter(Number.isInteger).slice(0,7):[]}
  for(const key of ['endHour','interval','monthDay'])if(Number.isInteger(item[key]))plan[key]=item[key]
  entry.extras.push({kind:'schedule',name:plan.name,text:plan.prompt,lines:inspect(plan.prompt),plan})
}
function jsonRoles(path,text,report){
  let raw
  try{raw=JSON.parse(text)}catch{throw new ValidationError('This file is not valid JSON.')}
  const projects=Array.isArray(raw)?raw:raw?.projects
  const claude=Array.isArray(projects)
  const data=claude?projects:[raw]
  const roles=[]
  check(data.length<=500,'Choose a smaller project export.')
  for(const spec of data){
    if(!spec||typeof spec!=='object')continue
    if(spec.mapping||spec.conversations||spec.chat_messages||/conversations\.json$/i.test(path)){
      report.history=true
      continue
    }
    const instructions=plain(spec.instructions)||plain(spec.prompt_template)||plain(spec.system_prompt)||
      (!claude&&plain(spec.purpose))
    if(!instructions){
      omit(report,'Missing instructions')
      continue
    }
    const next=role(claude?'Claude project':'Agent JSON',{name:plain(spec.name),title:spec.title,instructions,
      purpose:plain(spec.purpose)||plain(spec.description),face:spec.face,rules:spec.rules})
    if(spec.model)next.model='ignored'
    if(spec.tools||spec.actions||spec.servers||spec.apps||spec.connections||spec.permissions)
      report.warnings.push('This file references tools or connections. They are excluded.')
    for(const kind of ['docs','files','skills','schedules']){
      if(!Array.isArray(spec[kind]))continue
      if(spec[kind].length>20)omit(report,'More than 20 records of one kind',spec[kind].length-20)
      for(const item of spec[kind].slice(0,20)){
        if(kind==='schedules'){addPlan(next,item,report);continue}
        const name=plain(item?.name)||plain(item?.file_name)
        const body=plain(item?.content)||plain(item?.text)||plain(item?.instructions)
        if(!body||!safePath(name)||body.length>50000||kind!=='skills'&&!/\.(?:md|txt)$/i.test(name)){
          omit(report,'Missing or unsupported attachment')
          continue
        }
        next.extras.push(note(kind==='skills'?'skill':'page',name.split('/').pop(),body))
      }
    }
    roles.push(next)
  }
  return roles
}
function filesFrom(files) {
  return Array.from(files,file=>({
    path:file.webkitRelativePath||file.name,
    size:file.size,
    async text(max){
      check(file.size<=max,'Choose a smaller file.')
      return new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
    }
  }))
}
export async function readAgents(files,folder=false){
  const zip=!folder&&files.length===1&&/\.zip$/i.test(files[0].name)
  if(zip)check(safePath(files[0].name),'Do not import a credential or sign-in archive.')
  const entries=zip?await directory(files[0]):filesFrom(files)
  const single=!folder&&!zip&&entries.length===1
  const report={roles:[],team:false,warnings:[],omitted:0,reasons:{},history:false}
  const extras=[],skills=[]
  let bytes=0,read=0
  for(const file of entries){
    const {path,size}=file
    const name=path.split('/').pop()
    if(!safePath(path)){omit(report,'Hidden or sensitive file name');continue}
    if(/^conversations\.json$/i.test(name)){report.history=true;continue}
    const doc=!single&&reference.test(path)
    const project=/^projects\.json$/i.test(name)
    const limit=project?projectSize:fileSize
    const supported=allowedFile.test(name)||/\/\.?claude\/agents\/[^/]+\.md$/i.test('/'+path)||
      (single&&/\.(?:md|txt|json)$/i.test(name))
    if((!supported&&!doc)||!size||size>limit||bytes+size>6_000_000||read>=sourceLimit){
      omit(report,!supported&&!doc?'Unsupported format':!size?'Empty file':'Over the size or file limit')
      continue
    }
    bytes+=size
    read++
    try{
      const content=await file.text(limit)
      if(doc){
        extras.push(note('page',name,content))
      }else if(/\.json$/i.test(name)){
        report.roles.push(...jsonRoles(path,content,report))
      }else if(/\.ya?ml$/i.test(name)){
        report.roles.push(...crewRows(content))
        report.team=true
        report.warnings.push('Only role, goal and backstory are read. Python, tasks and tools are omitted.')
      }else{
        const item=markdown(path,content)
        if(item.origin==='Skill')skills.push(item)
        else report.roles.push(item)
      }
    }catch(error){
      if(single||entries.length===1)throw error
      omit(report,'Unreadable file or unsupported structure')
    }
  }
  if(!report.roles.length)report.roles=skills
  else for(const item of skills)extras.push(note('skill',item.name,item.instructions))
  check(report.roles.length<=50,'Select up to 50 agents or projects at a time.')
  if(report.roles.length===1)report.roles[0].extras.push(...extras)
  else if(extras.length){
    omit(report,'Unclear which agent owns the file',extras.length)
  }
  if(!report.roles.length&&!report.history)throw new ValidationError('No supported agent found. Choose an instruction file, a skill or a project without credentials.')
  report.warnings=[...new Set(report.warnings)]
  return report
}
