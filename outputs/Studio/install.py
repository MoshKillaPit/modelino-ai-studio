import hashlib,sys,subprocess as sp,os,shutil,traceback
from pathlib import Path
here=Path(__file__).resolve().parent
base=here.parents[1]/'work'
base.mkdir(exist_ok=True)
py=base/'env/Scripts/python.exe'
def run(*args):
 print(*args,flush=True)
 sp.check_call(list(map(str,args)),cwd=here,stdout=log,stderr=sp.STDOUT)
def setup():
 if sys.version_info[:2]!=(3,12):raise RuntimeError('Требуется Python 3.12 x64')
 if not py.exists():run(sys.executable,'-m','venv',base/'env')
 if not (base/'env/Lib/site-packages/torchvision').exists():
  run(py,'-m','pip','install','torch==2.9.1','torchvision==0.24.1','--index-url','https://download.pytorch.org/whl/cu128')
 run(py,'-m','pip','install','-r','requirements.txt')
 run(py,'-m','pip','check')
 if not (base/'prusa/PrusaSlicer-2.9.8/prusa-slicer-console.exe').exists():
  archive=base/'prusa.zip'
  if not archive.exists():run('curl.exe','-fL','--retry','3','-o',archive,'https://github.com/prusa3d/PrusaSlicer/releases/download/version_2.9.8/PrusaSlicer-2.9.8.zip')
  if hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()!='225b91c988d06b0d6a41baf3bbe213dd6c0b6d4d3513f2f693d564207d080246':raise ValueError('PrusaSlicer SHA256')
  run(sys.executable,'-m','zipfile','-e',archive,base/'prusa')
 if not (base/'hy/hy3dgen').exists():
  run('git','clone','https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git',base/'hy')
  run('git','-C',base/'hy','checkout','f8db63096c8282cb27354314d896feba5ba6ff8a')
 for name,url,sha in [('u2netp.onnx','https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx','309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8'),('blender.zip','https://download.blender.org/release/Blender4.5/blender-4.5.3-windows-x64.zip','6b657c8bdd3a7b65b07b9e1ae17eb4be7dd4aa23121da7f3d3354fc2551330a7')]:
  f=base/name
  if not f.exists():run('curl.exe','-fL','--retry','3','-o',f,url)
  if hashlib.file_digest(f.open('rb'),'sha256').hexdigest()!=sha:raise ValueError(name)
 if not (base/'blender-4.5.3-windows-x64/blender.exe').exists():
  run(sys.executable,'-m','zipfile','-e',base/'blender.zip',base)
 if not all(len(list((base/k).rglob('*.safetensors')))>=n for k,n in [('image',4),('vision',1),('shape',1)]):
  run(py,'fetch.py')
def shortcut():
 run('powershell.exe','-NoProfile','-Command',"""$desktop=[Environment]::GetFolderPath('DesktopDirectory'); $file=Join-Path $desktop 'Modelino AI Studio.lnk'; $obj=New-Object -ComObject WScript.Shell; $link=$obj.CreateShortcut($file); $exe=(Resolve-Path '..\\Modelino AI Studio.exe').Path; if((Test-Path $file) -and $link.TargetPath -ne $exe){throw 'Shortcut exists'}; $link.TargetPath=$exe; $link.WorkingDirectory=(Resolve-Path '..').Path; $link.Save()""")
with (base/'install.log').open('a',encoding='utf8') as log:
 try:
  if '--shortcut' not in sys.argv:setup()
  shortcut()
 except Exception:
  traceback.print_exc(file=log)
  raise
