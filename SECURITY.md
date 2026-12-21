# Research use and reporting

This is a local historical replay tool for trusted inputs. Anthropic documents
[known holes in Rattle and AnTT](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md).
Keep it isolated from live feeds and trading decisions. Do not point the compiler
at third-party projects or share its caches across trust boundaries.

The replay listener binds to IPv4 loopback. It has no client authentication.
Anyone with local access may be able to read the loaded data. Use synthetic data
on shared machines. Do not expose the listener via a proxy, public bind or tunnel.
Keep addresses, raw orders, fills, strategy data and sidecars out of source control.
No demo requires a key, wallet or exchange account.

The binary reads the entire input. Split large trusted datasets into bounded
segments before running. Invalid inputs can terminate the process with partial
output. The wrapper checks process exit, lengths, continuity, queue identity,
price order and L2 totals before publishing a new file. File and memory limits are
backstops, not a security sandbox. A gap ends the session. Restart from a validated
snapshot with its matching input and context.

Report concerns privately through the repository owner's private reporting channel
when available. Include a minimal synthetic reproducer and the compiler revision.
Never post captures or credentials in a public issue.
