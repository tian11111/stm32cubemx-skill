# STM32CubeMX Skill

**English** | [简体中文](README.zh-CN.md)

[![Tests](https://github.com/tian11111/stm32cubemx-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/tian11111/stm32cubemx-skill/actions/workflows/tests.yml)

## What it does

This skill helps AI coding assistants inspect STM32CubeMX-managed configuration, change and read back settings, generate code in a project copy, and review the resulting files. Its Python controller sends interactive CubeMX commands one at a time and stops on detected errors; the repository also includes environment and output checks and recorded probe findings.

## Why not let the agent edit the `.ioc` directly?

Because that is where STM32 projects quietly break:

- **Hand-edited `.ioc` files drift from what CubeMX would write.** The `.ioc` format is undocumented and version-sensitive; an agent guessing at keys produces a file CubeMX may reject, silently reinterpret, or overwrite on the next save.
- **Regeneration clobbers user code.** Generating into the live project can overwrite edits outside `USER CODE` sections — and sometimes inside them — with no diff to review first.
- **"Done" without readback is a guess.** An agent that changes a clock or pin setting and never reads the value back cannot tell an applied change from a rejected command, a typo, or a CubeMX error dialog it never saw.

This skill exists to close those three gaps: changes go through CubeMX's own interactive commands, generation happens in a project copy you can diff, and every change is read back before it is reported as done. The controller stops on detected errors instead of pushing through them.

![Replay of selected F103 CubeMX run logs](assets/cubemx-demo.gif)

The demonstration is a replay of selected logs from a real F103 run, not a live screen recording. That run used a temporarily corrected CubeMX 6.18.1 generator. Output checks do not establish that the project builds or works on hardware.

## Installation and requirements

Install with the skills CLI (where supported):

```bash
npx skills add tian11111/stm32cubemx-skill
```

Or clone manually: clone this repository as `stm32cubemx` inside your assistant's skills directory (for example, `~/.codex/skills`, `~/.claude/skills`, `~/.agents/skills` for the default DeepSeek Harness configuration, or `~/.zcode/skills` for ZCode). Keep the repository's directory structure. If the destination already exists, inspect it before updating. Reload your assistant, then invoke `stm32cubemx` using its skill command; see the [platform-specific instructions](README.zh-CN.md#安装).

Use `$stm32cubemx` in Codex, `/stm32cubemx` in Claude Code or DSH, and `$stm32cubemx` in ZCode after refreshing and enabling the skill in settings. DSH discovery depends on its profile, plugins and environment settings. Consult the [Claude Code](https://code.claude.com/docs/en/skills), [DSH](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/skill/skill-filesystem/README.md) and [ZCode](https://zcode.z.ai/cn/docs/skill) documentation for your version.

You need STM32CubeMX, Python 3 and the target's local firmware package; a compatible toolchain is also needed for builds. ST software, firmware packages and probe patches are not included. This repository is licensed under the [MIT License](LICENSE); ST products remain subject to their own licenses.

## Usage and verification

Use interactive `-i` for configuration changes and readback. Use quiet `-q` for the fixed F103 fixture generation and Debug build, with an executable capability check in `doctor.py --check-quiet`. See the [F103 fixture instructions](references/f103-fixture.md).

Start with [SKILL.md](SKILL.md) and the target project's actual `.ioc` and generated files. Back up the project and first work in a temporary copy. Read back changes, inspect the complete log and generated files, and review differences before applying them to the original; see the [verification workflow](references/verification.md). The controller does not isolate network access, undo file changes or validate hardware. Interactive behavior has been tested on Windows with CubeMX 6.18.1; verify the command and response formats before using another version. Run the repository tests with `python -m unittest discover -s tests -v`; they do not replace generation, build or hardware checks.
