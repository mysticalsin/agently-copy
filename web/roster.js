import {s,all,agents,mine,lead} from './state.js'

// Until there's a conversation, keep the order of creation. A room picker
// shows everyone, while keyboard positions follow the current sidebar filter.
export function byActivity(){
  const latest=new Map()
  for(const job of all('job'))latest.set(job.agent,Math.max(latest.get(job.agent)||0,job.updated))
  return agents().sort((a,b)=>Number(b.lead)-Number(a.lead)||(latest.get(b.id)||0)-(latest.get(a.id)||0))
}
export function visibleAgents(){
  const list=byActivity().filter(a=>!a.lead)
  switch(s.filters.agents){
    case 'Mine': return list.filter(mine)
    case 'Workspace': return list.filter(a=>a.scope==='workspace')
    case 'A–Z': return list.sort((a,b)=>a.name.localeCompare(b.name))
    default: return list
  }
}
export function atPosition(position){
  return position===1 ? lead() : visibleAgents()[position-2]
}
