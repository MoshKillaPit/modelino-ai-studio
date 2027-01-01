from html import escape
from urllib.parse import quote
def page(root,group):
 header='''<!doctype html><html lang="ru"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Modelino • Коллекция</title>
<style>*{box-sizing:border-box}body{margin:0 auto;padding:32px 5%;max-width:1600px;font:16px/1.5 "Segoe UI",sans-serif;background:#14141e;color:#fbfaff}nav,section,.line{display:flex;align-items:center;gap:12px;flex-wrap:wrap}nav{justify-content:space-between;border-bottom:1px solid #38374d;padding-bottom:22px}strong{font-size:21px}b{color:#beaaff}h1{font-size:clamp(27px,4vw,47px);letter-spacing:-.04em;margin:28px 0 12px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(345px,100%),1fr));gap:22px;margin-top:24px}article{background:#222230;overflow:hidden;border-radius:20px;border:1px solid #343449;max-width:700px}img{width:100%;aspect-ratio:1;display:block;object-fit:contain;background:#2c2b3c}.body{padding:18px}h2{font-size:21px;line-height:1.3;margin:10px 0}a,button,input{color:inherit;background:#302f43;border:1px solid #46445a;text-decoration:none;padding:9px 14px;border-radius:10px;font:inherit;cursor:pointer}a:hover,button:hover,button.active,.primary{background:#7144d2;border-color:#9567ff}small,p{color:#b4b1ca}.line{justify-content:space-between}.pass{color:#74dfc9}.review{color:#ffcb83}summary{cursor:pointer;color:#c9b5ff;margin:14px 0}section{gap:7px}article a{font-size:14px}input{cursor:text} [hidden]{display:none}</style>
<nav><strong><b>◈</b>　Modelino AI Studio</strong><input type=search placeholder="Найти в коллекции" oninput="filterCards(this.value)"></nav>
<h1>Коллекция для 3D-печати</h1><p>Размеры в миллиметрах. Оценка ИИ субъективна. Для печати проверьте профиль своего принтера и материал.</p>
<section id="modes">'''
 for label,f in [('Обложка','cover.jpg'),('Одноцветный STL','clay.jpg'),('Спереди','front.jpg'),('Сбоку','side.jpg'),('Сзади','back.jpg'),('Деталь','details.jpg'),('Сверху','top.jpg'),('Применение','usage.jpg'),('Концепт','concept.png')]:
  header+='<button data-pic="'+f+'" '+('class=active' if f=='cover.jpg' else '')+'>'+label+'</button>'
 header+='</section><main>'
 for d,m in group:
  path=quote(d.relative_to(root).as_posix())+'/'
  t=m['technical'];review=m['art'] or {}
  score=review.get('score','—')
  issues=' · '.join(m['issues'])
  status='Проверить' if issues else 'Проверки пройдены'
  size=' × '.join(str(round(x,1)) for x in t['mm'])
  sliceinfo=t.get('slice',{});weight=sliceinfo.get('summary',{}).get('filament used [g]','—')
  links=''.join(f'<a href="{path}model.{ext}" download>{ext.upper()}</a>' for ext in ['stl','3mf','glb'])
  available=' '.join(f.name for f in d.iterdir() if f.suffix in ['.jpg','.png'])
  header+=f'''<article data-path="{path}" data-pics="{escape(available)}"><img loading=lazy src="{path}cover.jpg" alt="{escape(str(m['name_ru']))}"><div class=body><div class=line><small class="{'review' if issues else 'pass'}">{status}</small><b>{score} / 100</b></div><h2>{escape(str(m['name_ru']))}</h2><p>{size} мм</p><section><a class=primary href="{path}preview.html">Смотреть 3D</a>{links}</section><details><summary>Описание и проверка</summary><p>{escape(str(m.get('description','')))}</p>{escape(issues)}<p>Треугольники　{int(t['triangles']):,}<br>Слои　{sliceinfo.get('layers','—')}<br>Расход PLA　{escape(str(weight))} г</p><a href="{path}metadata.json">Метаданные</a></details></div></article>'''
 return header+'''</main><script>const cards=[...document.querySelectorAll('article')];function filterCards(q){for(let c of cards)c.hidden=!c.textContent.toLowerCase().includes(q.toLowerCase())}document.querySelectorAll('button').forEach(b=>b.onclick=()=>{document.querySelector('.active').classList.remove('active');b.classList.add('active');for(let c of cards){const img=c.querySelector('img');img.hidden=!c.dataset.pics.split(' ').includes(b.dataset.pic);if(!img.hidden)img.src=c.dataset.path+b.dataset.pic}})</script></html>'''
