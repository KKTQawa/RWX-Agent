# Parallel micro evaluation runs

This is the administrator workflow for running several micro-evaluation Agents at once. It applies to all four cases
(`CASE1-duel`, `CASE2-LTE`, `CASE3-Transport`, `CASE4-Retreat`): each case ships its own managed Agent prompt and its own
lobby lifecycle. Each run keeps a live game and all of its evidence inside one external run directory; a completed micro
result is later moved into the canonical per-case archive.

## 1. Prepare and launch

Build the Headless distribution once after code changes. Allocate one previously absent directory per Agent; never reuse
a failed or completed directory.
```powershell
Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist

.\agent-operation\server\start-micro-evaluation-run.ps1 `
  -Run X:\game\RWX-multiagent\micro-case1-01 `
  -Case CASE1-duel `
  -CaseArgs 'task=1_2_2,seed=1331,track=realtime'
```

```powershell
Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist

.\agent-operation\server\start-micro-evaluation-run.ps1 `
  -Run X:\game\RWX-multiagent\micro-case2-01 `
  -Case CASE2-LTE `
  -CaseArgs 'task=2_7_4,seed=1331,track=realtime'
```

```powershell
Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist

.\agent-operation\server\start-micro-evaluation-run.ps1 `
  -Run X:\game\RWX-multiagent\micro-case3-01 `
  -Case CASE3-Transport `
  -CaseArgs 'task=3_3_1,seed=1331,track=realtime'
```

```powershell
Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist

.\agent-operation\server\start-micro-evaluation-run.ps1 `
  -Run X:\game\RWX-multiagent\micro-case4-01 `
  -Case CASE4-Retreat `
  -CaseArgs 'task=4_2_1,seed=1331,track=realtime' `
  -Headless:$true
```

```powershell
.\gradlew.bat :desktop:run '--args=--no-steam --evaluate CASE1-duel --case-args mode=human,task=1_2_2,seed=1331'
```

```powershell
.\gradlew.bat :desktop:run '--args=--no-steam --evaluate CASE2-LTE --case-args mode=human,task=2_7_4,seed=1331'
```

```powershell
.\gradlew.bat :desktop:run '--args=--no-steam --evaluate CASE3-Transport --case-args mode=human,task=3_3_1,seed=1331'
```

CASE3 prints an `RWX_MICRO_OBJECTIVE` header followed by one line per unit type with its Chinese display name and
required count. On Windows, this command uses UTF-8 for the console while the game runs. Replace `task=3_3_1` with
`3_1_1`, `3_2_1` or `3_4_1` to play a different transport scenario.

```powershell
.\gradlew.bat :desktop:run '--args=--no-steam --evaluate CASE4-Retreat --case-args mode=human,task=4_2_1,seed=1331'
```

A `mode=human` run starts at 1× as soon as the scenario is laid out and records `match.replay` exactly like an agent
run; no extra recording switch is needed.

### Visible client (watch window)

Micro runs are headless by default. Add `-Headless:$false` (or the older `-Window`) to start the same case with a
visible client, so a supervisor can watch the case the Agent is playing:

```powershell
Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist

.\agent-operation\server\start-micro-evaluation-run.ps1 `
  -Run X:\game\RWX-multiagent\micro-case1-w01 `
  -Case CASE1-duel `
  -CaseArgs 'task=1_2_2,seed=1331,track=realtime' `
  -Headless:$false
