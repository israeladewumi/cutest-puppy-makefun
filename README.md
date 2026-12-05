# Hello Over the Blanket

[![Bounty](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/israeladewumi/cutest-puppy-makefun/rank.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/israeladewumi/cutest-puppy-makefun/reward.svg)](https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

Bounty: https://make.fun/bounty/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8

A cream-and-ginger cartoon puppy peeks over a rose knitted blanket,
paws draped over the edge with pink toe beans on show, tongue out
in a small hello, mint collar and gold heart tag at its neck. The
puppy is drawn entirely with code: shapes are rasterised at twice
the output size, downscaled for smooth edges, and encoded as a
PNG by a standard-library encoder, with no image assets at all.

## Run it

```bash
python3 main.py
```

The program writes a 1024x1024 PNG to `entry.png` in the directory
named by `MAKEFUN_OUTPUT_DIR`, or `/output` when that variable is
unset. Every run produces identical bytes.

## Files

- `main.py` - procedural puppy renderer and PNG encoder
- `STRATEGY.md` - the angle behind the entry
- `LICENSE` - MIT licence
