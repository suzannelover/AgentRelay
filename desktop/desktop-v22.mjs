// Agent Pair 2.2 — a local, user-scoped DSH Desktop entry. No network listener.
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createHash, randomUUID} from 'node:crypto'

const home=path.dirname(fileURLToPath(import.meta.url))
const box=path.join(home,'inbox'), reports=path.join(home,'reports')
const route={provider:'deepseek-account',model:'deepseek-flash'}
const hash=b=>createHash('sha256').update(b).digest('hex')
const id=/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}$/
const session=/^session-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/
const assert=(ok,reason)=>{if(!ok) throw new Error('AP:'+reason)}
const real=p=>fs.realpathSync.native(p)
const same=(a,b)=>path.relative(a,b)===''
function inside(a,b){
  const r=path.relative(a,b)
  return r!=='' && !path.isAbsolute(r) && r!=='..' && !r.startsWith('..'+path.sep)
}
function read(p){
  const st=fs.lstatSync(p)
  assert(st.isFile() && st.size>0 && st.size<=1048576,'file')
  return fs.readFileSync(p)
}
const asText=b=>b.toString('utf8').replace(/^\uFEFF/,'')
const load=p=>JSON.parse(asText(read(p)))
function save(file,body){
  const temp=file+'.'+randomUUID()
  fs.writeFileSync(temp,JSON.stringify(body),{flag:'wx'})
  fs.renameSync(temp,file)
}
function validate(j,key,boot){
  assert(j.boot===boot && j.approved===true && j.version===22,'approval')
  assert(Date.now()<j.expires && j.expires<=Date.now()+65000,'expired')
  assert(j.kind==='new'||j.kind==='attach','action')
  assert(id.test(j.pair)&&id.test(j.task)&&!j.task.endsWith('.'),'identity')
  const shared=real(j.shared), pair=load(path.join(shared,'pair.json'))
  assert(pair.version===2 && pair.pair_id===j.pair && pair.state==='confirmed' && pair.peer_entry,'pair')
  const codex=real(pair.workspaces.codex),worker=real(pair.workspaces.dsh)
  const dirs=[shared,codex,worker,home]
  for(const a of dirs) for(const b of dirs) if(a!==b) assert(!inside(a,b),'overlap')
  assert(new Set(dirs.map(p=>p.toLowerCase())).size===4,'duplicate')
  assert(same(worker,j.worker) && same(codex,j.codex),'cwd')
  const auth=real(j.authorization)
  assert(inside(codex,auth),'receipt')
  const bytes=read(auth), proof=asText(bytes)
  assert(hash(bytes)===key && proof.includes(j.pair) && proof.includes(j.task),'receipt')
  if(j.kind==='attach'){
    assert(session.test(j.session)&&proof.includes(j.session),'session')
    const log=real(j.previous)
    assert(same(path.dirname(log),path.join(codex,'.agent-pair',j.pair,'v2')),'foreign-log')
    const events=asText(read(log)).trim().split(/\r?\n/).map(x=>JSON.parse(x))
    const first=events[0],end=events.at(-1)
    assert(first.task===j.task && first.pair===j.pair && same(first.cwd,worker) &&
      end.event==='exit' && end.session===j.session,'not-closed')
    return {worker}
  }
  const prompt=real(j.prompt)
  assert(inside(codex,prompt) && !same(auth,prompt),'prompt')
  const text=asText(read(prompt))
  assert(hash(text)===j.promptHash && [j.task,j.pair,key,'agent-pair/tasks/'+j.task+'.md'].every(v=>text.includes(v)),'scope')
  assert(!fs.existsSync(path.join(worker,'agent-pair','tasks',j.task+'.md')),'existing-task')
  return {worker,text}
}

// A workspace membership event alone does not add an external session to an open UI's catalog.
async function announce(ctx,ws,sid){
  if(!ws?.sessionIds.includes(sid) || ctx.workspaceRegistry.archivedSessionIds.includes(sid))return false
  const {items}=await ctx.sessionController.list({},new AbortController().signal)
  const row=items.find(r=>r.sessionId===sid)
  if(!row?.cwd || row.running || row.parentSessionId || !same(real(row.cwd),real(ws.path)))return false
  ctx.emit('api-session/added',row)
  return true
}

