import os
import ast
import json
from typing import Dict, Any, List

class ASTVisitor(ast.NodeVisitor):
    def __init__(self, content: str):
        self.content = content
        self.classes = []
        self.functions = []
        self.imports = []

    def visit_Import(self, node):
        for name in node.names:
            self.imports.append({
                "module": name.name,
                "names": [],
                "line": node.lineno
            })
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        module = node.module or ""
        names = [name.name for name in node.names]
        self.imports.append({
            "module": module,
            "names": names,
            "level": node.level,
            "line": node.lineno
        })
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        class_doc = ast.get_docstring(node) or ""
        methods = []
        
        # Traverse class body for methods
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                method_doc = ast.get_docstring(item) or ""
                args = [arg.arg for arg in item.args.args]
                methods.append({
                    "name": item.name,
                    "start_line": item.lineno,
                    "end_line": getattr(item, "end_lineno", item.lineno),
                    "docstring": method_doc,
                    "args": args
                })
        
        self.classes.append({
            "name": node.name,
            "start_line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "docstring": class_doc,
            "methods": methods
        })
        # Do not recurse into ClassDef body functions to avoid adding methods as top-level functions
        # But we still visit sub-classes if any (rare, but generic_visit handles it)
        for item in node.body:
            if not isinstance(item, ast.FunctionDef):
                self.visit(item)

    def visit_FunctionDef(self, node):
        # This only handles top-level functions because visit_ClassDef does not call generic_visit on FunctionDefs
        doc = ast.get_docstring(node) or ""
        args = [arg.arg for arg in node.args.args]
        self.functions.append({
            "name": node.name,
            "start_line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "docstring": doc,
            "args": args
        })
        self.generic_visit(node)

def parse_python_file(filepath: str) -> Dict[str, Any]:
    """Parses a python file and returns its AST structure."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        
        tree = ast.parse(content, filename=filepath)
        visitor = ASTVisitor(content)
        visitor.visit(tree)
        return {
            "classes": visitor.classes,
            "functions": visitor.functions,
            "imports": visitor.imports
        }
    except Exception as e:
        return {
            "error": str(e),
            "classes": [],
            "functions": [],
            "imports": []
        }

class CodebaseIndexer:
    def __init__(self, root_dir: str):
        self.root_dir = os.path.abspath(os.path.realpath(root_dir))
        self.index_file = os.path.join(self.root_dir, ".context_compactor_index.json")
        self.ignored_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist"}
        self.ignored_files = {".DS_Store", ".context_compactor_index.json"}

    def safe_scan(self, max_depth: int = 10) -> List[str]:
        """Safely scans the codebase, avoiding loops and path traversal."""
        files_to_index = []
        visited_dirs = set()
        
        def walk(current_dir: str, depth: int):
            if depth > max_depth:
                return
            
            try:
                real_current = os.path.realpath(current_dir)
                if real_current in visited_dirs:
                    return # Loop detected!
                visited_dirs.add(real_current)
                
                for entry in os.scandir(current_dir):
                    if entry.is_dir():
                        if entry.name not in self.ignored_dirs and not entry.name.startswith("."):
                            walk(entry.path, depth + 1)
                    elif entry.is_file():
                        if entry.name not in self.ignored_files:
                            # We focus on Python files for AST indexing, but record others
                            files_to_index.append(entry.path)
            except Exception:
                pass # Fail safe
                
        walk(self.root_dir, 0)
        return files_to_index

    def build_index(self):
        """Constructs AST map and serialized file relationships."""
        files = self.safe_scan()
        index_data = {
            "root": self.root_dir,
            "files": {},
            "relationships": {}
        }

        # First pass: parse AST for python files
        for filepath in files:
            rel_path = os.path.relpath(filepath, self.root_dir).replace(os.sep, "/")
            if filepath.endswith(".py"):
                ast_data = parse_python_file(filepath)
                index_data["files"][rel_path] = ast_data
            else:
                # Non-python files are indexed with empty details
                index_data["files"][rel_path] = {
                    "classes": [],
                    "functions": [],
                    "imports": []
                }

        # Second pass: build file relationship map
        # Map module names to relative filepaths
        module_to_file = {}
        for rel_path in index_data["files"]:
            if rel_path.endswith(".py"):
                module_name = rel_path[:-3].replace("/", ".")
                module_to_file[module_name] = rel_path
                # If module is inside src or lib directory, map it without the prefix as well
                parts = module_name.split(".")
                if parts and parts[0] in ("src", "lib"):
                    stripped_module_name = ".".join(parts[1:])
                    module_to_file[stripped_module_name] = rel_path
                # Also index packages (like package.submodule)
                for i in range(1, len(parts)):
                    parent_module = ".".join(parts[:i])
                    init_rel = "/".join(parts[:i] + ["__init__.py"])
                    if init_rel in index_data["files"]:
                        module_to_file[parent_module] = init_rel
                        if parts[0] in ("src", "lib") and i > 1:
                            stripped_parent = ".".join(parts[1:i])
                            module_to_file[stripped_parent] = init_rel

        # Initialize relationships
        for rel_path in index_data["files"]:
            index_data["relationships"][rel_path] = {
                "imports": [],
                "imported_by": []
            }

        # Populate imports and imported_by
        for rel_path, file_info in index_data["files"].items():
            for imp in file_info.get("imports", []):
                module = imp["module"]
                level = imp.get("level", 0)
                resolved_rel = None
                
                if level > 0:
                    # Resolve relative import
                    curr_module = rel_path[:-3].replace("/", ".")
                    curr_parts = curr_module.split(".")
                    if level <= len(curr_parts):
                        base_parts = curr_parts[:-level]
                        if module:
                            target_module = ".".join(base_parts + [module])
                        else:
                            target_module = ".".join(base_parts)
                        
                        if target_module in module_to_file:
                            resolved_rel = module_to_file[target_module]
                        elif target_module.startswith("src.") and target_module[4:] in module_to_file:
                            resolved_rel = module_to_file[target_module[4:]]
                        elif target_module.startswith("lib.") and target_module[4:] in module_to_file:
                            resolved_rel = module_to_file[target_module[4:]]
                else:
                    # Resolve absolute import
                    if module in module_to_file:
                        resolved_rel = module_to_file[module]
                    else:
                        # Check parent packages (e.g. from my_package.utils import X -> my_package.utils)
                        # We try to find the longest matching prefix
                        parts = module.split(".")
                        for i in range(len(parts), 0, -1):
                            prefix = ".".join(parts[:i])
                            if prefix in module_to_file:
                                resolved_rel = module_to_file[prefix]
                                break

                if resolved_rel and resolved_rel != rel_path:
                    if resolved_rel not in index_data["relationships"][rel_path]["imports"]:
                        index_data["relationships"][rel_path]["imports"].append(resolved_rel)
                    if rel_path not in index_data["relationships"][resolved_rel]["imported_by"]:
                        index_data["relationships"][resolved_rel]["imported_by"].append(rel_path)

        # Write index file
        with open(self.index_file, "w", encoding="utf-8") as f:
            json.dump(index_data, f, indent=2)

    def load_index(self) -> Dict[str, Any]:
        """Loads index from disk, building it if missing."""
        if not os.path.exists(self.index_file):
            self.build_index()
        try:
            with open(self.index_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            self.build_index()
            with open(self.index_file, "r", encoding="utf-8") as f:
                return json.load(f)
