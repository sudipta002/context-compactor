import os
import sys
import json
from dotenv import load_dotenv
from google.antigravity import Agent, LocalAgentConfig
from google.antigravity.utils.interactive import run_interactive_loop
from context_compactor.policies import get_security_policies

# Load environment variables from .env in the current workspace
load_dotenv()

def check_auth():
    """Checks for the Gemini API key and prompts the user if missing."""
    if not os.environ.get("GEMINI_API_KEY"):
        print("=" * 70, file=sys.stderr)
        print("WARNING: GEMINI_API_KEY is not set in the environment or .env file!", file=sys.stderr)
        print("To query or chat with the agent, please obtain an API key from:", file=sys.stderr)
        print("  https://aistudio.google.com/app/api-keys", file=sys.stderr)
        print("Then add it to your environment or a .env file: GEMINI_API_KEY=your_key", file=sys.stderr)
        print("=" * 70, file=sys.stderr)

def create_tools(root_dir: str):
    """Creates closure-based tools configured for the specific root directory."""
    abs_root = os.path.abspath(os.path.realpath(root_dir))

    def query_ast_index(query: str) -> str:
        """Queries the AST index to find matching classes, functions, methods, or imports.
        
        Args:
            query: The search term (e.g. class name or function name).
        """
        index_path = os.path.join(abs_root, ".context_compactor_index.json")
        if not os.path.exists(index_path):
            return "Index has not been built yet. Please index the workspace first."
        
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except Exception as e:
            return f"Error reading index: {e}"

        results = []
        q = query.lower()
        
        for rel_path, info in index_data.get("files", {}).items():
            # Check classes
            for cls in info.get("classes", []):
                if q in cls["name"].lower():
                    results.append(
                        f"Class '{cls['name']}' in {rel_path} (lines {cls['start_line']}-{cls['end_line']})\n"
                        f"Docstring: {cls['docstring']}"
                    )
                for m in cls.get("methods", []):
                    if q in m["name"].lower():
                        results.append(
                            f"Method '{cls['name']}.{m['name']}' in {rel_path} (lines {m['start_line']}-{m['end_line']})\n"
                            f"Docstring: {m['docstring']}\n"
                            f"Args: {', '.join(m['args'])}"
                        )
            
            # Check functions
            for func in info.get("functions", []):
                if q in func["name"].lower():
                    results.append(
                        f"Function '{func['name']}' in {rel_path} (lines {func['start_line']}-{func['end_line']})\n"
                        f"Docstring: {func['docstring']}\n"
                        f"Args: {', '.join(func['args'])}"
                    )

        if not results:
            return f"No symbols matching '{query}' found in the AST index."
        return "\n\n".join(results)

    def get_file_skeleton(filepath: str) -> str:
        """Retrieves the class and method signatures (skeleton) of a file, stripping bodies.
        
        Args:
            filepath: The relative or absolute path of the file to skeletonize.
        """
        from context_compactor.compactor import compact_file
        # Resolve target path safely relative to root
        if os.path.isabs(filepath):
            target_path = os.path.abspath(os.path.realpath(filepath))
        else:
            target_path = os.path.abspath(os.path.realpath(os.path.join(abs_root, filepath)))
            
        return compact_file(target_path, skeleton_mode=True)

    def get_compressed_file(filepath: str) -> str:
        """Retrieves file content with comments, docstrings, and boilerplate imports stripped.
        
        Args:
            filepath: The relative or absolute path of the file to retrieve.
        """
        from context_compactor.compactor import compact_file
        if os.path.isabs(filepath):
            target_path = os.path.abspath(os.path.realpath(filepath))
        else:
            target_path = os.path.abspath(os.path.realpath(os.path.join(abs_root, filepath)))
            
        return compact_file(target_path, skeleton_mode=False)

    def get_file_relations(filepath: str) -> str:
        """Gets files that import or are imported by the specified file.
        
        Args:
            filepath: The relative or absolute path of the file.
        """
        index_path = os.path.join(abs_root, ".context_compactor_index.json")
        if not os.path.exists(index_path):
            return "Index has not been built yet."
        
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                index_data = json.load(f)
        except Exception as e:
            return f"Error reading index: {e}"
            
        rel_path = os.path.relpath(os.path.abspath(os.path.realpath(filepath)), abs_root)
        rel_path_key = rel_path.replace(os.sep, "/")
        
        relations = index_data.get("relationships", {}).get(rel_path) or index_data.get("relationships", {}).get(rel_path_key)
        if not relations:
            for k, v in index_data.get("relationships", {}).items():
                if k.endswith(rel_path) or rel_path.endswith(k):
                    relations = v
                    rel_path_key = k
                    break
                    
        if not relations:
            return f"No relationship data found for file: {rel_path}"
            
        imports = relations.get("imports", [])
        imported_by = relations.get("imported_by", [])
        
        res = [f"File: {rel_path_key}"]
        res.append("Imports (Dependencies):")
        if imports:
            res.extend(f" - {imp}" for imp in imports)
        else:
            res.append(" - None")
            
        res.append("Imported By (Dependents):")
        if imported_by:
            res.extend(f" - {dep}" for dep in imported_by)
        else:
            res.append(" - None")
            
        return "\n".join(res)

    return [query_ast_index, get_file_skeleton, get_compressed_file, get_file_relations]

async def start_agent_chat(root_dir: str, prompt: str = None):
    """Starts the safe agent and executes either a single query or interactive chat."""
    check_auth()
    
    config = LocalAgentConfig(
        system_instructions=(
            "You are an expert codebase navigation assistant. Your goal is to help developers "
            "search, understand, and navigate local repositories efficiently. You have access to "
            "custom tools to query symbol indexes, look at file skeletons (class/method signatures "
            "only), and retrieve compressed file contents (stripped of boilerplate imports, "
            "comments, and docstrings). Prefer using get_file_skeleton first to get an overview of a file "
            "before fetching full compressed contents with get_compressed_file. "
            "Strict safety policies restrict your filesystem access to the targeted project root."
        ),
        tools=create_tools(root_dir),
        policies=get_security_policies(root_dir),
    )
    
    async with Agent(config) as agent:
        if prompt:
            # Single prompt mode
            response = await agent.chat(prompt)
            async for token in response:
                sys.stdout.write(token)
                sys.stdout.flush()
            print()
        else:
            # Interactive terminal loop mode
            print("Starting Context-Compactor Chat Session...")
            print("Type 'exit' or 'quit' to end the session.")
            await run_interactive_loop(agent)
