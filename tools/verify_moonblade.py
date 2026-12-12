from pathlib import Path
import re,math,sys,yaml
root=Path(__file__).resolve().parents[1]

sys.path.insert(0,str(root/'tools'))
import gen_moonblade as g
s=(root/'MagicSpells'/'spells-moonblade.yml').read_text('utf8')
assert g.build()==s==g.build()
class Checked(yaml.SafeLoader):
 def construct_mapping(self,node,deep=False):
  result=super().construct_mapping(node,deep)
  assert len(node.value)==len(result),node.start_mark
  return result
d=yaml.load(s,Loader=Checked)
count=0
def refs(name):
 v=d[name]
 return [x.split('(')[0] for x in v.get('spells',[]) if not x.startswith('DELAY')]+[x.split()[-1] for x in v.get('modifiers',[]) if ' castinstead ' in x]
for name,v in d.items():
 for x in refs(name):assert x in d,x
 for line in v.get('variable-mods-cast',[]):assert line.split()[0] in d['variables']
 for e in v.get('effects',{}).values():
  c=e.get('effectlib')
  if not c:continue
  assert e['delay']>=0
  for coord in 'xyz':
   expr=c[coord+'Equation'].replace('^','**')
   assert not set(re.findall(r'[a-zA-Z]+',expr))-set('t sin cos abs floor sqrt'.split()),expr
   code=compile(expr,'fx','eval')
   for t in range(c['iterations']*c['particles']):
    assert math.isfinite(eval(code,dict(__builtins__={},t=t,cos=math.cos,sin=math.sin,abs=abs,sqrt=math.sqrt,floor=math.floor)))
    count+=1
import json
I='moonblade_'
def init(phase=0, target=True):
 global state,log,aim
 state={key:0 for key in d['variables']}
 state[I+'phase']=phase
 aim=target
 log=[]

sneak=False
queue=None
def cast(n,t=0):
 now=t
 n=n.split('(')[0]
 if not n.startswith(I):n=I+n
 v=d[n]
 for mod in v.get('modifiers',[]):
  if mod.startswith('holdingprecise'):continue
  if mod.startswith('sneaking'):
   if sneak and 'castinstead' in mod:return cast(mod.split()[-1],t)
   if not sneak and 'required' in mod:return
   if sneak and 'denied' in mod:return
   continue
  op,expr,rule,*extra=mod.split()
  key,val=expr.split(':')
  assert op in ('variableequals','variablemorethan'),op
  passed=state[key]==float(val) if op=='variableequals' else state[key]>float(val)
  if rule=='castinstead' and passed:return cast(extra[0],t)
  if rule=='denied' and passed or rule=='required' and not passed:return
 log.append((n[len(I):],t))
 if v.get('require-entity-target') and not aim:return
 for line in v.get('variable-mods-cast',[]):
  key,value=line.split()
  state[key]=float(value[1:]) if value.startswith('=') else state[key]+float(value)
  assert 0<=state[key]<=d['variables'][key]['max'],(key,state[key])
 if v['spell-class']=='.targeted.AreaEffectSpell':
  if n==I+'n_star_pick' and aim:cast('n_star',t)
  return
 for step in v.get('spells',[]):
  if step.startswith('DELAY'):t+=int(step.split()[1])
  elif queue is not None and t>now:queue.setdefault(t,[]).append(step)
  else:cast(step,t)
def names():return [a for a,b in log]
def setv(k,v):state[I+k]=v
def get(k):return state[I+k]
for i in range(4):
 for mask in range(16):
  init(i)
  for j in range(4):
   if mask&(1<<j):setv('trial'+str(j),3)
  cast('phase_next')
  assert get('phase')==(i+1)%4
  assert ('prime_'+g.PHASES[(i+1)%4] in names())==bool(mask&(1<<i))
  assert not any(get('trial'+str(j)) for j in range(4))
 init(i)
 cast('melee')
 assert not any(get(k) for k in g.TRIALS)
 for k in range(12):cast('tick')
 cast('phase_next')
 assert not any(z.startswith('prime_') for z in names())
 for key in ('r','sl','sr','ss'):
  init(i)
  setv('blade',30)
  cast('chfn'[i]+'_'+key)
  hits=names().count('blade_area')
  assert hits==int(key in ('sr','sl') or (key=='ss' and i in (0,3))), (i,key,hits)
  assert get('cd_'+key)==g.CD[key]
  log.clear()
  cast('chfn'[i]+'_'+key)
  assert not log
  for tick in range(4*g.CD[key]):cast('tick')
  assert get('cd_'+key)==0
 for boost in (False,True):
  init(i)
  setv('blade',30)
  if boost:setv('echo',5)
  for k in range(6):
   cast('chfn'[i]+'_l')
   assert get('combo')==(k+1)%5
   gap=get('wait')
   assert gap==(((6,7,7) if i==2 else (3,3,4))[k%3] if boost else (10 if i==2 else 5))
   for _ in range(int(gap)):cast('pulse')
  assert names().count('blade_area')==6
  assert sum(x in [f'echo{k}' for k in range(1,6)] for x in names())==6*boost
