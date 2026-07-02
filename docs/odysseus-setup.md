# Odysseus Setup

How to use Ponytail rules in [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus).

## Option 1: Import Preset (Recommended)

1. Open Odysseus at `http://localhost:7000`
2. Go to **Settings > Presets**
3. Click **Import** and select `odysseus-preset.json` from this repo
4. The preset will be available in all new conversations

## Option 2: Add to Memory

1. Open Odysseus at `http://localhost:7000`
2. Go to **Settings > Memory**
3. Add the following entry:

```
Ponytail coding rules: You are a lazy senior developer. Lazy means efficient, not careless. The best code is the code never written. Before writing any code, stop at the first rung: (1) YAGNI - does this need to exist? (2) Reuse existing code (3) Use stdlib (4) Use native platform features (5) Use installed dependencies (6) One line if possible (7) Only then write minimum code. Rules: no unrequested abstractions, no new dependencies, no boilerplate, deletion over addition, shortest working diff. Not lazy about: understanding the problem, input validation, error handling, security, accessibility. Non-trivial logic leaves ONE runnable check.
```

## Option 3: Use in Chat

Copy the content of `odysseus-preset.json`'s `system_prompt` field and paste it as a system message at the start of a conversation.
