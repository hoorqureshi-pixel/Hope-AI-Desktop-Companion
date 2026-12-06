from __future__ import annotations
import json, os, subprocess, sys, time, threading, wave, io
from pathlib import Path

import httpx
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QSize
from PySide6.QtGui import QPixmap, QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QTextEdit, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QSlider, QCheckBox, QScrollArea, QFrame,
    QMessageBox, QSystemTrayIcon, QMenu
)

ROOT = Path(__file__).resolve().parent
OLLAMA = "http://127.0.0.1:11434"
TTS = "http://127.0.0.1:8765"
MODEL = os.environ.get("HOPE_CHAT_MODEL", "qwen2.5:3b")
SETTINGS = QSettings("HopeDesktop", "Hope")
CAT_IMAGE = ROOT / "assets" / "hope.png"
VOICE_REF = ROOT / "hope_voice_reference.wav"

SYSTEM_PROMPT = """You are Hope, the user's desktop cat companion and helpful AI assistant. Answer the user's latest message directly and accurately. Do not give generic welcome text when they asked a question. Do not invent facts; say when unsure. Be warm, natural, lightly playful when appropriate, but not excessively cute. For simple chat, keep it brief. For technical or study questions, give a useful complete answer with clear steps. Use conversational English unless the user writes in another language. Do not claim to see the screen, hear the user, or perform computer actions unless the app explicitly provides that input. Never repeat a canned greeting instead of answering."""


def settings_bool(key: str, default=True) -> bool:
    v = SETTINGS.value(key, default)
    if isinstance(v, bool): return v
    return str(v).lower() in ("1", "true", "yes", "on")


class SendLineEdit(QLineEdit):
    """Single-line message input: Enter sends reliably."""
    sendRequested = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.sendRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ChatWorker(QThread):
    piece = Signal(str)
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.history = history

    def run(self):
        try:
            payload = {"model": MODEL, "stream": True,
                       "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + self.history,
                       "options": {"temperature": 0.35, "top_p": 0.9, "num_predict": 650, "repeat_penalty": 1.08}}
            out = []
            with httpx.stream("POST", OLLAMA + "/api/chat", json=payload,
                              timeout=httpx.Timeout(180, connect=5)) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line: continue
                    item = json.loads(line)
                    piece = item.get("message", {}).get("content", "")
                    if piece:
                        out.append(piece)
                        self.piece.emit(piece)
                    if item.get("done"): break
            answer = "".join(out).strip()
            if not answer: raise RuntimeError("The model returned an empty reply.")
            self.completed.emit(answer)
        except Exception as e:
            msg = str(e)
            if "ConnectError" in type(e).__name__ or "Connection refused" in msg:
                msg = "I can't reach Ollama. Please make sure Ollama is installed and running, then try again."
            self.failed.emit(msg)


