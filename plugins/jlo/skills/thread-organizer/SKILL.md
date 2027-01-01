---
name: thread-organizer
description: Keep a Claude project's main chat organized by giving each topic its own thread, titled "[Category] Short name". Use in a Claude project when a new message arrives in the project chat, before starting, titling or renaming a thread, or when the user asks to organize, categorize, sort or rename threads. Not for naming git branches, issues or pull requests.
---

# Thread organizer

The main chat is an index. Each topic lives in its own thread, and its title says what kind of topic it is. A thread does not need a pull request, a file or any code behind it: a discussion, a plan or a research question earns one too.

## Where a message goes

Look at the existing threads first, then take the first rule that fits.

1. **Same goal as an existing thread:** send it there, even if that thread is finished and has to be reopened. Sharing a category is not enough; the goal must match.
2. **Several separate goals in one message:** one thread for each. Steps toward one goal stay together.
3. **Done in one reply:** answer in the main chat. This covers thanks, status checks, quick facts and choices about something just said there.
4. **Anything else:** start a thread. Typical cases are work to do, research, comparing options, planning, brainstorming, and a question that will need follow-ups.

If a main chat exchange stays on one topic past two replies, move it: start a thread, carry over what was decided, and leave a one-line link in the main chat.

When the user says where something should go, that wins.

## Title

`[Category] Short name`

- Exactly one category, capitalized, in square brackets, then one space.
- The name is three to six words in sentence case. Start with the verb of the user's goal and name the specific thing, in the user's words.
- It must make sense in a list without opening the thread.
- Leave out the project's name, dates, PR numbers and status such as "done" or "WIP". The thread list already shows status.

| Instead of | Write |
| --- | --- |
| PR 12 | [Fix] Stop login page reloading |
| Research | [Research] Compare motor driver ICs |
| [Plan] [Build] Board stuff WIP | [Plan] Choose parts for rev B |

## Categories

Use the project's own list if its instructions or memory have one. Otherwise start from this one:

| Category | The thread is for |
| --- | --- |
| Build | making something new or adding to it |
| Fix | something that is broken or wrong |
| Research | finding out facts or comparing options |
| Plan | deciding what to do, brainstorming, design choices |
| Learn | explaining or teaching the user something |
| Setup | installs, accounts, access, settings, tooling |
| Docs | writing meant to be read, such as guides and reports |

- Choose by what the user wants at the end, not by the first step. Reading up on a bug in order to fix it is `Fix`.
- If two fit, choose the one the user would look under to find it again.
- When a project keeps making one kind of thing, a category named after that thing beats `Build`. A project for agent skills uses `[Skill]`; a hardware project might use `[PCB]` and `[Firmware]`.
- Add a category only when at least two threads need it and none on the list fits. Keep the list under ten. Tell the user when you add one.
- Save the project's list to project memory when it first differs from the table above, and whenever it changes, so that every thread uses the same words.

## Renaming

- Rename a thread when its goal changes. Planning that turns into building goes from `[Plan]` to `[Build]` in the same thread.
- Do not rename just because a step finished, and do not replace a title the user wrote, except to add a category when they ask for that.
- From inside a thread, rename only that thread. Ask the coordinator for any other.

## Organizing existing threads

When the user asks to clean up the thread list:

1. List every thread, including finished ones, and read any whose title does not reveal its goal.
2. Rename those that do not follow the format. Names can be changed back, so no approval is needed.
3. Report a table of old and new titles.
4. List threads that share a goal and suggest which one to keep. Do not close or merge any until the user agrees.

If you have no tool to rename a thread, give the user the table to apply.