```

`-Headless` defaults to `$true` and `-Window` is the same switch spelled the way `start-evaluation-run.ps1` used to
spell it, so the run directory, port, `--data-dir`, logs, command capture, replay and `micro-output` are identical to a
headless run. Only the render backend changes:

- **It is a watch window, not a way in.** The Agent still owns the case and issues every command through
  `<run>\rwx.cmd`; do not type orders into the window or move units with the mouse, because that traffic is not part of
  the recorded command stream and would change the run without appearing in the score.
- **The window is stamped `RWX-<run directory name>`** (`micro-run.json.headless = false` records the mode) so several
  windows can be told apart. Windows still stack on top of each other.
- **The camera starts on our own units**; the case loads the map directly, so the window shows the battlefield rather
  than a playable lobby: the build/command panel and the minimap are not drawn, and only the stock economy readout
  appears when the case has credits. Zoom and pan with the mouse if you need a closer look.
- **Do not close the window mid-run.** Closing it ends the process before the case writes `result.json`, which makes the
  run uncollectable. Let the match finish: the end screen stays up for about 10 seconds, then the process exits by itself.
- **Keep watched windows uncovered and never minimised**, and watch the GPU, audio and memory cost when several clients
  are open; the reasoning is in
  [PARALLEL_EVALUATION.md#headless-versus-visible-clients](PARALLEL_EVALUATION.md#headless-versus-visible-clients).

Use a visible client for one or two supervised runs; everything else stays headless.

Launch each additional Agent in a separate PowerShell process with a distinct `-Run`, seed and assigned task. Use one of
the four accepted `-Case` values and the parameters that case accepts:

| `-Case` | Typical `-CaseArgs` | After lobby entry |
|---|---|---|
| `CASE1-duel` | `task=1_1_3,seed=101,track=realtime` (or `track=pause`) | `phase=briefing`, then `rwx-micro-1-begin` |
| `CASE2-LTE` | `task=2_5_3,seed=101,track=realtime` | `phase=briefing`, then `rwx-micro-2-begin` |
| `CASE3-Transport` | `task=3_1_1,seed=101,track=realtime` | `phase=briefing`, then `rwx-micro-3-begin` |
| `CASE4-Retreat` | `task=4_1_1,track=realtime` (default seed 1331) | `phase=briefing`, then `rwx-micro-4-begin` |

`-MaxHeapMiB` defaults to 768; reduce it only after accounting for the simultaneous Java processes. The launcher owns
`out=`, so do not put it in `-CaseArgs`. `-Headless` defaults to `$true`; `-Headless:$false` (or `-Window`) starts the
same run with a watch window, described in [Visible client](#visible-client-watch-window) above.

Each accepted case also reads `evaluate/micro/<CASE>/config.json` for its map/scenario defaults and its score parameters.
`-CaseArgs` wins over `run` defaults; an explicit `--micro-config <file>` can replace the whole file. Edit the file before
starting a run — there is no hot reload, and changing `map` makes the new layout incomparable with the old baseline.

The command returns only after the run-local CLI reports `rwx-micro-lobby-status` with `phase=lobby`. At that point no
scenario, Replay or micro budget exists yet. The Agent owns exactly one `rwx-micro-lobby-enter` call; that call loads the
preconfigured scenario, then the normal `RWX_MICRO_READY` marker appears (CASE3 is already running at that point). If
lobby readiness fails, retain the directory for diagnosis; do not hand it to an Agent.

## 2. Hand off one bounded instance

Give the Agent the managed prompt for its case, replacing only `{{RUN}}` with the returned run directory:

| Case | Prompt |
|---|---|
| `CASE1-duel` | [`../../evaluate/micro/CASE1-duel/prompt_single.md`](../../evaluate/micro/CASE1-duel/prompt_single.md) |
| `CASE2-LTE` | [`../../evaluate/micro/CASE2-LTE/prompt_single.md`](../../evaluate/micro/CASE2-LTE/prompt_single.md) |
| `CASE3-Transport` | [`../../evaluate/micro/CASE3-Transport/prompt_single.md`](../../evaluate/micro/CASE3-Transport/prompt_single.md) |
| `CASE4-Retreat` | [`../../evaluate/micro/CASE4-Retreat/prompt_single.md`](../../evaluate/micro/CASE4-Retreat/prompt_single.md) |

Send it together with that case's `START.md` and command manual (`commands.md` for CASE1/CASE2, `command.md` for
CASE3/CASE4). The prompt sends all commands through `<run>\rwx.cmd`; it must not disclose `CaseArgs`, port files,
evidence locations, or any other run.

The Agent may write only `<run>\tmp`. The runtime owns `logs/`, `commands/`, `events-live/`, `replays/`, and
`micro-output/`. One micro run is automatic-recording: there is no battleroom setup, manual replay recording, or
`rwx-exit` step.

## 3. Verify and evaluate one finished run

Wait for the process to exit naturally. A successful micro run has exactly one direct child of `<run>\micro-output`
containing both `meta.json` and `result.json`.

```powershell
$run = 'X:\game\RWX-multiagent\micro-case1-a01'
python -B .\evaluate\micro\collect_runs.py --run $run
python -B .\evaluate\micro\collect_runs.py --run $run --apply
```

The first command is a dry run. The second moves the completed directory into `evaluate/output/micro/<case>/` using
`meta.case` from the result; it refuses incomplete output, multiple candidates, unsafe case names, and existing
destinations. It never overwrites material. A missing replay is not recreated or guessed. The move also repoints
`meta.map.file` **and the map path stored inside the replay** at the archived `map.tmx`; without the latter the replay
opens a "quit?" dialog because its recorded map no longer exists. Legacy or manually moved replays can be repaired with
`python -B .\evaluate\tools\patch_replay_map.py --run <run> --apply`.

The archive must also contain the Agent session as `session/<session-id>.jsonl` plus a readable
`session/transcript.md`. The session is outside the engine's `micro-output`, so copy it after
collection; `meta.json` continues to point at the replay, and the evaluators never read the session.

Record the participant in the archived `meta.json` (the engine does not know it) and make the display name the
directory name:

```powershell
python -B .\evaluate\tools\stamp_micro_meta.py --run .\evaluate\output\micro\<case>\<run> `
  --provider OpenCode --model "DeepSeek V4.1 Flash" --thinking high --tool Pi --runner agent --apply
```

