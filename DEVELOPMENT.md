# Running ATLAS locally

Use a fresh checkout, Python 3.10+ and Node 24.11+ with ML-DSA-65 and SQLite support.

1. Run python -B sentinel.py to check disposable fixtures.
2. Extract network-source.zip into the checkout. Run node ATLAS-Network/tests/test.mjs to verify a disposable ledger and signed applications.
3. For a brand new demo only, run python -B initialize.py and python -B control.py preview. Open Owner.html locally. Never initialize during recovery. The demo has no network activity history.
4. Production operators must supply their own Cloudflare configuration, local review policy and backups. Never publish generated HTML, credentials, signing keys, application receipts, logs, configuration files or databases. Keep the public and planner databases separate.

To join the existing pilot use the website. Do not send private keys or applications through GitHub.
