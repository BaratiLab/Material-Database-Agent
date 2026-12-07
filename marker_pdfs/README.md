# Marker PDFs MCP Server

This MCP server processes individual PDF files one at a time from numbered folders under `PDF_BASE_DIR` and converts them to markdown with image extraction enabled.

## Features

- Processes PDFs one file at a time from numbered folders
- Outputs markdown to corresponding folders in `OUTPUT_BASE_DIR`
- Image extraction is enabled by default
- Supports processing specific folders or all folders at once

## Directory Structure

- Input: `$PDF_BASE_DIR/{folder_number}/`
- Output: `$OUTPUT_BASE_DIR/{folder_number}/`

## Tools Available

### 1. convert_pdfs_to_markdown
Convert PDFs from specific folders to markdown.

Parameters:
- `folder_numbers`: List of folder numbers to process (e.g., ['1', '2', '12'])
- `num_devices`: Number of devices for marker conversion (default: 3)
- `num_workers`: Number of workers for marker conversion (default: 7)
- `enable_images`: Whether to enable image extraction (default: True)

### 2. convert_all_pdfs_to_markdown
Convert ALL PDFs from all folders automatically.

Parameters:
- `num_devices`: Number of devices for marker conversion (default: 3)
- `num_workers`: Number of workers for marker conversion (default: 7)
- `enable_images`: Whether to enable image extraction (default: True)

## Installation and use

The [extraction guide](../docs/extraction.md) covers the environment, conversion tool paths, and registration with Claude Code or Codex.