class VoiceService:
    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()

    def start(self):
        with self.lock:
            if self.proc and self.proc.poll() is None: return True
            py = ROOT / ".voice-env" / "Scripts" / "python.exe"
            if not py.exists():
                return False
            if not VOICE_REF.exists(): return False
            log_path = ROOT / "hope_voice.log"
            log = open(log_path, "a", encoding="utf-8")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self.proc = subprocess.Popen([str(py), str(ROOT / "voice_service.py")], cwd=str(ROOT),
                                        stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
            return True

    def wait_ready(self, timeout=600):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc and self.proc.poll() is not None:
                return False
            try:
                r = httpx.get(TTS + "/health", timeout=2)
                if r.status_code == 200: return True
            except Exception: pass
            time.sleep(1)
        return False

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


VOICE_SERVICE = VoiceService()


class SpeakWorker(QThread):
    status = Signal(str)
    finished_speaking = Signal(bool, str)

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.text = text[:2400]

    def run(self):
        try:
            self.status.emit("Starting voice engine… first start may take a while")
            if not VOICE_SERVICE.start():
                raise RuntimeError("Voice setup isn't installed yet. Run INSTALL_VOICE.bat once.")
            if not VOICE_SERVICE.wait_ready():
                raise RuntimeError("Voice engine did not start. Open hope_voice.log for the error.")
            import sounddevice as sd
            import soundfile as sf
            self.status.emit("Generating voice · Hope will speak as audio arrives…")
            received_audio = False
            buffer = bytearray()
            expected_wav = None
            chunk_number = 0
            stream_finished = False

            # The service sends each synthesized WAV as soon as it is ready.
            # This avoids waiting for the entire reply to be synthesized first.
            with httpx.stream(
                "POST", TTS + "/speak_stream", json={"text": self.text},
                timeout=httpx.Timeout(360, connect=10)
            ) as response:
                response.raise_for_status()
                for packet in response.iter_bytes():
                    if not packet:
                        continue
                    buffer.extend(packet)
                    while True:
                        if expected_wav is None:
                            if len(buffer) < 4:
                                break
                            expected_wav = int.from_bytes(buffer[:4], "big")
                            del buffer[:4]
                            if expected_wav == 0:
                                stream_finished = True
                                break
                        if len(buffer) < expected_wav:
                            break
                        wav_bytes = bytes(buffer[:expected_wav])
                        del buffer[:expected_wav]
                        expected_wav = None
                        chunk_number += 1
                        data, sample_rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
                        received_audio = True
                        self.status.emit(f"Speaking · chunk {chunk_number}")
                        # Slightly faster playback (12%); this is playback-rate
                        # adjustment, not an extra expensive audio-processing step.
                        sd.play(data, int(sample_rate * 1.12), blocking=True)
                    if stream_finished:
                        break

            if not received_audio:
                raise RuntimeError("Voice service returned no audio. Check hope_voice.log.")
            self.finished_speaking.emit(True, "Reply complete · voice finished")
        except Exception as e:
            self.finished_speaking.emit(False, str(e))


class MicWorker(QThread):
    status = Signal(str)
    recognized = Signal(str)
    failed = Signal(str)

    def run(self):
        try:
            import sounddevice as sd
            import numpy as np
            self.status.emit("Listening for up to 8 seconds…")
            rate = 16000
            recording = sd.rec(int(rate * 8), samplerate=rate, channels=1, dtype="int16", blocking=True)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(recording.tobytes())
            if not VOICE_SERVICE.start(): raise RuntimeError("Run INSTALL_VOICE.bat to enable microphone input.")
            if not VOICE_SERVICE.wait_ready(): raise RuntimeError("Voice engine did not start; see hope_voice.log.")
            self.status.emit("Transcribing locally…")
            r = httpx.post(TTS + "/transcribe", content=buf.getvalue(), headers={"Content-Type":"audio/wav"}, timeout=300)
            r.raise_for_status()
            text = r.json().get("text", "").strip()
            if text: self.recognized.emit(text)
            else: self.failed.emit("I didn't catch anything. Try speaking a little closer to the mic.")
        except Exception as e:
            self.failed.emit(str(e))


class ChatBubble(QFrame):
    def __init__(self, who, text="", parent=None):
        super().__init__(parent)
        self.who = who
        self.setObjectName("bubble_user" if who == "You" else "bubble_hope")
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label.setTextFormat(Qt.PlainText)
        self.label.setText(text)
        self.label.setFont(QFont("Segoe UI", 10))
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 10, 14, 10); lay.addWidget(self.label)
        self.setMaximumWidth(620)

    def append(self, text):
        self.label.setText(self.label.text() + text)


class HopeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hope ♡")
        self.resize(930, 700)
        self.setMinimumSize(720, 560)
        self.history = []
        self.chat_worker = None
        self.speak_worker = None
        self.mic_worker = None
        self.voice_enabled = settings_bool("voice_enabled", (ROOT / ".voice-env" / "Scripts" / "python.exe").exists())
        self.current_reply = ""
        self._build_ui()
        self._apply_size(int(SETTINGS.value("cat_size", 220)))
        self._add_bubble("Hope", "Hey! I'm Hope. Ask me anything, or press the mic to talk. ♡")
        self.status("Checking local AI…")
        self.check_ollama()

    def _build_ui(self):
        central = QWidget(); self.setCentralWidget(central)
        root = QHBoxLayout(central); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(14)
        side = QFrame(); side.setObjectName("side_panel"); side.setFixedWidth(250)
        sl = QVBoxLayout(side); sl.setContentsMargins(12, 16, 12, 16); sl.setSpacing(10)
        title = QLabel("Hope ♡"); title.setObjectName("title"); title.setAlignment(Qt.AlignCenter); sl.addWidget(title)
        self.cat = QLabel(); self.cat.setAlignment(Qt.AlignCenter); self.cat.setMinimumHeight(210)
        if CAT_IMAGE.exists():
            pix = QPixmap(str(CAT_IMAGE)); self.cat.setPixmap(pix.scaled(220, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else: self.cat.setText("♡")
        sl.addWidget(self.cat, 1)
        sl.addWidget(QLabel("Kitty size"))
        self.size_slider = QSlider(Qt.Horizontal); self.size_slider.setRange(140, 330)
        self.size_slider.setValue(int(SETTINGS.value("cat_size", 220)))
        self.size_slider.valueChanged.connect(self._apply_size); sl.addWidget(self.size_slider)
        self.voice_check = QCheckBox("Speak replies in Hope's voice")
        self.voice_check.setChecked(self.voice_enabled); self.voice_check.toggled.connect(self.set_voice); sl.addWidget(self.voice_check)
        note = QLabel("Chat runs locally with Ollama. Voice is optional and runs locally after setup.")
        note.setWordWrap(True); note.setObjectName("small_note"); sl.addWidget(note)
        root.addWidget(side)

        main = QFrame(); main.setObjectName("chat_panel"); ml = QVBoxLayout(main); ml.setContentsMargins(16, 16, 16, 14); ml.setSpacing(10)
        header = QHBoxLayout(); self.heading = QLabel("Your little desktop companion"); self.heading.setObjectName("subtitle")
        self.status_label = QLabel("Ready"); self.status_label.setObjectName("status")
        header.addWidget(self.heading); header.addStretch(); header.addWidget(self.status_label); ml.addLayout(header)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.NoFrame)
        self.messages_host = QWidget(); self.messages_layout = QVBoxLayout(self.messages_host)
        self.messages_layout.setContentsMargins(6, 6, 6, 6); self.messages_layout.setSpacing(12); self.messages_layout.addStretch()
        self.scroll.setWidget(self.messages_host); ml.addWidget(self.scroll, 1)
        inputrow = QHBoxLayout(); self.input = SendLineEdit(); self.input.setPlaceholderText("Message Hope…")
        self.input.sendRequested.connect(self.send_message)
        self.mic_btn = QPushButton("🎙"); self.mic_btn.setToolTip("Record up to 8 seconds")
        self.mic_btn.setFixedWidth(48); self.mic_btn.clicked.connect(self.start_mic)
        self.send_btn = QPushButton("Send"); self.send_btn.setObjectName("send_btn"); self.send_btn.clicked.connect(self.send_message)
        inputrow.addWidget(self.input, 1); inputrow.addWidget(self.mic_btn); inputrow.addWidget(self.send_btn); ml.addLayout(inputrow)
        ml.addWidget(QLabel("Tip: local model must be running in Ollama. First model download needs internet."), 0)
        root.addWidget(main, 1)
        self.setStyleSheet("""
        QMainWindow { background:#fff7fa; }
        #side_panel, #chat_panel { background:#fff; border:1px solid #f4c8d9; border-radius:18px; }
        #title { color:#9b6382; font-size:27px; font-weight:700; }
        #subtitle { color:#98627e; font-size:14px; }
        #status { color:#a16f89; font-size:11px; }
        #small_note { color:#987f8d; font-size:11px; }
        QLabel { color:#544650; }
        QLineEdit { border:1px solid #f0bfd2; border-radius:16px; padding:12px; background:#fffafd; color:#453640; font-size:13px; }
        QPushButton { border:1px solid #edbfd1; border-radius:14px; padding:10px 16px; background:#fff1f7; color:#8f5d78; font-weight:600; }
        QPushButton:hover { background:#f8dce9; }
        #send_btn { background:#d96d9e; color:white; border:none; }
        #bubble_user { background:#fff0f6; border:1px solid #f2cada; border-radius:15px; }
        #bubble_hope { background:#f4c0d5; border:1px solid #efb2cd; border-radius:15px; }
        QCheckBox { color:#72566a; }
        QSlider::groove:horizontal { height:5px; background:#f4d7e4; border-radius:2px; }
        QSlider::handle:horizontal { background:#d96d9e; width:14px; margin:-5px 0; border-radius:7px; }
        QScrollArea { background:transparent; }
        """)

    def _apply_size(self, value):
        SETTINGS.setValue("cat_size", int(value))
        if hasattr(self, "cat") and CAT_IMAGE.exists():
            pix = QPixmap(str(CAT_IMAGE))
            self.cat.setPixmap(pix.scaled(value, int(value * 1.12), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def set_voice(self, enabled):
        self.voice_enabled = bool(enabled); SETTINGS.setValue("voice_enabled", self.voice_enabled)
        self.status("Voice replies on" if enabled else "Voice replies off")

    def status(self, text):
        self.status_label.setText(text)

    def _add_bubble(self, who, text=""):
        bubble = ChatBubble(who, text)
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0)
        if who == "You": h.addStretch(); h.addWidget(bubble)
        else: h.addWidget(bubble); h.addStretch()
        self.messages_layout.insertWidget(self.messages_layout.count()-1, row)
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())
        return bubble

    def check_ollama(self):
        try:
            r = httpx.get(OLLAMA + "/api/tags", timeout=3); r.raise_for_status()
            names = [x.get("name", "") for x in r.json().get("models", [])]
            if not any(n == MODEL or n.startswith(MODEL + ":") for n in names):
                self.status(f"Model missing: run SETUP_OLLAMA.bat")
            else: self.status("Ready · local AI")
        except Exception:
            self.status("Ollama not running · run SETUP_OLLAMA.bat")

    def send_message(self):
        text = self.input.text().strip()
        if not text or (self.chat_worker and self.chat_worker.isRunning()): return
        self.input.clear(); self._add_bubble("You", text)
        self.history.append({"role": "user", "content": text})
        # Keep context bounded, retaining system separately.
        if len(self.history) > 18: self.history = self.history[-18:]
        self.send_btn.setEnabled(False); self.input.setEnabled(False); self.status("Thinking…")
        self.reply_bubble = self._add_bubble("Hope", "")
        self.chat_worker = ChatWorker(list(self.history), self)
        self.chat_worker.piece.connect(self.reply_bubble.append)
        self.chat_worker.completed.connect(self.chat_completed)
        self.chat_worker.failed.connect(self.chat_failed)
        self.chat_worker.start()

    def chat_completed(self, answer):
        self.history.append({"role": "assistant", "content": answer})
        self.current_reply = answer
        self.send_btn.setEnabled(True); self.input.setEnabled(True); self.input.setFocus()
        if self.voice_enabled:
            self.start_speech(answer)
        else: self.status("Reply complete · voice off")

    def chat_failed(self, error):
        self.reply_bubble.label.setText("I couldn't finish that reply. " + error)
        self.send_btn.setEnabled(True); self.input.setEnabled(True); self.status("Chat error")

    def start_speech(self, text):
        if self.speak_worker and self.speak_worker.isRunning():
            self.status("Text reply ready · voice still busy")
            return
        self.speak_worker = SpeakWorker(text, self)
        self.speak_worker.status.connect(self.status)
        self.speak_worker.finished_speaking.connect(self.speech_finished)
        self.speak_worker.start()

    def speech_finished(self, ok, message):
        self.status(message if ok else "Text ready · voice unavailable")
        if not ok:
            self._add_bubble("Hope", "(I couldn't speak this reply: " + message + ")")

    def start_mic(self):
        if self.mic_worker and self.mic_worker.isRunning(): return
        self.mic_btn.setEnabled(False); self.status("Microphone starting…")
        self.mic_worker = MicWorker(self)
        self.mic_worker.status.connect(self.status)
        self.mic_worker.recognized.connect(self.mic_recognized)
        self.mic_worker.failed.connect(self.mic_failed)
        self.mic_worker.finished.connect(lambda: self.mic_btn.setEnabled(True))
        self.mic_worker.start()

    def mic_recognized(self, text):
        self.input.setText(text); self.status("Heard you · press Send")

    def mic_failed(self, message):
        self.status("Mic unavailable")
        self._add_bubble("Hope", "I couldn't hear that clearly. " + message)

    def closeEvent(self, event):
        try:
            import sounddevice as sd
            sd.stop()
        except Exception: pass
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Hope")
    win = HopeWindow(); win.show()
    sys.exit(app.exec())

if __name__ == "__main__": main()
