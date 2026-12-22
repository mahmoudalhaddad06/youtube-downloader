import ctypes
import os
import re
import shutil
import sys
from pathlib import Path

import yt_dlp
from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

AUDIO_FORMATS = ["MP3", "M4A", "WAV", "OPUS", "FLAC"]
AUDIO_QUALITIES = [
    ("\u200e320 kbps", "320"),
    ("\u200e192 kbps", "192"),
    ("\u200e128 kbps", "128"),
]

VIDEO_FORMATS = ["MP4", "MKV", "WEBM"]
VIDEO_QUALITIES = [
    ("أفضل جودة", None),
    ("1080p", 1080),
    ("720p", 720),
    ("480p", 480),
    ("360p", 360),
]

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

STYLESHEET = """
QMainWindow, QWidget#root {
    background-color: #0E0F12;
    color: #F3F4F6;
    font-family: "Segoe UI", "Tahoma", sans-serif;
}

QLabel {
    color: #F3F4F6;
    background: transparent;
}

QLabel#title {
    font-size: 19px;
    font-weight: 600;
    color: #F9FAFB;
}

QLabel#fieldLabel {
    font-size: 12px;
    font-weight: 500;
    color: #8B92A0;
}

QLabel#infoLabel {
    font-size: 12px;
    color: #9CA3AF;
}

QLabel#statusLabel {
    font-size: 12px;
    color: #8B92A0;
}

QLineEdit {
    background-color: #16181D;
    color: #F3F4F6;
    border: 1px solid #262932;
    border-radius: 8px;
    padding: 0 12px;
    font-size: 13px;
    selection-background-color: #374151;
}

QLineEdit:focus {
    border: 1px solid #4B5563;
}

QLineEdit:read-only {
    color: #9CA3AF;
}

QPushButton {
    background-color: #16181D;
    color: #E5E7EB;
    border: 1px solid #262932;
    border-radius: 8px;
    padding: 0 14px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1E2128;
    border-color: #323642;
}

QPushButton:pressed {
    background-color: #13151A;
}

QPushButton:disabled {
    color: #525866;
    border-color: #1C1E26;
}

QPushButton#primaryBtn {
    background-color: #F3F4F6;
    color: #0E0F12;
    border: none;
    font-size: 14px;
    font-weight: 600;
}

QPushButton#primaryBtn:hover {
    background-color: #FFFFFF;
}

QPushButton#primaryBtn:disabled {
    background-color: #262932;
    color: #6B7280;
}

QPushButton#cancelBtn {
    background-color: #16181D;
    color: #F87171;
    border: 1px solid #2D2226;
}

QPushButton#cancelBtn:hover {
    background-color: #24171A;
    border-color: #7F1D1D;
}

QWidget#segContainer {
    background-color: #16181D;
    border: 1px solid #262932;
    border-radius: 9px;
}

QPushButton#segBtn {
    background-color: transparent;
    color: #8B92A0;
    border: none;
    border-radius: 7px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#segBtn:hover {
    color: #E5E7EB;
}

QPushButton#segBtn:checked {
    background-color: #262932;
    color: #F9FAFB;
    font-weight: 600;
}

QComboBox {
    background-color: #16181D;
    color: #F3F4F6;
    border: 1px solid #262932;
    border-radius: 8px;
    padding: 0 12px;
    font-size: 13px;
}

QComboBox:hover {
    border-color: #323642;
}

QComboBox:disabled {
    color: #525866;
    background-color: #121418;
}

QComboBox::drop-down {
    border: none;
    width: 26px;
}

QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #8B92A0;
    margin-left: 8px;
}

QComboBox QAbstractItemView {
    background-color: #16181D;
    color: #F3F4F6;
    border: 1px solid #262932;
    selection-background-color: #262932;
    selection-color: #FFFFFF;
    outline: 0;
}

QCheckBox {
    color: #9CA3AF;
    font-size: 12px;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #323642;
    background-color: #16181D;
}

QCheckBox::indicator:checked {
    background-color: #F3F4F6;
    border-color: #F3F4F6;
}

QProgressBar {
    background-color: #1B1E24;
    border: none;
    border-radius: 2px;
}

QProgressBar::chunk {
    background-color: #F3F4F6;
    border-radius: 2px;
}
"""


