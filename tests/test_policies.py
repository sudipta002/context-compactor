import os
from context_compactor.policies import path_traversal_predicate, infinite_loop_predicate

def test_path_traversal_predicate():
    root_dir = "/Users/sudiptaghosh/Documents/VS_Code_Project/context-compactor"
    
    # 1. Safe relative path
    args_safe_rel = {"filepath": "indexer.py"}
    assert not path_traversal_predicate(args_safe_rel, root_dir)
    
    # 2. Safe absolute path
    args_safe_abs = {"AbsolutePath": os.path.join(root_dir, "indexer.py")}
    assert not path_traversal_predicate(args_safe_abs, root_dir)
    
    # 3. Path traversal relative
    args_traversal_rel = {"filepath": "../model-merge-recipe/README.md"}
    assert path_traversal_predicate(args_traversal_rel, root_dir)
    
    # 4. Path traversal absolute
    args_traversal_abs = {"TargetFile": "/etc/passwd"}
    assert path_traversal_predicate(args_traversal_abs, root_dir)
    
    # 5. List of paths (one bad)
    args_list = {"paths": ["indexer.py", "../../bad.py"]}
    assert path_traversal_predicate(args_list, root_dir)
    
    # 6. Sensitive files (blocked)
    assert path_traversal_predicate({"filepath": ".env"}, root_dir)
    assert path_traversal_predicate({"filepath": "subdir/.env.local"}, root_dir)
    assert path_traversal_predicate({"filepath": ".git-credentials"}, root_dir)
    assert path_traversal_predicate({"filepath": ".ssh/id_rsa"}, root_dir)
    assert path_traversal_predicate({"filepath": "foo/bar/.git/config"}, root_dir)

def test_infinite_loop_predicate(tmp_path):
    # Setup test workspace in temp dir
    root_dir = str(tmp_path)
    
    # 1. Normal path - safe
    args = {"DirectoryPath": "subdir"}
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    assert not infinite_loop_predicate(args, root_dir)
    
    # 2. Too deep path - denied
    deep_path = "a/b/c/d/e/f/g/h/i/j/k/l"
    args_deep = {"DirectoryPath": deep_path}
    assert infinite_loop_predicate(args_deep, root_dir, max_depth=5)
    
    # 3. Cycle symlink loop - denied
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    # Create symlink pointing to parent or itself inside it
    link_path = loop_dir / "cycle"
    os.symlink("..", link_path)
    
    # Scanning a subdirectory containing cycle should match loop detection
    args_loop = {"DirectoryPath": "loop/cycle/loop/cycle"}
    assert infinite_loop_predicate(args_loop, root_dir)

def test_path_traversal_non_path_key():
    root_dir = "/Users/sudiptaghosh/Documents/VS_Code_Project/context-compactor"
    # Even if key is named 'query', value containing path traversal should be denied.
    assert path_traversal_predicate({"query": "../../etc/passwd"}, root_dir)
    assert path_traversal_predicate({"query": "/etc/passwd"}, root_dir)
    
    # A regular query without traversal should be allowed.
    assert not path_traversal_predicate({"query": "MyClass"}, root_dir)

def test_check_auth_raises_value_error(monkeypatch):
    from context_compactor.agent import check_auth
    import pytest
    
    # Temporarily remove GEMINI_API_KEY from environment
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    
    with pytest.raises(ValueError) as excinfo:
        check_auth()
    assert "GEMINI_API_KEY is not set" in str(excinfo.value)
