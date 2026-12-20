# 在 Qwen 老师的辅助下开发
# 蒟蒻第一次做 Qt 项目，请多关照（
import sys, os # SOS
import math
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QSystemTrayIcon
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QBrush, QAction, QIcon, QPixmap
from PySide6.QtCore import Qt, QPoint, QTimer
import signal
import json
import numpy
import sounddevice
import time

config = {
    "window_ysize": 120,
    "edge_color0": (0, 107, 237, 160),
    "edge_color1": (0, int(min(255, 107 * 2)), int(min(255, 237 * 2)), 233),
    "fill_color0": (85, 153, 238, 160),
    "fill_color1": (85, 153, 238, 0),
    "edgepx": 2,
    "floor": -50, # 灵敏度
    "rise_speed": 1,
    "fall_speed": 0.8
}

running = True
runonLinux = sys.platform.startswith("linux")
if not runonLinux:
    import darkdetect
    isdark = darkdetect.isDark()
else:
    isdark = True

class SpectrumBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool) # 工具窗口不会在任务栏显示
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) # 透明背景
        scr = QApplication.primaryScreen().availableGeometry() # Qwen 说这是计算位置并避开任务栏
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput) # 点击穿透
        window_ysize = config["window_ysize"]
        self.resize(scr.width(), window_ysize)
        self.move(scr.x(), scr.y() + scr.height() - window_ysize)

        self._create_tray()

        self.volume = 0
        # self.CNT = int(1024 // 7.5 + 1)
        self.CNT = 128
        self.maxp = -10
        # self.spectrum = numpy.zeros(self.CNT)
        # self.spectrum = numpy.full(self.CNT, -100)
        self.spectrum = numpy.full(self.CNT * 2, -100)
        self.smthL = numpy.full(self.CNT, -100)
        self.smthR = numpy.full(self.CNT, -100)
        self.stream = sounddevice.InputStream(samplerate = 44100, channels = 2, blocksize = 1024, callback = self.audio_callback)
        self.stream.start()
        self.timer = QTimer()
        self.timer.timeout.connect(self.update)
        self.timer.start(30)
    def process_singal_channel(self, data, smth): # 确实该封装一下
        if not running: return
        window = numpy.hanning(len(data))
        winded = data * window
        xft = numpy.fft.rfft(winded)
        magnitude = numpy.abs(xft)
        smth = 30 * numpy.log10(magnitude + 1e-5)
        # signal.signal(signal.SIGINT, signal.SIG_DFL)
        # 对数重采样
        minf = 50
        maxf = 15000
        sample_rate = 44100
        freq = numpy.logspace(numpy.log10(minf), numpy.log10(maxf), self.CNT + 1)
        fidx = (freq * len(data) / sample_rate).astype(int)
        # logsp = numpy.zeros(self.CNT)
        logsp = numpy.full(self.CNT, -100)
        for i in range(self.CNT):
            start = fidx[i]
            end = fidx[i + 1]
            if end <= start: end = start + 1
            if start < end and end < len(xft):
                logsp[i] = 20 * numpy.log10(numpy.mean(magnitude[start: end]) + 1e-5)
        # smooth
        # rise_speed = 0.8
        # fall_speed = 0.4
        rise_speed = config["rise_speed"]
        fall_speed = config["fall_speed"]
        if not hasattr(self, "smsp"):
            smsp = logsp
        else:
            rise = logsp > smsp
            smsp[rise] = smsp[rise] * (1 - rise_speed) + logsp[rise] * rise_speed
            smsp[~rise] = smsp[~rise] * (1 - fall_speed) + logsp[~rise] * fall_speed
        return smsp
    def audio_callback(self, indata, frames, time, status):
        if not running: return
        # volume = numpy.linalg.norm(indata) * 50
        # self.volume = volume
        # data = indata.flatten() # 降维
        self.spectrum = numpy.concatenate((self.process_singal_channel(indata[:, 0], self.smthL), numpy.flip(self.process_singal_channel(indata[:, 1], self.smthR))))
    def paintEvent(self, e): # 刷新时 Qt 会自动调用此函数
        if not running: return
        # print("min", round(float(numpy.min(self.spectrum)), 1),
        #             "max", round(float(numpy.max(self.spectrum)), 1),
        #             "head", [round(float(v),1) for v in self.spectrum[:4]],
        #             "tail", [round(float(v),1) for v in self.spectrum[-4:]], file = sys.stderr)

        p = QPainter(self) # 灵魂画手
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing) # 抗锯齿 开了边缘会变糊（

            pen = QPen(QColor(*config["edge_color0"]))
            pen.setWidth(2)
            p.setPen(pen)

            # 渐变
            gradient = QLinearGradient(0, 0, 0, self.height())
            gradient.setColorAt(0, QColor(*config["fill_color0"]))
            gradient.setColorAt(1, QColor(*config["fill_color1"]))
            line_grad = QLinearGradient(0, 0, 0, self.height())
            line_grad.setColorAt(0, QColor(*config["edge_color1"]))
            line_grad.setColorAt(1, QColor(*config["edge_color0"]))
	
            points = []
            # pointn = 2024 // 4 + 1
            pointn = self.CNT * 2
            step = self.width() / (pointn - 1)
            K = 0.66
            # floor = -60
            floor = config["floor"]
            self.maxp = max(self.maxp * 0.9, numpy.max(self.spectrum))
            peak = max(self.maxp, floor + 20)
            # peak = 100
            a = peak - floor # 出现了，自带混淆
            if a < 1e-3:
                a = 1e-3
            for i in range(pointn):
                x = int(i * step)
                # dB = self.spectrum[min(i, pointn - 1)]
                # h = numpy.clip((dB + 80) * K, 0, self.height())
                h = numpy.clip((self.spectrum[i] - floor) / a, 0, 1) * self.height()
                y = self.height() - h
                points.append(QPoint(x, y))

            # 正片开始（？）
            # rizline = [QPoint(i, int(self.height() / 2 + math.sin(i / 40) * self.volume)) for i in range(0, self.width(), 4)]
            rizline = points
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
        finally:
            p.end()
    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            if self.isVisible(): self.hide()
            else: self.show()
    def _quit_app(self):
        running = False
        time.sleep(0.1)
        if hasattr(self, "stream"):
            self.stream.stop()
            self.stream.close()
        QApplication.quit()
        exit()
        while True: sys.exit()
    def _hide_bar(self):
        if self.isVisible(): self.hide()
        else: self.show()
    def _create_tray(self):
        # icon_path = "iconl.png"
        if isdark: icon_path = "icon.png"
        else: icon_path = "iconl.png"
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
        else:
            # print("我图标呢？", file = sys.stderr)
            icon = QIcon()

        menu = QMenu()
        hidew = QAction("显隐", self)
        hidew.triggered.connect(self._hide_bar)
        menu.addAction(hidew)
        quita = QAction("退出", self)
        quita.triggered.connect(self._quit_app)
        menu.addAction(quita)

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("MCH 的“幽蓝边界”")
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if not os.path.exists("MCHConfig.json"):
        with open("MCHConfig.json", "w", encoding = "utf-8") as f:
            tmpcf = {}
            tmpcf["AV"] = config
            json.dump(tmpcf, f, indent = 4, ensure_ascii = False)
    with open("MCHConfig.json", "r", encoding = "utf-8") as f:
        try:
            tmpcf = json.load(f)
            tmpcf = tmpcf["AV"]
            for key in config:
                if key in tmpcf:
                    try:
                        if key == "window_ysize" or key == "edgepx" or key == "floor": config[key] = int(tmpcf[key])
                        elif key == "rise_speed" or key == "fall_speed": config[key] = float(tmpcf[key])
                        else: config[key] = tuple(float(i) for i in tmpcf[key])
                    except: pass
        except: pass
    # signal.signal(signal.SIGINT, signal.SIG_DFL) # 恢复默认的 Ctrl+C 行为
    app = QApplication(sys.argv) # 应用程序对象
    win = SpectrumBar() # win（各种意义上的）
    win.show()
    # signal.signal(signal.SIGINT, signal.SIG_DFL)
    try: sys.exit(app.exec())
    except KeyboardInterrupt:
        # running = False
        # time.sleep(0.1)
        # if hasattr(win, "stream"):
        #     win.stream.stop()
        #     win.stream.close()
        # app.quit()
        # exit()
        win._quit_app()
        while True: sys.exit()

