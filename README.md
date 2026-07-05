# PAUL - Personal AI Universal Lexicon

A desktop AI assistant with voice commands, web search, file management, and face recognition — built with Flask and Python.

---

## 🧩 Multi-Agent Architecture

PAUL routes each command through a lightweight dispatcher that classifies 
intent (keyword/regex matching) and hands it to the right specialized handler:

- **Vision Agent** — Captures the screen (PIL `ImageGrab`) or an uploaded 
  image and sends it to a Gemini vision model for description, OCR, and 
  visual Q&A.
- **Researcher Agent** — Pulls live web results via the Tavily Search API 
  and injects them as context before generating a synthesized answer.
- **Coder Agent** — Uses a dedicated system prompt tuned for programming 
  help, debugging, and code explanation.

Each agent is a role-specific persona (distinct system prompt) built on a 
shared LLM backend (Groq primary, Gemini fallback, with automatic 
model-failover if one is rate-limited or unavailable). Deterministic 
system tasks — opening apps, folder operations, volume/shutdown control — 
are handled directly via OS calls and never touch the LLM, keeping those 
actions fast and free.

A **command parser** also detects compound voice commands (e.g. *"open 
Chrome and search cats"*) and splits them into an ordered batch, executing 
each step and reporting success/failure individually.

## Features

- Voice Commands (Wake word: "PAUL")
- AI responses powered by Groq (Llama) and Gemini
- Web search via Tavily API
- Face recognition login
- File operations: copy, move, rename, search, open
- Folder management: create, delete
- System info: battery, RAM, disk space
- Quick actions: screenshot, volume control, lock, shutdown/restart
- Open applications and websites
- Play music on Spotify / YouTube
- Math calculations
- Time and date

---

## Project Structure

```
PAUL/
├── app.py                    # Main Flask application
├── paul_logic.py             # Core AI and system functions
├── config.py                 # Loads API keys from .env
├── database.py               # SQLite user database
├── face_recognition_utils.py # Face recognition
├── command_parser.py         # Multi-command parser
├── conversation_manager.py   # Conversation context
├── intelligent_functions.py  # Intelligent assistant features
├── advanced_paul/            # Authentication blueprint
├── templates/                # HTML templates
├── static/                   # JavaScript files
├── requirements.txt          # Python dependencies
├── .env.example              # API key template (copy to .env)
└── README.md
```

---

## Installation

### Prerequisites
- Python 3.11 or higher
- Windows OS
- Internet connection

### Steps

**1. Clone the repository**
```bash
git clone https://github.com/KztoFlex/PAUL-AI-ASSISTANT.git
cd PAUL-AI-ASSISTANT
```

**2. Create and activate virtual environment**
```bash
python -m venv .venv

# Windows Command Prompt
.venv\Scripts\activate.bat

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Install optional packages**
```bash
pip install psutil          # Battery, RAM, disk info
pip install Pillow          # Screenshots and image analysis
pip install pyttsx3         # Text-to-speech
pip install opencv-python   # Face recognition
```

**5. Configure API keys**

Copy `.env.example` to `.env`:
```bash
copy .env.example .env
```

Then open `.env` and fill in your keys:
```
GEMINI_API_KEY=your_gemini_key_here
GROQ_API_KEY=your_groq_key_here
TAVILY_API_KEY=your_tavily_key_here
```

Get your free API keys here:
- Groq (FREE): https://console.groq.com/keys
- Gemini: https://makersuite.google.com/app/apikey
- Tavily (FREE): https://tavily.com

**6. Run the app**
```bash
python app.py
```

**7. Open in browser**

Browser opens automatically at: http://127.0.0.1:5000

Register your account and start using voice commands!

---

## PyAudio Installation (Windows)

If `pip install pyaudio` fails, download the pre-built wheel for your Python version:

- Python 3.12: `PyAudio-0.2.14-cp312-cp312-win_amd64.whl`
- Python 3.13: `PyAudio-0.2.14-cp313-cp313-win_amd64.whl`

Then install manually:
```bash
pip install PyAudio-0.2.14-cpXXX-cpXXX-win_amd64.whl
```

---

## Troubleshooting

**Packages fail to install:**
- Update pip: `python -m pip install --upgrade pip`
- Install Visual C++ Build Tools from Microsoft

**Microphone not working:**
- Check browser permissions for microphone access
- Set default microphone in Windows Sound Settings

**Face recognition not working:**
- Install opencv: `pip install opencv-python`
- Ensure webcam is connected

---

*University Project — Desktop AI Assistant designed for non-technical users*