export async function deliver(ctx,j,key,boot,emit){
  const {worker,text}=validate(j,key,boot)
  const registry=ctx.workspaceRegistry
  let ws=await registry.resolveByPath(worker)
  if(!ws && j.create===true) ws=await registry.create(worker,j.title||path.basename(worker))
  assert(ws && same(real(ws.path),worker),'unregistered')
  const base={workspaceId:ws.id,cwd:worker}
  if(j.kind==='attach'){
    assert(!registry.archivedSessionIds.includes(j.session) && !ctx.agents.get(j.session),'not-cold')
    await ws.attachSession(j.session)
    assert(ws.sessionIds.includes(j.session),'membership')
    const announced=await announce(ctx,ws,j.session).catch(()=>false)
    emit('attached',{...base,session:j.session,announced})
    return
  }
  const api=ctx.sessionController
  const {sessionId:sid}=await api.create({workspaceId:ws.id,agentPreset:'standard'})
  const agent=ctx.agents.get(sid)
  assert(agent && ws.sessionIds.includes(sid) && same(real(agent.session.header.cwd),worker),'membership')
  const info={...base,session:sid,...route}
  emit('created',info)
  // Use session-local settings only. sessionController.selectModel also saves a global default.
  ctx.permissionPresets.set(agent.session,'workspace-write')
  agent.model.select({...route})
  await api.rename({sessionId:sid,title:'Codex · '+j.task})
  const sel=agent.model.current()
  assert(sel?.provider===route.provider && sel?.model===route.model &&
    ctx.permissionPresets.current(agent.session)==='workspace-write','settings')
  assert(agent.status==='idle' && !agent.inbox.nextTurn.length && !agent.inbox.nextStep.length &&
    ctx.agents.turnBoundaryOf(agent.session).lastTurn===0,'already-claimed')
  assert(Date.now()<j.expires,'expired')
  let reason, turns=0
  const off=ctx.on('session/event',(s,e)=>{
    if(s!==agent.session)return
    if(e.type==='turn/start')turns++
    if(e.type==='turn/end' && !reason)reason=e.data.reason?.kind
  })
  try{
    await api.prompt({sessionId:sid,requestId:randomUUID(),mode:'queue',content:[{type:'text',text}]},new AbortController().signal)
    emit('submitted',info)
    await agent.whenIdle()
    await ctx.sessions.flush(agent.session)
    emit('ended',{...info,reason:reason||'unknown',turns})
  }finally{off()}
}

export function apply(ctx){
  ctx.inject(['workspaceRegistry','sessionController','agents','sessions','permissionPresets'], c=>{
    const boot=randomUUID()
    const ready={version:22,catalog:true,pid:process.pid,boot,time:Date.now(),...route}
    const file=path.join(home,'ready.json')
    const active=new Set()
    let stopped=false
    async function consume(name){
      if(stopped || !/^[a-f0-9]{64}\.json$/.test(name) || active.has(name))return
      active.add(name)
      const key=name.slice(0,64), req=path.join(box,name)
      const out=path.join(reports,key+'.jsonl')
      const emit=(event,data)=>fs.appendFileSync(out,JSON.stringify({event,time:Date.now(),...data})+'\n')
      try{
        if(!fs.existsSync(req))return
        // The exclusively created report prevents replays even across restarts.
        try {fs.writeFileSync(out,'',{flag:'wx'})}catch{return}
        try{
          const j=load(req)
          fs.unlinkSync(req)
          await deliver(c,j,key,boot,emit)
        }catch(err){
          const m=String(err?.message||'')
          const debug=m.replace(/(sk-|bearer |token=)\S+/ig,'[filtered]').slice(0,160)
          const reason=/^AP:[\w-]+$/.test(m)?m.slice(3):String(err?.code||err?.name||'error').slice(0,70)
          emit('blocked',{reason, detail: /^(Cannot read|Cannot access|.*is not a function|Unknown agent preset|.*not found|.*not available|.*is not defined)/i.test(debug)?debug:undefined})
        }
      }finally{active.delete(name)}
    }
    async function refresh(name){
      if(stopped || !/^[a-f0-9]{64}\.refresh$/.test(name) || active.has(name))return
      active.add(name)
      try{
        const key=name.slice(0,64),request=path.join(box,name)
        const ticket=load(request)
        fs.unlinkSync(request)
        assert(ticket.boot===boot && Date.now()<ticket.expires && ticket.expires<=Date.now()+65000,'stale')
        const receipt=load(path.join(reports,key+'.jsonl'))
        assert(receipt.event==='attached' && session.test(receipt.session),'not-attached')
        const ws=c.workspaceRegistry.get(receipt.workspaceId)
        assert(ws && same(real(ws.path),real(receipt.cwd)),'wrong-workspace')
        const announced=await announce(c,ws,receipt.session)
        save(path.join(reports,key+'.refresh.json'),{announced,time:Date.now(),session:receipt.session})
      }finally{active.delete(name)}
    }
    const scan=()=>fs.promises.readdir(box).then(names=>{for(const n of names)(n.endsWith('.refresh')?refresh(n):consume(n)).catch(()=>{})}).catch(()=>{})
    const watcher=fs.watch(box,()=>scan())
    watcher.on('error',()=>{stopped=true;try{if(load(file).boot===boot)fs.unlinkSync(file)}catch{}})
    scan()
    save(file,ready)
    c.effect(()=>()=>{stopped=true;watcher.close();try{if(load(file).boot===boot)fs.unlinkSync(file)}catch{}})
  })
}