def find_ffmpeg_location() -> str | None:
    """Locate bundled ffmpeg.exe (PyInstaller _MEIPASS / exe dir) or system PATH."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "ffmpeg.exe")
        candidates.append(Path(sys.executable).parent / "ffmpeg.exe")
    else:
        candidates.append(Path(__file__).parent / "ffmpeg.exe")

    for path in candidates:
        if path.is_file():
            return str(path.parent)

    which_ffmpeg = shutil.which("ffmpeg")
    if which_ffmpeg:
        return str(Path(which_ffmpeg).parent)
    return None


def enable_windows_dark_titlebar(hwnd: int) -> None:
    if sys.platform != "win32":
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


class DownloadCancelled(Exception):
    pass


class InspectWorker(QObject):
    finished = Signal(bool, str)

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url

    def run(self) -> None:
        try:
            opts = {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "skip_download": True,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                data = ydl.extract_info(self.url, download=False)
            if data:
                title = data.get("title", "فيديو غير معروف")
                duration = data.get("duration")
                dur_str = ""
                if isinstance(duration, (int, float)):
                    mins, secs = divmod(int(duration), 60)
                    hrs, mins = divmod(mins, 60)
                    dur_str = f" · {hrs}:{mins:02d}:{secs:02d}" if hrs else f" · {mins}:{secs:02d}"
                short_title = title if len(title) <= 58 else title[:55] + "..."
                self.finished.emit(True, f"{short_title}{dur_str}")
            else:
                self.finished.emit(False, "تعذر قراءة معلومات الرابط")
        except Exception:
            self.finished.emit(False, "تعذر فحص الرابط")


class DownloadWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(bool, bool, str)  # success, cancelled, message

    def __init__(self, url: str, ydl_opts: dict) -> None:
        super().__init__()
        self.url = url
        self.ydl_opts = ydl_opts
        self.cancel_requested = False

    def cancel(self) -> None:
        self.cancel_requested = True

    def _progress_hook(self, d: dict) -> None:
        if self.cancel_requested:
            raise DownloadCancelled()

        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            pct = int((downloaded / total) * 100) if total > 0 else 0

            pct_str = ANSI_RE.sub("", d.get("_percent_str", f"{pct}%")).strip()
            speed_str = ANSI_RE.sub("", d.get("_speed_str", "")).strip()
            eta_str = ANSI_RE.sub("", d.get("_eta_str", "")).strip()

            parts = [pct_str]
            if speed_str and speed_str != "Unknown B/s":
                parts.append(speed_str)
            if eta_str and eta_str != "Unknown":
                parts.append(f"متبقي {eta_str}")
            self.progress.emit(pct, "  ·  ".join(parts))
        elif status == "finished":
            self.progress.emit(98, "جاري التحويل...")

    def _postprocessor_hook(self, d: dict) -> None:
        if self.cancel_requested:
            raise DownloadCancelled()
        if d.get("status") == "started":
            self.progress.emit(98, "جاري المعالجة...")

    def run(self) -> None:
        try:
            opts = dict(self.ydl_opts)
            opts["progress_hooks"] = [self._progress_hook]
            opts["postprocessor_hooks"] = [self._postprocessor_hook]
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])
            self.finished.emit(True, False, "تم التحميل بنجاح")
        except DownloadCancelled:
            self.finished.emit(False, True, "تم إلغاء التحميل")
        except Exception as exc:
            msg = ANSI_RE.sub("", str(exc)).replace("ERROR:", "").strip()
            if len(msg) > 90:
                msg = msg[:87] + "..."
            self.finished.emit(False, False, msg or "فشل التحميل، تحقق من الرابط")


class YouTubeDownloaderWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("محمّل يوتيوب")
        self.setFixedWidth(540)

        self.default_dir = str(Path.home() / "Downloads" / "YouTube")
        Path(self.default_dir).mkdir(parents=True, exist_ok=True)

        self._inspect_thread: QThread | None = None
        self._inspect_worker: InspectWorker | None = None
        self._dl_thread: QThread | None = None
        self._dl_worker: DownloadWorker | None = None

        self._build_ui()
        self._on_mode_changed()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        enable_windows_dark_titlebar(int(self.winId()))

    def _build_ui(self) -> None:
        root = QWidget(objectName="root")
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        title = QLabel("محمّل يوتيوب", objectName="title")
        layout.addWidget(title)

        url_group = QVBoxLayout()
        url_group.setSpacing(8)
        url_group.addWidget(QLabel("الرابط", objectName="fieldLabel"))

        url_row = QHBoxLayout()
        url_row.setSpacing(8)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url_input.setFixedHeight(38)
        self.url_input.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.url_input.setAlignment(Qt.AlignmentFlag.AlignLeft)
        url_row.addWidget(self.url_input, 1)

        self.paste_btn = QPushButton("لصق")
        self.paste_btn.setFixedHeight(38)
        self.paste_btn.clicked.connect(self._paste_url)
        url_row.addWidget(self.paste_btn)

        self.inspect_btn = QPushButton("فحص")
        self.inspect_btn.setFixedHeight(38)
        self.inspect_btn.clicked.connect(self._inspect_url)
        url_row.addWidget(self.inspect_btn)

        url_group.addLayout(url_row)

        self.info_label = QLabel("", objectName="infoLabel")
        self.info_label.setVisible(False)
        self.info_label.setWordWrap(True)
        url_group.addWidget(self.info_label)

        layout.addLayout(url_group)

        seg_container = QWidget(objectName="segContainer")
        seg_container.setFixedHeight(40)
        seg_layout = QHBoxLayout(seg_container)
        seg_layout.setContentsMargins(4, 4, 4, 4)
        seg_layout.setSpacing(4)

        self.audio_tab = QPushButton("صوت", objectName="segBtn")
        self.audio_tab.setCheckable(True)
        self.audio_tab.setChecked(True)
        self.audio_tab.setFixedHeight(30)

        self.video_tab = QPushButton("فيديو", objectName="segBtn")
        self.video_tab.setCheckable(True)
        self.video_tab.setFixedHeight(30)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.audio_tab, 0)
        self.mode_group.addButton(self.video_tab, 1)
        self.mode_group.idToggled.connect(lambda _id, checked: checked and self._on_mode_changed())

        seg_layout.addWidget(self.audio_tab)
        seg_layout.addWidget(self.video_tab)
        layout.addWidget(seg_container)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)

        fmt_col = QVBoxLayout()
        fmt_col.setSpacing(6)
        fmt_col.addWidget(QLabel("الصيغة", objectName="fieldLabel"))
        self.format_combo = QComboBox()
        self.format_combo.setFixedHeight(38)
        self.format_combo.currentTextChanged.connect(self._on_format_changed)
        fmt_col.addWidget(self.format_combo)

        qual_col = QVBoxLayout()
        qual_col.setSpacing(6)
        qual_col.addWidget(QLabel("الجودة", objectName="fieldLabel"))
        self.quality_combo = QComboBox()
        self.quality_combo.setFixedHeight(38)
        qual_col.addWidget(self.quality_combo)

        opts_row.addLayout(fmt_col, 1)
        opts_row.addLayout(qual_col, 1)
        layout.addLayout(opts_row)

        self.playlist_chk = QCheckBox("تحميل قائمة التشغيل كاملة إذا كان الرابط Playlist")
        layout.addWidget(self.playlist_chk)

        dir_group = QVBoxLayout()
        dir_group.setSpacing(6)
        dir_group.addWidget(QLabel("مجلد الحفظ", objectName="fieldLabel"))

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)

        self.dir_input = QLineEdit(self.default_dir)
        self.dir_input.setReadOnly(True)
        self.dir_input.setFixedHeight(36)
        self.dir_input.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.dir_input.setAlignment(Qt.AlignmentFlag.AlignLeft)
        dir_row.addWidget(self.dir_input, 1)

        self.browse_btn = QPushButton("تغيير")
        self.browse_btn.setFixedHeight(36)
        self.browse_btn.clicked.connect(self._browse_folder)
        dir_row.addWidget(self.browse_btn)

        self.open_btn = QPushButton("فتح")
        self.open_btn.setFixedHeight(36)
        self.open_btn.clicked.connect(self._open_folder)
        dir_row.addWidget(self.open_btn)

        dir_group.addLayout(dir_row)
        layout.addLayout(dir_group)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.download_btn = QPushButton("تحميل", objectName="primaryBtn")
        self.download_btn.setFixedHeight(42)
        self.download_btn.clicked.connect(self._start_download)
        action_row.addWidget(self.download_btn, 1)

        self.cancel_btn = QPushButton("إلغاء", objectName="cancelBtn")
        self.cancel_btn.setFixedHeight(42)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_download)
        action_row.addWidget(self.cancel_btn)

        layout.addLayout(action_row)

        prog_group = QVBoxLayout()
        prog_group.setSpacing(6)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        prog_group.addWidget(self.progress_bar)

        self.status_label = QLabel("جاهز", objectName="statusLabel")
        prog_group.addWidget(self.status_label)

        layout.addLayout(prog_group)
        self.adjustSize()
        self.setFixedHeight(self.sizeHint().height())

    def _is_audio_mode(self) -> bool:
        return self.audio_tab.isChecked()

    def _on_mode_changed(self) -> None:
        self.format_combo.blockSignals(True)
        self.format_combo.clear()
        self.quality_combo.clear()

        if self._is_audio_mode():
            self.format_combo.addItems(AUDIO_FORMATS)
            for label, code in AUDIO_QUALITIES:
                self.quality_combo.addItem(label, code)
            self.quality_combo.setEnabled(True)
        else:
            self.format_combo.addItems(VIDEO_FORMATS)
            for label, height in VIDEO_QUALITIES:
                self.quality_combo.addItem(label, height)
            self.quality_combo.setCurrentIndex(1)
            self.quality_combo.setEnabled(True)

        self.format_combo.blockSignals(False)
        self._on_format_changed(self.format_combo.currentText())

    def _on_format_changed(self, fmt: str) -> None:
        if self._is_audio_mode():
            self.quality_combo.setEnabled(fmt not in ("WAV", "FLAC"))
        else:
            self.quality_combo.setEnabled(True)

    def _paste_url(self) -> None:
        text = QApplication.clipboard().text().strip()
        if text:
            self.url_input.setText(text)
            self.info_label.setVisible(False)

    def _browse_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "اختر مجلد الحفظ", self.dir_input.text())
        if chosen:
            self.dir_input.setText(chosen)

    def _open_folder(self) -> None:
        folder = self.dir_input.text()
        Path(folder).mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    def _inspect_url(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self._set_status("الرجاء إدخال رابط أولاً", "#F59E0B")
            return

        self.inspect_btn.setEnabled(False)
        self.info_label.setText("جاري الفحص...")
        self.info_label.setVisible(True)

        self._inspect_thread = QThread()
        self._inspect_worker = InspectWorker(url)
        self._inspect_worker.moveToThread(self._inspect_thread)
        self._inspect_thread.started.connect(self._inspect_worker.run)
        self._inspect_worker.finished.connect(self._on_inspect_done)
        self._inspect_worker.finished.connect(self._inspect_thread.quit)
        self._inspect_thread.start()

    def _on_inspect_done(self, ok: bool, msg: str) -> None:
        self.inspect_btn.setEnabled(True)
        self.info_label.setText(msg)
        self.info_label.setStyleSheet("color: #9CA3AF;" if ok else "color: #F87171;")

    def _start_download(self) -> None:
        url = self.url_input.text().strip()
        if not url:
            self._set_status("الرجاء إدخال رابط أولاً", "#F59E0B")
            return

        out_dir = self.dir_input.text().strip()
        Path(out_dir).mkdir(parents=True, exist_ok=True)

        ydl_opts: dict = {
            "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
            "noplaylist": not self.playlist_chk.isChecked(),
            "quiet": True,
            "no_warnings": True,
        }

        ffmpeg_dir = find_ffmpeg_location()
        if ffmpeg_dir:
            ydl_opts["ffmpeg_location"] = ffmpeg_dir

        if self._is_audio_mode():
            fmt_code = self.format_combo.currentText().lower()
            qual_code = self.quality_combo.currentData() or "192"
            ydl_opts["format"] = "bestaudio/best"
            pp: dict = {"key": "FFmpegExtractAudio", "preferredcodec": fmt_code}
            if fmt_code not in ("wav", "flac"):
                pp["preferredquality"] = qual_code
            ydl_opts["postprocessors"] = [pp]
        else:
            fmt_code = self.format_combo.currentText().lower()
            height = self.quality_combo.currentData()
            if height is None:
                ydl_opts["format"] = "bestvideo+bestaudio/best"
            else:
                ydl_opts["format"] = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"
            ydl_opts["merge_output_format"] = fmt_code

        self.download_btn.setEnabled(False)
        self.download_btn.setText("جاري التحميل...")
        self.cancel_btn.setVisible(True)
        self.progress_bar.setValue(0)
        self._set_status("جاري الاتصال...", "#8B92A0")

        self._dl_thread = QThread()
        self._dl_worker = DownloadWorker(url, ydl_opts)
        self._dl_worker.moveToThread(self._dl_thread)
        self._dl_thread.started.connect(self._dl_worker.run)
        self._dl_worker.progress.connect(self._on_download_progress)
        self._dl_worker.finished.connect(self._on_download_finished)
        self._dl_worker.finished.connect(self._dl_thread.quit)
        self._dl_thread.start()

    def _cancel_download(self) -> None:
        if self._dl_worker:
            self._dl_worker.cancel()

    def _on_download_progress(self, pct: int, text: str) -> None:
        self.progress_bar.setValue(max(0, min(100, pct)))
        self._set_status(text, "#9CA3AF")

    def _on_download_finished(self, success: bool, cancelled: bool, msg: str) -> None:
        self.download_btn.setEnabled(True)
        self.download_btn.setText("تحميل")
        self.cancel_btn.setVisible(False)
        if success:
            self.progress_bar.setValue(100)
            self._set_status(msg, "#4ADE80")
        elif cancelled:
            self._set_status(msg, "#FBBF24")
        else:
            self._set_status(msg, "#F87171")

    def _set_status(self, text: str, color: str) -> None:
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color}; font-size: 12px;")


def main() -> None:
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLESHEET)

    window = YouTubeDownloaderWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
