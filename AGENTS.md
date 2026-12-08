# Agents Documentation

This project utilizes a multi-agent architecture to decompose complex real estate analysis tasks.

## Agent Roles (Planned)

### 1. GIS Scout Agent
Responsible for querying government GIS data and identifying property boundaries within the target school attendance areas.

### 2. Imagery Acquisition Agent
Coordinates the retrieval of historical aerial imagery based on identified properties, respecting rate limits and permissions.

### 3. Vision Inspector Agent
The core analytical agent. It uses local vision LLMs (via Ollama) to inspect images for specific maintenance indicators (e.g., roof damage, overgrown vegetation, cracked driveways).

### 4. Data Orchestrator Agent
Manages the flow of information between agents and ensures all findings are correctly validated and persisted in the SQLite database.
