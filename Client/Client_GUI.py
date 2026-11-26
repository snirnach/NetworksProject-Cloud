import sys

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QUrl, Qt
from PyQt6.QtGui import QAction, QShortcut, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QSlider,
    QSizePolicy,
    QDoubleSpinBox,

)
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

from Client.Client_logic import Client_logic


class MainWindow(QMainWindow):
    def __init__(self, dns_ip: str | None = None):
        super().__init__()

        # ---- logic ----
        self.logic = Client_logic(dns_ip=dns_ip)

        # ---- browser ----
        self.browser = QWebEngineView()

        s = self.browser.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        s.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)

        # Handle fullscreen requests from JS (requestFullscreen)
        self.browser.page().fullScreenRequested.connect(self.on_fullscreen_request)
        self._was_window_fullscreen_before_video = False
        self._video_fullscreen_active = False
        self._window_state_before_video = "normal"

        # ---- top bar ----
        self.top_bar = QWidget()
        self.top_bar.setFixedHeight(44)
        self.top_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.top_bar.setStyleSheet("""
            QPushButton {
                font-size: 16px;
                padding: 2px 6px;
                min-width: 28px;
                min-height: 24px;
            }
            QComboBox {
                min-height: 28px;
                padding: 2px 8px;
            }
            QLabel {
                font-size: 14px;
            }
        """)

        self.top_layout = QHBoxLayout(self.top_bar)
        self.top_layout.setContentsMargins(4, 2, 4, 2)
        self.top_layout.setSpacing(6)

        # ---- navigation buttons ----
        self.back_button = QPushButton("←")
        self.forward_button = QPushButton("→")
        self.reload_button = QPushButton("⟳")

        self.top_layout.addWidget(self.back_button)
        self.top_layout.addWidget(self.forward_button)
        self.top_layout.addWidget(self.reload_button)

        # ---- protocol selector ----
        self.top_layout.addSpacing(12)
        self.top_layout.addWidget(QLabel("Protocol:"))

        self.protocol_selector = QComboBox()
        self.protocol_selector.addItems(["TCP", "RUDP"])
        self.protocol_selector.setFixedWidth(80)
        self.protocol_selector.currentTextChanged.connect(self.on_protocol_selected)
        self.top_layout.addWidget(self.protocol_selector)

        # ---- loss probability controls ----
        self.top_layout.addSpacing(12)

        # label
        self.loss_label = QLabel("Loss probability: ")
        # input
        self.loss_input = QDoubleSpinBox()
        self.loss_input.setMinimum(0.0)
        self.loss_input.setMaximum(0.5)
        self.loss_input.setSingleStep(0.001)
        self.loss_input.setDecimals(3)
        self.loss_input.setValue(0.010)
        self.loss_input.setFixedWidth(90)
        self.loss_input.valueChanged.connect(self.on_loss_input_changed)

        # slider
        self.loss_slider = QSlider(Qt.Orientation.Horizontal)
        self.loss_slider.setMinimum(0)
        self.loss_slider.setMaximum(500)
        self.loss_slider.setSingleStep(1)
        self.loss_slider.setPageStep(10)
        self.loss_slider.setValue(10)
        self.loss_slider.setFixedWidth(200)
        self.loss_slider.valueChanged.connect(self.on_loss_changed)

        self.top_layout.addWidget(self.loss_label)
        self.top_layout.addWidget(self.loss_input)
        self.top_layout.addWidget(self.loss_slider)

        # accept
        self.accept_btn = QPushButton()
        self.accept_btn.setText("Accept")
        self.accept_btn.pressed.connect(self.set_loss_probability)
        

        self.top_layout.addWidget(self.accept_btn)

        # Spacer to push controls left
        self.top_layout.addStretch()

        # ---- central layout ----
        self.container = QWidget()
        self.main_layout = QVBoxLayout(self.container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.main_layout.addWidget(self.top_bar, 0)
        self.main_layout.addWidget(self.browser, 1)

        self.setCentralWidget(self.container)

        # ---- initial state ----
        self.loss_label.hide()
        self.loss_slider.hide()
        self.loss_input.hide()
        self.accept_btn.hide()

        # ---- browser controls ----
        self.back_button.clicked.connect(self.browser.back)
        self.forward_button.clicked.connect(self.browser.forward)
        self.reload_button.clicked.connect(self.browser.reload)

        self.back_button.setEnabled(False)
        self.forward_button.setEnabled(False)

        self.browser.urlChanged.connect(self.update_nav_buttons)
        self.browser.loadFinished.connect(lambda _: self.update_nav_buttons())

        # ---- optional shortcuts ----
        QShortcut(QKeySequence("Alt+Left"), self, activated=self.browser.back)
        QShortcut(QKeySequence("Alt+Right"), self, activated=self.browser.forward)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self.browser.reload)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_window_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.exit_fullscreen)

        # ---- load proxy home ----
        self.browser.load(QUrl(f"http://{self.logic.proxy_host}:{self.logic.proxy_port}/"))

        self.setWindowTitle("NetworksProject Client GUI")
        self.resize(1200, 800)

    # ---------------- UI helpers ----------------

    def on_protocol_selected(self, text: str):
        self.logic.is_tcp = (text == "TCP")
        show_loss = not self.logic.is_tcp

        self.loss_label.setVisible(show_loss)
        self.loss_slider.setVisible(show_loss)
        self.loss_input.setVisible(show_loss)
        self.accept_btn.setVisible(show_loss)


    def on_loss_changed(self, value: int):
        self.loss_input.blockSignals(True)
        loss_probability = value / 1000
        self.loss_input.setValue(loss_probability)
        self.loss_input.blockSignals(False)

        
    def on_loss_input_changed(self,value: float):
        self.loss_slider.blockSignals(True)
        self.loss_slider.setValue(int(value*1000))
        self.loss_slider.blockSignals(False)

    def set_loss_probability(self):
        self.logic.set_loss_probability(float(self.loss_input.value()))
        


    def update_nav_buttons(self):
        h = self.browser.history()
        self.back_button.setEnabled(h.canGoBack())
        self.forward_button.setEnabled(h.canGoForward())

    def toggle_window_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self._apply_fullscreen_ui(False)
        else:
            self.showFullScreen()
            self._apply_fullscreen_ui(True)

    def exit_fullscreen(self):
        if self._video_fullscreen_active:
            # leave video fullscreen via JS if needed
            self.browser.page().runJavaScript("""
                if (document.fullscreenElement) {
                    document.exitFullscreen();
                }
            """)
            return

        if self.isFullScreen():
            self.showNormal()
            self._apply_fullscreen_ui(False)

    def on_fullscreen_request(self, request):
        request.accept()

        if request.toggleOn():
            if self.isFullScreen():
                self._window_state_before_video = "fullscreen"
            elif self.isMaximized():
                self._window_state_before_video = "maximized"
            else:
                self._window_state_before_video = "normal"

            self._video_fullscreen_active = True

            if not self.isFullScreen():
                self.showFullScreen()

            self._apply_fullscreen_ui(True)

        else:
            self._video_fullscreen_active = False

            if self._window_state_before_video == "fullscreen":
                self.showFullScreen()
                self._apply_fullscreen_ui(True)

            elif self._window_state_before_video == "maximized":
                self.showMaximized()
                self._apply_fullscreen_ui(False)

            else:
                self.showNormal()
                self._apply_fullscreen_ui(False)

    def _apply_fullscreen_ui(self, fullscreen: bool):
        self.top_bar.setVisible(not fullscreen)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NetworksProject Client")
    parser.add_argument("--dns_ip", default="18.156.121.205", help="Cloud DNS Server IP (empty for local DHCP)")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    w = MainWindow(dns_ip=args.dns_ip or None)
    w.show()
    sys.exit(app.exec())