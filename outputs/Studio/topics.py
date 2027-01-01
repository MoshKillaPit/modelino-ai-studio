"""Public headlines only. No account data, no user prompts, no marketplace credentials."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from urllib.parse import urlencode
from xml.etree import ElementTree
from datetime import date
import re
sites=['makerworld.com','printables.com','crealitycloud.com','cults3d.com','thingiverse.com','thangs.com']
def fetch(site):
 url='https://trends.google.com/trending/rss?geo=RU' if site=='Google Trends' else 'https://news.google.com/rss/search?'+urlencode(dict(q='site:'+site+' when:30d',hl='en-US',gl='US',ceid='US:en'))
 try:
  with urlopen(url,timeout=12) as response:
   data=response.read(1500000)
  if b'<!ENTITY' in data:raise ValueError()
  items=ElementTree.fromstring(data).findall('./channel/item')
  titles=list(dict.fromkeys(i.findtext('title','').strip()[:160] for i in items if i.findtext('title')))
  return site,titles[:60],url
 except Exception:return site,[],url
categories={
 'Органайзеры и рабочее место':r'organizer|desk|holder|stand|storage|mount|подстав|держател',
 'Животные и фэнтези':r'dragon|fantasy|owl|cat\b|dog\b|animal|дракон|сова|кот\b',
 'Миниатюры и диорамы':r'statue|figure|figurine|miniature|terrain|фигурк',
 'Сезонный декор':r'halloween|christmas|easter|valentine|holiday|новогод|пасх|рождеств',
 'Интерьер и свет':r'lamp|vase|light|planter|decor|светильник|ваз[аы]',
 'Игры и головоломки':r'game|puzzle|toy|chess|игруш|головолом'}
def report(sources):
 lines=['Обзор на '+date.today().isoformat()+'. Числа отражают совпадения в заголовках за 30 дней. Данных о продажах и скачиваниях нет.']
 hits=[]
 for name,pattern in categories.items():
  values=[(site,title) for site,titles,url in sources if site!='Google Trends' for title in titles if re.search(pattern,title,re.I)]
  if values:hits.append((len(set(k for k,t in values)),len(values),name))
 for count,n,name in sorted(hits,reverse=True):
  lines.append(f'\n{name} • {n} упоминаний • площадок {count}')
  lines.append('Создай оригинальную коллекцию на тему «'+name+'». Различай силуэты и варианты применения, избегай чужих брендов и персонажей.')
 if not hits:lines.append('Недостаточно данных для ранжирования тем.')
 for site,titles,url in sources:
  lines.append('\n'+site+(' • общие темы' if site=='Google Trends' else ' • Google News')+' • '+(str(len(titles)) if titles else 'нет доступных данных'))
  lines.extend(titles[:4])
  lines.append(url)
 return '\n'.join(lines)
def latest():
 with ThreadPoolExecutor(4) as pool:return report(list(pool.map(fetch,sites+['Google Trends'])))
if __name__=='__main__':print(latest())
