# MP3Detective

**Version 1.2.0**

MP3Detective is a tool that automatically updates audio file metadata using AI language models. It supports OpenAI GPT models, local models via Ollama, and local models via LM Studio. The tool supports multiple audio formats and can identify song details and update metadata tags for any music genre and language.

You can run it from the command line or with a desktop GUI.

## Features

- **Three LLM providers**: OpenAI (cloud), Ollama (local), or LM Studio (local OpenAI-compatible API)
- **Desktop GUI**: Configure folders and providers, run batches, and cancel mid-run
- **Multi-format support**: MP3, FLAC, M4A, MP4, OGG, OPUS
- **Subfolder-aware**: Recursively finds audio files and preserves relative folder structure in the output
- **Batch processing**: Progress tracking, rate limiting, and detailed logging
- **Privacy options**: Use Ollama or LM Studio to keep data on your machine
- **Safe processing**: Copies files to the output folder before writing tags (originals stay untouched)

## Prerequisites

### Basic requirements

- **Python 3.8 or higher**
- **Git** (for cloning)
- **8GB RAM minimum** (16GB+ recommended for larger local models)
- **tkinter** (usually included with Python; required only for the GUI)

### LLM provider options

Choose **one**:

#### Option A: OpenAI (cloud)

- OpenAI API key ([get one here](https://platform.openai.com/api-keys))
- Internet connection required
- Pay-per-use pricing

#### Option B: Ollama (local)

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **RAM** | 8GB | 16GB+ |
| **Storage** | 10GB | 25GB+ |
| **GPU** | None | NVIDIA / Apple Silicon helps a lot |

Example models:

- Small (4B): `gemma3:4b` — ~8GB RAM
- Medium (7–8B): `mistral:7b`, `llama3.1:8b` — ~12–16GB RAM
- Large (12B): `gemma3:12b` — ~16GB+ RAM

#### Option C: LM Studio (local)

- Install [LM Studio](https://lmstudio.ai/)
- Download a model and start the **local server** (OpenAI-compatible API, default `http://localhost:1234`)
- Set `LMSTUDIO_MODEL` (or the GUI model field) to the model identifier shown in LM Studio

## Quick start

### 1. Clone and setup

```bash
git clone https://github.com/deepakness/mp3detective.git
cd mp3detective

python -m venv venv

# On Windows
venv\Scripts\activate

# On macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2A. OpenAI setup

Edit `app.py`:

```python
LLM_PROVIDER = "openai"
OPENAI_API_KEY = "your-actual-api-key-here"
OPENAI_MODEL = "gpt-4o"  # or gpt-4o-mini, gpt-3.5-turbo
```

### 2B. Ollama setup

Install Ollama from [https://ollama.ai](https://ollama.ai), then:

```bash
# Pull a model
ollama pull gemma3:4b
ollama list
```

Edit `app.py` (defaults already target Ollama):

```python
LLM_PROVIDER = "ollama"
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "gemma3:4b"
```

### 2C. LM Studio setup

1. Open LM Studio, load a model, and start the local server.
2. Edit `app.py`:

```python
LLM_PROVIDER = "lmstudio"
LMSTUDIO_BASE_URL = "http://localhost:1234/v1"
LMSTUDIO_MODEL = "local-model"  # use the exact name shown in LM Studio
```

### 3. Process audio files (CLI)

```bash
# Place audio files in the input/ directory (subfolders are supported)
python app.py
```

Processed files appear under `output/`, preserving any subfolder structure.

### 4. Desktop GUI (optional)

```bash
python gui.py
```

In the GUI:

1. Open the **Configuration** tab
2. Set input/output folders and choose a provider (Ollama, LM Studio, or OpenAI)
3. Click **Save Configuration** (optional — Start also applies the current form values)
4. On **Processing**, click **Start Processing**
5. Use **Stop** to cancel between files

GUI settings are stored at `~/.mp3detective_config.json` with restricted permissions (`0600`). OpenAI API keys saved there are stored in plain text on disk — treat that file as sensitive.

## CLI options

```bash
python app.py                  # use defaults from app.py configuration section
python app.py --config cfg.json
python app.py --version
```

Example config JSON:

```json
{
  "input_folder": "/path/to/music",
  "output_folder": "/path/to/tagged",
  "llm_provider": "ollama",
  "ollama_base_url": "http://localhost:11434",
  "ollama_model": "gemma3:4b",
  "overwrite": true,
  "rate_limit_delay": 1.0,
  "batch_size": 10
}
```

## Configuration (app.py)

```python
# Provider: "openai" | "ollama" | "lmstudio"
LLM_PROVIDER = "ollama"

# OpenAI
OPENAI_API_KEY = "your-api-key-here"
OPENAI_MODEL = "gpt-4o"

# Ollama
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "gemma3:4b"

# LM Studio (OpenAI-compatible local API)
LMSTUDIO_BASE_URL = "http://localhost:1234/v1"
LMSTUDIO_MODEL = "local-model"

# Paths and processing
INPUT_FOLDER = "input"
OUTPUT_FOLDER = "output"
BATCH_SIZE = 10
RATE_LIMIT_DELAY = 1.0
OVERWRITE = True
```

## Model recommendations

### OpenAI

| Model | Best for | Quality | Cost |
|-------|----------|---------|------|
| `gpt-4o` | Best overall | Excellent | $$$ |
| `gpt-4o-mini` | Balance | Very good | $$ |
| `gpt-3.5-turbo` | Speed / budget | Good | $ |

### Ollama

| Model | Size | RAM | Notes |
|-------|------|-----|-------|
| `gemma3:12b` | ~8GB | 16GB+ | Best local quality |
| `gemma3:4b` | ~3.5GB | 8GB+ | Good default |
| `llama3.1:8b` | ~5GB | 12GB+ | Strong general model |
| `mistral:7b` | ~5GB | 12GB+ | Fast and efficient |

### LM Studio

Use whatever model you load in LM Studio. Match `LMSTUDIO_MODEL` to the identifier in the LM Studio server UI. Quality and speed depend entirely on that model and your hardware.

## Directory structure

```
mp3detective/
├── app.py             # CLI + core metadata engine
├── gui.py             # Desktop GUI
├── requirements.txt   # Python dependencies
├── VERSION            # Package version (1.2.0)
├── README.md
├── LICENSE
├── input/             # Place source audio here (CLI default)
└── output/            # Tagged copies appear here (CLI default)
```

## Usage notes

1. **Filenames matter**: The model infers tags from the cleaned filename. Clear names (title / artist) work best.
2. **Originals are preserved**: Files are copied into `output/` (with relative subpaths) before tags are written.
3. **Logs**: See `metadata_updater.log` for detailed processing history.
4. **Overwrite**: When `OVERWRITE` is `False`, files that already have title/artist tags are skipped.

## Troubleshooting

### Installation

```bash
pip install -r requirements.txt
python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
```

If the GUI fails to start with a tkinter error, install your OS package for Tk (e.g. `python-tk` on some Linux distros).

### OpenAI

- Invalid API key → check [OpenAI API keys](https://platform.openai.com/api-keys)
- Rate limits → increase `RATE_LIMIT_DELAY`
- Billing → check [OpenAI billing](https://platform.openai.com/account/billing)

### Ollama

```bash
ollama serve
ollama list
ollama pull gemma3:4b
```

- Connection errors → ensure Ollama is running and `OLLAMA_BASE_URL` is correct
- Model not found → model name is case-sensitive; must match `ollama list`

### LM Studio

- Start the local server in LM Studio before running MP3Detective
- Default API base is `http://localhost:1234/v1` (note the `/v1` suffix)
- Model identifier must match the name LM Studio exposes on `/v1/models`

### Audio files

- Supported: MP3, FLAC, M4A, MP4, OGG, OPUS
- Ensure write permission for the output directory

## Privacy and security

- **OpenAI**: Filenames (and the metadata prompt) are sent to OpenAI
- **Ollama / LM Studio**: Processing stays on your machine
- Never commit API keys to git
- GUI config at `~/.mp3detective_config.json` may contain an OpenAI key; file mode is set to `0600`

## Changelog

### 1.2.0

- Desktop GUI (`gui.py`) with live progress, cancel, and saved settings
- LM Studio provider (OpenAI-compatible local API)
- Optional JSON `--config` for the CLI
- Output preserves input subfolder structure
- Shared processing path for CLI and GUI (callbacks + stop event)
- Safer config defaults (CLI default provider remains Ollama)

### 1.1

- Dual LLM support (OpenAI + Ollama)
- Multi-format audio support

### 1.0

- Initial release

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes
4. Push and open a Pull Request

## License

This project is licensed under the MIT License.

## Acknowledgments

- OpenAI for GPT APIs
- Ollama for local LLM inference
- LM Studio for local OpenAI-compatible serving
- Mutagen for audio metadata
- tqdm and requests

## Support

1. Check [Issues](https://github.com/deepakness/mp3detective/issues)
2. Open a new issue with logs from `metadata_updater.log`
3. Include OS, Python version, and LLM provider

## Real-world accuracy

Based on testing with diverse music collections:

- Overall accuracy: ~95% for mainstream music
- Genre variation: Pop/Rock higher than experimental
- Always verify metadata for critical collections

Accuracy depends on the model and how clear the filenames are.
