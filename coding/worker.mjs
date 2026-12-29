// The main page creates a fresh worker for each student-initiated run.
// A watchdog on the page can terminate the whole interpreter, even in a loop.
import {loadPyodide} from './pyodide/pyodide.mjs'

const run = `
import json, traceback

def location(e):
    line = e.lineno if isinstance(e, SyntaxError) else None
    for frame in traceback.extract_tb(e.__traceback__):
        if frame.filename == 'practice.py':
            line = frame.lineno
    return dict(error=type(e).__name__ + ': '+str(e)[:450], line=line)

def exercise(source, tests, drc):
    scope={'__name__':'practice'}
    try:
        exec(compile(source, 'practice.py', 'exec'), scope)
        check = scope['check']
    except BaseException as exc:
        return location(exc)
    rows=[]
    for args in tests:
        try:
            result = check(*args)
            if drc:
                valid = type(result) in (tuple,list) and len(result)==3 and all(type(v) is bool for v in result)
            else:
                valid = (type(result) is list and len(result)<=50
                         and all(type(v) is str and len(v)<=120 for v in result))
            if valid:
                rows.append(dict(value=list(result)))
            else:
                rows.append(dict(invalid=repr(result)[:200]))
        except BaseException as exc:
            rows.append(location(exc))
    return dict(rows=rows)

json.dumps(exercise(_source, json.loads(_tests), _is_drc))
`

self.onmessage=async ({data})=>{
 const send=self.postMessage.bind(self)
 self.onmessage=null
 try{
  const runtime=await loadPyodide({
   indexURL:new URL('./pyodide/',import.meta.url).href,
   fullStdLib:false, packages:[], jsglobals:Object.create(null),
   stdin:()=>null
  })
  // The exercise needs no remote imports. Do not pass network-capable
  // browser globals to Python through its usual JS bridge.
  const room=runtime.toPy({_source:data.code,_tests:JSON.stringify(data.args),_is_drc:data.drc})
  let text=''
  const output=chunk=>{
   if(text.length<3000)text+=(new TextDecoder().decode(chunk)).slice(0,3000-text.length)
   return chunk.length
  }
  runtime.setStdout({write:output})
  runtime.setStderr({write:output})
  send({event:'start'})
  const answer=JSON.parse(runtime.runPython(run,{globals:room}))
  runtime.runPython('import sys; sys.stdout.flush(); sys.stderr.flush()')
  room.destroy()
  send({event:'result',answer,text})
 }catch(err){
  send({event:'error',error:String(err).slice(-480)})
 }
}
