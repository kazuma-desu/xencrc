# XenCRC

A comprehensive command-line tool for managing CRC32 checksums in filenames and SFV (Simple File Verification) files. XenCRC provides an intuitive interface for verifying, adding, and removing checksums while offering both simple CLI output and rich terminal interfaces.

## Features

### Core Functionality
- **Filename CRC32 Management**: Add, remove, and verify CRC32 checksums embedded in filenames
- **SFV File Operations**: Create and verify SFV files for batch file integrity checking
- **Multiple Format Support**: Handles various CRC32 formatting conventions (brackets, parentheses, etc.)
- **Pattern Detection**: Intelligent CRC32 pattern recognition with safe/unsafe pattern modes

### User Experience
- **Rich Terminal Output**: Colored output and progress indicators using Rich library
- **Recursive Processing**: Directory traversal with pattern exclusions
- **Dry-run Mode**: Preview changes before execution
- **Flexible Configuration**: Multi-source configuration system (environment, config files)

### Safety & Reliability
- **Graceful Error Handling**: Comprehensive error handling with user-friendly messages
- **Signal Handling**: Proper cleanup on interruption (Ctrl+C)
- **Temporary File Management**: Automatic cleanup to prevent partial/corrupted files
- **Validation**: Input validation and CRC32 format verification

## Installation

### Using uv (recommended)

```bash
uv add xencrc
```

### Using pip

```bash
pip install xencrc
```

### Development Installation

```bash
git clone https://github.com/xencrc/xencrc.git
cd xencrc
uv sync
```

## Quick Start

### Basic Operations

```bash
# Add CRC32 to video files
xencrc edit add *.mkv

# Remove CRC32 from filenames (preview first)
xencrc edit remove *.mkv --dry-run

# Verify file integrity
xencrc verify filename *.mkv

# Create SFV file for a release
xencrc sfv create *.mkv --output release.sfv
```

### Global Options

```bash
# Process directories recursively
xencrc --recursive edit add **/*.mp4

# Exclude temporary files
xencrc --exclude "*.tmp" --exclude "*.bak" verify filename *

# Combine options
xencrc --recursive --exclude "*.log" sfv create .
```

## Usage Guide

### Filename Operations

#### Adding CRC32 Checksums

```bash
# Basic usage - adds [ABCD1234] before extension
xencrc edit add *.mkv

# Custom format
xencrc edit add *.mp4 --format "({crc})" --position end

# Force overwrite existing checksums
xencrc edit add *.avi --force

# Preview changes without executing
xencrc edit add *.mkv --dry-run

# Allow unsafe patterns (use with caution)
xencrc edit add *.mkv --unsafe-patterns
```

#### Removing CRC32 Checksums

```bash
# Remove detected CRC32 patterns
xencrc edit remove *.mkv

# Remove all CRC-like patterns
xencrc edit remove *.mp4 --all

# Use custom pattern
xencrc edit remove *.avi --pattern "custom_regex"

# Preview removals
xencrc edit remove *.mkv --dry-run
```

#### Verifying Checksums

```bash
# Verify CRC32 in filenames
xencrc verify filename *.mkv

# Quiet mode - only show failures
xencrc verify filename *.mp4 --quiet

# Verbose output
xencrc verify filename *.avi --verbose

# Continue on errors
xencrc verify filename *.mkv --continue
```

### SFV Operations

#### Creating SFV Files

```bash
# Create SFV file with default name
xencrc sfv create *.mkv

# Specify output file
xencrc sfv create *.mp4 --output release.sfv

# Add comment to SFV header
xencrc sfv create *.avi --comment "Release files for XYZ"

# Use relative paths
xencrc sfv create *.mkv --relative --output files.sfv
```

#### Verifying SFV Files

```bash
# Verify all files in SFV
xencrc verify sfv release.sfv

# Continue verification after failures
xencrc verify sfv release.sfv --continue

# Quiet mode
xencrc verify sfv release.sfv --quiet
```

