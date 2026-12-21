// Only a recognized cadence becomes an editable suggestion. No text here
// creates a job, authorizes a write or selects a room automatically.
export const days=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
const timing=/^at\s+(\d{1,2})(?::(\d{2}))?(?:\s*(am|pm)\b)?(?=$|[,\s])/i
function readTime(input){
  const found=input.match(timing)
  if(!found)return
  let hour=+found[1]
  const minute=found[2]||'00'
  if(+minute>59||hour>23)return
  if(found[3]){
    if(hour<1||hour>12)return
    hour=hour%12+(found[3].toLowerCase()==='pm'?12:0)
  }
  return {at:String(hour).padStart(2,'0')+':'+minute,rest:input.slice(found[0].length)}
}
function daily(label){
  if(label==='day')return {frequency:'Daily'}
  if(label==='weekday'||label==='weeknight')return {frequency:'Weekdays',days:[0,1,2,3,4]}
  const order=days.findIndex(day=>day.toLowerCase()===label)
  if(order!==-1)return {frequency:'Weekdays',days:[order]}
}
export function parseSchedule(input){
  const text=input.trim()
  let settings,rest,match
  if((match=text.match(/^every\s+(?:(1|2|3|4|6|12)\s+)?hours?(?=$|[,\s])/i))){
    settings={frequency:'Hourly',at:'08:00',endHour:20,interval:Number(match[1]||1)}
    rest=text.slice(match[0].length)
    // Decline to strip a custom range we have not parsed.
    if(/^\s+(from|starting|between|at)\b/i.test(rest))return
  }else{
    if((match=text.match(/^every\s+([a-z]+)\s+/i))){
      settings=daily(match[1].toLowerCase())
    }else if((match=text.match(/^on the (\d{1,2})(?:st|nd|rd|th)? of (?:every|each|the) month\s+/i))){
      if(+match[1]<1||+match[1]>31)return
      settings={frequency:'Monthly',monthDay:+match[1]}
    }else if((match=text.match(/^once on (\d{4}-\d{2}-\d{2})\s+/i))){
      settings={frequency:'Once',onDate:match[1]}
    }
    if(!settings)return
    const time=readTime(text.slice(match[0].length))
    if(!time)return
    settings.at=time.at
    rest=time.rest
  }
  const prompt=rest.replace(/^[\s,]+/,'')
  return {settings,prompt}
}
export function changeRequest(text){
  const change=text.match(/^change the schedule “(.+)” to\s+([\s\S]*)$/i)
  if(!change)return
  return {name:change[1],change:change[2].trim()}
}
export const isScheduledAsk=text=>/^Set up a schedule to /i.test(text)||!!changeRequest(text)||!!parseSchedule(text)
