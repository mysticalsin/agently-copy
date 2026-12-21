// Small, read-only ZIP directory for explicit browser imports. Read the
// directory and selected member slices only. No names ever become disk paths.
const utf8=new TextDecoder('utf-8',{fatal:true})
const cap=50_000_000
const crcTable=Uint32Array.from({length:256},(_,i)=>{
  for(let k=0;k<8;k++)i=(i>>>1)^((i&1)?0xedb88320:0)
  return i
})
function check(ok,reason='Choose a standard, unencrypted ZIP archive.'){
  if(!ok)throw new Error(reason)
}
async function view(blob,start,bytes){
  check(start>=0&&bytes>=0&&start+bytes<=blob.size)
  const data=new DataView(await blob.slice(start,start+bytes).arrayBuffer())
  return {u16:i=>data.getUint16(i,true),u32:i=>data.getUint32(i,true),
    name:(i,n)=>utf8.decode(new Uint8Array(data.buffer,i,n))}
}
async function decode(file,from,info){
  const {packed,size,method,crc}=info
  let stream=file.slice(from,from+packed).stream()
  if(method===8)stream=stream.pipeThrough(new DecompressionStream('deflate-raw'))
  const reader=stream.getReader(),parts=[]
  let total=0,sum=0xffffffff
  try{
    for(;;){
      const {done,value}=await reader.read()
      if(done)break
      total+=value.length
      check(total<=size,'This entry exceeds its declared size.')
      for(const byte of value)sum=(sum>>>8)^crcTable[(sum^byte)&255]
      parts.push(value)
    }
    check(total===size&&((~sum)>>>0)===crc,'This ZIP member is incomplete or has changed.')
    return utf8.decode(await new Blob(parts).arrayBuffer())
  }finally{await reader.cancel()}
}
async function read(file,entry,central,max){
  const {start,path,flags,method,packed,size}=entry
  check(size<=max&&packed<=cap,'The requested file is too large.')
  check(!(flags&1)&&[0,8].includes(method)&&start+30<=central)
  const local=await view(file,start,30)
  check(local.u32(0)===0x04034b50&&local.u16(6)===flags&&local.u16(8)===method)
  const nameSize=local.u16(26)
  const from=start+30+nameSize+local.u16(28)
  check(nameSize<=2048&&from+packed<=central)
  check((await view(file,start+30,nameSize)).name(0,nameSize)===path,'Conflicting ZIP entry names.')
  return decode(file,from,entry)
}
export function validPath(path){
  return path.length<=1024&&!/[\u0000-\u001f\\:]/.test(path)&&
    path.split('/').every(x=>x&&x!=='.'&&x!=='..')
}
export async function directory(file){
  check(file.size>=22&&file.size<=cap,'Select a ZIP file up to 50 MB.')
  // Require the fixed-size end record. Scanning the entire last 64 KiB
  // for a ZIP comment could read content from deliberately excluded files.
  const offset=file.size-22,at=0
  const end=await view(file,offset,22)
  check(end.u32(0)===0x06054b50&&!end.u16(20),'Choose a standard ZIP without an archive comment.')
  check(!end.u16(4)&&!end.u16(6))
  const count=end.u16(at+10),length=end.u32(at+12),central=end.u32(at+16)
  check(count===end.u16(at+8)&&count<=20000&&length<=5_000_000&&central+length===offset+at)
  const {u16,u32,name}=await view(file,central,length)
  const entries=[],seen=new Set()
  let i=0
  for(let n=0;n<count;n++){
    check(i+46<=length&&u32(i)===0x02014b50)
    const size=u32(i+24),len=u16(i+28)
    const next=i+46+len+u16(i+30)+u16(i+32)
    check(len<=2048&&next<=length&&!u16(i+34))
    const path=name(i+46,len)
    const mode=u32(i+38)>>>28
    if(validPath(path)&&(mode===0||mode===8)){
      check(!seen.has(path),'Choose a ZIP without duplicate file names.')
      seen.add(path)
      const metadata={path,size,packed:u32(i+20),start:u32(i+42),flags:u16(i+8),method:u16(i+10),crc:u32(i+16)}
      entries.push({path,size,text:max=>read(file,metadata,central,Math.min(cap,max))})
    }
    i=next
  }
  check(i===length)
  return entries
}
