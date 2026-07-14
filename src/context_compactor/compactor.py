import ast
import re

BOILERPLATE_MODULES = {
    "os", "sys", "json", "time", "datetime", "typing", "collections", 
    "math", "re", "functools", "itertools", "io", "logging", "pathlib", "asyncio"
}

class CompactorTransformer(ast.NodeTransformer):
    def __init__(self, strip_docstrings: bool = True, strip_boilerplate: bool = True):
        super().__init__()
        self.strip_docstrings = strip_docstrings
        self.strip_boilerplate = strip_boilerplate

    def visit_Module(self, node):
        self.generic_visit(node)
        if self.strip_docstrings and node.body:
            if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body.pop(0)
        return node

    def visit_ClassDef(self, node):
        self.generic_visit(node)
        if self.strip_docstrings and node.body:
            if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body.pop(0)
        return node

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        if self.strip_docstrings and node.body:
            if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body.pop(0)
        return node

    def visit_AsyncFunctionDef(self, node):
        self.generic_visit(node)
        if self.strip_docstrings and node.body:
            if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                node.body.pop(0)
        return node

    def visit_Import(self, node):
        if not self.strip_boilerplate:
            return node
        new_names = [name for name in node.names if name.name.split('.')[0] not in BOILERPLATE_MODULES]
        if not new_names:
            return None
        node.names = new_names
        return node

    def visit_ImportFrom(self, node):
        if not self.strip_boilerplate:
            return node
        if node.module and node.module.split('.')[0] in BOILERPLATE_MODULES:
            return None
        return node

class SkeletonTransformer(ast.NodeTransformer):
    def visit_FunctionDef(self, node):
        node.body = [ast.Pass()]
        return node

    def visit_AsyncFunctionDef(self, node):
        node.body = [ast.Pass()]
        return node

def compact_python_code(code_str: str, strip_docstrings: bool = True, strip_boilerplate: bool = True) -> str:
    """Compacts Python code by removing comments, docstrings, and boilerplate imports."""
    try:
        tree = ast.parse(code_str)
        transformer = CompactorTransformer(strip_docstrings, strip_boilerplate)
        transformed_tree = transformer.visit(tree)
        # ast.unparse automatically removes comments since comments aren't in the AST
        return ast.unparse(transformed_tree)
    except Exception as e:
        # Fallback to simple regex if code fails to parse (e.g. invalid syntax during editing)
        return clean_code_regex(code_str)

def generate_python_skeleton(code_str: str) -> str:
    """Generates class and method skeletons for Python code, stripping implementation details."""
    try:
        tree = ast.parse(code_str)
        # First remove docstrings/boilerplate
        compactor = CompactorTransformer(strip_docstrings=True, strip_boilerplate=True)
        tree = compactor.visit(tree)
        # Then convert bodies to Pass
        skeleton_transformer = SkeletonTransformer()
        tree = skeleton_transformer.visit(tree)
        return ast.unparse(tree)
    except Exception as e:
        return f"# Error generating skeleton: {e}\n" + clean_code_regex(code_str)

def clean_code_regex(code_str: str) -> str:
    """Fallback regex-based cleaner for stripping single-line comments."""
    lines = []
    for line in code_str.splitlines():
        # Strip inline comments (be careful with comments inside string quotes)
        stripped = re.sub(r'#.*$', '', line).rstrip()
        if stripped:
            lines.append(stripped)
    return "\n".join(lines)

def compact_file(filepath: str, skeleton_mode: bool = False) -> str:
    """Reads a file, detects its type, and returns its compacted version."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return f"# Error reading file: {e}"

    if filepath.endswith(".py"):
        if skeleton_mode:
            return generate_python_skeleton(content)
        else:
            return compact_python_code(content)
    else:
        # For non-python files, do basic regex comment cleaning
        return clean_code_regex(content)
