import os
import sys
import click
import asyncio
from context_compactor.indexer import CodebaseIndexer
from context_compactor.compactor import compact_file
from context_compactor.agent import start_agent_chat

@click.group()
def main():
    """Context-Compactor: A CLI codebase navigator with context optimization and safe agents."""
    pass

@main.command()
@click.argument("path", default=".")
def index(path):
    """Safely index a codebase and parse class/function AST definitions."""
    click.echo(f"Scanning and indexing codebase at: {os.path.abspath(path)}...")
    indexer = CodebaseIndexer(path)
    indexer.build_index()
    
    # Load statistics
    try:
        index_data = indexer.load_index()
        num_files = len(index_data.get("files", {}))
        num_py = sum(1 for f in index_data["files"] if f.endswith(".py"))
        num_classes = 0
        num_functions = 0
        for info in index_data["files"].values():
            num_classes += len(info.get("classes", []))
            num_functions += len(info.get("functions", []))
            
        click.secho("Index successfully built!", fg="green", bold=True)
        click.echo(f"  Total files scanned: {num_files}")
        click.echo(f"  Python files parsed: {num_py}")
        click.echo(f"  Classes extracted:   {num_classes}")
        click.echo(f"  Functions extracted: {num_functions}")
    except Exception as e:
        click.secho(f"Failed to build index: {e}", fg="red")

@main.command()
@click.argument("filepath")
def skeleton(filepath):
    """Retrieve the class/function signatures skeleton of a file."""
    if not os.path.exists(filepath):
        click.secho(f"Error: File '{filepath}' does not exist.", fg="red")
        sys.exit(1)
        
    skel = compact_file(filepath, skeleton_mode=True)
    click.echo(skel)

@main.command()
@click.argument("filepath")
def compact(filepath):
    """Retrieve file content with docstrings, comments, and boilerplate removed."""
    if not os.path.exists(filepath):
        click.secho(f"Error: File '{filepath}' does not exist.", fg="red")
        sys.exit(1)
        
    comp = compact_file(filepath, skeleton_mode=False)
    click.echo(comp)

@main.command()
@click.argument("path", default=".")
@click.option("--prompt", "-p", help="Single prompt execution mode.")
def chat(path, prompt):
    """Start a secure AI-powered codebase navigation session."""
    # Ensure index exists
    indexer = CodebaseIndexer(path)
    if not os.path.exists(indexer.index_file):
        click.echo("AST index file not found. Building index first...")
        indexer.build_index()
        
    # Start the async agent chat
    try:
        asyncio.run(start_agent_chat(path, prompt))
    except KeyboardInterrupt:
        click.echo("\nSession ended.")
    except Exception as e:
        click.secho(f"Error starting chat session: {e}", fg="red")

if __name__ == "__main__":
    main()