init(3)
cast('trial_hit3');cast('phase_next')
assert get('echo')==5
cast('trial_hit0');cast('phase_next')
assert get('echo')==5 and get('blade')==30
for t in range(20):cast('tick')
assert get('echo')==0 and get('blade')==25
for t in range(100):cast('tick')
assert get('blade')==0
init(1);setv('cd_sl',4);cast('trial_hit1');cast('phase_next')
assert ('free_reflux',1) in log and get('cd_sl')==4
for a in [False,True]:
 init(2,a);cast('trial_hit2');cast('phase_next')
 assert get('phase')==3 and get('cd_sl')==get('cd_ss')==0
 assert ('drop_start' in names())==a
 if a:
  for entry in [('n_step_back',1),('f_sl_route_hit22',23),('shadow_depart',24),('n_step_back',31),('n_ss_route_hit',33)]:assert entry in log,entry
init(1);setv('blade',30);setv('parry',1);cast('parry')
assert names().count('blade_area')==1
for ready in (False,True):
 for left in (0.25,15,30):
  init(0)
  cast('trial_hit0'); cast('phase_next')
  assert get('blade')==30
  setv('blade',left);setv('echo',2)
  if ready:cast('trial_hit1')
  log.clear();cast('phase_next')
  assert get('phase')==2 and get('blade')==0 and get('echo')==2
  assert ('free_reflux' in names())==ready
  cast('f_l');cast('f_sr')
  assert 'blade_area' not in names() and 'blade_fx' not in names()
assert all(x not in s for x in ('minecraft:title','moonblade_hud','moonblade_readout','ExternalCommandSpell'))
def seals():return [get('seal'+str(j)) for j in range(4)]
for start in range(4):
 for mask in range(16):
  init(start)
  sneak=False
  for j in range(4):
   ph=get('phase')
   if mask & (1<<int(ph)):cast('trial_hit'+str(int(ph)))
   cast('f')
  assert not any(n.startswith('eclipse_input') for n in names())
  assert seals()==[(mask>>j)&1 for j in range(4)]
  for j in range(4):
   if mask & (1<<int(get('phase'))):cast('trial_hit'+str(int(get('phase'))))
   cast('f')
  assert names().count('eclipse_ready')==int(mask==15)
  before=seals()
  setv('armed',1)
  log.clear()
  sneak=True
  cast('f')
  assert get('phase')==start and get('armed')==0
  assert 'phase_next' not in names() and 'eclipse_input' in names()
  expected=[] if mask==15 else ['eclipse_missing'+str(before.index(0))]
  assert [n for n in names() if n.startswith('eclipse_missing')]==expected
  assert ('eclipse_guard' in names())==(mask==15)
  assert seals()==([0]*4 if mask==15 else before)
  cast('f')
  assert names().count('eclipse_spend')==int(mask==15)
  assert names().count('eclipse_capture')==int(mask==15)
  if mask==15:
   hits=[(n,t) for n,t in log if n.startswith('eclipse_impact')]
   assert [t for n,t in hits]==[4,7,10,14,18,22,26,30,35,40,49]
   assert sum(d[refs(I+n)[0]]['damage'] for n,t in hits)==1000
   assert [n for n,t in log if n.startswith('n_step_')]==[]
   assert names().index('eclipse_spend')<names().index('eclipse_capture')
   assert get('busy')==0
  sneak=False
for j in range(4):
 init(j)
 cast('trial_hit'+str(j))
 for _ in range(12):cast('tick')
 cast('f')
 assert not any(seals())
print('Shift+F: 64 phase/charge cases, duplicate and expired links, damage timeline OK')


print('OK',len(d)-2,'spells;',count,'coordinates; phase gates, timing, nonrecursive procs, no periodic HUD, targeted follow-up')


assert d[I+'eclipse_hold']['duration']==2750
allowed=['c_r_route_hit6','c_r_route_hit8','h_sl_route_hit14','f_l5_area','n_r_route_hit1']
assert sorted(n[len(I):] for n in d if any(k.startswith(I+'trial_hit') for k in refs(n)))==sorted(allowed)
for j in range(4):
 init(j);sneak=False
 for _ in range(8):
  cast('melee');cast('f')
 assert not any(seals())
 init(j,False)
 for k in range(4):setv('seal'+str(k),1)
 sneak=True;cast('f')
 assert not any(seals()) and 'eclipse_spend' in names() and 'eclipse_impact49' in names()
 sneak=False
 init(j)
 cast('trial_hit'+str(j));cast('f')
 assert sum(seals())==1 and not any(get('trial'+str(k)) for k in range(4))
init(0)
for name in ['c_r_route_hit6','h_sl_route_hit14','f_l5_area','n_r_route_hit1']:
 cast(refs(I+name)[0]);cast('f')
