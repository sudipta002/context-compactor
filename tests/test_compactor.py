from context_compactor.compactor import compact_python_code, generate_python_skeleton

def test_strip_comments_and_docstrings():
    code = (
        "def my_func():\n"
        "    \"\"\"This is a docstring.\"\"\"\n"
        "    # This is a comment\n"
        "    x = 42  # Inline comment\n"
        "    return x\n"
    )
    compacted = compact_python_code(code)
    # Check that comments and docstring are removed, code is clean
    assert "docstring" not in compacted
    assert "comment" not in compacted
    assert "x = 42" in compacted
    assert "return x" in compacted

def test_strip_boilerplate_imports():
    code = (
        "import os\n"
        "import sys\n"
        "import my_custom_module\n"
        "from typing import List\n"
        "from my_package import util\n"
    )
    compacted = compact_python_code(code, strip_boilerplate=True)
    # Boilerplate imports should be gone
    assert "import os" not in compacted
    assert "import sys" not in compacted
    assert "typing" not in compacted
    # Custom imports should be preserved
    assert "my_custom_module" in compacted
    assert "my_package" in compacted

def test_generate_skeleton():
    code = (
        "class MyClass:\n"
        "    \"\"\"Class docstring\"\"\"\n"
        "    def method_a(self, x: int):\n"
        "        \"\"\"Method docstring\"\"\"\n"
        "        y = x + 1\n"
        "        return y\n"
        "def top_func():\n"
        "    print('hello')\n"
    )
    skeleton = generate_python_skeleton(code)
    # Sig should exist, body should be pass, docstrings gone
    assert "class MyClass:" in skeleton
    assert "def method_a(self, x: int):" in skeleton
    assert "def top_func():" in skeleton
    assert "y = x + 1" not in skeleton
    assert "print('hello')" not in skeleton
    assert "docstring" not in skeleton
    assert "pass" in skeleton

def test_indexer_relationships_and_layout(tmp_path):
    # Create a temporary workspace with src layout
    root_dir = tmp_path
    src_dir = root_dir / "src"
    pkg_dir = src_dir / "my_pkg"
    pkg_dir.mkdir(parents=True)
    
    # Write init file
    (pkg_dir / "__init__.py").write_text("# package")
    
    # Write module A (uses absolute import from package)
    (pkg_dir / "module_a.py").write_text(
        "from my_pkg.module_b import func_b\n"
        "def func_a():\n"
        "    return func_b()\n"
    )
    
    # Write module B (uses relative import)
    (pkg_dir / "module_b.py").write_text(
        "from .module_c import func_c\n"
        "def func_b():\n"
        "    return func_c()\n"
    )
    
    # Write module C
    (pkg_dir / "module_c.py").write_text(
        "def func_c():\n"
        "    return 42\n"
    )
    
    from context_compactor.indexer import CodebaseIndexer
    indexer = CodebaseIndexer(str(root_dir))
    indexer.build_index()
    
    index_data = indexer.load_index()
    
    # Check that paths in files use forward slashes
    assert "src/my_pkg/module_a.py" in index_data["files"]
    assert "src/my_pkg/module_b.py" in index_data["files"]
    assert "src/my_pkg/module_c.py" in index_data["files"]
    
    # Check relationships
    relationships = index_data["relationships"]
    
    # module_a.py imports module_b.py
    assert "src/my_pkg/module_b.py" in relationships["src/my_pkg/module_a.py"]["imports"]
    assert "src/my_pkg/module_a.py" in relationships["src/my_pkg/module_b.py"]["imported_by"]
    
    # module_b.py imports module_c.py (via relative import)
    assert "src/my_pkg/module_c.py" in relationships["src/my_pkg/module_b.py"]["imports"]
    assert "src/my_pkg/module_b.py" in relationships["src/my_pkg/module_c.py"]["imported_by"]
