# Real Estate AI Agent

Modular Python project designed to identify residential properties within specific school attendance boundaries that show visible exterior maintenance issues using GIS data and Vision LLMs.

## Features
- **Vision Analysis**: Uses Ollama (Gemma) to inspect aerial imagery.
- **GIS Integration**: Targets specific geographic boundaries and school zones.
- **Structured Data**: Persistent storage of property and analysis data via SQLite.
- **Modular Design**: Separated concerns for agents, tools, core logic, and configuration.

## Installation

1. Ensure you have Python 3.12+ installed.
2. Clone the repository.
3. Create a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
4. Install dependencies:
   ```bash
   pip install -e .
   ```
5. Set up your environment variables:
   ```bash
   cp .env.example .env
   ```

## Running Tests

Execute the test suite using pytest:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```
