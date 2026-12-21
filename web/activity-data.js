import {dayKey} from './time.js'

// Ordinals are UTC midnights representing *calendar dates* in the selected
// zone. Subtracting one ordinal day works across 23- and 25-hour local days.
export const day=86_400_000
const reported=n=>Number.isSafeInteger(n)&&n>=0
export function summarize(jobs,actor,at=Date.now()){
  const today=dayKey(at), first=today-364*day
  const days=Array.from({length:365},(_,i)=>({key:first+i*day,messages:0,tokens:0,counts:0,events:[]}))
  let messages=0,tokens=0,counts=0,incomplete=0
  function record(job,stamp,type,text,usage=0,hasReport=false){
    if(!Number.isFinite(stamp)||stamp>at)return
    const item=days[(dayKey(stamp)-first)/day]
    if(!item)return
    item.events.push({id:job.id,agent:job.agentName,stamp,type,text})
    if(type==='Model'){
      if(hasReport){counts++;item.counts++;item.tokens+=usage;tokens+=usage}
      else incomplete++
    }else{messages++;item.messages++}
  }
  for(const j of jobs){
    if(j.owner!==actor)continue
    if(!j.parentJob&&!j.schedule){
      if(!j.retryOf&&!j.toolCall&&j.proposal?.tool!=='email')record(j,j.created,'Message',j.prompt)
      if(j.answer)record(j,j.answerAt??j.steps?.find(x=>x.text==='Answer received')?.at,'Answer',j.answer)
    }
    if(j.usage){
      const {prompt_eval_count:input,eval_count:output}=j.usage
      const has=reported(input)&&reported(output)
      const stamp=j.usageAt??j.steps?.find(x=>x.tool==='Local model'&&x.text==='Received a reply')?.at??j.ended
      record(j,stamp,'Model',has?`${input} prompt · ${output} reply tokens`:'Token counts incomplete',has?input+output:0,has)
    }
  }
  let peak=null,streak=0,active=0
  for(const d of days){
    if(d.messages){
      active++
      streak++
      if(!peak||d.messages>=peak.messages)peak=d
    }else if(d.key!==today)streak=0
    d.events.sort((a,b)=>b.stamp-a.stamp)
  }
  return {days,first,today,messages,tokens,counts,incomplete,active,streak,peak}
}
