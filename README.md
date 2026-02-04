# Sub-Hunt 🎬

A modern CLI **and GUI** tool to automatically find and download subtitles for your movies and TV shows.

Built with Python 🐍, featuring a beautiful terminal interface powered by **Rich**, intelligent file detection with **GuessIt**, and a desktop UI powered by **Toga**.

![Demo](https://via.placeholder.com/800x400?text=SubHunt+Demo+Screenshot)

## ✨ Features

- 🔍 **Smart Search**: Automatically detects movie/series title, season, and episode from filename.
- 🌍 **Multi-Language**: Supports multiple languages (default: English, Portuguese-BR).
- 🚀 **Fast Download**: Direct integration with OpenSubtitles API.
- 🎨 **Beautiful UI**: Colorful terminal output, tables, and progress bars (CLI) + desktop app (GUI).
- 📦 **Easy Install**: Install as a global command-line tool or run the GUI.

## 🛠️ Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/gabrielhom/sub-hunt.git
    cd sub-hunt
    ```

2.  **Create a virtual environment (recommended):**
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configuration:**
    Create a `.env` file in the project root with your OpenSubtitles API Key:
    ```bash
    OPENSUBTITLES_API_KEY=your_api_key_here
    ```
    > Don't have a key? Get one for free at [opensubtitles.com](https://www.opensubtitles.com/en/consumers).

## 🚀 Usage

**CLI:**
```bash
sub-hunt "The.Matrix.1999.1080p.mkv"
```

**GUI:**
```bash
python -m src.sub_hunt.gui
```

**Options:**
- `--lang`: Specify languages (comma-separated). Default: `pt-br`.
  ```bash
  sub-hunt video.mkv --lang en,pt-br
  ```

## 🏗️ Tech Stack

- **[Typer](https://typer.tiangolo.com/)**: For building the CLI interface.
- **[Rich](https://rich.readthedocs.io/)**: For beautiful terminal output.
- **[GuessIt](https://guessit.readthedocs.io/)**: For extracting video metadata from filenames.
- **[Requests](https://docs.python-requests.org/)**: For API interaction.
- **[Toga](https://toga.readthedocs.io/)**: For the desktop GUI.

## 📝 License

MIT
