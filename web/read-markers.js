import {s,action,get,runs,mainThread,afterDraw} from './state.js'
import {$,$$,on,guard,rev} from './ui.js'

let cache,latest
function lastReply(thread){
  if(cache!==s.ws){
    cache=s.ws
    latest=new Map()
    for(const job of runs()){
      if(job.room||job.decision==='deferred'||!job.ended && job.status!=='waiting')continue
      if(job.updated>=(latest.get(job.thread)?.updated||0))latest.set(job.thread,job)
    }
  }
  return latest.get(thread)
}

export function unread(a){
  const id=mainThread(a.id)?.id
  const reply=id&&lastReply(id)
  return reply && reply.updated>(s.ws.member.read[id]||0)?reply:null
}

let timer,inflight
function schedule(){
  if(!s.ws?.personal.dock || inflight || timer || s.offline || document.hidden)return
  timer=setTimeout(guard(flush),180)
}
function visibleReplies(){
  if(!s.ws||s.offline||document.hidden||!s.ws.personal.dock||$('#dialog[open]'))return []
  const seen=new Map()
  for(const log of $$('.transcript')){
    const thread=get(log.dataset.scroll?.split('-').at(-1))
    if(!thread||thread.type!=='main'||thread.room)continue
    const a=get(thread.target)
    const reply=a&&unread(a)
    if(!reply || !log.clientHeight || getComputedStyle(log).visibility==='hidden')continue
    const turn=$('[data-job="'+reply.id+'"]',log)
    if(!turn)continue
    const viewport=log.getBoundingClientRect(),item=turn.getBoundingClientRect()
    // Seeing the newest status at the foot counts. Keep the marker if the
    // operator is scrolled back or the chat is behind the narrow browser.
    if(item.bottom>viewport.top && item.bottom<=viewport.bottom+8 &&
       item.right>0 && item.left<innerWidth)seen.set(reply.id,rev(reply))
  }
  return [...seen.values()].slice(0,12)
}
async function flush(){
  timer=null
  const replies=visibleReplies()
  if(!replies.length)return
  const request=inflight={wid:s.ws.id}
  let completed=false
  try{
    await action('dock.read',{replies})
    completed=true
  }finally{
    if(inflight===request){
      inflight=null
      if(completed&&request.wid===s.ws?.id)schedule()
    }
  }
}
on('dock-read',async key=>{
  const [id,version]=key.split('|')
  const item=get(id), target=item&&get(item.thread)?.target, wid=s.ws.id
  if(!item||!target)return
  await action('dock.read',{replies:[{id,version:Number(version)}]})
  if(wid!==s.ws?.id)return
  const back=$('.dock-face[data-key="'+target+'"]')||$('.agent-dock [data-cmd=dock-add]')
  back?.focus({preventScroll:true})
})
document.addEventListener('scroll',e=>{if(e.target.matches?.('.transcript'))schedule()},true)
document.addEventListener('visibilitychange',schedule)
document.addEventListener('close',schedule,true)
window.addEventListener('workspace-changing',()=>{
  clearTimeout(timer)
  timer=null
  inflight=null
  cache=null
  latest=null
})
afterDraw(schedule)
