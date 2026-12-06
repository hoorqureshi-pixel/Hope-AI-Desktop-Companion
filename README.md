# Hope — AI Desktop Companion

Hope is a Python-based desktop AI companion designed around a friendly cat interface. It combines local language-model inference, desktop interaction, and optional voice capabilities to create a personal AI assistant that runs on a user's computer.

## Overview

The project explores how locally hosted AI models can be integrated into an interactive desktop application, with an emphasis on conversational interaction, voice processing, and a lightweight graphical interface.

## Features

- **Desktop Interface:** Interactive chat window with a custom cat-themed visual.
- **Local AI Chat:** Uses Ollama with Qwen 2.5 3B for locally generated responses.
- **Voice Generation:** Optional voice synthesis using Qwen3-TTS and a supplied voice reference.
- **Speech Recognition:** Optional microphone input and transcription using Whisper.
- **Streaming Responses:** Displays generated chat responses progressively.
- **Voice Status Indicators:** Tracks voice service states such as starting, generating, speaking, and complete.
- **Resizable Interface:** Includes a cat-size slider that remembers its setting.
- **Session History:** Maintains conversation history during the current session.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Desktop GUI | PySide6 |
| Local LLM Runtime | Ollama |
| Language Model | Qwen 2.5 3B |
| Text-to-Speech | Qwen3-TTS |
| Speech Recognition | Whisper |
| Numerical Processing | NumPy |
| Version Control | Git and GitHub |

## Architecture

Hope uses separate components for its desktop interface, language-model interaction, and voice processing.

- `main.py` — Desktop application and chat interface.
- `voice_service.py` — Local voice service for speech generation and transcription.
- `assets/` — Visual assets used by the application.
- `requirements.txt` — Core Python dependencies.
- `requirements-voice.txt` — Additional voice-processing dependencies.

## Installation

### Prerequisites

- Windows
- Python 3.13
- Ollama
- Git (optional, for cloning the repository)

### 1. Clone the repository

```bash
git clone https://github.com/hoorqureshi-pixel/Hope-AI-Desktop-Companion.git
cd Hope-AI-Desktop-Companion
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Ollama

Install Ollama and download the required model:

```bash
ollama pull qwen2.5:3b
```

Make sure Ollama is running.

### 5. Launch Hope

```bash
python main.py
```

### Optional voice setup

Voice functionality requires additional dependencies and model downloads.

```bash
python -m pip install -r requirements-voice.txt
```

The voice service also requires its configured Qwen3-TTS and Whisper models. Refer to the setup scripts and project configuration for additional setup requirements.

## Project Structure

```text
Hope-AI-Desktop-Companion/
│
├── assets/
│   └── hope.png
│
├── main.py
├── voice_service.py
├── requirements.txt
├── requirements-voice.txt
├── README.md
├── LICENSE_NOTE.txt
├── INSTALL_HOPE.bat
├── INSTALL_VOICE.bat
├── SETUP_OLLAMA.bat
├── START_HOPE.bat
└── .gitignore
```

## Current Limitations

- Voice generation can be computationally expensive on CPU-based systems.
- Voice functionality requires separate model downloads and setup.
- Performance depends on the hardware and locally available resources.
- Chat history is currently maintained for the active session.

## Future Improvements

- Lower-latency voice generation and playback.
- Improved speech interaction.
- Persistent conversation history.
- Better resource optimisation.
- Expanded desktop interaction capabilities.

## Project Status

Hope is an experimental personal AI desktop companion under active development. Features and performance may change as the project evolves.

## Author

**Hoor Qureshi**

GitHub: [@hoorqureshi-pixel](https://github.com/hoorqureshi-pixel)

Project: [Hope AI Desktop Companion](https://github.com/hoorqureshi-pixel/Hope-AI-Desktop-Companion)

## Application Preview

![Hope AI Desktop Companion](assets/hope-demo.png)
