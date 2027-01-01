# Benchmarks

## MacBook M2, 8 GB (version 0.4 and 0.5, single runs)

| Job | Time | Peak memory |
|---|---|---|
| `zfx edit` to storyboard, 30 s of 4K upright speech | 74 s first run, about 47 s later | 1.6 GB |
| Preview render, 24 s video | about 17 s | not measured |
| Final render 1080x1920, 8 s, two shots, captions and five effects (faces already tracked) | 10.4 s | 0.8 GB |

## Older numbers: version 0.3 on Linux

Measured with `tests/bench.py` on a 30 s, 1080p, 30 fps source. Linux sandbox, **2 CPU cores**.

| Job | Quality | Seconds | Peak memory (MB) |
|---|---|---|---|
| captions + look | preview | 20.9 | 422 |
| captions + look + background blur | preview | 27.1 | 457 |
| captions only, 16:9 | preview | 15.9 | 393 |
| captions + look | final | 74.8 | 884 |
| captions + look + background blur | final | 119.0 | 957 |
| captions only, 16:9 | final | 30.7 | 798 |

## Known limitations
- Background effects are the slowest: about 4 s of work per second of video at final quality on this machine.
- Windows is untested.
