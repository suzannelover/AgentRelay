// Local DSH test double. Only the plugin inside an isolated test home is loaded.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {setTimeout as wait} from 'node:timers/promises'

const root=process.cwd()
const plugin=path.join(root,'home','.codex','agent-pair-desktop')
assert.equal(fs.readFileSync(path.join(root,'test-only'),'utf8'),'isolated')
const {apply}=await import(pathToFileURL(path.join(plugin,'desktop-plugin.mjs')))
const sid='session-12345678-1234-1234-1234-123456789abc'
const worker=path.join(root,'worker')
const ws={id:'demo',path:worker,sessionIds:[sid]}
let dispose,listener,selection,preset,title,calls=0
const session={header:{cwd:worker}}
const agent={session,model:{select:v=>selection=v,current:()=>selection},
  status:'idle',inbox:{nextTurn:[],nextStep:[]},whenIdle:async()=>{}}
const ctx={
  inject:(_keys,callback)=>callback(ctx),
  effect:fn=>{dispose=fn()},
  workspaceRegistry:{resolveByPath:async()=>ws},
  agents:{get:id=>id===sid?agent:null,turnBoundaryOf:()=>({lastTurn:0})},
  sessions:{flush:async()=>{}},
  permissionPresets:{set:(_s,v)=>preset=v,current:()=>preset},
  on:(_name,fn)=>{listener=fn;return ()=>{listener=null}},
  sessionController:{
    create:async()=>({sessionId:sid}),
    rename:async opts=>{title=opts.title},
    prompt:async opts=>{
      assert.equal(opts.mode,'queue')
      assert.equal(opts.content[0].text,fs.readFileSync(path.join(root,'codex','prompt.txt'),'utf8'))
      calls++
      listener(session,{type:'turn/start'})
      listener(session,{type:'turn/end',data:{reason:{kind:'completed'}}})
    }
  }
}
apply(ctx)
try {
  for(let n=0;n<400&&!calls;n++)await wait(25)
  assert.equal(calls,1)
  assert.equal(title,'Codex · demo-check')
  assert.equal(preset,'workspace-write')
  assert.equal(selection.model,'deepseek-flash')
  const receipts=fs.readdirSync(path.join(plugin,'reports'))
  assert.equal(receipts.length,1)
  const file=path.join(plugin,'reports',receipts[0])
  const events=fs.readFileSync(file,'utf8').trim().split('\n').map(JSON.parse)
  assert.deepEqual(events.map(e=>e.event),['created','submitted','ended'])
  assert.equal(events.at(-1).reason,'completed')
  fs.writeFileSync(path.join(plugin,'inbox',receipts[0].slice(0,-1)),'{}')
  await wait(250)
  assert.equal(calls,1)
  assert.equal(fs.readFileSync(file,'utf8').trim().split('\n').length,3)
} finally {dispose()}
