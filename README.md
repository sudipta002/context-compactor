# Context-Compactor: AI-Powered Codebase Navigator

**Context-Compactor** is a CLI-based codebase indexing, compaction, and secure interactive chat assistant. It is specifically designed to solve the primary challenge of local LLM agent navigation: **token bloat**.

By recursively parsing Python ASTs, stripping comments, docstrings, and boilerplate standard library imports, and generating signature-only skeletons, Context-Compactor allows developers to chat with LLM agents (powered by the Google Antigravity SDK) about massive local repositories without hitting context window limits or incurring excessive token costs.

---

## 🏗️ System Architecture & Workflow

Context-Compactor operates in two main phases: **Indexing (Build Phase)** and **Navigation/Chat (Query Phase)**.

```mermaid
flowchart TD
    subgraph Build Phase
        A[Local Codebase] --> B[Indexer: Safe Scan & AST Visitor]
        B --> C[File Relationship Engine]
        C --> D[.context_compactor_index.json]
    end

    subgraph Query Phase
        E[User Query] --> F[Antigravity Agent]
        F --> G{Security Policies}
        G -- Denied / Traversal / Loop --> H[Block Action]
        G -- Approved --> I[Compactor Engine]
        I -- Skeleton / Compact / Relations --> F
        F --> J[Response to User]
    end
```

### 1. The Build Phase (Indexing)
* **Codebase Scan**: Traverses the directory structure recursively up to a max depth of 10. To prevent infinite traversal loops, it tracks the canonical resolved path (`os.path.realpath`) of directories and skips previously visited paths (detecting circular symlinks).
* **AST Analysis**: For Python files, it uses the built-in `ast` parser to parse code and build an AST tree:
  - Top-level classes, methods, docstrings, start/end line numbers, and formal parameter lists.
  - Top-level functions, arguments, and docstrings.
  - Standard and relative imports (`Import` and `ImportFrom`).
* **Dependency Mapping**: Maps imports to their respective modules, producing a bidirectional relationship graph (`imports` vs. `imported_by`).
* **Serialized Database**: Stores the compiled codebase index in a local file named `.context_compactor_index.json`.

### 2. The Query Phase (Agent Chat / Commands)
* **Local Agent Config**: Prepares a configuration for the Google Antigravity SDK `Agent` with custom tools to query symbol indexes, request skeletons, fetch compacted files, and fetch file relationships.
* **Compaction Engine**: Reduces file contents to save tokens. When the agent asks to inspect a file, the compactor dynamically removes docstrings, standard library boilerplate imports, and comments (using AST transformations for Python, or a regex fallback for other files).
* **Declarative Security Guard**: Intercepts agent tool requests using policy hooks. If the agent attempts path traversal, accesses private configuration files, or scans circular paths, the execution is denied at the API boundary.

---

## 📂 Codebase & Module Directory

The directory structure is organized as follows:

```
context-compactor/
├── cli.py                        # Entrypoint script
├── requirements.txt              # Project dependency list
├── tests/                        # Automated unit tests
│   ├── test_compactor.py         # Unit tests for codebase compaction
│   └── test_policies.py          # Unit tests for agent security policies
└── src/
    └── context_compactor/
        ├── __init__.py           # Package initialization
        ├── __main__.py           # CLI package entrypoint
        ├── cli.py                # Command-line interface definitions (Click)
        ├── indexer.py            # AST parsing and relationship resolution logic
        ├── compactor.py          # AST transformation and comments regex cleaning
        ├── policies.py           # Declarative safety policies and predicates
        └── agent.py              # LLM Agent configuration and tools lifecycle
```

### Detailed Module Overview

* **`src/context_compactor/indexer.py`**:
  - `ASTVisitor(ast.NodeVisitor)`: A custom visitor that targets and extracts declarations of classes, methods, top-level functions, and imports from code.
  - `parse_python_file(filepath)`: Parses file content into an AST mapping structure.
  - `CodebaseIndexer`: Manages workspace scanning, filters ignored folders (like `.git`, `.venv`, `__pycache__`), builds the AST map, maps bidirectional import dependencies, and writes the JSON index.
* **`src/context_compactor/compactor.py`**:
  - `CompactorTransformer(ast.NodeTransformer)`: Modifies the AST to strip module, class, and function docstrings. Also removes standard library imports defined in `BOILERPLATE_MODULES` (e.g. `os`, `sys`, `json`, `typing`).
  - `SkeletonTransformer(ast.NodeTransformer)`: Replaces method and function bodies with `pass` to generate signature-only representations.
  - `compact_file(filepath, skeleton_mode=False)`: Coordinates the compaction process. For Python files, AST unparsing is used to ensure code remains syntactic and clean of comments. For non-Python files, a regex backup (`clean_code_regex`) strips line comments.