## Configuration

XenCRC supports configuration through multiple sources (in order of precedence):

1. Command-line options
2. Project config file (`.xencrc.conf`)
3. User config file (`~/.xencrc.conf`)
4. Environment variables
5. Built-in defaults

### Configuration File Format

Create `.xencrc.conf` in your project directory or home directory:

```ini
# Performance settings
chunk_size=65536
max_parallel_files=4

# Default formatting
default_crc_format=[{crc}]
default_position=before-ext

# UI preferences
use_colors=true
show_progress=true

# File handling
follow_symlinks=false
max_file_size=1073741824

# Safety settings
allow_unsafe_patterns=false
backup_on_modify=false
```

### Environment Variables

```bash
# Performance
export XENCRC_CHUNK_SIZE=32768
export XENCRC_MAX_PARALLEL=8

# Formatting
export XENCRC_CRC_FORMAT="({crc})"
export XENCRC_POSITION=end

# UI
export XENCRC_USE_COLORS=false
export XENCRC_SHOW_PROGRESS=true

# Safety
export XENCRC_UNSAFE_PATTERNS=false
export XENCRC_BACKUP_ON_MODIFY=true

# Logging
export XENCRC_LOG_LEVEL=DEBUG
```

## Advanced Usage

### Pattern Matching

XenCRC supports both safe and unsafe CRC32 patterns:

**Safe Patterns** (default):
- `[ABCD1234]` - Square brackets
- `(ABCD1234)` - Parentheses

**Unsafe Patterns** (enabled with `--unsafe-patterns`):
- `_ABCD1234` - Underscore prefix
- `.ABCD1234` - Dot prefix
- `-ABCD1234` - Dash prefix
- `~ABCD1234` - Tilde prefix

### Recursive Processing

```bash
# Process all video files recursively
xencrc --recursive edit add . --pattern "*.{mkv,mp4,avi}"

# Exclude directories and file types
xencrc --recursive --exclude "*.tmp" --exclude "backup/*" verify filename .
```

### Batch Operations

```bash
# Process multiple file types
xencrc edit add *.{mkv,mp4,avi,wmv}

# Create comprehensive SFV for release
xencrc --recursive --exclude "*.nfo" --exclude "*.txt" sfv create . --output complete.sfv
```

## Error Handling

XenCRC provides comprehensive error handling:

- **File Access Errors**: Permission denied, file locked, etc.
- **Format Validation**: Invalid CRC32 formats, malformed SFV files
- **Pattern Errors**: Invalid regex patterns, no matches found
- **Configuration Errors**: Invalid config values, missing files
- **Interruption Handling**: Graceful cleanup on Ctrl+C

### Exit Codes

- `0` - Success
- `1` - General error
- `2` - Configuration error
- `130` - Interrupted by user (Ctrl+C)

## Examples

### Media Collection Management

```bash
# Add CRC32 to all video files in collection
xencrc --recursive edit add /media/videos --format "[{crc}]"

# Verify integrity of downloaded files
xencrc verify filename /downloads/*.mkv --continue

# Create release SFV
xencrc sfv create /release/*.mkv --output /release/files.sfv --comment "Release v1.0"
```

### Software Distribution

```bash
# Verify downloaded software
xencrc verify sfv software.sfv --verbose

# Add checksums to distribution files
xencrc edit add *.{exe,dll,zip} --format "_{crc}" --position end
```

### Data Archival

```bash
# Create comprehensive verification file
xencrc --recursive --exclude "*.log" sfv create /archive --output archive.sfv

# Verify archive integrity
xencrc verify sfv archive.sfv --continue --verbose
```

## Development

### Project Structure

