# jlo-skill-stacks

Developing my own AI skill stack as I work on my projects.

## Install

Use one method per agent, or the same skill will show up twice.

### Claude projects, cloud sessions and Cowork

1. Open https://claude.ai/customize/plugins and choose **Add**, then **Add marketplace**.
2. Enter `Justinlo0502/jlo-skill-stacks`.
3. Add the **jlo** plugin, then start a new session.

To get updates without checking, turn on **Sync automatically** for the marketplace on that page. Claude Code in the terminal (2.1.273 or newer) also picks it up when signed in with the same claude.ai account, so skip the next section there.

### Claude Code only

```
claude plugin marketplace add Justinlo0502/jlo-skill-stacks
claude plugin install jlo@jlo-skill-stacks
```

Skills are then available in every project as `/jlo:<skill-name>`.

To update:

```
claude plugin marketplace update jlo-skill-stacks
claude plugin update jlo@jlo-skill-stacks
```

Or turn on auto-update once: `/plugin`, then **Marketplaces**, then **jlo-skill-stacks**.

### Codex, Cursor and other agents

Needs Node.js 22.20 or newer.

```
npx skills add Justinlo0502/jlo-skill-stacks -g
```

`-g` installs for every project on the machine. To update, run `npx skills update -g`.

## Layout

```
.claude-plugin/marketplace.json      lists every stack
plugins/
  jlo/                               my own skills
    .claude-plugin/plugin.json
    skills/<skill-name>/SKILL.md
  <forked-stack>/                    one folder per forked stack
    .claude-plugin/plugin.json
    LICENSE                          the original license
    skills/<skill-name>/SKILL.md
```

## Skills from other repos

These live in the `jlo` plugin so they install with everything else. They are unmodified copies, each with its original license.

| Skill | Source | Copied from commit |
| --- | --- | --- |
| `grill-me`, `grilling`, `teach` | [mattpocock/skills](https://github.com/mattpocock/skills) | `558baad` |
| `find-skills` | [vercel-labs/skills](https://github.com/vercel-labs/skills) | `d39719a` |

`grill-me` only starts `grilling`, so keep both.

`teach` only runs when you type it (`/jlo:teach <topic>`). It saves lessons and progress in the current folder, so run it in a folder of its own.

## Recommended separately

[Gateflow](https://github.com/codejunkie99/Gateflow-Plugin) adds RTL lint, simulation, synthesis, formal and a SystemVerilog learning mode. Its BSL 1.1 license is free for personal and educational use only, so it is not copied here. In Claude Code:

```
claude plugin marketplace add codejunkie99/Gateflow-Plugin
claude plugin install gateflow@gateflow
```

## Add a skill

Create `plugins/jlo/skills/<skill-name>/SKILL.md`, starting with:

```markdown
---
name: skill-name
description: What it does and when to use it.
---
```

Keep skill names unique across stacks, because `npx skills` installs them all into one folder.

## Add a forked stack

1. Check that its license allows redistribution, since this repo is public.
2. Copy it to `plugins/<stack>/` in the layout above, including its license file.
3. Add an entry for it to the `plugins` list in `.claude-plugin/marketplace.json`.

Run `claude plugin validate .` before pushing. The "No version specified" warning is expected: without a version, every pushed commit counts as an update.
