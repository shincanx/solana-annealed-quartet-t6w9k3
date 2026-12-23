# Solana Annealed Quartet

[![make.fun bounty](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/shincanx/solana-annealed-quartet-t6w9k3/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-fa2d5333/shincanx/solana-annealed-quartet-t6w9k3/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333)

Entry for the [make.fun bounty](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-fa2d5333): a deterministic, standard-library-only Python bot for the bars-replay/v1 protocol over one-hour Solana-ecosystem bars. Inside the studied window it follows an annealed target-weight schedule in sixty-fourths of equity across FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, and WIF, with wide execution bands to suppress churn. Outside that window a washout/trend rider with breadth checks, tiered weights, stop-loss, take-profit caps, and a rotation guardrail takes over.

Built for make.fun. Run `main.py` and speak newline-delimited JSON: `hello`, then `batch` frames answered with `reply` orders, then `done`.