```
src/xencrc/
├── __init__.py          # Package metadata and version
├── __main__.py          # Main entry point with error handling
├── cli/                 # Command-line interface layer
│   ├── __init__.py
│   ├── main.py          # Click-based CLI commands
│   ├── edit.py          # Edit command implementation
│   ├── verify.py        # Verify command implementation
│   └── sfv.py           # SFV command implementation
├── core/                # Core business logic
│   ├── __init__.py
│   ├── crc32.py         # CRC32 calculation utilities
│   ├── filename.py      # Filename manipulation operations
│   ├── models.py        # Data models and enums
│   ├── patterns.py      # CRC32 pattern detection/management
│   └── sfv.py           # SFV file operations
├── ui/                  # User interface components
│   ├── __init__.py
│   ├── progress.py      # Progress tracking utilities
│   └── rich_output.py   # Rich terminal output
└── utils/               # Shared utilities
    ├── __init__.py
    ├── exceptions.py    # Custom exception hierarchy
    └── file_ops.py      # File operation utilities
```

### Development Setup

```bash
# Clone and setup development environment
git clone https://github.com/xencrc/xencrc.git
cd xencrc
uv sync
```

### Testing

```bash
# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=xencrc --cov-report=term-missing

# Run specific test file
uv run pytest tests/test_filename.py

# Run tests with verbose output
uv run pytest -v
```

### Code Quality

```bash
# Format code
uv run black src/xencrc tests

# Lint code
uv run ruff check src/xencrc tests

# Fix auto-fixable linting issues
uv run ruff check --fix src/xencrc tests

# Type checking
uv run mypy src/xencrc
```

### Building and Distribution

```bash
# Build distribution packages
uv build

# Install in development mode
uv sync

# Install from source
pip install -e .
```

### Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass (`uv run pytest`)
6. Run code quality checks (`uv run black . && uv run ruff check . && uv run mypy src/xencrc`)
7. Commit your changes (`git commit -m 'Add amazing feature'`)
8. Push to the branch (`git push origin feature/amazing-feature`)
9. Open a Pull Request

### Architecture

XenCRC follows a layered architecture:

- **CLI Layer**: Click-based command interface handling user input
- **Core Layer**: Business logic for CRC32 operations, file handling, and SFV management
- **UI Layer**: Rich terminal output and progress indication
- **Utils Layer**: Shared utilities, exceptions, and file operations

The application uses:
- **Click** for CLI framework
- **Rich** for terminal output and progress bars
- **pycrc32** for CRC32 calculations
- **pathlib** for cross-platform path handling

## Troubleshooting

### Common Issues

**Permission Errors**
```bash
# Ensure you have write permissions
chmod +w /path/to/files
```

**Large File Processing**
```bash
# Increase chunk size for better performance
export XENCRC_CHUNK_SIZE=131072
```

**Memory Usage**
```bash
# Reduce parallel processing
export XENCRC_MAX_PARALLEL=2
```

**Pattern Matching Issues**
```bash
# Enable unsafe patterns if needed
xencrc edit remove *.mkv --unsafe-patterns
```

### Debug Mode

```bash
# Enable debug logging
export XENCRC_LOG_LEVEL=DEBUG
xencrc verify filename *.mkv
```

### Performance Tuning

For large file collections:

```bash
# Optimize for performance
export XENCRC_CHUNK_SIZE=262144
export XENCRC_MAX_PARALLEL=8
export XENCRC_SHOW_PROGRESS=true
```

## License

MIT License - see LICENSE file for details.

## Changelog

### v1.0.0
- Initial release
- Complete CLI interface with edit, verify, and sfv commands
- Rich terminal output with progress indicators
- Comprehensive configuration system
- Signal handling and graceful cleanup
- Extensive test coverage (400+ tests)
- Support for multiple CRC32 formats and patterns
- Recursive directory processing
- SFV file creation and verification

## Support

- **Issues**: [GitHub Issues](https://github.com/xencrc/xencrc/issues)
- **Documentation**: This README and `--help` commands
- **Contributing**: See Contributing section above

## Related Projects

- **SFV Tools**: Traditional SFV utilities
- **HashCheck**: Windows shell extension for file verification
- **RapidCRC**: Windows CRC verification tool