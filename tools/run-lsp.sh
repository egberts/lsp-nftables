#!/home/wolfe/work/chatgpt/lsp-nftables/.venv/lsp/bin/python
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent / "lark-nftables")]

from nftables_lsp.__main__ import main

raise SystemExit(main())
