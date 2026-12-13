# Prompt: turn any league table into the Football Lab format

Paste this into any chatbot, then paste your table (or a screenshot) below it.

---
Reformat the league table below for a tool that reads one team per line as:

Team, Played, Points

Rules:
- Use full club names (for example "Manchester United", not "Man Utd").
- Played and Points must be whole numbers. Points include any deductions already applied.
- Output only the lines, inside one code block. No header, no ranks, no extra columns, no commentary.
- If a row is unreadable, skip it and list it after the code block.

Example output:

```
Arsenal, 14, 31
Everton, 14, 18
```
