# EduViz: AI-Powered Multi-Modal Video Summarization

[![🚀 Launch Live Streamlit App](https://img.shields.io/badge/🚀_Launch_Live_Streamlit_App-10B981?style=for-the-badge)](https://sami-eduviz.streamlit.app/)

EduViz is an intelligent, multi-modal educational video summarization system that transforms long-form lecture videos into concise, interactive study materials. Built with a combination of Computer Vision, Deep Learning, and Natural Language Processing, EduViz extracts the most valuable visual frames and pairs them with high-quality AI-generated notes, quizzes, formulas, and concept maps.

![EduViz Dashboard](paper/dashboard.png)

## 🌟 Key Features

* **Multi-Modal Video Analysis**: Processes both the audio transcript (via Whisper) and video frames simultaneously to extract the most educationally valuable content.
* **Smart Keyframe Extraction**: Utilizes a novel dual-pass pipeline featuring a fine-tuned **Swin Vision Transformer**. It dynamically adapts to different lecture formats (Slides, Whiteboard, Coding Tutorials, Animations) and captures keyframes boasting a 98.85% micro F1-score for educational content classification.
* **Comprehensive NLP Pipeline**: Powered by Llama-3 (via Groq API) to generate:
  * **Structured Summaries**: Broken down by topic with timestamp navigation.
  * **Interactive Quizzes**: Multiple Choice Questions (MCQs) mapped to lecture topics.
  * **Formula Extraction**: Detects and explains key mathematical equations and technical definitions.
  * **Concept Maps**: Generates interactive Mermaid.js graphs showing relationships between topics.
* **Interactive Dashboard**: A clean, responsive Streamlit web application providing a "Cinema-mode" video player, 3D flippable flashcards, hover-to-zoom keyframes, and an AI Tutor chatbot that answers questions based on the video context.
* **Instant Re-Access**: Employs robust hashing and caching to save processed videos. Returning to a previously analyzed lecture loads all materials instantly.

## 🛠️ Tech Stack

* **Frontend / Web Framework**: [Streamlit](https://streamlit.io/)
* **Computer Vision**: OpenCV, PyTorch, Swin Transformer (Timm)
* **Audio & Transcription**: FFmpeg, [Groq Whisper API](https://groq.com/)
* **Natural Language Processing**: Llama 3 (via Groq), LangChain / custom prompts
* **Data Visualization**: Mermaid.js, Streamlit native components

## 🚀 Getting Started

### Prerequisites

Ensure you have the following installed to run EduViz locally:
* **Python 3.8+**
* **FFmpeg** (Must be installed and added to system PATH)
* **Groq API Key** (Required for Whisper transcription and Llama-3 text generation)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/sam-270/EduViz-Video-Summarizer.git
   cd EduViz-Video-Summarizer
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate 
   # On macOS/Linux: 
   # source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up your environment variables:**
   Create a `.env` file in the root directory and add your Groq API key:
   ```env
   GROQ_API_KEY=your_actual_groq_api_key_here
   ```

### Running the Application

Start the Streamlit development server:
```bash
streamlit run app.py
```
The application will automatically launch in your default web browser at `http://localhost:8501`.

## 📂 Project Structure

```text
EduViz-Video-Summarizer/
│
├── app.py                     # Main Streamlit application and UI
├── requirements.txt           # Python dependencies
├── .env                       # Environment variables (API Keys)
├── .gitignore                 # Files ignored by Git
│
├── app/                       # Core application logics
│   └── services/              # Key modular services
│       ├── transcriber.py     # Whisper audio extraction & processing
│       ├── summarizer.py      # LLM-based text generation scripts
│       ├── youtube.py         # YouTube video downloading utilities
│       ├── mcq_generator.py   # Code for MCQ generation
│       └── keyframe_extractor/# Computer vision & Swin Transformer pipeline
│
├── paper/                     # IEEE Research Paper documentation and assets
│
└── input_videos/, summaries/, temp_yt_video/  # Local caching & output dirs
```

## 🤝 Contributing

Contributions, issues, and feature requests are welcome! Feel free to check the [issues page](https://github.com/YourUsername/EduViz-Video-Summarizer/issues).

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).

---
*Built with ❤️ for educational accessibility and smarter learning.*
