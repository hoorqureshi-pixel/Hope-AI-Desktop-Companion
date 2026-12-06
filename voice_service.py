"""Hope's local Qwen voice service with sentence-by-sentence audio streaming."""

import io
import json
import re
import struct
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import torch
from qwen_tts import Qwen3TTSModel

PROJECT_DIR = Path(__file__).resolve().parent
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
REFERENCE_AUDIO = PROJECT_DIR / "hope_voice_reference.wav"
HOST = "127.0.0.1"
PORT = 8765
ASR_MODEL_ID = "openai/whisper-base"  # Multilingual, relatively light on CPU
ASR_CACHE_DIR = PROJECT_DIR / "models" / "whisper-transformers"

# Transcript used in the successful custom-voice test.
REFERENCE_TEXT = (
    "What should I talk about? Should I talk about two months, "
    "Susie and Fifi? Should I talk about my colleagues? "
    "Should I talk about you? Should I talk about me? "
    "Maybe I will talk about the muscles. "
    "So nowadays, be peace treaty, really avoid, "
    "and I don't have happened to her. "
    "She is awaiting me so bad, and it hurts when "
    "she is awaiting me so much."
)

print("Loading Hope's Qwen custom voice model on CPU...", flush=True)
if not REFERENCE_AUDIO.exists():
    raise FileNotFoundError(f"Missing reference audio: {REFERENCE_AUDIO}")

model = Qwen3TTSModel.from_pretrained(
    MODEL_ID,
    device_map="cpu",
    dtype=torch.float32,
)
print("Hope's voice model loaded. Local service is starting.", flush=True)
generation_lock = threading.Lock()
asr_lock = threading.Lock()
asr_model = None
asr_processor = None


def make_wav_bytes(samples, sample_rate):
    audio = np.asarray(samples, dtype=np.float32).squeeze()
    audio = np.clip(audio, -1.0, 1.0)
    pcm = (audio * 32767.0).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(int(sample_rate))
        wav_file.writeframes(pcm.tobytes())
    return buffer.getvalue()


