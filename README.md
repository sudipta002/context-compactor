# Context-Compactor: Codebase Navigator

**Context-Compactor** is a CLI-based codebase indexing and search assistant. It is designed to scan massive local repositories and allow developers to query and chat about their codebase without blowing past LLM context windows or incurring heavy token costs.

It operates by building an Abstract Syntax Tree (AST) map of project code and dynamically compacting file context before feeding it to the LLM agent (powered by the Google Antigravity SDK).

---

## Key Features

1. **AST & Relationship Map**: Safe recursive parsing of class/function structures and codebase dependency relationships.
2. **Context Compaction**:
   - Strips comments (block and inline).
   - Removes docstrings.
   - Cleans out boilerplate standard library imports (e.g. `os`, `sys`, `json`).
   - Generates **skeletons** (signatures only, replacing function bodies with `pass`) to represent class structures using minimal tokens.
3. **Declarative Security Policies**: Strict policies written in Python using the `google.antigravity.hooks.policy` system to block path traversal vulnerabilities and detect circular symlinks or folder scanning infinite loops.
4. **Interactive Agent Chat**: Launch a stateful, interactive session inside the terminal, equipped with secure tools to inspect codebase components.

---

## Installation & Setup

1. **Clone the Repository**:
   ```bash
   git clone <repo-url>
   cd context-compactor
   ```

2. **Set up Virtual Environment**:
   Context-Compactor should be installed inside a virtual environment to isolate dependencies:
   ```bash
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Authentication (Gemini API Key)**:
   A Gemini API Key is required to run the agent:
   - Obtain an API key from [Google AI Studio](https://aistudio.google.com/app/api-keys).
   - Create a `.env` file in the project root:
     ```env
     GEMINI_API_KEY=your_gemini_api_key_here
     ```

---

## Usage

Run CLI commands using the virtualenv python:

### 1. Index Codebase
Recursively scan and compile the AST index of your repository:
```bash
python3 cli.py index [PATH]
```
*Example:*
```bash
python3 cli.py index .
```

### 2. View Code Skeleton
Generate a clean, signature-only representation of a Python file:
```bash
python3 cli.py skeleton <FILEPATH>
```

### 3. View Compacted Code
View code with comments, docstrings, and boilerplate imports removed:
```bash
python3 cli.py compact <FILEPATH>
```

### 4. Interactive Agent Chat
Start a secure, conversational session with the navigation assistant:
```bash
python3 cli.py chat [PATH]
```
You can also run in single-query mode:
```bash
python3 cli.py chat . --prompt "Explain the class structure in indexer.py"
```

---

## Security Policies

Context-Compactor implements strict declarative security rules defined in `policies.py`:

1. **Path Traversal Protection**: Any file-system or path arguments passed to the agent tools are resolved to absolute canonical paths. If they resolve to any directory outside the designated workspace root, the tool execution is strictly denied.
2. **Infinite Loop / Symlink Cycle Protection**: SEQUENTIAL component-by-component trace is performed for directory traversal paths. If a folder cycle or recursive symlink is traversed, or if directory depth exceeds a default threshold (e.g. 10), execution is blocked.
3. **Shell Command Prevention**: Built-in shell execution capabilities are completely disabled for the agent.

---

## Testing

Verify the codebase navigation logic, compaction, and security rules:
```bash
PYTHONPATH=. pytest tests/
```
