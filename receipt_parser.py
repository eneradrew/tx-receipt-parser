'''Utilities for summarizing Ethereum-style transaction receipts.'''

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def parse_quantity(value: Any) -> int:
    '''Return an integer from a decimal or 0x-prefixed JSON quantity.'''
    if value is None:
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise ValueError(f'non-integral quantity: {value!r}')
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return 0
        try:
            if text.lower().startswith('0x'):
                return int(text, 16)
            return int(text, 10)
        except ValueError as exc:
            raise ValueError(f'invalid quantity: {value!r}') from exc
    raise ValueError(f'unsupported quantity type: {type(value).__name__}')


def is_failed(receipt: Mapping[str, Any]) -> bool:
    '''Interpret common receipt status encodings.'''
    status = receipt.get('status')
    if status is None:
        return False
    if isinstance(status, bool):
        return not status
    if isinstance(status, int):
        return status == 0
    text = str(status).strip().lower()
    if text in {'0x0', '0', 'false', 'failed', 'failure'}:
        return True
    if text in {'0x1', '1', 'true', 'success', 'succeeded'}:
        return False
    raise ValueError(f'unsupported status: {status!r}')


def log_count(receipt: Mapping[str, Any]) -> int:
    '''Count log entries in a receipt.'''
    logs = receipt.get('logs', [])
    if logs is None:
        return 0
    if not isinstance(logs, list):
        raise ValueError('receipt logs must be a list')
    return len(logs)


def receipt_list(payload: Any) -> list[Mapping[str, Any]]:
    '''Normalize a JSON payload to a list of receipt mappings.'''
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, Mapping):
        for key in ('receipts', 'result', 'data'):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                items = candidate
                break
        else:
            items = [payload]
    else:
        raise ValueError('payload must be a receipt object or an array')
    if not all(isinstance(item, Mapping) for item in items):
        raise ValueError('every receipt must be a JSON object')
    return list(items)


def load_receipts(path: Path) -> list[Mapping[str, Any]]:
    '''Read receipts from a UTF-8 JSON file.'''
    with path.open('r', encoding='utf-8') as handle:
        return receipt_list(json.load(handle))


def summarize(receipt: Mapping[str, Any]) -> dict[str, Any]:
    '''Build a compact summary for one receipt.'''
    tx_hash = receipt.get('transactionHash') or receipt.get('hash') or '<unknown>'
    return {
        'transactionHash': str(tx_hash),
        'blockNumber': receipt.get('blockNumber'),
        'gasUsed': parse_quantity(receipt.get('gasUsed')),
        'logCount': log_count(receipt),
        'failed': is_failed(receipt),
    }


def format_summary(item: Mapping[str, Any]) -> str:
    '''Format one summary as a single line.'''
    status = 'failed' if item['failed'] else 'ok'
    block = item['blockNumber']
    block_text = '?' if block is None else str(block)
    return 'tx={} block={} gas={} logs={} status={}'.format(
        item['transactionHash'],
        block_text,
        item['gasUsed'],
        item['logCount'],
        status,
    )


def build_parser() -> argparse.ArgumentParser:
    '''Create the command-line parser.'''
    parser = argparse.ArgumentParser(
        prog='receipt',
        description='Summarize gas used and log counts from transaction receipts.',
    )
    parser.add_argument('path', type=Path, help='receipt JSON file')
    parser.add_argument(
        '--failed-only',
        action='store_true',
        help='show only receipts whose status is failed',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the CLI and return an exit status.'''
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.path)
        summaries = [summarize(receipt) for receipt in receipts]
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    if args.failed_only:
        summaries = [item for item in summaries if item['failed']]
    for item in summaries:
        print(format_summary(item))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
