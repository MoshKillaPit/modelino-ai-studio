import sys,os,threading,subprocess as sp,time,webbrowser,shutil,json
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from engine import app,base,python,blender,Worker,query,add,defaults
from catalog import export,read
import psutil
def button(name,fn,primary=False):
 w=QPushButton(name)
 w.setCursor(Qt.PointingHandCursor)
 if primary:w.setObjectName('accent')
 w.clicked.connect(lambda:fn())
 return w
def combo(*values):
 w=QComboBox()
 w.addItems(values)
 return w
def spin(value,minv,maxv):
 w=QSpinBox()
 w.setRange(minv,maxv)
 w.setValue(value)
 return w
def row(*items):
 w=QWidget()
 l=QHBoxLayout(w)
 l.setContentsMargins(0,0,0,0)
 for x in items:l.addWidget(QLabel(x) if isinstance(x,str) else x)
 return w
def label(text):
 w=QLabel(text)
 w.setWordWrap(True)
 return w
class Studio(QMainWindow):
 notice=Signal(str)
 suggestion=Signal(str)
 def __init__(self,test=False):
  super().__init__()
  self.setWindowTitle('Modelino AI Studio')
  self.setWindowIcon(QIcon(str(app/'studio.ico')))
  self.resize(1240,840)
  self.worker=Worker()
  self.settings=QSettings(str(base/'settings.ini'),QSettings.IniFormat)
  self.notice.connect(lambda s:QMessageBox.information(self,'Modelino',s))
  self.refs=[]
  self.mesh=''
  self.sidebar=QListWidget()
  self.sidebar.setFixedWidth(235)
  self.sidebar.addItems(['  ◇   Создать модели','  ▧   По фотографии','  ≡   Массовая генерация','  ◌   Очередь','  ◫   Моя библиотека','  △   Требуют доработки','  ◈   Нейросети','  ↓   Экспорт','  ⚙   Настройки'])
  self.stack=QStackedWidget()
  panel=QWidget()
  left=QVBoxLayout(panel)
  left.addWidget(QLabel('<h2> ◈　Modelino</h2>　AI　S T U D I O<br>'))
  left.addWidget(self.sidebar)
  self.stats=label('')
  left.addWidget(self.stats)
  self.sidebar.currentRowChanged.connect(self.navigate)
  self.setCentralWidget(row(panel,self.stack))
  self.centralWidget().layout().setStretch(1,1)
  self.create_form()
  self.make_queue()
  self.make_models()
  self.make_export()
  self.preferences()
  self.inspire()
  self.expert()
  self.providers()
  self.sidebar.setCurrentRow(0)
  self.theme(self.dark.isChecked())
  self.timer=QTimer(self)
  self.timer.timeout.connect(self.refresh)
  self.timer.start(2500)
  self.refresh()
  if not test:threading.Thread(target=self.worker.loop,daemon=True).start()
 def page(self,title,desc):
  scroll=QScrollArea()
  scroll.setWidgetResizable(True)
  w=QWidget()
  v=QVBoxLayout(w)
  v.setContentsMargins(26,18,26,22)
  v.setSpacing(13)
  v.addWidget(QLabel('<h1>'+title+'</h1>'))
  v.addWidget(label(desc))
  scroll.setWidget(w)
  self.stack.addWidget(scroll)
  return v
 def navigate(self,i):
  self.stack.setCurrentIndex([0,0,0,1,1,1,2,3,4,5,6,7][i])
  if i==1:self.select('photos')
  if i==2:self.count.setFocus()
  if i in (3,4,5):self.refresh()
  if i==6:self.models_status()
 def create_form(self):
  v=self.page('Новая коллекция','Локальная студия　 /　 Изображение → объём → проверка печати → Cycles')
  self.brief=QPlainTextEdit()
  self.brief.setPlaceholderText('Например, восточный дракон на скале с рельефной чешуёй…')
  self.brief.setFixedHeight(86)
  v.addWidget(self.brief)
  self.count=spin(1,1,1000)
  self.brief.textChanged.connect(self.quantity_from_brief)
  self.quality=combo('Эскиз','Стандарт','Премиум','Ultra')
  self.quality.setCurrentIndex(2)
  self.concepts=spin(4,1,8)
  self.tries=spin(3,1,5)
  self.quality.currentIndexChanged.connect(lambda i:(self.concepts.setValue([1,2,4,8][i]),self.tries.setValue([1,2,3,5][i])))
  v.addWidget(row('Количество',self.count,'Качество',self.quality,'Концепты',self.concepts,'Попытки',self.tries))
  self.category=combo('Скульптура','Интерьер','Подставка','Органайзер','Украшение','Другое')
  self.style=QLineEdit('Коллекционная миниатюра')
  v.addWidget(row('Категория',self.category,'Стиль',self.style))
  self.input=label('Текст → SDXL → Hunyuan3D Mini')
  self.mv=QCheckBox('Hunyuan 2mv • четыре вида')
  v.addWidget(row(button('Фото',lambda:self.select('photos')),button('Папка фото',lambda:self.select('folder')),button('STL / GLB / OBJ',lambda:self.select('mesh')),button('Очистить вход',lambda:self.select('clear'))))
  v.addWidget(row(self.input,self.mv))
  self.extra=QLineEdit()
  self.extra.setPlaceholderText('Назначение, форма, поза, обязательные детали')
  self.negative=QLineEdit()
  self.negative.setPlaceholderText('Нежелательные элементы')
  v.addWidget(row(self.extra,self.negative))
  self.size=spin(120,1,2000)
  self.printer=combo('FDM','SLA','SLS')
  self.material=combo('PLA','PETG','ABS','Смола','Нейлон','TPU')
  self.res=combo('1024','2048','4096')
  v.addWidget(row('Длинная сторона, мм',self.size,self.printer,self.material,'Рендер, px',self.res))
  self.limits=[spin(a,1,3000) for a in [220,220,250]]
  self.wall=QDoubleSpinBox()
  self.wall.setRange(.05,20)
  self.wall.setValue(.8)
  self.flat=QCheckBox('Срез основания')
  self.flat.setChecked(True)
  v.addWidget(row('Стол XYZ, мм',*self.limits,'Стенка, мм',self.wall,self.flat))
  self.slot=QCheckBox('Паз по X, мм')
  self.width=QDoubleSpinBox()
  self.width.setValue(13)
  self.depth=spin(10,1,100)
  self.threshold=spin(80,0,100)
  self.critic=QCheckBox('AI-оценка')
  self.critic.setChecked(True)
  v.addWidget(row(self.slot,self.width,'Глубина',self.depth,self.critic,'Порог',self.threshold))
  self.manual=QCheckBox('Выбрать концепт вручную')
  self.baseplate=QCheckBox('Пьедестал')
  v.addWidget(row(self.manual,self.baseplate,button('Проверки и печать',lambda:self.sidebar.setCurrentRow(10))))
  self.folder=QLineEdit(str(self.settings.value('out',str(app.parent/'Коллекции'))))
  v.addWidget(row(self.folder,button('Папка сохранения',self.choose_out)))
  self.mode=combo('Локально • 0 ₽','Гибридный','Облачный','Автоматический')
  self.budget=spin(0,0,1000000)
  v.addWidget(row(self.mode,'Лимит, ₽',self.budget,button('Провайдер',lambda:self.sidebar.setCurrentRow(11)),button('Начать генерацию　 →',self.start,True)))
  v.addStretch()
 def quantity_from_brief(self):
  import re
  match=re.match(r'(?i)^\s*(?:созда(?:й|ть|йте)|сгенерир(?:уй|овать|уйте)|сдела(?:й|ть|йте))\s+(\d{1,4})\s+(?!(?:мм|см|mm|cm)\b)',self.brief.toPlainText())
  if match and self.count.isEnabled() and 1<=int(match[1])<=1000:self.count.setValue(int(match[1]))
 def choose_out(self):
  folder=QFileDialog.getExistingDirectory(self,'Сохранить в')
  if folder:self.folder.setText(folder)
 def select(self,kind):
  if kind=='clear':
   self.refs=[];self.mesh='';self.batch=False;self.mv.setChecked(False);self.input.setText('Текст → SDXL → Hunyuan3D Mini');self.count.setEnabled(True);self.quantity_from_brief();return
  if kind=='mesh':
   m=QFileDialog.getOpenFileName(self,'Геометрия','','Mesh (*.stl *.glb *.obj *.ply *.3mf)')[0]
   if not m:return
   self.mesh=m;self.refs=[];self.input.setText(Path(m).name)
  else:
   if kind=='folder':
    folder=QFileDialog.getExistingDirectory(self,'Папка фотографий')
    if not folder:return
    files=[str(p) for p in sorted(Path(folder).iterdir()) if p.suffix.lower() in ['.png','.jpg','.jpeg','.webp']]
   else:files=QFileDialog.getOpenFileNames(self,'Референсы','','Фото (*.png *.jpg *.jpeg *.webp)')[0]
   if not files:return
   if len(files)>(1000 if kind=='folder' else 8):return self.notice.emit('До 1000 файлов в папке или до 8 вариантов.')
   self.mesh='';self.refs=files
   self.input.setText(str(len(files))+(' фото • отдельная модель для каждого' if kind=='folder' else ' фото • выбор лучшего ракурса'))
  self.batch=kind=='folder'
  self.mv.setChecked(not self.batch and len(self.refs)==4 and self.settings.value('preferredShape','shape')=='mv')
  self.count.setValue(len(self.refs) if self.batch else 1);self.count.setEnabled(False)
 def start(self):
  if self.busy_models():return self.notice.emit('Дождитесь окончания обслуживания нейросетей.')
  theme=self.brief.toPlainText().strip()
  if self.mv.isChecked():
   if len(self.refs)!=4 or self.batch:return self.notice.emit('Выберите четыре фото через «Фото», названные 1, 2, 3, 4 по порядку — спереди, слева, сзади, справа.')
   if not (base/'mv/hunyuan3d-dit-v2-mv/model.fp16.safetensors').exists():return self.notice.emit('Сначала загрузите веса 2mv в разделе «Нейросети».')
   self.refs.sort()
  if not theme and not (self.mesh or self.refs):return self.notice.emit('Опишите тематику коллекции.')
  c=dict(theme=theme or 'Модель по референсу',mesh=self.mesh,refs=self.refs,category=self.category.currentText(),style=self.style.text(),extra=self.extra.text(),negative=self.negative.text(),level=self.quality.currentIndex(),concepts=self.concepts.value(),tries=self.tries.value(),threshold=self.threshold.value(),critique=self.critic.isChecked(),resolution=int(self.res.currentText()),printer=self.printer.currentText(),material=self.material.currentText(),limits=[x.value() for x in self.limits],size=self.size.value(),wall=self.wall.value(),flat=self.flat.isChecked(),slot=[self.width.value(),self.depth.value()] if self.slot.isChecked() else None,offload=self.offload.isChecked())
  folder=self.folder.text().strip()
  c['mv']=self.mv.isChecked()
  if self.hole.isChecked():c['hole']=[w.value() for w in self.bore]
  if self.lunar.isChecked():c['lunar']=True
  c['hdr']=self.hdr.text().strip()
  c['finish']=['violet','titanium','porcelain','bronze'][self.finish.currentIndex()]
  c.update(manual=self.manual.isChecked(),plinth={'height':4.5,'overlap':2} if self.baseplate.isChecked() else None,inspect=self.inspect.isChecked(),auto_repair=self.repair.isChecked(),reinforce=self.repair.isChecked() and not c['slot'],slice=self.slicing.isChecked() and c['printer']=='FDM' and c['material']=='PLA',layer=self.layer.value(),nozzle=self.nozzle.value(),yaw=self.yaw.value())
  if c.get('lunar'):c['plinth']={'height':7}
  if c['slice'] and c['layer']>.8*c['nozzle']:return self.notice.emit('Высота слоя должна быть не более 80% диаметра сопла.')
  if self.device.isChecked():
   if not c['slot'] or c['slot'][0]<=0:return self.notice.emit('Включите паз и укажите ширину.')
   c.update(rail=True,angled=[self.angle.value(),self.offset.value(),self.stop.value()],phone=[w.value() for w in self.phone],cable=self.cable.value(),reinforce=False)
  if not Path(folder).is_absolute():return self.notice.emit('Укажите полный путь.')
  try:
   import remote
   c['mode']=['local','hybrid','cloud','auto'][self.mode.currentIndex()]
   available=all((base/name).exists() for name in ['vision/model.safetensors','image/unet/diffusion_pytorch_model.fp16.safetensors','shape/hunyuan3d-dit-v2-mini/model.fp16.safetensors'])
   c['remote']=remote.routes(c['mode'],c['level'],self.allowed.isChecked() and self.budget.value()>0 and remote.keyfile.exists(),available)
   if c['remote']:
    if c['mv'] or c['mesh']:return self.notice.emit('Для 2mv и импорта сеток выберите локальный режим.')
    content='Тема, пожелания, изображения и рендеры' if 'critic' in c['remote'] else 'Выбранный концепт'
    if QMessageBox.question(self,'Платный API fal',content+' будут переданы fal. Лимит расчётных затрат '+str(self.budget.value())+' ₽. Проверьте цену в аккаунте. Разрешить эту серию?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
    c['permit']=remote.authorize(self.budget.value(),self.rate.value())
    self.allowed.setChecked(False)
    self.mode.setCurrentIndex(0)
    self.budget.setValue(0)
   r=add(folder,[dict(c,refs=[self.refs[i]]) if self.refs and self.batch else c for i in range(self.count.value())])
   self.settings.setValue('out',folder)
   self.export_folder.setText(str(r))
   self.sidebar.setCurrentRow(3)
  except Exception as e:self.notice.emit(str(e))
 def make_queue(self):
  v=self.page('Производство','Дважды нажмите строку для просмотра 3D или подробностей ошибки. Пауза срабатывает на границе этапа.')
  self.summary=label('')
  self.bar=QProgressBar()
  v.addWidget(self.summary);v.addWidget(self.bar)
  self.table=QTableWidget(0,6)
  self.table.setIconSize(QSize(46,46))
  self.table.verticalHeader().setDefaultSectionSize(51)
  self.table.verticalHeader().hide()
  self.table.setAlternatingRowColors(False)
  self.table.setHorizontalHeaderLabels(['ID','Задание','Статус','Этап','Версия','Время'])
  self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
  self.table.setColumnWidth(0,52);self.table.setColumnWidth(3,185)
  self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
  self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
  self.table.setMinimumHeight(285)
  self.table.cellDoubleClicked.connect(lambda *_:self.action('view'))
  v.addWidget(self.table)
  self.pause=button('Пауза',self.toggle)
  v.addWidget(row(self.pause,button('Приоритет ↑',lambda:self.action('up')),button('Отменить',lambda:self.action('cancel')),button('Продолжить',lambda:self.action('resume')),button('Заново',lambda:self.action('again'))))
  v.addWidget(row(button('Открыть папку',lambda:self.action('open')),button('Сравнить с концептом',lambda:self.action('compare')),button('Смотреть 3D',lambda:self.action('view'),True),button('К экспорту',lambda:self.action('export'))))
  v.addWidget(row(button('Выбор концепта',lambda:self.action('choose')),button('Отчёт качества',lambda:self.action('report')),button('Сравнить версии',lambda:self.action('versions'))))
  self.preview=QLabel()
  v.addWidget(self.preview)
  self.table.itemSelectionChanged.connect(self.preview_row)
 def preview_row(self):
  j=self.selected()
  if not j:return
  p=Path(j['path'])/'cover.jpg'
  if p.exists():self.preview.setPixmap(QPixmap(str(p)).scaledToHeight(135,Qt.SmoothTransformation))
  else:self.preview.clear()
 def toggle(self):
  self.worker.pause=not self.worker.pause
  self.pause.setText('Продолжить очередь' if self.worker.pause else 'Пауза')
 def selected(self):
  item=self.table.item(self.table.currentRow(),0)
  if item:return query('select * from jobs where id=?',int(item.text()))[0]
 def action(self,a):
  j=self.selected()
  if not j:return
  i=j['id'];d=Path(j['path'] or j['root'])
  if a=='up':query('update jobs set priority=priority+1 where id=?',i)
  if a=='cancel' and j['state'] in ['Ожидает','Работа','Выбор']:
   query("update jobs set state='Отмена' where id=?",i)
   if self.worker.current==i and self.worker.proc:self.worker.proc.terminate()
  if a=='resume' and j['state'] in ['Ошибка','Отмена']:query("update jobs set state='Ожидает' where id=?",i)
  if a=='again':
   c=json.loads(j['cfg']);c.pop('seed',None)
   if c.get('remote'):return self.notice.emit('Задайте новую серию и её лимит в разделе создания.')
   add(Path(j['root']).parent,[c])
  if a=='open':os.startfile(str(d if d.exists() else Path(j['root'])))
  if a=='choose' or (a=='view' and j['state']=='Выбор'):
   if j['state']!='Выбор':return self.notice.emit('Выберите задание со статусом «Выбор».')
   paths=read(d/'source/choices.json')
   dlg=QDialog(self);dlg.setWindowTitle('Выберите концепт для реконструкции')
   grid=QGridLayout(dlg)
   for index,p in enumerate(paths):
    b=QPushButton(str(index+1));b.setIcon(QIcon(p));b.setIconSize(QSize(215,215))
    b.clicked.connect(lambda _,n=index:dlg.done(n+1));grid.addWidget(b,index//4,index%4)
   pick=dlg.exec()
   if pick:
    from PIL import Image,ImageOps
    from catalog import save
    ImageOps.exif_transpose(Image.open(paths[pick-1])).save(d/'concept.png')
    save(d/'source/selection.json',dict(index=pick,mode='Вручную'))
    query("update jobs set state='Ожидает',stage='Концепт выбран' where id=?",i)
   return
  if a=='report' and (d/'metadata.json').exists():
   meta=read(d/'metadata.json')
   t=meta['technical'];art=meta.get('art') or {}
   status=', '.join(meta['issues']) or 'Программные проверки пройдены'
   rows=[str(meta['name_ru']),status,' × '.join(map(str,t['mm']))+' мм',str(t['triangles'])+' треугольников','Оценка Qwen  '+str(art.get('score','—')),str(art.get('issues','')),'Короткие замеры между встречными гранями  '+str(t.get('wall_audit',{}).get('opposed_thin','—')),'Грани с самопересечением  '+str(t.get('intersections',{}).get('affected_faces','—')),'Слоёв в пробной нарезке  '+str(t.get('slice',{}).get('layers','—'))]
   orient=t.get('orientation',{}).get('recommendation')
   if orient:rows+=['Рекомендуемый поворот для печати  '+orient['rotation'],'Площадь нависаний  '+str(orient['overhang_mm2'])+' мм²']
   if 'hole' in t:rows+=['Контроль отверстия  '+('пройден' if t['hole']['passed'] else 'требует проверки')]
   if 'fit' in t:
    rows+=['Контроль паза  '+('пройден' if t['fit']['passed'] else 'требует проверки')]
    if 'clearance_mm' in t['fit']:rows+=['Зазор  '+str(t['fit']['clearance_mm'])+' мм','Расчётный запас устойчивости  '+str(t['fit']['loaded_margin_mm'])+' мм']
   return self.notice.emit('\n'.join(rows))
  if a=='versions' and (d/'metadata.json').exists():
   item=read(d/'metadata.json')
   result=item.get('reconstructions')
   if result and (d/'source/version1/clay.jpg').exists():
    dlg=QDialog(self);dlg.setWindowTitle('Ultra • сравнение реконструкций')
    columns=QHBoxLayout(dlg)
    for idx,entry in enumerate(result['candidates'],1):
     col=QVBoxLayout()
     col.addWidget(label(('Выбран • ' if idx==result['winner'] else '')+entry.get('engine','Вариант '+str(idx))))
     for image_name in ('clay.jpg','back.jpg'):
      pic=QLabel()
      pic.setPixmap(QPixmap(str(d/'source'/f'version{idx}'/image_name)).scaledToHeight(240,Qt.SmoothTransformation))
      col.addWidget(pic)
     col.addWidget(label(f"Оценка {entry['score']} · Замечаний {entry['flags']} · Граней {entry['triangles']}"))
     columns.addLayout(col)
    return dlg.exec()
   old=[]
   for entry in query("select path from jobs where id<>? and state in ('Готово','Доработка') order by id desc",i):
    f=Path(entry['path'])/'metadata.json'
    if f.exists() and read(f)['technical']['sha256']==item.get('revision_of'):old.append(f.parent)
   old+=list((Path(j['root'])/'Требует доработки').glob(f"{j['num']:03}_v*"))
   old=[p for p in old if p!=d]
   if not old:return self.notice.emit('Предыдущая версия не найдена.')
   dlg=QDialog(self);dlg.setWindowTitle('Предыдущая версия   /   Выбранная версия')
   layout=QHBoxLayout(dlg)
   for p in [old[0],d]:
    pic=QLabel();pic.setPixmap(QPixmap(str(p/'clay.jpg')).scaledToWidth(420,Qt.SmoothTransformation));layout.addWidget(pic)
   return dlg.exec()
  if a=='view':
   if j['error']:self.notice.emit(j['error'])
   elif (d/'preview.html').exists():webbrowser.open((d/'preview.html').as_uri())
  if a=='export':self.export_folder.setText(j['root']);self.sidebar.setCurrentRow(7)
  if a=='compare':
   dlg=QDialog(self);dlg.setWindowTitle('Концепт   /   STL   /   Обратная сторона')
   l=QHBoxLayout(dlg)
   for name in ['concept.png','clay.jpg','back.jpg']:
    if (d/name).exists():
     pic=QLabel();pic.setPixmap(QPixmap(str(d/name)).scaled(340,340,Qt.KeepAspectRatio,Qt.SmoothTransformation));l.addWidget(pic)
   dlg.exec()
  self.refresh()
 def refresh(self):
  jobs=query('select * from jobs order by id desc')
  states=[j['state'] for j in jobs]
  good=states.count('Готово');bad=states.count('Доработка');errors=states.count('Ошибка')
  remaining=states.count('Ожидает')+states.count('Работа')+states.count('Выбор')
  times=[j['elapsed'] for j in jobs if j['state'] in ['Готово','Доработка'] and j['elapsed']]
  eta=str(round(remaining*sum(times)/len(times)/60))+' мин' if times else '—'
  self.summary.setText(f'Готово {good}　·　Доработка {bad}　·　Ошибки {errors}　·　Осталось {remaining}　·　Прогноз {eta}')
  self.bar.setValue(int(100*(len(jobs)-remaining)/max(len(jobs),1)))
  f={4:['Готово','Доработка'],5:['Доработка']}.get(self.sidebar.currentRow())
  rows=[j for j in jobs if not f or j['state'] in f]
  self.table.setUpdatesEnabled(False)
  self.table.setRowCount(len(rows))
  for r,j in enumerate(rows):
   for col,value in enumerate([j['id'],json.loads(j['cfg'])['theme'],j['state'],j['stage'],j['attempt'],str(int(time.time()-j['started'] if j['state']=='Работа' else j['elapsed']))+' с']):
    old=self.table.item(r,col)
    if not old or old.text()!=str(value) or (col==1 and old.data(Qt.UserRole)!=j['path']):
     item=QTableWidgetItem(str(value))
     if col==1:
      item.setData(Qt.UserRole,j['path'])
      cover=Path(j['path'])/'cover.jpg'
      if cover.exists():item.setIcon(QIcon(str(cover)))
     if col==2 and value in ['Готово','Доработка','Ошибка']:
      item.setForeground(QColor({'Готово':'#38b394','Доработка':'#dd982e','Ошибка':'#ea646c'}[value]))
     item.setToolTip(str(value))
     self.table.setItem(r,col,item)
  self.table.setUpdatesEnabled(True)
  try:gpu=sp.check_output(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,temperature.gpu','--format=csv,noheader,nounits'],creationflags=sp.CREATE_NO_WINDOW,timeout=2).decode().strip().split(', ')
  except Exception:gpu=['—']*3
  import remote
  self.stats.setText(f'CPU  {psutil.cpu_percent()} %　 RAM  {psutil.virtual_memory().percent} %\nGPU  {gpu[0]} %　 {gpu[2]} °C\nVRAM  {gpu[1]} МиБ\n\nРезерв fal　{remote.spending():.2f} ₽')
 def providers(self):
  import remote
  self.sidebar.addItem('  ◉   Провайдер')
  v=self.page('Внешняя обработка','По умолчанию внешние запросы выключены. Локальный режим не читает ключ. Для одной серии с fal укажите курс, разрешите обработку и задайте бюджет при создании.')
  v.addWidget(label('Гибридный режим передаёт концепт в Hunyuan3D v2. Облачный использует также FLUX Schnell и any-llm/vision. Автоматический оставляет обычные серии локальными, при разрешении использует облачную сетку для Ultra или облачный цикл при отсутствии локальных весов. Рендеры и нарезка остаются на ПК.'))
  key=QLineEdit();key.setEchoMode(QLineEdit.Password);key.setPlaceholderText('Ключ fal • защита Windows DPAPI')
  def storekey():
   try:remote.setkey(key.text());key.clear();self.notice.emit('Ключ сохранён для текущего пользователя Windows.')
   except Exception as e:self.notice.emit(str(e))
  v.addWidget(row(key,button('Сохранить',storekey)))
  self.rate=spin(0,0,10000)
  self.allowed=QCheckBox('Разрешить выбор fal для следующей серии')
  v.addWidget(row('Курс ₽ за USD',self.rate,self.allowed))
  v.addWidget(label('Резерв на запрос в USD — 0,16 за геометрию, 0,006 за изображение, 0,01 за языковой этап. После сбоя резерв сохраняется. Фактические тарифы, курс, налог и итоговое списание определяет провайдер. Жёсткий предел расходов настройте в аккаунте fal.'))
  def revoke():
   self.allowed.setChecked(False);remote.revoke()
   self.notice.emit('Новые запросы заблокированы. Запросы, уже принятые fal, могут завершиться.')
  v.addWidget(button('Остановить новые внешние запросы',revoke))
  self.hdr=QLineEdit()
  self.hdr.setPlaceholderText('Необязательная карта освещения HDRI')
  v.addWidget(row(self.hdr,button('Выбрать HDRI',lambda:self.hdr.setText(QFileDialog.getOpenFileName(self,'Карта освещения','','HDRI (*.hdr *.exr)')[0]))))
  v.addWidget(button('Вернуться к заданию',lambda:self.sidebar.setCurrentRow(0),True));v.addStretch()
 def make_models(self):
  v=self.page('Нейросети','Локальный запуск без платы за запросы. Проверка обновлений и установка обращаются к Hugging Face. Рабочие процессы освобождают видеопамять по завершении этапа.')
  self.probe=None
  self.models={}
  for k,name,size,desc in [('vision','Qwen3-VL 2B','4.3','Идеи, выбор, критика • Apache 2.0'),('image','SDXL 1.0','6.9','Концепты • FP16 • OpenRAIL++'),('shape','Hunyuan3D 2 Mini','3.8','Сетка • FP16 • Tencent Community'),('mv','Hunyuan3D 2mv','4.93','Четыре вида • FP16 • Tencent Community')]:
   status=QLabel()
   self.models[k]=status
   v.addWidget(row(label('<b>'+name+'</b> • '+size+' ГБ<br>'+desc),status,button('Установить / обновить',lambda key=k:self.download(key))))
   v.addWidget(row(button('Проверить обновления',lambda key=k:self.check_model(key)),button('Запустить тест на GPU',lambda key=k:self.probe_model(key)),button('В архив',lambda key=k:self.archive_model(key)),button('В корзину',lambda key=k:self.trash_model(key))))
  self.preferred=combo('Hunyuan Mini','Hunyuan 2mv')
  self.preferred.setCurrentIndex(int(self.settings.value('preferredShape','shape')=='mv'))
  self.preferred.currentIndexChanged.connect(lambda i:self.settings.setValue('preferredShape',['shape','mv'][i]))
  v.addWidget(row('Основная для четырёх фото',self.preferred,button('Остановить тест',self.stop_probe)))
  v.addWidget(label('Тест показывает пиковое выделение памяти PyTorch при загрузке. Полная генерация требует дополнительной памяти. Архив остаётся на диске в work/archived.'))
  v.addWidget(button('Проверить файлы',self.models_status))
  v.addWidget(button('Лицензии и ограничения',lambda:os.startfile(str(app/'AI_MODELS.md'))))
  v.addStretch()
 def models_status(self):
  for key,w in self.models.items():
   files=list((base/key).rglob('*.safetensors'))
   result=base/('probe-'+key+'.log')
   lines=result.read_text('utf8',errors='replace').splitlines() if result.exists() else []
   w.setText(('Файлы на месте'+('\n'+lines[-1] if lines and lines[-1].startswith('OK') else '')) if len(files)>=(4 if key=='image' else 1) else 'Не готово')
 def busy_models(self):
  return getattr(self,'downloading',False) or self.probe is not None
 def maintenance(self):
  if self.busy_models() or self.worker.current or query("select id from jobs where state in ('Ожидает','Работа')"):
   self.notice.emit('Для обслуживания дождитесь освобождения очереди и завершения теста.')
   return False
  return True
 def check_model(self,key):
  from fetch import inspect_files
  self.background(lambda:inspect_files(key,True))
 def trash_model(self,key):
  if key not in self.models or not self.maintenance():return
  src=base/key
  if not src.is_dir() or src.resolve().parent!=base.resolve() or src.is_junction() or src.is_symlink():return self.notice.emit('Установленная папка весов не найдена.')
  if QMessageBox.question(self,'Удаление весов','Переместить всю папку '+str(src)+' в корзину Windows? Для повторного запуска потребуется восстановление или загрузка.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  if not QFile(str(src)).moveToTrash():return self.notice.emit('Перемещение в корзину недоступно.')
  self.models_status()
 def archive_model(self,key):
  if not self.maintenance():return
  src=base/key
  if not src.is_dir():return self.notice.emit('Модель не установлена.')
  if QMessageBox.question(self,'Архив','Переместить '+key+' в work/archived? Генерация этим модулем станет недоступна.',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  try:
   dest=base/'archived'/(key+time.strftime('-%Y%m%d-%H%M%S'))
   dest.parent.mkdir(exist_ok=True)
   src.rename(dest)
   self.models_status()
  except Exception as e:self.notice.emit(str(e))
 def stop_probe(self):
  if self.probe is not None:self.probe.kill()
 def probe_model(self,key):
  if not self.maintenance():return
  proc=QProcess(self)
  self.probe=proc
  log=base/('probe-'+key+'.log')
  proc.setProcessChannelMode(QProcess.MergedChannels)
  proc.setStandardOutputFile(str(log))
  def done(code,*args):
   if self.probe is not proc:return
   self.probe=None
   self.models_status()
   self.notice.emit('Тест завершён. '+log.read_text('utf8',errors='replace').strip().splitlines()[-1] if code==0 else 'Тест остановлен или завершился ошибкой. Журнал '+str(log))
   proc.deleteLater()
  proc.finished.connect(done)
  proc.errorOccurred.connect(lambda err:done(1) if err==QProcess.FailedToStart else None)
  proc.start(str(python),['-X','utf8',str(app/'probe.py'),key])
 def download(self,key):
  if not self.maintenance():return
  if getattr(self,'downloading',False):return self.notice.emit('Загрузка уже запущена.')
  self.downloading=True
  def get():
   try:
    with (base/'download.log').open('wb') as log:
     sp.check_call([str(python),str(app/'fetch.py'),key],stdout=log,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
    return 'Контрольные суммы весов проверены.'
   finally:self.downloading=False
  self.background(get)
 def background(self,fn):
  def task():
   try:self.notice.emit('Завершено\n'+str(fn() or ''))
   except Exception as e:self.notice.emit(str(e))
  threading.Thread(target=task,daemon=True).start()
 def make_export(self):
  v=self.page('Передача коллекции','Экспорт сохраняется локально. Проверьте текст карточек на личные данные и права на цифровую продажу перед передачей.')
  recent=query("select root from jobs order by id desc limit 1")
  self.export_folder=QLineEdit(recent[0]['root'] if recent else '')
  v.addWidget(row(self.export_folder,button('Выбрать коллекцию',lambda:self.export_folder.setText(QFileDialog.getExistingDirectory(self,'Коллекция')))))
  self.limit=combo('50','100','200','500');self.limit.setEditable(True)
  self.include=QCheckBox('Включать отмеченные для проверки')
  v.addWidget(row('Лимит ZIP, МБ',self.limit,self.include))
  v.addWidget(button('Подготовить для загрузки на Modelino',self.pack,True))
  v.addWidget(button('Открыть галерею',lambda:webbrowser.open((Path(self.export_folder.text()).resolve()/'gallery.html').as_uri())))
  v.addWidget(button('Резервная копия коллекции с исходниками',self.snapshot))
  v.addStretch()
 def snapshot(self):
  from catalog import snapshot
  root=Path(self.export_folder.text())
  if not root.is_absolute() or not (root/'catalog.json').is_file():return self.notice.emit('Выберите готовую коллекцию.')
  if query("select id from jobs where root=? and state in ('Работа','Ожидает')",str(root)):return self.notice.emit('Дождитесь окончания генерации.')
  self.background(lambda:snapshot(root))
 def pack(self):
  root=Path(self.export_folder.text())
  if not root.is_absolute() or not self.limit.currentText().isdigit():return self.notice.emit('Выберите папку и размер в МБ.')
  size=int(self.limit.currentText());include=self.include.isChecked()
  self.background(lambda:export(root,size,include))
 def preferences(self):
  v=self.page('Настройки','По умолчанию выбран локальный режим. Обработка идёт, пока приложение открыто. Можно свернуть окно.')
  self.dark=QCheckBox('Тёмная тема')
  self.dark.setChecked(self.settings.value('dark','1')=='1')
  self.dark.toggled.connect(self.theme)
  self.offload=QCheckBox('Выгружать SDXL в ОЗУ и уменьшить блоки декодирования 3D')
  v.addWidget(self.dark);v.addWidget(self.offload)
  night=QCheckBox('Ночной режим • начинать новые задания с 23 до 7 часов')
  night.toggled.connect(lambda x:setattr(self.worker,'night',x))
  v.addWidget(night)
  rest=spin(0,0,3600);rest.valueChanged.connect(lambda x:setattr(self.worker,'rest',x))
  v.addWidget(row('Пауза между моделями, секунд',rest))
  v.addWidget(button('Индексировать папку STL',self.scan))
  v.addWidget(button('Открыть журналы и базу',lambda:os.startfile(str(base))))
  v.addStretch()
 def expert(self):
  self.sidebar.addItem('  ◇   Проверки и печать')
  v=self.page('Проверки и печать','Изменения применяются к новым заданиям. Профиль нарезки рассчитан на FDM и PLA. Перед печатью проверьте настройки своего принтера.')
  self.inspect=QCheckBox('Проверять самопересечения в MeshLab')
  self.repair=QCheckBox('Усиление тонких деталей и восстановление скульптуры в Blender')
  self.slicing=QCheckBox('Пробная нарезка в PrusaSlicer с поддержками')
  for w in (self.inspect,self.repair,self.slicing):w.setChecked(True);v.addWidget(w)
  def dec(x,lo,hi):
   b=QDoubleSpinBox();b.setRange(lo,hi);b.setSingleStep(.05);b.setValue(x);return b
  self.nozzle=dec(.4,.1,1.2);self.layer=dec(.2,.03,.8)
  self.yaw=spin(0,-180,180)
  v.addWidget(row('Сопло, мм',self.nozzle,'Слой, мм',self.layer,'Поворот Z, °',self.yaw))
  self.lunar=QCheckBox('Лунный рельеф с кратерами вместо обычного пьедестала')
  self.finish=combo('Сиреневый','Титан','Фарфор','Бронза')
  v.addWidget(row('Материал рендера',self.finish))
  v.addWidget(self.lunar)
  self.hole=QCheckBox('Сквозное отверстие вдоль Z, от центра модели в мм')
  self.bore=[dec(0,-1000,1000),dec(0,-1000,1000),dec(4,.3,150),dec(.2,0,5)]
  v.addWidget(self.hole)
  v.addWidget(row('X',self.bore[0],'Y',self.bore[1],'Диаметр',self.bore[2],'Добавка к диаметру',self.bore[3]))
  self.device=QCheckBox('Наклонный паз под смартфон с упором и проверкой посадки')
  v.addWidget(self.device)
  v.addWidget(label('Сначала включите «Паз по X» в задании. Координаты паза подбираются по конкретной сетке. Проверка моделирует прямоугольный телефон, вертикальное сечение опоры и положение центра масс.'))
  self.phone=[spin(x,1,2500) for x in [76,156,11,220,110]]
  v.addWidget(row('Ш × В × Т, мм',*self.phone[:3],'Телефон, г',self.phone[3],'Опора, г',self.phone[4]))
  self.angle=dec(41.5,0,85);self.offset=dec(66.5,-500,500);self.stop=dec(0,-500,500);self.cable=spin(14,0,30)
  v.addWidget(row('Угол, °',self.angle,'Смещение',self.offset,'Упор',self.stop,'Кабель, мм',self.cable))
  v.addWidget(label('<h3>Контрольный образец шарнира</h3>Создаёт две створки и палец отдельными STL в папке сохранения. Проверка пересечений каждые 5°. Для подбора зазора потребуется печать образца.'))
  self.hinge_fields=[dec(36,15,150),dec(4,1,12),dec(.3,.05,1.2),dec(2,1,6),spin(120,0,180)]
  h=self.hinge_fields
  v.addWidget(row('Длина',h[0],'Палец Ø',h[1],'Зазор',h[2],'Стенка',h[3],'Ход, °',h[4]))
  v.addWidget(button('Создать образец и проверить ход',self.check_hinge))
  v.addWidget(button('Вернуться к заданию',lambda:self.sidebar.setCurrentRow(0),True));v.addStretch()
 def check_hinge(self):
  folder=Path(self.folder.text())
  if not folder.is_absolute():return self.notice.emit('Укажите полный путь сохранения.')
  params=[w.value() for w in self.hinge_fields]
  def run():
   from hinge import test
   dest,result=test(folder,*params)
   message='На проверенных углах пересечений нет.' if result['passed'] else 'Обнаружено пересечение. Проверьте motion.json.'
   return message+'\n'+str(dest)
  self.background(run)
 def inspire(self):
  self.sidebar.addItem('  ✦   Идеи и тренды')
  v=self.page('Идеи и тренды','Qwen работает локально. Поиск Google Trends выполняется только по кнопке. Он показывает общие поисковые темы, без оценки продаж STL.')
  self.topic=QLineEdit()
  self.topic.setPlaceholderText('Например, зимние украшения для дома')
  self.draft=QPlainTextEdit()
  self.suggestion.connect(self.draft.setPlainText)
  v.addWidget(self.topic)
  v.addWidget(row(button('Придумать концепцию',self.brainstorm,True),button('Темы Google Trends',self.trends),button('6 площадок через Google News',self.market)))
  v.addWidget(self.draft)
  v.addWidget(button('Использовать выделение или весь текст',self.apply_idea))
 def apply_idea(self):
  self.brief.setPlainText(self.draft.textCursor().selectedText() or self.draft.toPlainText())
  self.sidebar.setCurrentRow(0)
 def market(self):
  def get():
   from topics import latest
   report=latest()
   (base/'topics.txt').write_text(report,'utf8')
   self.suggestion.emit(report)
   return 'Выделите одну строку задания для переноса в новую коллекцию.'
  self.background(get)
 def trends(self):
  def get():
   import urllib.request as request,xml.etree.ElementTree as ET
   with request.urlopen('https://trends.google.com/trending/rss?geo=RU',timeout=18) as r:
    data=ET.fromstring(r.read(1500000))
   topics=[x.text for x in data.findall('./channel/item/title') if x.text]
   if not topics:raise ValueError('Для региона нет доступных тем.')
   self.suggestion.emit('\n'.join(topics))
   return 'Выделите интересную тему и перенесите её в задание.'
  self.background(get)
 def brainstorm(self):
  if self.worker.current or query("select id from jobs where state='Ожидает'"):return self.notice.emit('Дождитесь освобождения GPU.')
  topic=self.topic.text().strip() or 'Оригинальная полезная вещь для дома'
  def run():
   from catalog import save
   import secrets
   d=base/'ideas'/secrets.token_hex(5)
   d.mkdir(parents=True)
   save(d/'job.json',dict(theme=topic,level=2,seed=secrets.randbelow(2**30)))
   with (d/'idea.log').open('wb') as log:
    sp.check_call([str(python),'-X','utf8',str(app/'neural.py'),'idea',str(d)],stdout=log,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
   v=read(d/'source/idea.json')
   self.suggestion.emit(str(v.get('name_ru',topic))+'\n'+str(v.get('description',''))+'\n'+v['prompt'])
   return 'Концепция сохранена.'
  self.background(run)
 def scan(self):
  p=QFileDialog.getExistingDirectory(self,'STL')
  if p:self.background(lambda:sp.check_call([str(python),str(app/'geometry.py'),'scan',p],creationflags=sp.CREATE_NO_WINDOW))
 def theme(self,dark):
  self.settings.setValue('dark',str(int(dark)))
  bg,fg,panel,line,hover=('#171720','#f5f3ff','#252532','#3a394c','#403561') if dark else ('#f5f5fa','#25243a','#ffffff','#dad8eb','#e6e1ff')
  self.setStyleSheet(f"""QWidget{{font: 10.5pt 'Segoe UI';color:{fg};background:{bg}}}QScrollArea,QListWidget{{border:0}}QListWidget::item{{padding:13px 4px;border-radius:8px}}QListWidget::item:selected,QPushButton:hover{{background:{hover}}}QPushButton,QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTableWidget,QHeaderView::section{{background:{panel};border:1px solid {line};border-radius:8px;padding:8px;selection-background-color:#7757df}}QPushButton#accent{{background:#7247e5;color:white;font-weight:600;padding:13px}}QPushButton#accent:hover{{background:#865fff}}QTableWidget{{gridline-color:{line}}}QProgressBar{{border:0;background:{panel};text-align:center}}QProgressBar::chunk{{background:#7757df}}""")
 def closeEvent(self,event):
  self.stop_probe();self.worker.stop();event.accept()
if __name__=='__main__':
 qt=QApplication(sys.argv)
 lock=QLockFile(str(base/'running.lock'))
 if not lock.tryLock(100):sys.exit(0)
 test='--test' in sys.argv
 window=Studio(test);window.show()
 if test:
  qt.processEvents()
  window.grab().save(str(base/'screen.png'))
  QTimer.singleShot(100,qt.quit)
 sys.exit(qt.exec())
