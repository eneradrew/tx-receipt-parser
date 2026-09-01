# tx-receipt-parser

Tx receipt parser for JSON exports of Ethereum-style transaction receipts. It reads a receipt object or an array, extracts `gasUsed`, and reports the number of log entries; `--failed-only` restricts output to receipts whose status is zero.

The implementation is deliberately small: `receipt_parser.py` exposes loading, normalization, and formatting functions, while `tests/` exercises hexadecimal quantities, nested payloads, and CLI filtering.

```sh
python receipt_parser.py receipts.json --failed-only
```
