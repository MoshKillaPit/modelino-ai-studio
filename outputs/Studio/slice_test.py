import json,sys,tempfile,subprocess,re
from pathlib import Path
from catalog import save,read
base=Path(__file__).resolve().parents[2]/'work'
exe=base/'prusa/PrusaSlicer-2.9.8/prusa-slicer-console.exe'
def slice_test(d,c):
 if c.get('printer')!='FDM':raise ValueError('Пробный профиль доступен для FDM')
 nozzle=float(c.get('nozzle',.4))
 layer=float(c.get('layer',.2))
 if not .1<=nozzle<=1.2 or not .03<=layer<=nozzle*.8:raise ValueError('Проверьте диаметр сопла и высоту слоя')
 with tempfile.TemporaryDirectory(dir=base) as td:
  out=Path(td)/'test.gcode'
  opts=['--threads','4','--export-gcode','--center','110,110','--layer-height',str(layer),'--first-layer-height',str(layer),'--nozzle-diameter',str(nozzle),'--filament-diameter','1.75','--filament-density','1.24','--perimeters','3','--fill-density','15%','--support-material','--output',str(out),str(d/'model.stl')]
  r=subprocess.run([str(exe),*opts],capture_output=True,timeout=900,creationflags=subprocess.CREATE_NO_WINDOW)
  msg=(r.stdout+r.stderr).decode('utf8','replace')
  (d/'source/slice.log').write_text(msg,'utf8')
  if r.returncode or not out.exists():raise RuntimeError(msg[-900:])
  layers=0;summary={};moves=0
  with out.open('rb') as f:
   for raw in f:
    if raw.startswith(b';LAYER_CHANGE'):layers+=1
    elif raw.startswith(b'G1 ') and b' E' in raw and b' X' in raw:moves+=1
    elif raw.startswith((b'; estimated printing time',b'; filament used',b'; total filament used')):
     a,sep,b=raw.decode('utf8','replace').partition('=')
     if sep:summary[a.strip('; ')]=b.strip()
  report=dict(slicer='PrusaSlicer 2.9.8',profile='Тест FDM, PLA, 3 периметра, заполнение 15%, поддержки',nozzle_mm=nozzle,layer_mm=layer,layers=layers,extrusion_moves=moves,summary=summary,passed=bool(moves>0 and layers>0),warnings=[s for s in msg.splitlines() if 'warning' in s.lower() or 'error' in s.lower()])
  save(d/'source/slice.json',report)
  print(report)
if __name__=='__main__':
 for arg in sys.argv[1:]:
  d=Path(arg).resolve()
  slice_test(d,read(d/'job.json'))
