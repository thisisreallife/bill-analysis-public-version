"""
账单分析 GUI：选择加密 ZIP 目录 → 破解/解压（含进度）→ 分析 → 打开 HTML 报告。
已破解的 ZIP 密码会写入缓存，下次同路径可直接解压。
"""
import sys
import os
import tempfile
import webbrowser
from pathlib import Path

# 确保 stage2_builder 在路径中，以便导入 run_analysis
STAGE3_ROOT = Path(__file__).resolve().parent
REPO_ROOT = STAGE3_ROOT.parent
if getattr(sys, "frozen", False):
    REPO_ROOT = Path(sys._MEIPASS)
    # 单文件 exe 下让 Qt 找到 platform 插件（qwindows.dll 等）
    os.environ.setdefault("QT_PLUGIN_PATH", str(REPO_ROOT / "PyQt6" / "Qt6" / "plugins"))
STAGE2_PATH = REPO_ROOT / "stage2_builder"
if str(STAGE2_PATH) not in sys.path:
    sys.path.insert(0, str(STAGE2_PATH))

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QProgressBar,
    QTextEdit,
    QFileDialog,
    QMessageBox,
    QGroupBox,
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QFont, QPalette, QColor

# 本包模块（stage3_architect）
sys.path.insert(0, str(STAGE3_ROOT))
from password_cache import get_password, set_password
from zip_extractor import ZipExtractor


# 主色：深青/蓝，用于主按钮、进度条、GroupBox 边框
_ACCENT = "#0d7377"
_ACCENT_HOVER = "#0a5c5f"
_BG = "#f5f5f5"
_GROUP_BG = "#fafafa"
# 强制浅色主题下的文字颜色，避免系统深色主题导致白字白底
_TEXT = "#1a1a1a"
_TEXT_MUTED = "#555555"

APP_STYLESHEET = f"""
    QMainWindow, QWidget {{
        background-color: {_BG};
        color: {_TEXT};
        font-weight: normal;
    }}
    QLabel, QLineEdit, QTextEdit, QProgressBar {{
        color: {_TEXT};
        font-weight: normal;
    }}
    QGroupBox {{
        font-weight: normal;
        color: {_ACCENT};
        border: 1px solid {_ACCENT};
        border-radius: 6px;
        margin-top: 10px;
        padding-top: 10px;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 6px;
        color: {_ACCENT};
        font-weight: bold;
    }}
    QLineEdit {{
        padding: 6px 8px;
        border: 1px solid #ccc;
        border-radius: 4px;
        background-color: #ffffff;
        color: {_TEXT};
    }}
    QLineEdit:focus {{ border-color: {_ACCENT}; }}
    QLineEdit::placeholder {{ color: #888; }}
    QPushButton {{
        color: {_TEXT};
        font-weight: normal;
    }}
    QPushButton#startBtn {{
        background-color: {_ACCENT};
        color: white;
        padding: 8px 20px;
        border-radius: 6px;
        font-weight: normal;
    }}
    QPushButton#startBtn:hover {{ background-color: {_ACCENT_HOVER}; }}
    QPushButton#startBtn:disabled {{ background-color: #b0b0b0; color: #666; }}
    QPushButton#openReportBtn {{
        background-color: #e8e8e8;
        color: #333;
        padding: 8px 16px;
        border-radius: 6px;
    }}
    QPushButton#openReportBtn:hover {{ background-color: #d0d0d0; }}
    QPushButton#openReportBtn:disabled {{ color: #999; }}
    QProgressBar {{
        border: 1px solid #ccc;
        border-radius: 4px;
        text-align: center;
        background-color: #ffffff;
        color: {_TEXT};
    }}
    QProgressBar::chunk {{ background-color: {_ACCENT}; border-radius: 3px; }}
    QTextEdit {{
        background-color: #ffffff;
        color: {_TEXT};
        border: 1px solid #ddd;
        border-radius: 4px;
        padding: 6px;
    }}
"""


def _run_analysis_from_path(data_path: str, output_dir: str, step_callback):
    """在 worker 中调用：使用 stage2_builder.run_analysis。"""
    import run_analysis
    return run_analysis.run_analysis_from_path(
        data_path,
        config_path=None,
        output_dir=output_dir,
        open_browser=False,
        step_callback=step_callback,
    )


