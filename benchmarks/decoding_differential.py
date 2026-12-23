"""Compare old/new decoder observations; write canonical JSON to argv[1].

Run once with each checked-out extension on PYTHONPATH, then compare the files.
Fixtures and mutations are deterministic; this is not a timing benchmark.
"""
from pathlib import Path
import gc,hashlib,json,math,random,sys,warnings
import cjson5
def main():
    rng=random.Random(20261223)
    seeds=['{"a": [1,{"b":2}],"c":true}', '{a /*k*/: /*v*/[.5,+1,-0xF,],}',
           '{"a":"ascii", "a":null}', '{"a":"é世界🙂"}', r'{"a":"\u0100\ud83d\ude42"}',
           '{"a":"x\u2028y"}', '["ascii",NaN,Infinity,-Infinity]', '{"":{},"a\\u0000b":[1]}',
           '{"a":1.25,"b":1e-320,"c":123456789012345678901234567890}']
    corpus=set(seeds)
    for seed in seeds:
     corpus.update(seed[:i] for i in range(len(seed)+1))
    for _ in range(3000):
     source=rng.choice(seeds);i=rng.randrange(len(source)+1)
     corpus.add(source[:i]+rng.choice(['',':',',','}',']','/*x*/','\0','"','世界','1',' '])+source[i+rng.randrange(2):])
    def canon(x):
     if type(x) is float:return ['float',x.hex()]
     if type(x) is dict:return ['dict',[[canon(k),canon(v)] for k,v in x.items()]]
     if type(x) is list:return ['list',[canon(v) for v in x]]
     return [type(x).__name__,x]
    observations=[]
    for text in sorted(corpus):
     for binary in (False,True):
      source=text.encode() if binary else text
      for strict in (False,True):
       for mode in ('direct','hooks','duplicates','limits'):
        events=[];opts={'strict_json':strict}
        if mode=='hooks':
         opts.update(object_hook=lambda x:(events.append(list(x)),x)[1],parse_int=lambda x:(events.append(x),int(x,0))[1])
        if mode=='duplicates':opts['allow_duplicate_keys']=False
        if mode=='limits':opts.update(max_depth=2,max_int_digits=20)
        with warnings.catch_warnings(record=True) as seen:
         warnings.simplefilter('always')
         try:result=['ok',canon(cjson5.loads(source,**opts))]
         except Exception as e:result=['error',type(e).__name__,str(e),getattr(e,'pos',None),getattr(e,'lineno',None),getattr(e,'colno',None),getattr(e,'limit_name',None),getattr(e,'observed',None)]
        observations.append([text,binary,strict,mode,result,events,[(type(w.message).__name__,str(w.message)) for w in seen]])
    raw=json.dumps(observations,ensure_ascii=True,separators=(',',':')).encode()
    Path(sys.argv[1]).write_bytes(raw)
    print(dict(corpus=len(corpus),observations=len(observations),sha256=hashlib.sha256(raw).hexdigest(),facade=cjson5.__file__,extension=cjson5._core.__file__))


if __name__ == "__main__":
    main()
