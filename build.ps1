$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
npm.cmd ci --prefer-offline --no-fund --no-audit
if ($LASTEXITCODE) { throw 'npm ci failed' }
New-Item -ItemType Directory -Force work | Out-Null
& .\node_modules\.bin\esbuild.cmd outputs\Studio\viewer.js --minify --bundle --outfile=work/viewer.min.js
if ($LASTEXITCODE) { throw 'Viewer build failed' }
$html = @'
<!doctype html><meta charset=utf-8><title>Modelino • 3D</title>
<style>body{margin:0;color:white;background:#191825;font:16px Segoe UI}header{position:fixed;top:20px;left:20px}button,select{background:#6546cb;color:white;padding:10px;border:0;border-radius:8px;margin:6px}</style>
<header>MODELINO　 DIMENSIONS мм <button>Сетка</button><select><option value="#bba4ff">Лаванда</option><option value="#eeeeee">Гипс</option><option value="#d6a461">Бронза</option></select></header>
<script type="text/plain" id="stl">DATA64</script><script>BUNDLE</script>
<!-- LICENSE_TEXT -->
'@
$js = Get-Content work/viewer.min.js -Raw -Encoding UTF8
$license = Get-Content node_modules/three/LICENSE -Raw -Encoding UTF8
[IO.File]::WriteAllText((Join-Path $PWD 'outputs\Studio\viewer.html'),$html.Replace('BUNDLE',$js).Replace('LICENSE_TEXT',$license),[Text.UTF8Encoding]::new($false))
Copy-Item node_modules/three/LICENSE outputs\Studio\THREE-LICENSE.txt
$compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
& $compiler /nologo /target:winexe /codepage:65001 '/out:outputs\Modelino AI Studio.exe' outputs\Studio\Launcher.cs
if ($LASTEXITCODE) { throw 'Launcher build failed' }
& $compiler /nologo /target:winexe /codepage:65001 /define:SETUP '/out:outputs\Modelino Setup.exe' outputs\Studio\Launcher.cs
if ($LASTEXITCODE) { throw 'Setup build failed' }
