# Tapes

Recorded model traffic for every harness and task, replayed in CI with no key and no network.
The `.json` files are [Tape](https://github.com/issamYahiaoui/llm-replay-proxy) tapes, one per
request; `results.txt` is what each run did when it was recorded, and replay must match it.

```sh
make tapes-replay    # needs `tape` on PATH
make tapes-record    # re-record from the keyless scripted model
TAPE_UPSTREAM=https://api.openai.com SHOOTOUT_MODEL_NAME=gpt-5-mini \
  SHOOTOUT_MODEL_API_KEY=... make tapes-record   # from a real provider
```

`redact.txt` holds Tape `--redact` rules, one per line, applied alike when recording and
replaying. They hide what changes on every run: the temporary working directory and the date
that the Claude Code CLI writes into its system prompt, its version, and the OS version.

The committed set was recorded from the scripted model on Linux: all five harnesses on all 14
tasks, 240 exchanges. `tests/unit/test_committed_tapes.py` checks that `results.txt` lists every
harness on every task, so adding either means recording again.

To commit a new set, run the `Tapes` workflow by hand with `record` and add the files from its
`tapes` artifact here, or run `make tapes-record` on Linux (the redacted prompt still names the
platform). Tapes keep prompts and answers. Keys are scrubbed, but review a recording from a real provider
before committing it.