def split_for_speech(text, max_chars=110):
    """Return one speech chunk per sentence; split only unusually long sentences."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks = []
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) <= max_chars:
            chunks.append(sentence)
            continue
        part = ""
        for word in sentence.split():
            candidate = f"{part} {word}".strip()
            if len(candidate) > max_chars and part:
                chunks.append(part)
                part = word
            else:
                part = candidate
        if part:
            chunks.append(part)
    return chunks


def transcribe_wav_bytes(wav_bytes):
    """Transcribe a PCM WAV recording locally with multilingual Whisper-base."""
    global asr_model, asr_processor
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    with asr_lock:
        if asr_model is None or asr_processor is None:
            print("Loading local Whisper-base speech recognizer...", flush=True)
            ASR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            asr_processor = WhisperProcessor.from_pretrained(
                ASR_MODEL_ID, cache_dir=str(ASR_CACHE_DIR)
            )
            asr_model = WhisperForConditionalGeneration.from_pretrained(
                ASR_MODEL_ID, cache_dir=str(ASR_CACHE_DIR)
            ).to("cpu")
            asr_model.eval()
            torch.set_num_threads(min(4, torch.get_num_threads()))
            print("Whisper-base speech recognizer loaded.", flush=True)

    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            sample_rate = wav_file.getframerate()
            frame_count = wav_file.getnframes()
            raw = wav_file.readframes(frame_count)
    except Exception as exc:
        raise ValueError(f"Could not read microphone WAV: {exc}") from exc

    if sample_width != 2:
        raise ValueError(f"Expected 16-bit microphone WAV, got {sample_width * 8}-bit")
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if audio.size == 0:
        return ""

    # Whisper expects 16 kHz. Resample with linear interpolation, avoiding extra packages.
    if sample_rate != 16000:
        new_length = max(1, int(round(audio.size * 16000 / sample_rate)))
        old_positions = np.arange(audio.size, dtype=np.float64)
        new_positions = np.linspace(0, audio.size - 1, new_length, dtype=np.float64)
        audio = np.interp(new_positions, old_positions, audio).astype(np.float32)

    inputs = asr_processor(
        audio, sampling_rate=16000, return_tensors="pt"
    ).input_features
    forced_ids = asr_processor.get_decoder_prompt_ids(language="english", task="transcribe")
    with torch.inference_mode():
        predicted_ids = asr_model.generate(
            inputs, forced_decoder_ids=forced_ids, num_beams=1, max_new_tokens=128
        )
    text = asr_processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
    return text.strip()


class HopeTTSHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"



    def do_GET(self):
        if self.path == "/health":
            body = json.dumps({"status": "ready"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def _start_chunked_response(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-hope-audio-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()

    def _write_http_chunk(self, payload):
        # HTTP chunk + our own 4-byte length-prefixed WAV frame.
        self.wfile.write(f"{len(payload):X}\r\n".encode("ascii"))
        self.wfile.write(payload)
        self.wfile.write(b"\r\n")
        self.wfile.flush()

    def _finish_http_stream(self):
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    def do_POST(self):
        if self.path not in ("/speak", "/speak_stream", "/transcribe"):
            self.send_error(404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2_000_000:
                self.send_error(400, "Invalid request size")
                return
            raw_request = self.rfile.read(length)

            if self.path == "/transcribe":
                print(f"Transcribing local microphone audio ({length} bytes)...", flush=True)
                recognized_text = transcribe_wav_bytes(raw_request)
                body = json.dumps({"text": recognized_text}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                print(f"Recognized: {recognized_text}", flush=True)
                return

            if length > 20000:
                self.send_error(400, "Speech text request is too large")
                return
            request_data = json.loads(raw_request.decode("utf-8"))
            text = request_data.get("text", "")
            if not isinstance(text, str) or not text.strip():
                self.send_error(400, "Text is required")
                return
            text = text.strip()[:2400]

            # Keep the legacy full-WAV endpoint for troubleshooting/backward compatibility.
            if self.path == "/speak":
                print(f"Generating speech for {len(text)} characters...", flush=True)
                with generation_lock:
                    with torch.inference_mode():
                        wavs, sample_rate = model.generate_voice_clone(
                            text=text,
                            language="English",
                            ref_audio=str(REFERENCE_AUDIO),
                            ref_text=REFERENCE_TEXT,
                            x_vector_only_mode=True,
                        )
                body = make_wav_bytes(wavs[0], sample_rate)
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                print("Full speech generated and sent.", flush=True)
                return

            chunks = split_for_speech(text)
            if not chunks:
                self.send_error(400, "No speech text")
                return

            print(f"Streaming {len(chunks)} speech chunk(s)...", flush=True)
            self._start_chunked_response()
            try:
                for index, chunk in enumerate(chunks, start=1):
                    print(f"Generating speech chunk {index}/{len(chunks)} ({len(chunk)} chars)...", flush=True)
                    with generation_lock:
                        with torch.inference_mode():
                            wavs, sample_rate = model.generate_voice_clone(
                                text=chunk,
                                language="English",
                                ref_audio=str(REFERENCE_AUDIO),
                                ref_text=REFERENCE_TEXT,
                                x_vector_only_mode=True,
                            )
                    wav_bytes = make_wav_bytes(wavs[0], sample_rate)
                    frame = struct.pack(">I", len(wav_bytes)) + wav_bytes
                    self._write_http_chunk(frame)
                    print(f"Chunk {index} sent; generating next chunk.", flush=True)
                # Four zero bytes mark the end of our audio frames.
                self._write_http_chunk(struct.pack(">I", 0))
                self._finish_http_stream()
                print("Streaming speech completed.", flush=True)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                print("Desktop disconnected while audio was streaming.", flush=True)
            except Exception as error:
                print(f"Streaming speech error after response began: {error}", flush=True)
                try:
                    self._write_http_chunk(struct.pack(">I", 0))
                    self._finish_http_stream()
                except Exception:
                    pass

        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            print("Client closed the voice connection.", flush=True)
        except Exception as error:
            message = str(error).encode("utf-8", errors="replace")[:2000]
            print(f"Speech service error: {error}", flush=True)
            try:
                self.send_response(500)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(message)))
                self.end_headers()
                self.wfile.write(message)
            except Exception:
                pass

    def log_message(self, format_string, *args):
        print("[Hope TTS] " + format_string % args, flush=True)


server = ThreadingHTTPServer((HOST, PORT), HopeTTSHandler)
print(f"Hope TTS service listening at http://{HOST}:{PORT}", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
finally:
    server.server_close()
