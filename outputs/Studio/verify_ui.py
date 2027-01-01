"""Launch Qt and exercise only non-mutating views."""
from studio import *
qt=QApplication([])
w=Studio(True)
w.folder.setText('D:/Modelino/Collections')
w.resize(1440,900)
w.show()
w.brief.setPlainText('Создай 50 уникальных премиальных 3D-моделей драконов')
assert w.count.value()==50
w.brief.setPlainText('Создай 150 мм подставку')
assert w.count.value()==50
w.brief.setPlainText('Создай 3 модели лунного дракона на устойчивой подставке')
for i in [0,2,3,4,5,6,7,8,9,10,11]:
 w.sidebar.setCurrentRow(i)
 qt.processEvents()
 assert w.stack.currentIndex()==[0,0,0,1,1,1,2,3,4,5,6,7][i]
 if i in (0,4,6,10):
  assert w.grab().save(str(base/f'ui-{i}.png'))
w.close()
print('PASS Qt pages, 50-model input, local settings')