* **`src/context_compactor/policies.py`**:
  - Contains path validation predicates used by the security engine to guard tool usage:
    - `is_safe_path()`: Ensures all accessed files resolve inside the workspace root.
    - `is_sensitive_file()`: Blocks reading environment configs (`.env`), credentials, or SSH/git configs.
    - `infinite_loop_predicate()`: Tracks step-by-step path resolution to detect symlink loops and guards max directory scan depth.
  - `get_security_policies(root_dir)`: Defines a list of strict declarative rules using the `google.antigravity.hooks.policy` API.
* **`src/context_compactor/agent.py`**:
  - `create_tools(root_dir)`: Returns a suite of workspace-scoped functions exposed to the agent:
    - `query_ast_index`: Searches class and method metadata in `.context_compactor_index.json`.
    - `get_file_skeleton`: Returns the signature-only code structure of a file.
    - `get_compressed_file`: Returns compacted source code (docstrings, comments, standard imports removed).
    - `get_file_relations`: Discovers dependencies (`imports`) and dependents (`imported_by`) for a target file.
  - `start_agent_chat(root_dir, prompt=None)`: Boots the safe `Agent` runtime. Starts either a single query task or an interactive chat session inside the terminal.

---

## 🛠️ Installation & Setup

1. **Clone the Repository**:
   ```bash
   git clone <repo-url>
   cd context-compactor
   ```

2. **Set up a Virtual Environment**:
   Context-Compactor should be run in an isolated environment:
   ```bash
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Add Gemini API Credentials**:
   An API key is required to use the interactive agent:
   - Obtain an API key from [Google AI Studio](https://aistudio.google.com/app/api-keys).
   - Create a `.env` file in the project root:
     ```env
     GEMINI_API_KEY=your_gemini_api_key_here
     ```

---

## 🚀 CLI Commands & Examples

Invoke all commands using the root-level wrapper script:

### 1. Build Codebase Index
Recursively scan and compile the codebase AST structure:
```bash
python3 cli.py index [PATH]
```
*Example:*
```bash
python3 cli.py index .
```
*Output:*
```
Scanning and indexing codebase at: /Users/sudiptaghosh/Documents/VS_Code_Project/context-compactor...
Index successfully built!
  Total files scanned: 12
  Python files parsed: 5
  Classes extracted:   3
  Functions extracted: 14
```

### 2. View Compacted File Content
Prints a clean version of the target file with boilerplate code, comments, and docstrings removed:
```bash
python3 cli.py compact <FILEPATH>
```
*Example:*
```bash
python3 cli.py compact src/context_compactor/compactor.py
```

### 3. View File Skeleton
Prints class and function definitions only, replacing logic bodies with `pass`:
```bash
python3 cli.py skeleton <FILEPATH>
```
*Example:*
```bash
python3 cli.py skeleton src/context_compactor/indexer.py
```

### 4. Interactive Agent Chat
Start a secure, conversational terminal interface with the navigation agent:
```bash
python3 cli.py chat [PATH]
```
*Example:*
```bash
python3 cli.py chat .
```

You can also run in **Single-Query Mode** by passing a prompt argument:
```bash
python3 cli.py chat . --prompt "Explain the class structure in indexer.py"
```

---

## 🛡️ Declarative Security Policies

Context-Compactor enforces security rules dynamically at the tool execution boundary:

1. **No Shell Execution**: The agent does not have access to command execution or subshell tools (the `run_command` capability is explicitly denied).
2. **Path Traversal Protection**: Every file/directory parameter passed to tools is checked. If it resolves outside the project root, it is rejected.
3. **Sensitive File Guard**: The agent is restricted from viewing confidential files:
   - Files matching `.env*`, `.git-credentials`, `.npmrc`, `.pypirc`, `.netrc`.
   - Any path matching `.ssh` or `.git` directory trees.
4. **Infinite Traversal Protection**: Any recursive symlink loop or directory scan exceeding a depth of 10 is blocked.

---

## 🧪 Testing

To run the unit tests, verify you are inside the virtual environment and execute:

```bash
PYTHONPATH=src .venv/bin/pytest tests/
```
