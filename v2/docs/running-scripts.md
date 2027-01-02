# Running kit scripts

Every kit script runs the same way on every host: `python -X utf8 -m crav1_2 <words>`, the engine call a skill names. The engine applies these rules itself in `crav1_2/run_rules.py`; the help skill's `ask-kit` word quotes this page with its file and line.

## The interpreter

Pick the interpreter, and stop at the first one that runs. On Windows the interpreter is `python`, then `py -3`, then `python3`. Elsewhere it is `python3`, then `python`, then `py -3`. A command is not found when the shell says it is missing, and when Windows prints the Store alias message `Python was not found`: treat that message as not found and try the next interpreter, never stop on it. Do not run `python3` alone on Windows; that name is often the Store alias. `list-skills` prints the order for this host.

Set UTF-8 for the process: `PYTHONUTF8=1` and `-X utf8`. Use the same interpreter for every kit script in a run once one of them works. A script the engine starts itself runs with the engine's own interpreter, `-X utf8` and `PYTHONUTF8=1`.

```text
# Windows (PowerShell)
$env:PYTHONUTF8 = "1"
python -X utf8 -m crav1_2 <words>

# Elsewhere
PYTHONUTF8=1 python3 -X utf8 -m crav1_2 <words>
```

## A silent finder

Copy one of these when the shell should pick the interpreter and stay quiet. The Store alias message means not found; the finder does not stop on it and does not print it. The finder sets `PYTHONUTF8=1`; pass `-X utf8` when you run the engine.

```bash
crav1_python() {
  local candidate out
  local -a candidates
  candidates=(python3 python "py -3")
  case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) candidates=(python "py -3" python3) ;;
  esac
  if [ "${OS:-}" = "Windows_NT" ]; then
    candidates=(python "py -3" python3)
  fi
  for candidate in "${candidates[@]}"; do
    out=$(eval "$candidate -c \"import sys\"" 2>&1) || continue
    case "$out" in
      *"Python was not found"*) continue ;;
    esac
    export PYTHONUTF8=1
    printf '%s\n' "$candidate"
    return 0
  done
  return 1
}
```

```powershell
function Get-Crav1Python {
  $candidates = @("python3", "python", "py -3")
  if ($env:OS -eq "Windows_NT") { $candidates = @("python", "py -3", "python3") }
  foreach ($candidate in $candidates) {
    $parts = $candidate -split " ", 2
    $arg = @("-c", "import sys")
    if ($parts.Length -gt 1) { $arg = @($parts[1]) + $arg }
    try { $out = & $parts[0] @arg 2>&1 | Out-String } catch { continue }
    if ($out -match "Python was not found") { continue }
    if ($LASTEXITCODE -eq 0) { $env:PYTHONUTF8 = "1"; return $candidate }
  }
  return $null
}
```

## Files, paths and the temp folder

Change a kit file with the host's file edit tool. Never change one with an inline script: no `python -`, no `python -c`, no `node -e` and no heredoc. The engine writes its own files through its path guard.

Name a local file as a code span, such as `crav1/specs/orders/spec.md`. When the work spans several repos, put the repo first, as in `orders-api/src/orders.py`. Never name a local file as a link, a `file://` address or an absolute path. An ending the engine prints refuses a `file://` address, a link to a local file and an absolute path into the project's kit folders; a file you named outside every repo, such as a handover file in the temp folder, is shown as you gave it.

Do not use `/tmp` as a portable path: on Windows it is not the temp folder. Use the host temp directory (`$TMPDIR`, `$TEMP`, or `[System.IO.Path]::GetTempPath()`), or read the answer from the output and skip the file. The engine's own temp files go to the host temp directory.

On Windows Git Bash, set `MSYS_NO_PATHCONV=1` for a command that passes a `rev:path` argument, such as `git show HEAD:crav1/specs/<slug>/spec.md`. Without it, MSYS rewrites the path part into a Windows path and git cannot find the file. The engine's own git calls set it there.

```bash
MSYS_NO_PATHCONV=1 git show HEAD:crav1/specs/<slug>/spec.md
```

## One field, and long output

Read the output directly, never through a pipe. When you need one value, add `--get <field>` to the words. On the JSON answer the field is a dotted path, such as `--get run_next` or `--get next.part`: text prints as it is, a list or an object prints as JSON. On plain text, and on a word that prints only text, the field is a line label, such as `--get run next`: it prints that line's value and the lines listed under it. A missing field prints nothing.

Plain output over 400 lines is cut. The cut line says how many lines were cut and how to see all of it: the same words with `--get text`.

## Another skill's command

A `Run next:` line names command words, and every command word runs through its engine words. A host that refuses to start a command because it is command-only is never a reason to stop: follow the skill file instead, the word's section in that skill's `SKILL.md`, and run the engine words it names. `python -X utf8 -m crav1_2 words engine <skill> <word>` prints the skill file and the engine words of one command word, and the walk's next part names them for the step it ends on.

A part that runs inside a walk step does not start its command again, and prints no `Run next:` of its own: the walk's reply ends the run. The walk's packet for the part says so on its `Inside:` line.
