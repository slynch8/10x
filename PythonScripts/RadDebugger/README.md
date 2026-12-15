# 10x + RAD Debugger

Debug from the [10x editor](https://10xeditor.com) with the [RAD Debugger](https://github.com/EpicGames/raddebugger) (raddbg) instead of Visual Studio.

F5 in 10x starts raddbg, and the two stay in sync: breakpoints, stepping, the current line, call stack, locals and watches.

## Install

1. Copy `RadDebugger.py` to `%APPDATA%\10x\PythonScripts\`. 10x loads it right away, no restart needed.
2. Set a debug command for the workspace (the exe, arguments and working directory F5 runs), if it doesn't have one.
3. Press F5. If raddbg isn't installed, the latest release is downloaded first.

Optional: to build before launching, like Visual Studio does, set `BuildBeforeStartDebugging: true` in `%APPDATA%\10x\Settings\Settings.10x_settings`.

**Requirements:** Windows, 10x 1.1.9 or newer (1.1.20 to expand arrays, currently early access: `EarlyAccessUpdates: true` in the 10x settings), raddbg 0.9.29 or newer.

## Usage

10x's usual debug commands drive raddbg, with your own key mappings:

| 10x command | Default key | Action |
|---|---|---|
| StartDebugging | F5 | start a session, or continue when paused |
| DebugStepOver / DebugStepInto / DebugStepOut | F10 / F11 / Shift+F11 | step over / into / out |
| RestartDebugging | Ctrl+Shift+F5 | restart |
| StopDebugging | Shift+F5 | stop (kills the target, or detaches if attached) |
| OpenCurrentFileInDebugger | Alt+X | show the current file and line in raddbg |

- **Breakpoints** sync both ways: add, remove or move them in 10x or raddbg. Each new session starts from the 10x breakpoints.
- **Stops** (breakpoint, step, exception) open the file in 10x at the current line. A breakpoint hit or exception brings 10x to the front; steps don't. The status bar turns orange while paused.
- **Callstack, Locals and Watch panels** are filled at each stop. Selecting a frame in Callstack selects it in raddbg, and Watch and hover values are evaluated in that frame. Arrays expand one level (10x 1.1.20+).
- **Attach** to a running process with *RAD Debugger → Attach to Process...*. Shift+F5 or *Detach* leaves it running.

## Menu and commands

The *RAD Debugger* menu, also available in the command panel (Ctrl+Shift+X) or bindable to keys:

| Menu item | Command |
|---|---|
| Attach to Process... | `RadDebuggerAttach()`, or `raddebuggerattach <name or pid>` to skip the list when only one process matches |
| Detach (while attached) | `RadDebuggerDetach()` |
| Update raddbg | `RadDebuggerUpdate()` |
| Enabled | `RadDebuggerToggleEnabled()` |

**Updating raddbg** downloads the latest release if it's newer. Close raddbg first, a running raddbg.exe can't be replaced. It only updates the script's own copy in `%LOCALAPPDATA%\10x-raddbg\`, not a raddbg you pointed it at.

**Unchecking Enabled** goes back to the Visual Studio debugger. It's remembered across restarts. Deleting the script works too.

## Virtual file system (eg: Unreal builds with UBA's)

With `bUseVFS`, PDBs contain virtual paths (`Z:/UEVFS/Root/...` for the engine, `Z:/UEVFS/<Project>/...` for the project), and breakpoints don't bind until raddbg can map them. For an Unreal workspace the script does this itself: it starts raddbg with a project file (`%LOCALAPPDATA%\10x-raddbg\Projects\<workspace>_<hash>.raddbg_project`) that maps `Z:/UEVFS/Root` to the UE root and `Z:/UEVFS/<Project>` to the project folder, for the projects named in the debug arguments (a `.uproject` path, or a name with a folder of that name in the UE root). raddbg keeps what you save to the project in that file, and the script only adds missing maps to it. A raddbg window that was already open doesn't get them: the script prints the map to add when a breakpoint is set in an unmapped root. Other maps go in raddbg's F1 → *File Path Map*. The script reads raddbg's maps to open the right files in 10x.

## Limitations

- raddbg only names the locals of the frame it stopped in. In other frames the Locals panel shows them unnamed.
- Structs come back from raddbg without member names, like `{1, 2.5, "hello"}`, so they don't expand. Watch a member (`t->x`) instead.
- The panels open when a session starts, close when it stops, and clear while the target runs. 10x's *Debug* menu reopens them.

## Settings

At the top of `RadDebugger.py`:

| Setting | Default | |
|---|---|---|
| `RadDebuggerExe` | empty | path to raddbg.exe. Otherwise: `%RADDBG_PATH%`, `raddbg.exe` on `PATH`, then the downloaded copy |
| `RadDebuggerFocusOnBreak` | `True` | bring 10x to the front (or flash its taskbar button) on a breakpoint hit or exception |
| `RadDebuggerFocusOnStop` | `False` | let raddbg take the focus at each stop instead |
| `RadDebuggerShowViews` | `True` | open the debug panels when a session starts |
| `RadDebuggerPausedStatusBarColour` | orange | status bar colour while paused, `None` for 10x's debugging colour |
| `RadDebuggerMaxChildren` | `256` | elements listed when an array is expanded |
| `RadDebuggerVfsPathMaps` | `True` | Unreal workspaces: start raddbg with a project file holding the VFS file path maps |
| `RadDebuggerVfsRoot` | `"Z:/UEVFS"` | the virtual folder UBA puts the UE root and the projects under |
| `RadDebuggerRunningPollInterval` / `RadDebuggerPausedPollInterval` | `0.25` / `1.0` | seconds between polls of raddbg while running / paused |
| `RadDebuggerEnabled` | `True` | `False` disables the script until the *Enabled* menu item is used |

## Troubleshooting

- Messages go to the 10x Output window with a `RadDebugger:` prefix (also in `%APPDATA%\10x\10x*.log`). Each launch prints the raddbg command line.
- Only the raddbg started by the last F5 is driven. A raddbg you started yourself isn't touched.
- raddbg handles one IPC message per frame (~60 ms with a large program loaded), so holding F10 sends the next step only once the last stop was seen.
- If the first stop after an attach has no source, raddbg is probably still loading symbols. The call stack is read again for a few seconds.

## How it works

- Each F5 starts `raddbg --ipc_port:<port> --no_focus_on_stop <exe> <args>`. The port is the first free one from 7423, so an older raddbg window still open doesn't receive commands meant for the new one.
- Commands go straight to raddbg's IPC port over TCP, one connection per command (`clear_breakpoints`, `add_breakpoint file:line`, `remove_breakpoint $id`, `toggle_breakpoint file:line`, `find_code_location file:line`, `run`, `continue`, `step_over`, `step_into`, `step_out`, `restart`, `kill_all`), on a background thread so 10x doesn't stall.
- Raddbg IPC quirks the script works around:
  - A connection that's closed gracefully (FIN) wedges raddbg's listener, so every connection is closed with a reset (`SO_LINGER` 0). That includes the startup check that waits for raddbg to listen. Checking the port by binding it instead could take the port from a raddbg that's still starting.
  - Multi-line replies start each line with a NUL byte, which the script strips.
  - raddbg never closes the connection. `eval`, `line_from_vaddr` and `state` reply with one `{ }` block each, other commands with `done` or `$id`, so the script reads until the reply is complete.
  - `query:breakpoints` is cut at about 512 characters, so breakpoints are read one entry at a time (`eval query:breakpoints[i]`, batched).
  - `eval` renders structs positionally, padding included (`{7, [0, 0, 0, 0], 9}`), and no IPC command lists members, so only arrays expand: their elements are `expr[i]`.
  - `line_from_vaddr` returns the paths in the PDB, without raddbg's File Path Map applied. The script reads the maps (`eval query:file_path_maps[i]`) and applies them itself. They can't be added over IPC (`add_file_path_map` creates an empty one, `set_file_replacement_path` takes both paths from one string), so the script puts the VFS ones in a project file passed with `--project:`.
- When there's nothing to send, the background thread polls raddbg once a second while paused, 4 times a second while the target runs, and continuously for 2 seconds after a step, continue or restart from 10x. Each poll costs raddbg a frame:
  - `line_from_vaddr` of the stopped thread's ip for the full path, and `state`, in one message. Only the head of the `state` reply is read (`running`, `stop_count`, `ip`, threads): the module list after it is huge for big programs.
  - the breakpoint list (at most once a second, not while stepping), to mirror into 10x what changed in raddbg since the last poll. Breakpoints are matched by file and line, which also drops the echo of a change applied from the other side.
- The call stack, watch, hover and frame selection run on a second thread, so stepping never waits on them. A newer stop or a step on its way cancels a call stack read.
- On a new stop, each frame of the stopped thread comes from `eval query:current_thread.call_stack[i].address`: rendered, it's the frame's name (`[inlined] ...` for inline frames); through `(void *)`, the concrete function (the fallback); cast to `uint64`, the frame's ip. Inline frames share their concrete frame's ip. `line_from_vaddr` (ip - 1 for return addresses) gives the file and line. Frames are selected with `--unwind_count:<concrete frame> --inline_depth:<inline frames above it> -- select_unwind`.
- Evals are batched with `;` and repeated until two rounds agree, because raddbg reads target memory asynchronously and a first answer can be stale.
- `attach <pid>` breaks into the process, so the script waits for that stop and continues. raddbg's `detach` leaves its breakpoint instructions in the code, and the process dies on the next one it runs into. So detaching takes the breakpoints out, continues, detaches, then puts them back.
- 10x quirks:
  - The background thread never calls into 10x. `CallOnMainThread` from another thread can deadlock with the main thread running Python, so UI work is queued and an update function (called even while 10x is idle) runs the queue on the main thread.
  - 10x breakpoint lines are 1-based like raddbg's, but cursor positions and the debugger step line are 0-based.
  - The panels are filled with `SetDebugCallstack(items, selected_index)` and `SetDebugLocals(items)`. The attach panel calls back with a pid (`AddAttachDebuggerFunction`, return True once attached).
  - The Watch panel and the hover box ask for values through `AddEvaluateDebugExpressionFunction`, answered with `SetEvaluatedDebugExpressionValue` once the views thread has evaluated them. Selecting another frame re-evaluates what was asked at this stop.
  - 1.1.20+: `SetEvaluatedDebugExpressionValue` and every `SetDebugLocals` item take a `has_children` flag. A Locals item without it crashes 10x. Expanding asks `AddEvaluateDebugExpressionChildrenFunction(expression, child_path)`, for Locals too, answered with `SetEvaluatedDebugExpressionChildren`. A children list with an expandable child in it never shows (the row stays at "..."), so elements are sent as not expandable.
