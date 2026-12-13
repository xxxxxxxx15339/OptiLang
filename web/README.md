# OptiLang web demo

A one-page interface for the full pipeline:

1. **Describe** an optimization problem in plain text (or load ES1 Exercise 3 + 4, or Exercise 2).
2. **Generate**: an LLM, called through OpenRouter, translates it into OptiLang.
3. **Review**: the program appears in an editor. Nothing runs until you click compile, and you can edit it first. The human stays in the loop.
4. **Compile & solve**: the real `optilang` binary runs. The page shows each compiler phase as passed, failed or skipped, the error with its line and column, or the optimal solution.
5. **On error**: either edit the program yourself, or click **Ask the LLM to fix it**, which sends the compiler's message back to the LLM.

It uses only the Python standard library: nothing to install.

## Run it

```bash
# 1. Build the compiler (once)
cmake -S . -B build/cmake
cmake --build build/cmake -j

# 2. Add your OpenRouter key (once)
cp web/.env.example web/.env
#    then edit web/.env and paste your key

# 3. Start the demo
python3 web/server.py
```

Open http://localhost:8000.

On Windows, run all three steps inside WSL (Ubuntu): the server must run in the
same system as the compiled `optilang` binary. WSL forwards `localhost:8000`, so
you can still open the page in your Windows browser.

## Settings (in `web/.env` or as environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `OPENROUTER_API_KEY` | (none) | Your OpenRouter key. `web/.env` is in `.gitignore`. |
| `OPENROUTER_MODEL` | `anthropic/claude-sonnet-5` | Any model id from openrouter.ai/models |
| `OPTILANG_BIN` | `build/cmake/optilang` | Path to the compiler, if it is somewhere else |
| `PORT` | `8000` | Port of the local server |
| `OPTILANG_MOCK_LLM` | (off) | Set to `1` to skip the API and return `web/mock_output.opt`. Useful as a fallback if the network fails during a demo. |

## Files

- `server.py`: local server. Calls OpenRouter, runs the compiler, reads its output phase by phase.
- `index.html`: the page.
- `system_prompt.md`: the instructions sent to the LLM: the OptiLang grammar (EBNF), the rules it tends to break (no division, explicit `x >= 0`, `int` for countable items) and one example.
- `mock_output.opt`: the program returned in mock mode (ES1 Exercise 4).
