# 在 Qwen 老师的辅助下开发
# 蒟蒻第一次做 Qt 项目，请多关照（
import sys, os # SOS
import math
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QSystemTrayIcon
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QBrush, QAction, QIcon, QPixmap
from PySide6.QtCore import Qt, QPoint, QTimer, QByteArray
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
    "floor": -30,
    "peak": -1,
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
            self.maxp = max(self.maxp * 0.99, numpy.max(self.spectrum))
            if config["peak"] < 0: peak = max(self.maxp, floor + 20) # -1 自动调整
            else: peak = config["peak"]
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
        # if isdark: self.icon_path = "icon.png"
        # else: self.icon_path = "iconl.png"
        if isdark: self.icon_b64 = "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"
        else: self.icon_b64 = "iVBORw0KGgoAAAANSUhEUgAAAKAAAACICAYAAABgMOB2AAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAJcEhZcwAADsMAAA7DAcdvqGQAABPrSURBVHhe7Z0JkBzleYbff2ZPSavVwWpXB1pJFtqVFknoFqfAKSAVm4pwYsr4AMcGI0JSBCgXCU5BcBKXiwTH5VRBUgYSsLGNceHYSAIDRhICgZGEBOi+ha5daS+t9pqju/N+3TPSsOqdnWN32yzfU3yMdmb6757ut7+r/54xDoGiBEQo8agogaACVAJFBagEigpQCRQVoBIoKkAlUFSASqCoAJVAUQEqgaICVAJFBagEigpQCRQVoBIoKkAlUFSASqCoAJV+4XgUOBpL/JEFKkAlb45ReDXbLMzaZqMhSxGqAJW8aY07iMEg4gD76QmzQQWo5M0bbUApxVfIf/+iObs7PFSASt6sbXNQGLcRdhysbnVw2kq8kAEqQCUv2ii2zR0OjO2g1rLRaQO/pggzRQWo5MVbZxxEmANWU3NL4xZiloPnWhIvZoAKUMkLCb/UHGqNjVmOjWH848MOGx90Jd7QBypAJWck0K5jAcL0DzUMwQV8YoFtu39nWoyoAJWc2dnl4ETUwUiKbzzlaIzBYuaBjMT4DfPALgqxL1SASs644Zfiq2HoNUYE6KASNqbQC7bGgdX0jn2hAlRyZu1pxw23tRRdKottK+MwrAJUckLaL+91GLD2QI2hkBh+kzaPrxcwFP+h3cEBuTySBhWgkhNvnnEQZfitpvcrTjyXpMhxMI9hOcbXn2tRASoDgOR/EmZnUmxGCpAettRiGKaX/FULq+Q0GlQBKlkjelqXKEBmUUEmxFDcw6oZlivpBeujwOv0lr2hAlSyZkenQ2E5GEnvN54hmFrztUv5epwi/XmaYkQFqGSN134BZrnh1l98YotYDRuG4bXt6HWeoApQyZqzAgxJ/49i68VG0ObQQ0YsBz8+xQV8UAEqWSFTrbZ0UFmJ9gv/S2t1VGrTaeDRg5Z7zbgnKkAlK5Ltl88YB8VSjvipLsUWheQasY3uOPBC4/leUAWoZIV39cNBHYWV2nzuzcIU4U1FNir5+NuT57tAFaCSMSKfdfSANh3ZTIex2H2mb7umwEYBRbuxzcb2DnnuHCpAJWO2dzo4GQVGMfxOoHJSIm1aK+H/Li1i6LYMnj6hAlRyJHn1w22/MLxmY1cVARYXXt1koz7l+rAKUMmYdWdY/FI7FzP/o6aystFcZm6hg66Yg2cbVIBKlrjtl3b+gwlgrfT/xAtmadcwDMs9I79ssM9OVlUBKhmxnuE3SvFdRG9WQpfmF2b7suoCYGoYaI4BL5z0FKgCVDJiVYuX/9WZ3q/9ZmKfLQGicQfP1NtuOFcBKn0i0+t/0WijmY+T81TMbIbvMVTiwS5gTYutAlTSE6XXu2OHhQjFJxNNp4YdhKiaXC3MELys2GYuCPzvCY6VWI+inIfUqt/Za+H9VhvTu+L4Xont9vTy5bIioJDxdxPzShWg0is/PGRhZQNdFXO2O0cx/NL7peZzuVqJcXB5kcySoVfk34pyHr9kkfDEEYok5uC2cmBSoX9lm6tdU2pgW+oBP3FsYjiMJHpoA8UbrHj/ZZ+FrqiDm0c4qC3Mre+Xzsawmp5fzH/rT/Z/chDhTX416nqQZ+YV4LoKCWj9y452B7d+GEdTl4PrSx18ngIcKA6xsFEPmCPvn/YqxMHk9yctdDNvamdO9u0dcTy4x0IrQ2R/sfW0gxXbLTR3O1hcDNxQxpytR+jsT5vKsK4CzAHxRNdtiOLClyN4/dTgBZCtrczFeMQWMnR1R4Hnj1pYvimO3zbkfyacjAGf2xzHltM2qrmOr5ZLqDy/gOhvUwHmwOYWG1Em0B30Rvdui+HBXXGcZjgZSOTe2tfoAWOWjVvGOPhOhY0prEqPMmQ+sNPCbR/EcZhhMxdkqX/iGOJZi20b3xptI+w+O/CmAsyBhi7w4BvMYpjqZqL+K3qiP38nihf7wRP1xjvNDpojwPhCYGKRQSUf/+4C4JbRDsIU5ZunbPzlZguP7rdQzxCaDU8dtvDWqTiqWQ78c2UIo/nZ/GY3D4gltkHJgi30gDIt/boyeqIqx81ljnXQE22P4/at9ESd2QkgE16u9759dFEZD1lKDFsyDHiokmG5FGjqtPFdeuMFa6PYdiazk+HNJhuPUbTSbvlGBTCN4T11/IG2IS3AIxTCsRzDUjq2tnq3JU4vEU9kcHeFw7AIzxM1Wvgi87LHD1n9tm4pPNY1epMBFgw/PzcbwaN4yygHd461UcRVtjMdeJghtZneOR0fcf/ISdPO990wCphV8vFxB8OGrADl4C95NYLFr0RwvB9FKGPV00rDwAQ5YNyLYktHMI+aYLBIPBGTw/s3x7CI6z7aD+te12ijjZXPVAr+Aobe5Dp72iXDDB6b4ripwU4WEyvojXsTYQfzvXu3xdHIcD2fXvS6cqlM/ccdSBuyAtwi39BJTyB2tB9Dong/8UTTSrwEmvvwrLmeiJ7wvirvNzO8lgn/kSe/Y24Z4zoXDuu7MpX87f4JwAXclh0JEbb0aNXIXw/ujGN3m41KFjJfYy7pN9Zg2JAUoGQ//3PQQmnIwWgqYfVxKqGfkPxPvpTnIno6vx0qVkNP9QUe1IlFwAZWrvnQRvFsYPh1uM6FIzJrjUiaeA9PgrHGcUV4x5aPi/BJFh2/PyXFi4MV4wyKuVDPMQbLhqQAXzph41C7gykUQikPwhp6EGkx9AdbWxL5H8Od37dCJe0SqoD/Yk6Y33qlz9hFodSUGows5Jg+6/KzsgKD+yaGznnChAjXNzl4/IBXdNxeaVDBitpv+cGyISdA8X5P0fvJb1csZ1V3EQ9cewx4rV5eyY+miIPDHTZ4bFFNt9HzbE61GcMZhh0Hu3jwGyN8IkdeSlS/i0ekX5+fiSe8dzzzRj5u53bcwuLo/m0xdDAvXC5FB/eN33KDaRkLUHpLA1FRCqe6bexJ8x1y2ZD0fhXMbRaWGVzK5FoO4Mpj+QvQrX4d4+V/9Kw9m6qpVkCrpWikYS09ulw4RcFvpsdlJoF57jXZ7K2M++He8RKOgTeabGxvczC71MF1FKDf+wfbMhKgJPELV0Ww9KUIxSIL9h9Src1fFcW1r0XdRms+pHq/PxsLhFlmzR8ZcnOcba02DlKY+ZDM/2YMC53fUPWxuTwB5FtC15/KLQ98halDlIvOZpU6LI/mcDld9u1VIbBoZ0oCfJku0e99gZj3UdMj1z7FOpg3iIfpL6RF8PA27xJQJ+3D1vwS9rPer8DBIgpPKKSnWkAhyFeErcqzGPH6fwafkZ+GzIA6Vq3yNRYbG203j8uW3zWw4pbwW5Z4Ig8uLHLw2FTgB1NDGFOQePKPgIwE+CFdd1WhgyImjU/tj/dLX03E99cb49hNDziRp+bEYmBtyg3L2ZLq/T7HeMNNPdtrumy054lEoDnowOVMHNjHNMEwr5smBUjK+L1ZWSHDNb2XiO9dJv/ZIE1iyduKeYTmSP7nM362JgXHJArR77WgLCMBbmmywLQHF48A2piXPLozv+aWiO8uJsQivnE8G/9xOjeD469hwn0my1/cTuJ5PxmPHqNHU3VqKVBJgZ/ssvG2z1eEZcL77uU3YArHKuLmpo6fzmZTPCL+bPNAr/fnYB6LmWzW90mzjAT4frPXfP36pBDC3CnrGyyskXsFciApvl3MySopvnuqgUlM0mZyR3dRfK+cyH7cpPeTfOnzF3h5BT/bx+wytxgBVh7PTYBb3PtiJf87f+x0dgnXK8u9xTyQDxnzMqt2Ee4SphJ+4w4V61OAh5lTNbJKLZe72nn238hkVm7R++EuC51ZauV88RlWaV4r4IoxXsX44pHsBZj0flL5Lh7p31q4tJxOlgp486SFlix/Vl7Yym2WfG6GhF/+nalVFQLjGIobu6UVkpkCd3OfH+xwMJzlb53Ptd+hZH0KcAvzP2m8zpADyyWWUSiTmbPJ7I8f7808FJ8Luw4PiOf5yijCpCuew0JhOLdmd5v0zjJ3FWe9Hzflhgp+oMR4Pa2cIqhjOJRLcy9n6WUlh9vF7ZK7F6aLB/QZP51dQi8mXjDTavh5noRyMi7mcq439xlzqFgGAvR+92sGBeIuQPvaxBBifPK5w3HszaB/V8+z/5t/iLnikwr1PopvJAWRuiEFYWApiwUJky8ezVwgPz9s4wA9xjiOu6Sc4SplzJ52hRQjFMLKY9kJcBu3270fQ66scDv9xk5nc8u8qyfrE9+Hkg6JKv+1L+62vqSK9htvKFmfApT8z/WA9B5JLqQHvIaVZnfc4JEd8bS5zaYmCuvlCNYxp7mAIVLEJ5eJ/Lh8jPz2rONetejOoFyVGckPvB9z04TP0jP7j3oO8bLDjOOeNDvb+hZDEsn/JPxexDw1F6Zz3w3jnpYWUbqJEXJ72APvRdFBLy29yzoJCUOctJ9QDmxTt+Pmf5XcI6kNxBurwhjOnfQBq8Pf+Hgs2Zk/O2Dhno0xnKFQpQF620TDUNh7E3RCSQjTmGe2Mudc08elM/dgbY5608gdG1eODvuOmWqFdN+XjpJwKF42GwF67ZtaCsJv3L4szFNj9ghvWv36NNXwTw7E8S5fryt08IOLQiiht/Ubb0hZ4rP7IvlfMvy6fZIUK2GC/KXxDrpjDh7bHftYYt8YcXDPphj+c1ccHRELX6oCnpgbQjXzp57j9LQrxzK8c519XTr7yf44NvJgzeTBemRGCMUheb//mKl2+SgKgWp6tZ55VvpVuMi2SPEgBcz00szW4WdzyzgW19tbO+ZtFkdP7Ikjyv35jQuNm2v6jTPUrA8BWu6lpxrJ//h3T1tEb1LHsNQSNfjRbq8gkTzn1vVRbGiw3e//uGuKwa0TgbFScCSWS2eLyump+Li12XZnNPuRerC+OdmgRhq1fD4Tu5CuuJq5XCtPmLUZtJJ2MFR38W1VxcxbmTr4jZmJzZZ2CveHfK62Hr1OCcsPb01MEqgK4eIh3npJtbQCTOZ/NVIBM3z52VcmheDwzF59NI67343h7zdFUc8dOoMJ9EMzw5hDkfot15sVU6hLxtAL8qCv9Ant7sHa4h2sGyeGcfEoBjifcdLZlWMl18ysJ5icflXDE81vrEytlOKtLQvR68r8vnOfq5Pn7T8wlZDr4AtGGVxPAfotP1StVwGezf/ojiT/81OvmLy2jGFz72ngWXeeGfDF8SHcPS3s5o5+y/RlV472wtVLDMOSeyVxDxYF3swQv6AcuH5c79uVzpbSy4aYRG5kiiHT69Mh13+pGdRk2f/zs3kj4Yr5zUQ1LHnsv34Qw95W2/Wwt07+9Hi+pPUqQC//k/Db906R5rTkhMW0u6aFcC2FQXH7vjcTm8bqRu63kJk3GxI5U/Jg7WM+VlVk8PUpktr7L9+XDQ8bzKcIxYuuSuMF5ZUPRIDcD7XcJr+xsrF5DK0iwHe4byW3fIZ5rFx+LGQyftfUMPdh/uv4pFkaAcqlI4YNnrXcP2lteIGDR+vCeH5xAebywPq9J1u7aow3jy/ZE3QP1nHLnWf3N9OlQsxvPVeyGPmInuehjVE8yXzyuE++Ke2aNlYqciPQmCL/cbKxsRxDWlhtzD+f5ud5cq+FGPPYO6aGUEEP6LfMULdQSy9z8NzrvxSA5C18X59Wy0KllHL2ey0XkxksMufzbXpACcVP7uHBijtYQU/hTiP3WSYbk5aPzDSRKWaPb4/h5jUR/O2GKFYfsdypYYLkf/K9UDKx1G+MXEw8bzfH//dtMXRS3F+YwEKulyLvU2E/3RtzvjKdyVoKkv99dW0EPCnxb3PD3pMB8PhBC++2MhQyBFJz+IsJBn9a1X/b00RPJLOOReSb5YTjcwUU5fBC5rXjw9jH17fw+b9iFX8VT4j+YHc7cCcrXpHcTfw8dzBX/jRjbn6923n26mLXHSb5v8MWHmG+NY9n67cC3EHvMf+6j9sh36R008QQVgzgtkRsw6LEwluNNva3Ux7Gxm4WVI4J4b/rQq6H7w/kmviXN3qf6ekFYYwTN/wpJiRfbrOpxxw59/qvG35lp0s4CsaqS6XhDTe0L5/Ap3ze018mjewrKgzunxnG9+aEcHVFCAUUCdM21Izg/3yWycUkl3x6YQF+tqiA4gt2//4xmFn6607n2klhfHeh7GqP5a9FcPSMhe/PSe6k4DjBSriY1aEcuMFGKu8jXcBk96qEMhCYpS90OsMosuf/pBhj+Hgu/3PwH/PkmoSiDByhuaO8CaYvJSaCuvP/eObXyuUgOj81tYG00NVVXr9tFQUoISd5/Xem9P8kRqupDaCFLmalKw3SZDEi/T+59FQn11gpUTW1gbSQ3Ly9rDLs3gDz031x9/rv6ELj3kVGD6mmNqDmNqGWVciDgzUnvDlytSPlJUUZeMyu+pg0ZPCj3RZePBZHUdjg2zMLcfU4FaEy8Jxtw19TGUJ73Lgzm2v74asgFCUTZNaUG4snlUrDF27Tt5CPyefV1AbU9jQkpn4QuZeD9QfK5cq/ogwCZm+DlwMqShCYfSdVgEpwmP2nzoVgRRlszAEVoBIgFKCGYCU4zKFG9YBKcJhDTSpAJTjMYRWgEiDmo2YVoBIc5ogKUAkQc1QFqASIOdYqd4AoSjCY463qAZXgODsfUFGCwNSf1hCsBId6QCVQTEObekAlOMzJMypAJTjMKRWgEiCmUQWoBIhpapcv4lCUYDDNHeoBleDQNowSKKa1U0OwEhzqAZVAMac7NQdUgsO0dWsIVoLDnFEBKgFi2lWASoCYjogKUAkO06kCVALEdMpPeCtKQJjumPw6iKIEAwWoHlAJDhNRASoBYqJxDcFKcJiYpQJUgsPE5ZcJFSUgDPWnAlQCw9gqQCVAdD6gEiDA/wN87vOKHkQH3AAAAABJRU5ErkJggg=="
        # if os.path.exists(self.icon_path):
        # if os.path.exists(self.icon_b64):
        #     # self.icon = QIcon(self.icon_path)
        #     self.icon = QIcon()
        #     self.icon.loadFromData(QByteArray.fromBase64(self.icon_b64.encode()))
        # else:
        #     # print("我图标呢？", file = sys.stderr)
        #     self.icon = QIcon()
        self.pm = QPixmap()
        self.pm.loadFromData(QByteArray.fromBase64(self.icon_b64.encode()))
        self.icon = QIcon(self.pm)

        self.menu = QMenu()
        self.hidew = QAction("显隐")
        self.hidew.triggered.connect(self._hide_bar)
        self.menu.addAction(self.hidew)
        self.quita = QAction("退出")
        self.quita.triggered.connect(self._quit_app)
        self.menu.addAction(self.quita)

        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("MCH 的“幽蓝边界”")
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if not os.path.exists("MCHConfig.json"):
        print("没有配置文件？新建一个！", file = sys.stderr)
        with open("MCHConfig.json", "w", encoding = "utf-8") as f:
            tmpcf = {}
            tmpcf["AV"] = config
            json.dump(tmpcf, f, indent = 4, ensure_ascii = False)
            print("写完了，文件名叫 MCHConfig.json ！", file = sys.stderr)
    noconinfile = False
    with open("MCHConfig.json", "r", encoding = "utf-8") as f:
        try:
            tmpcf = json.load(f)
            if "AV" not in tmpcf:
                print("文件中没有配置……将写入默认配置。", file = sys.stderr)
                noconinfile = True
            else:
                print("严肃读取配置文件中的设定。", file = sys.stderr)
                tmpcf = tmpcf["AV"]
                for key in config:
                    if key in tmpcf:
                        try:
                            if key == "window_ysize" or key == "edgepx" or key == "floor" or key == "peak": config[key] = int(tmpcf[key])
                            elif key == "rise_speed" or key == "fall_speed": config[key] = float(tmpcf[key])
                            else: config[key] = tuple(float(i) for i in tmpcf[key])
                        except: print("配置有问题？", file = sys.stderr)
        except Exception as e: print(f"……出错了？（{type(e).__name__}: {e}）", file = sys.stderr)
    if noconinfile:
        with open("MCHConfig.json", "w", encoding = "utf-8") as f:
            tmpcf["AV"] = config
            json.dump(tmpcf, f, indent = 4, ensure_ascii = False)
            print("写完了，要开始了呦！", file = sys.stderr)
    # signal.signal(signal.SIGINT, signal.SIG_DFL) # 恢复默认的 Ctrl+C 行为
    app = QApplication(sys.argv) # 应用程序对象
    app.setQuitOnLastWindowClosed(False)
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