assert all(seals())
print('Untargeted activation, no basic-F farming, all 4 trial paths OK')

# Replay scheduled actions and the real pulse/tick order instead of jumping to the end.
for original in range(4):
 for offset in range(5):
  queue={}
  init(original)
  for k in range(4):setv('seal'+str(k),1)
  sneak=True
  cast('f',0)
  assert get('casting')>0 and not get('dan')
  for now in range(1,657):
   sneak=False
   cast('pulse',now)
   if now%5==offset:cast('tick',now)
   for step in queue.pop(now,[]):cast(step,now)
   if now in (1,49,55,56,130,655):
    for sneak in (True,False):cast('f',now)
    assert get('phase')==original and not any(n=='phase_next' for n,_ in log)
   if now<56:assert get('casting')>0 and get('dan')==0
   elif now<656:assert get('dan')>0 and get('casting')==0
   else:assert get('dan')==get('casting')==0 and get('phase')==original
  assert ('d_enter',56) in log and ('d_exit',656) in log and ('eclipse_impact49',49) in log
  sneak=False
  cast('f',657)
  for step in queue.pop(658):cast(step,658)
  assert get('phase')==(original+1)%4
queue=None
for i in range(4):
 init(i);cast('d_enter')
 for k,wait in enumerate([3,4,6,3,9],1):
  cast('lm')
  assert get('wait')==wait and get('combo')==k%5
  cast('lm')
  assert names().count('d_l'+str(k))==1
  for _ in range(wait):cast('pulse')
 assert sum(n.startswith('d_l') and '_pulse' in n for n in names())==11
 for key,input_name,sneak in [('r','rm',False),('sl','lm',True),('sr','rm',True),('ss','ss',True)]:
  log.clear();cast(input_name);cast(input_name)
  assert names().count('d_'+key+'_cost')==1,(key,names())
  assert get('cd_d_'+key)==g.CD['d_'+key] and get('cd_'+key)==0
  if key=='sr':assert len([x for x in names() if x.startswith('d_sr_pulse')])==16
  assert get('busy')==0
 sneak=False
print('20 timed runs: 56t opening, 600t locked form, restoration; 5 inputs and cooldowns OK')

assert '가칭' not in s and '월광검' not in s
assert not any('ready'+str(i) in s for i in range(1,5))
item=d['predefined-items']['moonblade']
assert re.sub('&.','',item['name'])=='단월검'
assert not re.search('적중|초 안|충전|조건|획득',str(item['lore']))
assert sorted(k for k,val in d.items() if any(re.search('trial[0-3] =3',x) for x in val.get('variable-mods-cast',[])))==[I+'trial_hit'+str(k) for k in range(4)]
for j in range(4):
 bonus='prime_'+g.PHASES[(j+1)%4]
 assert [key for key in d if I+bonus in refs(key)]==[I+'eclipse_earn'+str(j)]
 for acquired in [0,1]:
  for eligible in [0,1]:
   init(j);setv('seal'+str(j),acquired)
   if eligible:cast('trial_hit'+str(j))
   else:cast('melee')
   cast('f')
   assert names().count(bonus)==int(eligible and not acquired)
   assert get('seal'+str(j))==int(eligible or acquired)
for key,r,hits in [('eclipse',14,11),('d_sr',11,16)]:
 v=d[I+key]
 assert v['point-blank'] and not v['require-entity-target'] and not v['stop-on-fail']
 pulses=[d[k] for k in refs(I+key) if d[k]['spell-class']=='.targeted.AreaEffectSpell']
 assert len(pulses)==hits+1
 for w in pulses:assert w['horizontal-radius']==r and w['max-targets']==50 and not w['point-blank'] and not w['target-caster']
for enemy in [True,False]:
 init(3,enemy);sneak=True;cast('rm')
 assert names().count('n_sr_route')==int(not enemy)
 assert len([n for n in names() if n.startswith('n_star_step')])==10*enemy
 assert names().count('n_star_finish')==int(enemy)
 assert get('cd_sr')==30
print('First-acquisition bonus, field hits and shadow star fallback OK')

for key,prefix,count,total,fin,tick in [('eclipse','eclipse_impact',11,1000,420,49),('d_sr','d_sr_pulse',16,794,225,30),('n_star','n_star_',5,220,165,21),('n_sr_route','n_sr_route_hit',5,220,165,21)]:
 init(3)
 for j in range(4):setv('seal'+str(j),1)
 cast(key)
 stats=[]
 for name,t in log:
  if not name.startswith(prefix) or d[I+name]['spell-class']!='.targeted.AreaEffectSpell':continue
  stats.append((t,d[refs(I+name)[0]]['damage']))
 assert len(stats)==count and sum(x for _,x in stats)==total and stats[-1]==(tick,fin),(key,stats)
 assert len(set(t for t,_ in stats))==count
 if key=='n_star':assert [t for n,t in log if n.startswith('n_star_step')]==list(range(1,21,2))
 print(key,stats)
