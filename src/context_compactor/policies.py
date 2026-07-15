import os
from google.antigravity.hooks import policy

def is_safe_path(path_str: str, root_dir: str) -> bool:
    """Checks if a path resolves inside the root directory, preventing path traversal."""
    try:
        # Get absolute canonical root
        abs_root = os.path.abspath(os.path.realpath(root_dir))
        
        # If absolute path, resolve it directly; if relative, resolve it relative to root
        if os.path.isabs(path_str):
            abs_path = os.path.abspath(os.path.realpath(path_str))
        else:
            abs_path = os.path.abspath(os.path.realpath(os.path.join(abs_root, path_str)))
            
        # Check if abs_path is within abs_root
        return os.path.commonpath([abs_root, abs_path]) == abs_root
    except Exception:
        return False
def is_sensitive_file(path_str: str) -> bool:
    """Checks if a path refers to a sensitive configuration or credential file."""
    try:
        basename = os.path.basename(path_str)
        # Block env files, git credentials, ssh keys, and known configs containing tokens
        if basename.startswith(".env") or basename in [".git-credentials", ".npmrc", ".pypirc", ".netrc"]:
            return True
        # Block if accessing .ssh directory or .git repository contents
        path_parts = path_str.replace("\\", "/").split("/")
        if ".ssh" in path_parts or ".git" in path_parts:
            return True
    except Exception:
        pass
    return False

def path_traversal_predicate(args: dict, root_dir: str) -> bool:
    """Predicate to check if any path argument is outside the root directory or accesses sensitive files."""
    for key, value in args.items():
        # Check strings
        if isinstance(value, str):
            is_path_arg = any(term in key.lower() for term in ["path", "file", "dir", "src", "dest", "target", "location", "uri"])
            has_traversal = ".." in value or os.path.isabs(value) or value.startswith("/") or value.startswith("\\")
            if is_path_arg or has_traversal:
                if not is_safe_path(value, root_dir) or is_sensitive_file(value):
                    return True  # Deny
        # Check lists of strings (e.g., paths=...)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    is_path_arg = any(term in key.lower() for term in ["path", "file", "dir", "src", "dest", "target", "location", "uri"])
                    has_traversal = ".." in item or os.path.isabs(item) or item.startswith("/") or item.startswith("\\")
                    if is_path_arg or has_traversal:
                        if not is_safe_path(item, root_dir) or is_sensitive_file(item):
                            return True  # Deny
    return False

def infinite_loop_predicate(args: dict, root_dir: str, max_depth: int = 10) -> bool:
    """Predicate to check directory scanning paths for loops or excessive depth."""
    for key, value in args.items():
        if isinstance(value, str) and any(term in key.lower() for term in ["path", "dir", "location", "uri"]):
            try:
                abs_root = os.path.abspath(os.path.realpath(root_dir))
                if os.path.isabs(value):
                    abs_path = os.path.abspath(os.path.realpath(value))
                else:
                    abs_path = os.path.abspath(os.path.realpath(os.path.join(abs_root, value)))

                # Check for path traversal and sensitive files first
                if not is_safe_path(value, root_dir) or is_sensitive_file(value):
                    return True # Deny

                # Get relative path components
                if os.path.isabs(value):
                    rel_val = os.path.relpath(value, abs_root)
                else:
                    rel_val = value
                
                rel_val = os.path.normpath(rel_val)
                if rel_val in (".", ""):
                    continue
                    
                components = rel_val.split(os.sep)
                
                # Verify depth
                if len(components) > max_depth:
                    return True # Deny: too deep
                
                # Trace path component-by-component to find symlink loops
                current_path = abs_root
                visited = {abs_root}
                for comp in components:
                    if comp in (".", ""):
                        continue
                    if comp == "..":
                        next_path = os.path.dirname(current_path)
                    else:
                        next_path = os.path.join(current_path, comp)
                        
                    resolved_next = os.path.abspath(os.path.realpath(next_path))
                    if resolved_next in visited:
                        return True # Loop detected!
                    visited.add(resolved_next)
                    current_path = resolved_next

            except Exception:
                return True  # Fail secure
    return False

def get_security_policies(root_dir: str):
    """Returns a list of strict declarative security policies for the agent."""
    return [
        # Deny all commands that execute shell commands (safety first)
        policy.deny("run_command", name="deny_shell_execution"),
        
        # Deny any tool if a path traversal is attempted
        policy.deny("*", when=lambda args: path_traversal_predicate(args, root_dir), name="block_path_traversal"),
        
        # Guard list_directory, search_directory, find_file against infinite loops or excessive depths
        policy.deny("list_directory", when=lambda args: infinite_loop_predicate(args, root_dir), name="prevent_loop_list"),
        policy.deny("search_directory", when=lambda args: infinite_loop_predicate(args, root_dir), name="prevent_loop_search"),
        policy.deny("find_file", when=lambda args: infinite_loop_predicate(args, root_dir), name="prevent_loop_find"),
    ]
