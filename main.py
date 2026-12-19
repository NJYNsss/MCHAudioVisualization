# 在 Qwen 老师的辅助下开发
# 蒟蒻第一次做 Qt 项目，请多关照（
import sys, os # SOS
import math
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QBrush
from PySide6.QtCore import Qt, QPoint, QTimer
import signal
import json
import numpy
import sounddevice

config = {
    "window_ysize": 120,
    "edge_color0": (0, 107, 237, 160),
    "edge_color1": (0, int(min(255, 107 * 2)), int(min(255, 237 * 2)), 233),
    "fill_color0": (85, 153, 238, 160),
    "fill_color1": (85, 153, 238, 0),
    "edgepx": 2
}

class SpectrumBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool) # 工具窗口不会在任务栏显示
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) # 透明背景
        scr = QApplication.primaryScreen().availableGeometry() # Qwen 说这是计算位置并避开任务栏
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput)
        window_ysize = config["window_ysize"]
        self.resize(scr.width(), window_ysize)
        self.move(scr.x(), scr.y() + scr.height() - window_ysize)
    def paintEvent(self, e): # 这是绘制事件 刷新时 Qt 会自动调用此函数
        p = QPainter(self) # 灵魂画手
        p.setRenderHint(QPainter.RenderHint.Antialiasing) # 抗锯齿 开了边缘会变糊（

        # p.fillRent(self.rect(), QColor(20, 28, 38, 140)) # RGBA

        pen = QPen(QColor(*config["edge_color0"]))
        pen.setWidth(2)
        p.setPen(pen)

        # 渐变
        gradient = QLinearGradient(0, 0, 0, self.height()) # 神秘渐变
        gradient.setColorAt(0, QColor(*config["fill_color0"]))
        gradient.setColorAt(1, QColor(*config["fill_color1"]))
        line_grad = QLinearGradient(0, 0, 0, self.height())
        line_grad.setColorAt(0, QColor(*config["edge_color1"]))
        line_grad.setColorAt(1, QColor(*config["edge_color0"]))

        # 正片开始（？）
        rizline = [QPoint(i, int(self.height() / 2 + math.sin(i / 40) * 50)) for i in range(0, self.width(), 4)] # 先看看显示出来啥样子，之后换掉
        fillriz = [QPoint(0, self.height())] + rizline + [QPoint(self.width(), self.height())]
        p.setBrush(QBrush(gradient))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(fillriz)
        # p.setPen(QPen(QBrush(line_grad), config["edgepx"]))
        # p.drawPolyline(rizline) # 律 动 轨 迹
        for i in range(len(rizline) - 1):
            doty = (rizline[i].y() + rizline[i + 1].y()) / 2
            bili = doty / self.height()
            dotr = int(config["edge_color1"][0] * (1 - bili) + config["edge_color0"][0] * bili)
            dotg = int(config["edge_color1"][1] * (1 - bili) + config["edge_color0"][1] * bili)
            dotb = int(config["edge_color1"][2] * (1 - bili) + config["edge_color0"][2] * bili)
            dota = int(config["edge_color1"][3] * (1 - bili) + config["edge_color0"][3] * bili)
            p.setPen(QPen(QColor(dotr, dotg, dotb, dota), config["edgepx"]))
            p.drawLine(rizline[i], rizline[i + 1])

if __name__ == "__main__":
    if not os.path.exists("MCHConfig.json"):
        with open("MCHConfig.json", "w", encoding = "utf-8") as f:
            json.dump(config, f, indent = 4, ensure_ascii = False)
    with open("MCHConfig.json", "r", encoding = "utf-8") as f:
        tmpcf = json.load(f)
        for key in config:
            if key in tmpcf:
                try:
                    if key == "window_ysize" or key == "window_edgepx": config[key] = int(tmpcf[key])
                    else: config[key] = tuple(float(i) for i in tmpcf[key])
                except: pass
    signal.signal(signal.SIGINT, signal.SIG_DFL) # 恢复默认的 Ctrl+C 行为
    app = QApplication(sys.argv) # 应用程序对象
    win = SpectrumBar() # win（各种意义上的）
    win.show()
    sys.exit(app.exec())