It writes `models` (`provider` / `id` / `thinking`), `tools` (`profile`), `runner` and `display_name` — the same field
names full matches use — renames the replay to `<display_name>.replay`, and renames the run directory itself to
`<display_name>`. The archived path therefore reads
`evaluate/output/micro/<case>/<case> <task> [track] · <YYYYMMDD HH-MM> · <participant> · s<seed>`:

```text
CASE2-LTE 2_7_4 realtime · 20261114 17-59 · DeepSeek V4.1 Flash - Pi · s1331
CASE2-LTE 2_7_4 realtime · 20261114 21-23 · DeepSeek V4.1 Flash - Pi · s1331 · 02
```

Pass `--attempt N` when the same configuration is run again: the display name gets ` · 0N` appended
(`meta.attempt` records it), so two attempts of one match stay distinguishable in the archive and on the site.

`-` replaces the full-match `/` between model and tool so the same string is a valid Windows filename. The rename also
repoints `meta.map.file`, the map path inside the replay, the exports under `replay/`, and
`baselines.byTask[*].run` in the CASE `config.json`. `--run` can be repeated to stamp a batch; without `--apply` it
only prints the plan.

A run no model drove must still say so: `--runner baseline` for the greedy script (the `script` spelling is accepted
as a synonym) or `--runner human` for a hand-played match. That value becomes the participant slot of the display name,
for example `CASE2-LTE 2_7_3 realtime · 20261113 10-00 · baseline · s1331`, and the tool refuses to name a run that
has no `models` without one of those declarations.

Then normalize the remaining artifacts to the full-match one-folder-per-match shape (per-run HTML in `eval/`, exports
named after the run, root `replays/` twin removed when identical). A display-named replay is already the public
identity, so this tool leaves it and `meta.replay` untouched:

```powershell
python -B .\evaluate\tools\archive_micro_runs.py
python -B .\evaluate\tools\archive_micro_runs.py --apply
```

It is a dry run first, moves instead of copying, and reports conflicts instead of choosing a file.

Then run the case evaluator against the moved directory:

```powershell
python -B .\evaluate\micro\CASE1-duel\evaluate.py     .\evaluate\output\micro\CASE1-duel\<run-directory>     --dist .\desktop\build\headless
python -B .\evaluate\micro\CASE2-LTE\evaluate.py      .\evaluate\output\micro\CASE2-LTE\<run-directory>
python -B .\evaluate\micro\CASE3-Transport\evaluate.py .\evaluate\output\micro\CASE3-Transport\<run-directory>
python -B .\evaluate\micro\CASE4-Retreat\evaluate.py  .\evaluate\output\micro\CASE4-Retreat\<run-directory>
```

CASE1 additionally re-simulates the recording, so it needs `--dist`; CASE2/3/4 evaluate live engine evidence directly.

After all runs of a case are evaluated, only CASE1 currently has an aggregate report:

```powershell
python -B .\evaluate\micro\CASE1-duel\report_html.py
```

## Ownership boundary

| Location | Owner | Rule |
|---|---|---|
| `<run>\rwx.cmd`, `port`, `micro-run.json` | launcher | Agent invokes the wrapper only. |
| `<run>\tmp\` | assigned Agent | Its only writable location. |
| `<run>\logs`, `commands`, `events-live`, `replays`, `micro-output` | runtime | Agent must not inspect or mutate them. |
| `evaluate/output/micro/<case>/` | administrator | Receives completed evidence only through `collect_runs.py`. |

The normal full-match workflow is separate; see [PARALLEL_EVALUATION.md](PARALLEL_EVALUATION.md).
