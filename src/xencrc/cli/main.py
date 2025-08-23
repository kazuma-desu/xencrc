"""Main CLI entry point."""

import click

from .. import __version__
from .edit import edit
from .verify import verify
from .sfv import sfv


@click.group()
@click.option(
    '--recursive', '-R',
    is_flag=True,
    help='Process directories recursively'
)
@click.option(
    '--exclude', '-x',
    multiple=True,
    help='Exclude patterns (can be used multiple times)'
)
@click.version_option(version=__version__)
@click.pass_context
def cli(ctx, recursive, exclude):
    """XenCRC - Manage CRC32 checksums in filenames and SFV files.
    
    A comprehensive command-line tool for managing CRC32 checksums in filenames
    and SFV (Simple File Verification) files. Supports adding, removing, and
    verifying checksums with rich terminal output and progress indication.
    
    \b
    Global Options:
    --recursive: Process directories recursively, including all subdirectories
    --exclude: Exclude files matching the specified patterns (can be used multiple times)
    
    \b
    Examples:
    # Add CRC32 to all video files recursively
    xencrc --recursive edit add *.mkv
    
    # Verify files excluding temporary files  
    xencrc --exclude "*.tmp" verify filename *.mp4
    
    # Create SFV file for all files except backups
    xencrc --exclude "*.bak" --exclude "*.old" sfv create *
    """
    # Store global options in context for subcommands
    ctx.ensure_object(dict)
    ctx.obj['recursive'] = recursive
    ctx.obj['exclude'] = list(exclude)


# Add command groups
cli.add_command(edit)
cli.add_command(verify)
cli.add_command(sfv)


if __name__ == "__main__":
    cli()
