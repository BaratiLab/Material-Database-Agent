# Bulk-modulus passage benchmark

This workflow also includes a comparison against the Polak and Morgan (2024) ChatExtract benchmark for text-based extraction of bulk modulus values. This benchmark is not one of the two main multimodal MDA datasets; it is used as a previous-generation baseline for constrained text-only extraction.

The local spreadsheet is [BulkModulus_test_database_MPPolak_DMorgan.xlsx](BulkModulus_test_database_MPPolak_DMorgan.xlsx). It contains two sheets:

- `Positive` - 179 labeled rows from 63 papers. Columns are `passage`, `sentence`, `previous_sentence`, `title`, `doi`, `material`, `value`, and `unit`. These rows contain positive examples where a material and bulk modulus value are annotated. All units are `GPa`; the parsed numeric values range from 9.6 to 843.0 GPa.
- `Negative` - 1,912 rows from the same 63 papers. Columns are `passage`, `sentence`, `previous_sentence`, `title`, and `doi`. These rows provide paper context that should not be extracted as positive material-bulk-modulus records.

The bulk modulus extraction workflow uses this spreadsheet with ten independent subagents. The prompt instructs the agents to read each row of the `passage` column, group rows by shared DOI values, and extract the unique material and bulk modulus values for each row. Opus 4.6 is evaluated on this benchmark at 99.23% precision and 100% recall, compared with the 2024 ChatExtract GPT-4 result of 90.8% precision and 87.7% recall.
