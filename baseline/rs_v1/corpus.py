import sys, glob, os, json, collections, re
sys.path.insert(0,'/home/claude/rs')
from schem import Schematic, parse_state
root=sys.argv[1]
ok=fail=0; errs=collections.Counter(); vers=collections.Counter(); dvs=collections.Counter()
blocks=collections.Counter(); per_file=[]; sizes=[]
SIM={'redstone_wire','redstone_torch','redstone_wall_torch','repeater','comparator','lever','stone_button','oak_button','redstone_block','redstone_lamp'}
for f in glob.glob(root+'/**/*.schem',recursive=True):
    try:
        s=Schematic.load(f); ok+=1; vers[s.version]+=1; dvs[s.data_version]+=1; sizes.append(s.size)
        names=collections.Counter(parse_state(v)[0].split(':')[1] for v in s.blocks.values())
        blocks.update({k:1 for k in names}); per_file.append((f,names))
    except Exception as e:
        fail+=1; errs[type(e).__name__+': '+str(e)[:60]]+=1
print('read ok',ok,'failed',fail); print('errors',errs.most_common(5))
print('schem versions',dict(vers)); print('data versions (top)',dvs.most_common(8))
import statistics
vol=[w*h*l for w,h,l in sizes]; print('volume median',statistics.median(vol),'max',max(vol), 'max dims', max(sizes,key=lambda s:s[0]*s[1]*s[2]))
fits=collections.Counter()
for w,h,l in sizes:
    m=max(w,h,l); fits[next((c for c in (16,32,64,128) if m<=c),'>128')]+=1
print('fits canvas',dict(fits))
print('\nmost common block types (files using):'); 
for k,v in blocks.most_common(45): print(f'  {v:4d} {k}')
redstoney={'redstone_wire','repeater','comparator','redstone_torch','redstone_wall_torch','observer','piston','sticky_piston','target','redstone_lamp','lever','note_block','hopper','dropper','dispenser','copper_bulb','barrel','redstone_block','slime_block','honey_block','composter','lectern','daylight_detector','tripwire_hook','rail','powered_rail'}
cov=0
for f,n in per_file:
    used={k for k in n if k in redstoney or k.endswith('copper_bulb') or k.endswith('_button') or k.endswith('_pressure_plate')}
    if all(k in SIM or k.endswith('copper_bulb') for k in used): cov+=1
print('\nfiles using only components the sim models:',cov,'of',len(per_file))
