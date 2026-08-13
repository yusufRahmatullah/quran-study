#!/usr/bin/env python3
"""Quran web UI."""

from __future__ import annotations

import argparse

import uvicorn

DEFAULT_PORT = 7421


def main() -> None:
    parser = argparse.ArgumentParser(description='Quran study web UI')
    parser.add_argument('-p', '--port', type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    url = f'http://127.0.0.1:{args.port}/'
    print(f'Quran → {url}')
    uvicorn.run('quran.web.app:app', host='127.0.0.1', port=args.port, reload=True)


if __name__ == '__main__':
    main()
