# Running a kit script

A kit script is a `.py` file a skill names, next to that skill. Pick the interpreter (1.144.0). Stop at the first one that runs the script.

On Windows the interpreter is `python`. Elsewhere it is `python3`. If that command is missing, try the next one.

1. On Windows: `python`, then `py -3`, then `python3`
2. Elsewhere: `python3`, then `python`, then `py -3`

A command is not found when the shell says it is missing, and when Windows prints the Store alias message `Python was not found`. Treat that message as not found and try the next interpreter. Do not stop on it. Do not run `python3` alone on Windows. That name is often the Store alias.

Set UTF-8 for the process: `PYTHONUTF8=1` and `-X utf8`. Use the same interpreter for every script in that run once one of them works. Do not hand-edit the file the script owns.

```text
# Windows
$env:PYTHONUTF8 = "1"
python -X utf8 <skill folder>/scripts/<script>.py

# Elsewhere
PYTHONUTF8=1 python3 -X utf8 <skill folder>/scripts/<script>.py

# When both of those are missing
py -3 -X utf8 <skill folder>/scripts/<script>.py
```

Do not redirect a script's output with `>` and do not pipe it into another program. Read the output directly. That includes bash `| head`, `| tail` and `| grep`, and PowerShell `Select-Object` (1.201.1). A session that piped an ending through `head` cut it off at a lone `{`. In PowerShell, do not redirect a script's output with `>` either: a redirect adds a byte order mark (BOM), and the JSON then fails to parse (1.164.0).

## One field (1.218.0)

When you need one value, ask the script for it with `--get <field>` instead of piping. The field is a dotted path into the JSON. Text prints as is; a list or an object prints as JSON. A missing field prints nothing.

```text
<interpreter> -X utf8 <skill crav1-build-walk>/scripts/build_walk.py next --root docs/specs/<slug> --branch <branch> --get ending --vendor copilot
<interpreter> -X utf8 <skill crav1-build-walk>/scripts/repo_sync.py status --repo docs/specs/<slug> --get line --vendor copilot
<interpreter> -X utf8 <skill crav1-verify-build-against-spec>/scripts/verify_rows.py set --file docs/specs/<slug>/verify.md --task T3 --status "Implemented, verified" --evidence "<evidence>" --get line
<interpreter> -X utf8 <skill crav1-tighten-and-plan-ready-to-build>/scripts/walk_progress.py readiness --root docs/specs/<slug> --get counts.ready --vendor copilot
```

## Git Bash and `rev:path` (1.218.0)

On Windows Git Bash (MSYS), set `MSYS_NO_PATHCONV=1` for a command that passes a `rev:path` argument, such as `git show HEAD:docs/specs/<slug>/tasks.md` or a script flag that takes one. Without it, MSYS rewrites the path part into a Windows path and git cannot find the file.

```bash
MSYS_NO_PATHCONV=1 git show HEAD:docs/specs/<slug>/tasks.md
```

## Exit codes (1.218.0)

A script that finds something that needs the user's yes exits 0 and says so in its JSON (`needs_yes`, `status: needs-yes`, or a `card`). A non-zero exit means the script could not run or the input was wrong, never "ask the user".

In a skill instruction, `<interpreter>` means that choice. The command still includes every argument the script requires.

```text
<interpreter> -X utf8 <skill crav1-tasks-ready-to-build>/scripts/resolve_spec.py "<query>" --root docs/specs
```

`resolve_spec.py` reads `docs/specs` when `--root` is omitted and that folder exists. Pass `--root docs/specs` anyway. A missing folder is an error that names that flag.

```text
<interpreter> -X utf8 <skill crav1-tasks-ready-to-build>/scripts/build_map.py docs/specs/<slug> --recommend T1 --vendor copilot
```

The map page (1.162.0) needs the spec folder or its `build-map.md`. `--export` writes one file to share; without it the page goes to a temp file and opens in the browser.

```text
<interpreter> -X utf8 <skill crav1-tasks-ready-to-build>/scripts/open_build_map.py docs/specs/<slug>
<interpreter> -X utf8 <skill crav1-tasks-ready-to-build>/scripts/open_build_map.py docs/specs/<slug> --export
```

The tighten-and-plan walk starts with one command. `--root` is a spec folder or a slug. `--playbook` is optional.

```text
<interpreter> -X utf8 <skill crav1-tighten-and-plan-ready-to-build>/scripts/walk_progress.py start --root <folder-or-slug> --vendor copilot
```

The walk's ready check writes the build map. The standalone `/crav1-tasks-ready-to-build` command still writes that file itself.

```text
<interpreter> -X utf8 <skill crav1-tighten-and-plan-ready-to-build>/scripts/walk_progress.py readiness --root <spec-folder> --write-map --vendor copilot
```

## A silent finder (1.136.0)

Copy one of these when the shell should pick the interpreter and stay quiet. On Windows try `python`, then `py -3`, then `python3`. Elsewhere try `python3`, then `python`, then `py -3`. The Windows Store alias writes `Python was not found`. That message means the command was not found. Do not stop on it, and do not print it. The finder sets `PYTHONUTF8=1`. Pass `-X utf8` when you run the script.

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
    out=$(eval "$candidate -c \"import sys\"" 2>&1) || true
    if printf '%s' "$out" | grep -q "Python was not found"; then
      continue
    fi
    if eval "$candidate -c \"import sys\"" >/dev/null 2>&1; then
      export PYTHONUTF8=1
      printf '%s\n' "$candidate"
      return 0
    fi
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
    $out = & $parts[0] @arg 2>&1 | Out-String
    if ($out -match "Python was not found") { continue }
    if ($LASTEXITCODE -eq 0) { $env:PYTHONUTF8 = "1"; return $candidate }
  }
  return $null
}
```

Do not use `/tmp` as a portable path. On Windows that path is not the temp folder. Use the host temp directory (`$TMPDIR`, `$TEMP`, or `[System.IO.Path]::GetTempPath()`), or write the script's result to stdout and skip a file.

`<interpreter> -X utf8 <skill>/scripts/build_map.py docs/specs/<slug> --recommend T1 --vendor copilot` needs that spec folder. Passing `tasks.md` or `spec.md` prints `A spec folder is required` and the parent folder to pass instead. The first line is the branch name (1.140.0). Later lines are `source`, `from`, and `because`. Do not use those later lines as the branch name.
