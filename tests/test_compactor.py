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
