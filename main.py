# 在 Qwen 老师的辅助下开发
# 蒟蒻第一次做 Qt 项目，请多关照（
import sys
import math
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QBrush
from PySide6.QtCore import Qt, QPoint
import signal

class SpectrumBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool) # 工具窗口不会在任务栏显示
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) # 透明背景
        scr = QApplication.primaryScreen().availableGeometry() # Qwen 说这是计算位置并避开任务栏
        # WINDOW_YSIZE = 120 # 这样改的时候方便点
        pass # 之后读取文件
        window_ysize = 120
        self.resize(scr.width(), window_ysize)
        self.move(scr.x(), scr.y() + scr.height() - window_ysize)
    def paintEvent(self, e): # 这是绘制事件 刷新时 Qt 会自动调用此函数
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing) # 抗锯齿 开了边缘会变糊（

        # p.fillRent(self.rect(), QColor(20, 28, 38, 140)) # RGBA

        pass # 先挖个坑
        pen = QPen(QColor(220, 230, 240, 200)) # 注意到是硬编码的，以后会换成读取配置文件
        pen.setWidth(2)
        p.setPen(pen)

        # 正片开始（？）
        pass # read config
        rizline = [QPoint(i, int(self.height() / 2 + math.sin(i / 40) * 12)) for i in range(0, self.width(), 4)] # 先看看显示出来啥样子，之后换掉
        fillriz = [QPoint(0, self.height())] + rizline + [QPoint(self.width(), self.height())]
        gradient = QLinearGradient(0, 0, 0, self.height()) # 神秘渐变
        gradient.setColorAt(0, QColor(85, 153, 238, 150))
        gradient.setColorAt(1, QColor(85, 155, 238, 0))
        p.setBrush(QBrush(gradient))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(fillriz)
        p.setPen(pen)
        p.drawPolyline(rizline) # 律 动 轨 迹

signal.signal(signal.SIGINT, signal.SIG_DFL) # 恢复默认的 Ctrl+C 行为
app = QApplication(sys.argv) # 应用程序对象
win = SpectrumBar() # win（各种意义上的）
win.show()
sys.exit(app.exec())