class Worker(QThread):
    """后台线程：破解/解压 → 分析 → 生成报告。"""
    crack_progress = pyqtSignal(int, int)   # tried, total
    crack_file = pyqtSignal(str)             # 当前破解的文件名
    step_message = pyqtSignal(str)           # 分析步骤文案
    report_ready = pyqtSignal(str)           # 报告路径
    error = pyqtSignal(str)

    def __init__(self, zip_dir: str, parent=None):
        super().__init__(parent)
        self.zip_dir = zip_dir
        self._cancelled = False

    def run(self):
        try:
            zip_path = Path(self.zip_dir)
            if not zip_path.is_dir():
                self.error.emit(f"不是有效目录: {self.zip_dir}")
                return
            zips = sorted(zip_path.glob("*.zip"))
            if not zips:
                self.error.emit("该目录下没有 .zip 文件")
                return

            extractor = ZipExtractor()
            extract_to = Path(tempfile.mkdtemp(prefix="bill_gui_extract_"))
            cache_file = zip_path / "zip_passwords.json"

            def on_progress(tried: int, total: int):
                self.crack_progress.emit(tried, total)

            for i, zp in enumerate(zips):
                self.crack_file.emit(zp.name)
                password = get_password(zp, cache_file=cache_file)
                if password is None:
                    password = extractor.crack_password(zp, progress_callback=on_progress)
                    if password is None:
                        self.error.emit(f"无法破解: {zp.name}")
                        return
                    set_password(zp, password, cache_file=cache_file)
                else:
                    self.crack_progress.emit(1, 1)
                extractor.extract_files(zp, password, extract_to)

            self.crack_progress.emit(100, 100)
            self.step_message.emit("解压完成，开始分析...")

            def step_cb(msg: str):
                self.step_message.emit(msg)

            if getattr(sys, "frozen", False):
                out_dir = Path(os.environ.get("APPDATA", ".")) / "BillAnalysis" / "output"
            else:
                out_dir = REPO_ROOT / "output"
            out_dir.mkdir(parents=True, exist_ok=True)
            report_path = _run_analysis_from_path(
                str(extract_to),
                output_dir=str(out_dir),
                step_callback=step_cb,
            )
            self.report_ready.emit(report_path)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("账单分析 - ZIP 破解与报告生成")
        self.setMinimumSize(640, 520)
        self.resize(720, 560)

        central = QWidget()
        self.setCentralWidget(central)
        self.setStyleSheet(APP_STYLESHEET)
        layout = QVBoxLayout(central)

        # 选择目录
        dir_group = QGroupBox("ZIP 目录")
        dir_layout = QHBoxLayout(dir_group)
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText("选择包含加密 ZIP 的文件夹...")
        dir_layout.addWidget(self.dir_edit)
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self._on_browse)
        dir_layout.addWidget(browse_btn)
        layout.addWidget(dir_group)

        # 破解进度
        progress_group = QGroupBox("破解进度")
        progress_layout = QVBoxLayout(progress_group)
        self.crack_file_label = QLabel("当前文件: -")
        self.crack_file_label.setStyleSheet(f"color: {_TEXT_MUTED}; font-size: 13px;")
        progress_layout.addWidget(self.crack_file_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        progress_layout.addWidget(self.progress_bar)
        layout.addWidget(progress_group)

        # 分析日志
        log_group = QGroupBox("分析步骤")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Microsoft YaHei UI", 9))
        self.log_text.setMaximumHeight(180)
        log_layout.addWidget(self.log_text)
        layout.addWidget(log_group)

        # 按钮行
        btn_layout = QHBoxLayout()
        self.start_btn = QPushButton("开始破解并分析")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.clicked.connect(self._on_start)
        btn_layout.addWidget(self.start_btn)

        self.open_report_btn = QPushButton("打开报告")
        self.open_report_btn.setObjectName("openReportBtn")
        self.open_report_btn.setEnabled(False)
        self.open_report_btn.clicked.connect(self._on_open_report)
        btn_layout.addWidget(self.open_report_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self._report_path = ""

    def _on_browse(self):
        path = QFileDialog.getExistingDirectory(self, "选择包含 ZIP 的目录")
        if path:
            self.dir_edit.setText(path)

    def _on_start(self):
        zip_dir = self.dir_edit.text().strip()
        if not zip_dir:
            QMessageBox.warning(self, "提示", "请先选择包含加密 ZIP 的目录")
            return
        self.log_text.clear()
        self.progress_bar.setValue(0)
        self.crack_file_label.setText("当前文件: -")
        self.open_report_btn.setEnabled(False)
        self._report_path = ""
        self.start_btn.setEnabled(False)

        self.worker = Worker(zip_dir)
        self.worker.crack_progress.connect(self._on_crack_progress)
        self.worker.crack_file.connect(self._on_crack_file)
        self.worker.step_message.connect(self._on_step)
        self.worker.report_ready.connect(self._on_report_ready)
        self.worker.error.connect(self._on_error)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    def _on_crack_progress(self, tried: int, total: int):
        if total <= 0:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
            return
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(tried)

    def _on_crack_file(self, name: str):
        self.crack_file_label.setText(f"当前文件: {name}")

    def _on_step(self, msg: str):
        self.log_text.append(msg)

    def _on_report_ready(self, path: str):
        self._report_path = path
        self.open_report_btn.setEnabled(True)
        self.log_text.append(f"\n报告已生成: {path}")
        # 完成后自动在浏览器中打开报告
        if path and os.path.isfile(path):
            abs_path = os.path.abspath(path)
            if os.name == "nt":
                file_url = f"file:///{abs_path.replace(os.sep, '/')}"
            else:
                file_url = f"file://{abs_path}"
            webbrowser.open(file_url)

    def _on_error(self, msg: str):
        QMessageBox.critical(self, "错误", msg)
        self.start_btn.setEnabled(True)

    def _on_worker_finished(self):
        self.start_btn.setEnabled(True)

    def _on_open_report(self):
        if not self._report_path or not os.path.isfile(self._report_path):
            QMessageBox.warning(self, "提示", "报告路径无效")
            return
        abs_path = os.path.abspath(self._report_path)
        if os.name == "nt":
            file_url = f"file:///{abs_path.replace(os.sep, '/')}"
        else:
            file_url = f"file://{abs_path}"
        webbrowser.open(file_url)


def _set_light_palette(app: QApplication):
    """强制使用浅色调色板，避免系统深色主题导致白字白底。"""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(245, 245, 245))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(26, 26, 26))
    palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Text, QColor(26, 26, 26))
    palette.setColor(QPalette.ColorRole.Button, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(26, 26, 26))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(136, 136, 136))
    app.setPalette(palette)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    _set_light_palette(app)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
