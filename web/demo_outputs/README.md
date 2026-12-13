# Real LLM outputs (for the slides)

Generated on 13 December 2026 through the web demo, with the real OpenRouter API.

- Model: `anthropic/claude-sonnet-5`, `temperature: 0`
- Prompt: the system prompt is [../system_prompt.md](../system_prompt.md); the user
  message is the problem text in each `*_problem.txt` file, exactly as the page's
  example buttons send it.

| Exercise | Problem | Generated program | Compiler output | Result |
|---|---|---|---|---|
| ES1 Exercises 3 + 4 | [problem](exercise_3_4_problem.txt) | [program](exercise_3_4_generated.opt) | [output](exercise_3_4_compiler_output.txt) | MILP, OPTIMAL: x1 = 2600, x2 = 7400, profit = 70400 |
| ES1 Exercise 2 | [problem](exercise_2_problem.txt) | [program](exercise_2_generated.opt) | [output](exercise_2_compiler_output.txt) | Rejected: `semantic error at 8:16: nonlinear multiplication` (exit code 1) |

Even at `temperature: 0` the model varies slightly between runs. A second run of
Exercise 2 in the page used `x*y`, labels `peri`, `x_nonneg` and `y_nonneg`, and no
blank line after the comment, so the error was reported at **7:16** instead of 8:16.
The error is the same; only its position moves.
