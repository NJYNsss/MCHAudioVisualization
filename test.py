import sys
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication(sys.argv)
window = QWidget()
window.setWindowTitle("Qt 频谱准备就绪！")
window.resize(400, 300)
window.show()
sys.exit(app.exec())
