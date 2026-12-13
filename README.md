# OptiLang

```text
 ██████╗  ██████╗  ████████╗ ██╗ ██╗       █████╗  ███╗   ██╗  ██████╗
██╔═══██╗ ██╔══██╗ ╚══██╔══╝ ██║ ██║      ██╔══██╗ ████╗  ██║ ██╔════╝
██║   ██║ ██████╔╝    ██║    ██║ ██║      ███████║ ██╔██╗ ██║ ██║  ███╗
██║   ██║ ██╔═══╝     ██║    ██║ ██║      ██╔══██║ ██║╚██╗██║ ██║   ██║
╚██████╔╝ ██║         ██║    ██║ ███████╗ ██║  ██║ ██║ ╚████║ ╚██████╔╝
 ╚═════╝  ╚═╝         ╚═╝    ╚═╝ ╚══════╝ ╚═╝  ╚═╝ ╚═╝  ╚═══╝  ╚═════╝
```

OptiLang is a C++17 compiler for a small language for linear and mixed-integer
optimization. Write decision variables, an objective, and constraints in a
`.opt` file to find the best allocation, cost, or profit allowed by the model.

```text
.opt source
    -> Flex lexer -> Bison parser -> abstract syntax tree (AST)
    -> symbol table -> semantic analysis -> sparse linear IR
    -> GLPK optimizer (with solve;) -> status and solution
```

CMake builds the compiler and generates the Flex and Bison sources. CTest runs
the C++ unit tests and command-line tests. GLPK uses simplex for continuous
models and integer optimization for models with integer variables.

## Build and run

On Arch Linux or Omarchy, install GCC, Make, CMake, Flex, Bison, and GLPK:

```bash
sudo pacman -S --needed gcc make cmake flex bison glpk
```

On Debian, Ubuntu, or Windows with WSL (Ubuntu):

```bash
sudo apt-get install -y g++ make cmake flex bison libglpk-dev
```

On macOS: `brew install cmake glpk flex bison`.

From the root of the cloned repository:

```bash
cmake -S . -B build/cmake -DCMAKE_BUILD_TYPE=Debug
cmake --build build/cmake -j
./build/cmake/optilang examples/simple.opt
```

Use any C++17-compatible toolchain with CMake 3.16 or later. The
`ctest --test-dir` command below requires CMake 3.20 or later.

## Mixed-integer example

[examples/simple.opt](examples/simple.opt) maximizes profit under a shared
capacity. The integer variable `x` earns 3 per unit and the real variable `y`
earns 5, so all 100 units of capacity go to `y`.

```text
param capacity = 100;

var x: int;
var y: real;

maximize profit: 3*x + 5*y;

subject to:
    c1: x + y <= capacity;
    c2: x >= 0;
    c3: y >= 0;

solve;
print x, y, profit;
```

Solution excerpt:

```text
Method: MILP
Status: OPTIMAL
x = 0
y = 100
profit = 500
```

For a continuous minimization example, run
`./build/cmake/optilang examples/continuous.opt`. It returns `x = -2.5` and
`cost = -1.5`.

## Language at a glance

- Write optional `param` declarations first. Parameters are evaluated at
  compile time and may reference parameters declared later.
- Declare at least one `var` with type `real` or `int`. All variables are
  unrestricted until the model constrains them.
- Define an optional named `maximize` or `minimize` objective followed by
  an optional `subject to:` section. Constraints use `<=`, `>=`, or `=`
  and may have labels.
- Use affine expressions with `+`, `-`, multiplication by a constant,
  parentheses, and decimal or scientific-notation literals. Start a comment
  with `#`.
- Use `solve;` to optimize a model with an objective. An optional trailing
  `print` selects decision-variable or objective values. By default all
  solution values are printed when available.

The executable returns `0` for successful validation or a reported optimum,
`1` for input or compiler errors, and `2` when solving finishes without a
proven optimum.

## Web demo: from a problem in English to a solved model

The [web/](web/) folder holds a small local web page that puts an LLM in front
of the compiler:

1. **Describe** an optimization exercise in plain English.
2. **Generate**: an LLM (called through [OpenRouter](https://openrouter.ai))
   translates it into OptiLang, guided by the grammar and rules in
   [web/system_prompt.md](web/system_prompt.md).
3. **Review**: the program appears in an editable editor. Nothing runs until
   you click *Compile & solve*, so a human stays in the loop.
4. **Compile & solve**: the real `optilang` binary runs. The page shows each
   compiler phase as passed, failed, or skipped, the error with a caret under
   its line and column, or the optimal solution.
5. **On error**: edit the program yourself, or click *Ask the LLM to fix it*,
   which sends the compiler's message back to the LLM.

The LLM's output is untrusted: the compiler's checks and GLPK's proof of
optimality are the guarantees. For example, the "rectangle of perimeter 100
with maximal area" exercise produces `length * width`, which the compiler
rejects as nonlinear before it ever reaches GLPK.

The server uses only the Python standard library. After building the compiler:

```bash
cp web/.env.example web/.env      # then paste your OpenRouter key into web/.env
python3 web/server.py             # open http://localhost:8000
```

`web/.env` is listed in `.gitignore`, so the key is never committed. Set
`OPTILANG_MOCK_LLM=1` to run the page without any API call (it returns
[web/mock_output.opt](web/mock_output.opt)). On Windows, build and run the
server inside WSL. See [web/README.md](web/README.md) for every setting.

## Tests

```bash
ctest --test-dir build/cmake --output-on-failure
```

With CMake 3.16–3.19, run `(cd build/cmake && ctest --output-on-failure)`.

## Repository layout

| Path | Contents |
|---|---|
| `src/` | Lexer, parser, driver, semantic analysis, IR lowering, and GLPK backend |
| `include/core/` | AST, symbol table, and compiler interfaces |
| `examples/` | Runnable continuous and mixed-integer models |
| `tests/` | C++ unit tests and CTest command-line cases |
| `web/` | Local web demo: LLM (OpenRouter) → OptiLang program → compiler and GLPK |
| `docs/` | [Language specification](docs/STEP1_LANGUAGE_SPEC.md) and [AST and symbol table](docs/STEP2_AST_SYMBOL_TABLE.md) |
| `CMakeLists.txt` | Build and test configuration |

## Known limitations

- OptiLang supports affine models. Division, strict inequalities, arrays,
  and functions are outside the language.
- Computation uses floating point and GLPK tolerances. For example, the
  current simplex configuration can misclassify a bound with a coefficient
  of `1e-10`. Use coefficients and units of comparable scale.
- The current GLPK backend can abort on a variable name or constraint label
  longer than 255 bytes.
- The MILP backend may report `UNKNOWN` when the continuous relaxation is
  unbounded and the integer model's status has not been certified.

## Credits

See the repository's Git history for OptiLang contributions. The compiler
uses Flex and GNU Bison for parsing and GNU GLPK for optimization.
