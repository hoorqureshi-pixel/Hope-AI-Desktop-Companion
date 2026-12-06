HOPE — CLEAN FINAL DESKTOP COMPANION
====================================
This is a separate, clean project folder. It does not need any of the previous Hope folders.

WHAT'S INCLUDED
- Hope chat window with your cat image
- Local Ollama chat (Qwen 2.5 3B)
- Replies stream into the chat without QTextEdit.insertText errors
- Voice status is explicit: starting / generating / speaking / complete
- Optional local cloned voice using your supplied voice reference
- Optional microphone transcription (local Whisper; requires voice setup)
- Kitty size slider remembers its setting
- Chat history is kept in the current session

FIRST SETUP (CHAT)
1. Extract this ZIP to a normal folder, e.g. Desktop\Hope_FINAL_CLEAN.
2. Double-click INSTALL_HOPE.bat and let it finish.
3. Double-click SETUP_OLLAMA.bat and let qwen2.5:3b download.
4. Double-click START_HOPE.bat.

VOICE (OPTIONAL; DO AFTER CHAT WORKS)
1. Double-click INSTALL_VOICE.bat.
2. This installs CPU PyTorch, Qwen TTS and Whisper. It can take a while and needs several GB of disk space.
3. Open Hope and turn on "Speak replies in Hope's voice".
4. First voice use downloads the local voice model; first microphone use also downloads Whisper.

IMPORTANT
- Ollama is a separate application. SETUP_OLLAMA.bat opens the official installer if it is missing.
- Chat model: qwen2.5:3b. You can change HOPE_CHAT_MODEL in START_HOPE.bat if needed.
- Voice service logs: hope_voice.log. Chat errors are shown in Hope's status or this terminal.
- The cloned voice is generated from the included audio reference. Voice generation is local after model download.
- Screen monitoring is intentionally not included in this stable base: it is not needed for chat or voice and should only be added after this version runs reliably.
- This package was syntax-checked and reviewed for the previous QTextEdit.insertText issue. It cannot be end-to-end tested on your Windows laptop from here; if Windows, Python, or model downloads fail, send the exact error window.
- Keep this ZIP until Hope launches successfully. Once this clean version works, you can delete the old Hope folders.
