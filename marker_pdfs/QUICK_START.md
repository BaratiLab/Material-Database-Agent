# Marker quick start

Use the [extraction guide](../docs/extraction.md) to install the environment and register the server with your agent. Input folders are numbered by paper. For example, an article and its supplement can share an input folder.

| Input PDF under `PDF_BASE_DIR` | Converted directory under `OUTPUT_BASE_DIR` |
|---|---|
| `1/file1.pdf` | `1/file1/` |
| `12/file12.pdf` | `12/file12/` |
| `12/supp12.pdf` | `12/supp12/` |

Call `convert_pdfs_to_markdown` with the folder numbers to process, or `convert_all_pdfs_to_markdown` for all numbered folders. If conversion fails, inspect `OUTPUT_BASE_DIR/{folder_number}/{pdf_name}_marker.log` and check that `MARKER_CHUNK_CONVERT_BIN` points to the installed converter.
