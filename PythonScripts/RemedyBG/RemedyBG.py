'''
RemedyBG debugger integration for 10x (10xeditor.com) 
RemedyBG: https://remedybg.handmade.network/ (should be above 0.3.8)
Original Script author: septag@discord / septag@pm.me

SETUP:
    To activate and hook RemedyBG to your project. Just set `DebuggerExe` setting to remedybg.exe path. Either in Settings.10x_settings, or LocalSettings.10x_settings or your project's ProjectName.10x_settings file. If debugger path exists, this script will hook itself to the editor and act as the default debugger.

RDBG_Options: 
    - RemedyBG.OutputDebugText: (default=True) receives and output debug text to 10x output
    - RemedyBG.KeepSessionOnActiveChange: (default=False) when active project or config is changed, it leaves the previously opened RemedyBG session
                                           This is useful when you want to debug multiple binaries within a project like client/server apps
    - RemedyBG.StartProcessExtraCommand: Extra 10x command that will be executed after process is started in RemedyBG. Several commands can be separated by semicolon.
    - RemedyBG.StopProcessExtraCommand: Extra 10x command that will be executed after process is stopped in RemedyBG. Several commands can be separated by semicolon.
    - RemedyBG.BringToForegroundOnSuspended: (default=True) Bring debugger to front when debugging session is paused

Commands:
    - RDBG_StartDebugging: Same behavior as default StartDebugging. Launches remedybg if not opened before and runs the executable in the debugger. 
                           If "BuildBeforeStartDebugging" option is set, it builds it before running the session
                           If debugger is already running, it does nothing
                           If debugger is in suspend/pause state, it continues the debugger
    - RDBG_StopDebugging: Stops if debugger is running
    - RDBG_RestartDebugging: Restart debugging 
    - RDBG_OpenDebugger: Only opens debugger but doesn't run the session

Extras:
    - RDBG_RunToCursor: Run up to selected cursor. User should already started a debugging session before calling this
    - RDBG_GoToCursor: Goes to selected cursor in remedybg and bring it to foreground
    - RDBG_AddSelectionToWatch: Adds selected text to remedybg's watch window #1. With no selection, adds the word under the cursor
    - RDBG_StepInto: Steps into line when debugging, also updates the cursor position in 10x according to position in remedybg
    - RDBG_StepOver: Steps over the line when debugging, also updates the cursor position in 10x according to position in remedybg
    - RDBG_StepOut: Steps out of the current line when debugging, also updates the cursor position in 10x according to position in remedybg
    - RDBG_UnbindSession: Unbinds any session files for the current Config/Platform build configuration. 
                          This is useful when you have already binded a session file to configuration before but want to clear it
    - RDBG_Reset: Saves any opened sessions in RemedyBG, quits the debugger and closes the connection.
    - RDBG_Break: Breaks the execution of the application

RemedyBG sessions:
    As of version 0.11.0, RemedyBG session support has been added to the plugin.
    If you save RemedyBG session while connected to the project. It will store the reference to the session file 
    and it will load that next time instead of starting a new session

History:
  0.14.1
    - RDBG_AddSelectionToWatch: with no selection, adds the word under the cursor; reports the result in the status bar

  0.14
    - Fixed rdbg_String encoding
    - Fixed RDBG_RunToCursor and RDBG_GoToCursor targeting the line above the cursor
    - SOURCE_LOCATION_CHANGED event: read the reason as uint16
    - GET_WINDOW_POS now also reads the trailing is_maximized flag and returns (x, y, w, h, is_maximized)
    - Fixed endless retry in RDBG_StepOver when the debugger fails to open (it re-launched RemedyBG until the recursion limit)
    - RDBG_StepInto now opens the debugger when no session exists, like RDBG_StepOver.
      RDBG_StepOut without a session now steps into the program instead of stepping over
    - Fixed StopProcessExtraCommand running twice
    - RDBG_StartDebugging: when the active project/config changes, the program is no longer run twice,
    - Fixed a crash in "Open current file in debugger" when no session exists; it now opens the debugger first
    - Fixed a crash when changing debug command-line args if RemedyBG fails to return the session configs
    - Closing the connection no longer blocks the editor: it waits at most 5 seconds
    - Breakpoints synced from an existing RemedyBG session now use forward slashes
    - UPDATE_BREAKPOINT_LINE is no longer sent for breakpoints unknown to RemedyBG.
    - Removed unused optparse import and WNDENUMPROC

  0.13.3
    - Fix version checking

  0.13.2
    - Removed VisualStudioSync setting override

  0.13.1
    - Quotes are now stripped of the value in DebuggerExe, inaddition to spaces
    
  0.13.0
    - BREAKING: RemedyBG.Path and RemedyBG.Hook options has been removed. With the newer 10x editor versions, you only need to set DebuggerPath setting to remedybg.exe path and it will automatically hook itself to the project.
    - Added version checking

  0.12.4
    - Improved event receiver loop, so it gets all pending messages in one go instead of per-frame. Much better response time.
    - Fixes and improvements to the first start of the app. For some reason, we don't received TargetStarted event when executable runs for the first time. This change fixes that.
    - Added RDBG_Break command

  0.12.3
    - Fixed a bug while setting debug arguments from Args selector introduced in the last build

  0.12.2
    - Improvements and minor fixes for Debug commands and Debug arguments 

  0.12.1 
    - Output a debug message to indicate we are retrying a debugger connection 
    
  0.12.0
    - Added 10x CommandLineArgSelector support with immediate changes to RemedyBG session. Needs RemedyBG v0.4.0.4 and higher.
    
  0.11.11
    - Minor bug fixed when opening a workspace for json sessions for the first time and start debugging

  0.11.10
    - Fix for the stepper arrow. Now it shows where your program is actually at. Won't show the arrow for callstack walks and other things

  0.11.9
    - Now StepIn/StepOut starts debugging and steps into the program with the new RemedyBG update (0.3.9.8)
    - Minor improvement to OpenDebugger command
    - Debugger suspend event now works when we pause the program in RemedyBG (0.3.9.8)
    - RestartDebugging starts the session if not it's started before

  0.11.8
    - Fixed bugs and improved `KeepSessionOnActiveChange` experience. Now when user switches from one workspace/config to another, RemedyBG sessions are properly retained and reloaded
    - Fixed a bug when we do not receive events right after RemedyBG session opens
    - Fixed a bug with 10x debug state not updated properly when RemedyBG is closed by user
    - `StartProcessExtraCommand` and `StopProcessExtraCommand` now receives several commands, semicolon separated

  0.11.7
    - Minor cleanups

  0.11.6
    - Removed start_after_build workaround. Since 10x is now getting debugger state and starting the debugger correctly after build itself
    - Getting better in sync with 10x by calling OnDebuggerStarted/OnDebuggerStopped/OnDebuggerPaused/OnDebuggerResumed functions

  0.11.5
    - Now BringToForegroundWindow is only called when we are not stepping
    - Fixed the arrow icon not disappearing when executable is stopped
    - Fixed StepOut events not acting accordingly
    
  0.11.4
    - Added StepIn/StepOut/StepOver callbacks to hook them with new 10x commands

  0.11.3
    - Adding step line arrow in debug mode with the new 10x API
    - Using new SetForegroundWindow() API instead of enumerating windows and calling win32 api
    - Change 10x status bar color based on debugging state
    - Add .lower() to boolean settings for less strict checking

  0.11.2
    - Fixed RDBG_Reset command
    - new 'RDBG_UnbindSession' command to unbind the session file from current configuration

  0.11.1
    - Syncing breakpoints from RemedyBG when pre-existing session is used
    - Fixes and improvements for 'BringToForegroundOnSuspended'. Now both 10x and RemedyBG windows will come into foreground on suspend when the setting is enabled
    - Fixed OpenDebugger command

  0.11.0
    - Added RDBG_OpenDebugger command 
    - Remove SnapWindow setting
    - Added 'BringToForegroundOnSuspended' setting
    - RemedyBG Sessions support. It will keep track of saved sessions in RemedyBG for each config/project and try to load them instead of a fresh session

  0.10.6
    - RemedyBG.Path can now be both the executable or directory. In case of directory, we will attempt to append 'remedybg.exe' to the end of it

  0.10.5 
    - Fixed STEP_OUT command
    
  0.10.4
    - Fix a recursive error bug, when trying to close the connection on errors in send_command

  0.10.3:
    - Gracefully quitting RemedyBG 

  0.10.2:
    - moved the initialise onto the main thread

  0.10.1:
    - Added the ability to retrieve unresolved breakpoints from remedybg

  0.10.0
    - Added Setting override for `VisualStudioSync` and `BuildBeforeStartDebugging`
    - Added support for `StopDebuggingOnBuild` setting

  0.9.1
    - Removed double quotes from debug_args (this might create regression bugs, we'll see)

  0.9.0
    - Added StartProcessExtraCommand, StopProcessExtraCommand settings to run commands on target start/stop
    - Snap window option to snap remedybg window to 10x window when debugging starts

  0.8.1
    - Prefix all types with RDBG_ to avoid global name collisions with other scripts

  0.8.0
    - Improved debugger session names, now debugging sessions are more immune to overlapping
    - Added `RemedyBG.KeepSessionOnActiveChange` that keeps the current debugging session when active project or config is changed

  0.7.0
    - Invalidates RemedyBG session if either active project/config/platform is changed

  0.6.3
    - Minor bug fixed on workspace paths with spaces

  0.6.2
    - Changed tabs to spaces :(
    - Fixed a minor bug in RemedyBG.Hook
    - Added target state tracking (not yet working as it should/unsupported by 10x)

  0.6.1
    - Added RemedyBG.Hook option to hook remedybg to default debugging functions instead of msvc integration

  0.6.0
    - Added new location sync events with RemedyBg
    - Added experimental StepInto/StepOver/StepOut functions

  0.5.2
    - Fixed a regression bug for remedybg filepaths introduced in the previous version

  0.5.1
    - Fix for breakpoint filepath inconsistencies between slash and backslash

  0.5.0
    - Added support for new RemedyBG events and breakpoint syncing
    - Added breakpoint fixing/resolving by RemedyBG

  0.4.3
    - Fixed/Improved opening connection to remedybg for the first time

  0.4.2
    - Fixed current directory path being empty issue
    - Improved error handling when openning a session
    
  0.4.1
    - Added BREAKPOINT_HIT handling. Now when breakpoint hits it moves 10x editor to it's position
    - Adding breakpoints also makes remedybg to go to that position as well
    - Two sided breakpoint data (breakpoint_rdbg dictionary)
    - Fixed GetBreakpoints when opening a new session

  0.3.0
    - Added event receiver in update function 
    - Added output debug text to 10x output and a new option 'RemedyBG.OutputDebugText'
  0.2.0
    - Added new AddBreakpointUpdatedFunction and implemented proper breakpoint syncing from 10x to remedybg
    - Changed from GetSelectionStart/End API to new GetSelection function in AddWatch

  0.1.0
    - First release
'''

from enum import Enum, IntEnum
import win32file, win32pipe, pywintypes, win32api, ctypes.wintypes
import io, os, ctypes, time, typing, subprocess
import json
import shutil

from N10X import Editor

RDBG_HANDLE = typing.Any
RDBG_PREFIX:str = '\\\\.\\pipe\\'
RDBG_TITLE:str = 'RemedyBG'
RDBG_PROCESS_POLL_INTERVAL:float = 1.0
RDBG_MIN_10x_VERSION = "1.0.340"

class RDBG_Options():
    def __init__(self):
        global gOptionsOverride

        print('RDBG: Reading settings')
        if Editor.GetSetting("RemedyBG.Path") != "" or Editor.GetSetting("RemedyBG.Hook") != "":
            print('RDBG Path:', Editor.GetSetting("RemedyBG.Path"))
            print('RDBG Hook:', Editor.GetSetting("RemedyBG.Hook"))
            Editor.ShowMessageBox(RDBG_TITLE, 
                                  '"RemedyBG.Path" and "RemedyBG.Hook" Settings has gone obsolete and would not work. '\
                                  'To enable RemedyBG for your project, set "DebuggerExe" setting to remedybg.exe path')

        debugger_exe:str = Editor.GetSetting("DebuggerExe").strip("'\"")
        debugger_exe_lower:str = debugger_exe.lower()
        if debugger_exe_lower.endswith('remedybg') or debugger_exe_lower.endswith('remedybg.exe'):
            if debugger_exe_lower.startswith('remedybg'):
                self.executable = shutil.which(debugger_exe)    # it's not full path, search in PATH and resolve fullpath
            else:
                self.executable = debugger_exe
        else:
            self.executable = None
        
        self.output_debug_text = True
        output_debug_text = Editor.GetSetting("RemedyBG.OutputDebugText") 
        if output_debug_text and output_debug_text == 'false':
            self.output_debug_text = False
        else:
            self.output_debug_text = True

        self.hook_calls = self.executable and os.path.isfile(self.executable)
        if self.hook_calls:
            print('RDBG: Found RemedyBG debugger:', self.executable)
        else:
            print('RDBG: RemedyBG debugging is disabled, because no valid debugger is found for "DebuggerExe" setting')
            
        keep_session = Editor.GetSetting("RemedyBG.KeepSessionOnActiveChange")
        if keep_session and keep_session.lower() == 'true':
            self.keep_session = True
        else:
            self.keep_session = False

        if  Editor.GetSetting("StopDebuggingOnBuild") and Editor.GetSetting("StopDebuggingOnBuild").lower() == 'true':
            self.stop_debug_on_build = True
        else:
            self.stop_debug_on_build = False

        self.start_debug_command:str = Editor.GetSetting("RemedyBG.StartProcessExtraCommand").strip()
        self.stop_debug_command:str = Editor.GetSetting("RemedyBG.StopProcessExtraCommand").strip()

        bring_to_foreground_on_suspend = Editor.GetSetting("RemedyBG.BringToForegroundOnSuspended")
        if  bring_to_foreground_on_suspend and bring_to_foreground_on_suspend.lower() == 'false':
            self.bring_to_foreground_on_suspend:bool = False
        else:
            self.bring_to_foreground_on_suspend:bool = True

class RDBG_TargetState(IntEnum):
    NONE = 1
    SUSPENDED = 2
    EXECUTING = 3

class RDBG_TargetBehavior(IntEnum):
    TARGET_STOP_DEBUGGING = 1
    TARGET_ABORT_COMMAND = 2

class RDBG_ModifiedSessionBehavior(IntEnum):
    IF_SESSION_IS_MODIFIED_SAVE_AND_CONTINUE = 1
    IF_SESSION_IS_MODIFIED_CONTINUE_WITHOUT_SAVING = 2
    IF_SESSION_IS_MODIFIED_ABORT_COMMAND = 3

class RDBG_Command(IntEnum):
    BRING_DEBUGGER_TO_FOREGROUND = 50
    SET_WINDOW_POS = 51
    GET_WINDOW_POS = 52
    SET_BRING_TO_FOREGROUND_ON_SUSPENDED = 53
    COMMAND_EXIT_DEBUGGER = 75
    GET_IS_SESSION_MODIFIED = 100
    GET_SESSION_FILENAME = 101
    NEW_SESSION = 102
    OPEN_SESSION = 103
    SAVE_SESSION = 104
    SAVE_AS_SESSION = 105
    GET_SESSION_CONFIGS = 106
    GET_ACTIVE_SESSION_CONFIG = 111
    MODIFY_SESSION_CONFIG = 112
    GOTO_FILE_AT_LINE = 200
    CLOSE_FILE = 201
    CLOSE_ALL_FILES = 202
    GET_CURRENT_FILE = 203
    GET_TARGET_STATE = 300
    START_DEBUGGING = 301
    STOP_DEBUGGING = 302
    RESTART_DEBUGGING = 303
    STEP_INTO_BY_LINE = 307
    STEP_OVER_BY_LINE = 309
    STEP_OUT = 311
    CONTINUE_EXECUTION = 312
    RUN_TO_FILE_AT_LINE = 313
    BREAK_EXECUTION = 314
    GET_BREAKPOINTS = 600
    ADD_BREAKPOINT_AT_FILENAME_LINE = 604
    UPDATE_BREAKPOINT_LINE = 608
    DELETE_BREAKPOINT = 610
    GET_BREAKPOINT = 612
    DELETE_ALL_BREAKPOINTS = 611
    ADD_WATCH = 701

class RDBG_BreakpointKind(IntEnum):
    FUNCTION_NAME = 1
    FILENAME_LINE = 2
    ADDRESS = 3
    PROCESSOR = 4

class RDBG_CommandResult(IntEnum):
    UNKNOWN = 0
    OK = 1
    FAIL = 2
    ABORTED = 3
    INVALID_COMMAND = 4
    BUFFER_TOO_SMALL = 5
    FAILED_OPENING_FILE = 6
    FAILED_SAVING_SESSION = 7
    INVALID_ID = 8
    INVALID_TARGET_STATE = 9
    FAILED_NO_ACTIVE_CONFIG = 10
    INVALID_BREAKPOINT_KIND = 11

class RDBG_SourceLocChangedReason(IntEnum):
    UNSPECIFIED = 0
    COMMAND_LINE = 1
    DRIVER = 2
    BREAKPOINT_SELECTED = 3
    CURRENT_FRAME_CHANGED = 4
    THREAD_CHANGED = 5
    BREAKPOINT_HIT = 6
    EXCEPTION_HIT = 7
    STEP_OVER = 8
    STEP_IN = 9
    STEP_OUT = 10
    NON_USER_BREAKPOINT = 11
    DEBUG_BREAK = 12

class RDBG_EventType(IntEnum):
    EXIT_PROCESS = 100
    TARGET_STARTED = 101
    TARGET_ATTACHED = 102
    TARGET_DETACHED = 103
    TARGET_CONTINUED = 104
    KIND_BREAKPOINT_HIT = 600
    KIND_BREAKPOINT_RESOLVED = 601
    OUTPUT_DEBUG_STRING = 800
    BREAKPOINT_ADDED = 602
    BREAKPOINT_MODIFIED = 603
    BREAKPOINT_REMOVED = 604
    SOURCE_LOCATION_CHANGED = 200
    EXTERNAL_TEXT_EDITOR_LAUNCHED = 201

# Writes an rdbg_String: uint16 byte length followed by the UTF-8 bytes (not nul-terminated)
def _RDBG_WriteString(buffer:io.BytesIO, s:str):
    data:bytes = s.encode('utf-8')
    buffer.write(ctypes.c_uint16(len(data)))
    buffer.write(data)

class RDBG_Session:
    def __init__(self):
        self.process:subprocess.Popen = None
        self.cmd_pipe:RDBG_HANDLE = None
        self.event_pipe:RDBG_HANDLE = None
        self.last_poll_time:float = 0
        self.ignore_next_remove_breakpoint:bool = False
        self.breakpoints = {}    # key=10x breakpoint id
        self.breakpoints_rdbg = {}  # key=remedybg breakpoint id
        self.target_state:RDBG_TargetState = RDBG_TargetState.NONE
        self.active_project:str = ""    # Format: project_path;config;platform
        self.session_refs = []  # contains remedybg session filepath for each project config (see active_project formatting)
        self.rdbg_current_session_filepath = None
        self.first_start = True
        self.cwd_dir:str = ""

        workspace_name:str = os.path.basename(Editor.GetWorkspaceFilename())
        self.update_active_project()
        self.name = workspace_name + '_' + hex(hash(self.active_project))

    def get_breakpoint(self, bp_id:int):
        if self.cmd_pipe is None:
            return ('', 0)
        cmd_buffer = io.BytesIO()
        cmd_buffer.write(ctypes.c_uint16(RDBG_Command.GET_BREAKPOINT))
        cmd_buffer.write(ctypes.c_uint32(bp_id))
        try:
            out_data = win32pipe.TransactNamedPipe(self.cmd_pipe, cmd_buffer.getvalue(), 8192, None)
        except pywintypes.error as pipe_error:
            print('RDBG', pipe_error)
            self.close()
            return ('', 0)

        out_buffer = io.BytesIO(out_data[1])
        result_code : RDBG_CommandResult = int.from_bytes(out_buffer.read(2), 'little')
        if result_code == 1:
            uid:int = int.from_bytes(out_buffer.read(4), 'little')
            enabled:bool = int.from_bytes(out_buffer.read(1), 'little')
            module_name:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
            condition_expr:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
            kind:int = int.from_bytes(out_buffer.read(1), 'little')
            match kind:
                case RDBG_BreakpointKind.FUNCTION_NAME:
                    function_name:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    overload_id:int = int.from_bytes(out_buffer.read(4), 'little')

                case RDBG_BreakpointKind.FILENAME_LINE:
                    filename:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    line_num:int = int.from_bytes(out_buffer.read(4), 'little')
                    return (filename, line_num)

                case RDBG_BreakpointKind.ADDRESS:
                    address:int = int.from_bytes(out_buffer.read(8), 'little')

                case RDBG_BreakpointKind.PROCESSOR:
                    address_expression:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    num_bytes:int = int.from_bytes(out_buffer.read(1), 'little')
                    access_kind:int = int.from_bytes(out_buffer.read(1), 'little')

        return ('', 0)
    
    def sync_breakpoints(self, two_way:bool):
        # send all breakpoints from 10x to RemedyBG
        for bp in Editor.GetBreakpoints():
            self.send_command(RDBG_Command.ADD_BREAKPOINT_AT_FILENAME_LINE, id=bp[0], filename=bp[1], line=bp[2])

        if two_way:
            rdbg_bps = self.send_command(RDBG_Command.GET_BREAKPOINTS)
            if not rdbg_bps or rdbg_bps == 0:
                return
            
            for bp in rdbg_bps:
                bp_id = bp['id']
                if bp_id not in self.breakpoints_rdbg:
                    filename:str = bp['filename'].replace('\\', '/')
                    id_10x:int = Editor.AddBreakpoint(filename, bp['line'])
                    self.breakpoints_rdbg[bp_id] = (id_10x, filename, bp['line'])
                    self.breakpoints[id_10x] = bp_id

    def send_command(self, cmd:RDBG_Command, **cmd_args)->int:
        if self.cmd_pipe is None:
            return 0

        cmd_buffer = io.BytesIO()
        cmd_buffer.write(ctypes.c_uint16(cmd))

        if cmd == RDBG_Command.ADD_BREAKPOINT_AT_FILENAME_LINE:
            _RDBG_WriteString(cmd_buffer, cmd_args['filename'])
            cmd_buffer.write(ctypes.c_uint32(cmd_args['line']))
            cmd_buffer.write(ctypes.c_uint16(0))
        elif cmd == RDBG_Command.DELETE_BREAKPOINT:
            if cmd_args['id'] in self.breakpoints:
                rdbg_id = self.breakpoints[cmd_args['id']]
                cmd_buffer.write(ctypes.c_uint32(rdbg_id))
                self.breakpoints.pop(cmd_args['id'])
                if rdbg_id in self.breakpoints_rdbg:
                    self.breakpoints_rdbg.pop(rdbg_id)
            else:
                return 0
        elif cmd == RDBG_Command.GOTO_FILE_AT_LINE:
            _RDBG_WriteString(cmd_buffer, cmd_args['filename'])
            cmd_buffer.write(ctypes.c_uint32(cmd_args['line']))
        elif cmd == RDBG_Command.START_DEBUGGING:
            cmd_buffer.write(ctypes.c_uint8(0))
        elif cmd == RDBG_Command.STEP_INTO_BY_LINE:
            pass
        elif cmd == RDBG_Command.STEP_OVER_BY_LINE:
            pass
        elif cmd == RDBG_Command.STEP_OUT:
            pass
        elif cmd == RDBG_Command.STOP_DEBUGGING:
            pass
        elif cmd == RDBG_Command.RESTART_DEBUGGING:
            pass
        elif cmd == RDBG_Command.CONTINUE_EXECUTION:
            pass
        elif cmd == RDBG_Command.BRING_DEBUGGER_TO_FOREGROUND:
            pass
        elif cmd == RDBG_Command.RUN_TO_FILE_AT_LINE:
            _RDBG_WriteString(cmd_buffer, cmd_args['filename'])
            cmd_buffer.write(ctypes.c_uint32(cmd_args['line']))
        elif cmd == RDBG_Command.GET_TARGET_STATE:
            pass
        elif cmd == RDBG_Command.ADD_WATCH:
            cmd_buffer.write(ctypes.c_uint8(1)) 	# watch window 1
            _RDBG_WriteString(cmd_buffer, cmd_args['expr'])
            cmd_buffer.write(ctypes.c_uint16(0))	# empty comment
        elif cmd == RDBG_Command.UPDATE_BREAKPOINT_LINE:
            if cmd_args['id'] in self.breakpoints:
                rdbg_id = self.breakpoints[cmd_args['id']]
                cmd_buffer.write(ctypes.c_uint32(rdbg_id))
                cmd_buffer.write(ctypes.c_uint32(cmd_args['line']))
            else:
                return 0
        elif cmd == RDBG_Command.SET_WINDOW_POS:
            cmd_buffer.write(ctypes.c_int32(cmd_args['x']))
            cmd_buffer.write(ctypes.c_int32(cmd_args['y']))
            cmd_buffer.write(ctypes.c_int32(cmd_args['w'])) 
            cmd_buffer.write(ctypes.c_int32(cmd_args['h'])) 
        elif cmd == RDBG_Command.GET_WINDOW_POS:
            pass
        elif cmd == RDBG_Command.COMMAND_EXIT_DEBUGGER:
            cmd_buffer.write(ctypes.c_uint8(RDBG_TargetBehavior.TARGET_STOP_DEBUGGING))
            cmd_buffer.write(ctypes.c_uint8(RDBG_ModifiedSessionBehavior.IF_SESSION_IS_MODIFIED_CONTINUE_WITHOUT_SAVING))
        elif cmd == RDBG_Command.SET_BRING_TO_FOREGROUND_ON_SUSPENDED:
            cmd_buffer.write(ctypes.c_uint8(cmd_args['enabled']))
        elif cmd == RDBG_Command.GET_IS_SESSION_MODIFIED:
            pass
        elif cmd == RDBG_Command.GET_SESSION_FILENAME:
            pass
        elif cmd == RDBG_Command.SAVE_SESSION:
            pass
        elif cmd == RDBG_Command.BREAK_EXECUTION:
            pass
        elif cmd == RDBG_Command.GET_BREAKPOINTS:
            pass
        elif cmd == RDBG_Command.GET_SESSION_CONFIGS:
            pass
        elif cmd == RDBG_Command.GET_ACTIVE_SESSION_CONFIG:
            pass
        elif cmd == RDBG_Command.MODIFY_SESSION_CONFIG:
            cmd_buffer.write(ctypes.c_uint32(cmd_args['config_id']))
            _RDBG_WriteString(cmd_buffer, cmd_args['command'])
            _RDBG_WriteString(cmd_buffer, cmd_args['command_args'])
            _RDBG_WriteString(cmd_buffer, cmd_args['working_dir'])
            _RDBG_WriteString(cmd_buffer, cmd_args['env_vars'])
            cmd_buffer.write(ctypes.c_uint8(cmd_args['inherit_environment_vars_from_parent']))
            cmd_buffer.write(ctypes.c_uint8(cmd_args['break_at_nominal_entry_point']))
            _RDBG_WriteString(cmd_buffer, cmd_args['display_name'])
        else:
            assert 0
            return 0		# not implemented

        try:
            out_data = win32pipe.TransactNamedPipe(self.cmd_pipe, cmd_buffer.getvalue(), 8192, None)
        except pywintypes.error as pipe_error:
            print('RDBG', pipe_error)
            self.close(ignore_send_command=True)
            return 0

        # Process result. Always get 2-byte result code
        out_buffer = io.BytesIO(out_data[1])		
        result_code : RDBG_CommandResult = int.from_bytes(out_buffer.read(2), 'little')
        if result_code == 1:
            if cmd == RDBG_Command.ADD_BREAKPOINT_AT_FILENAME_LINE:
                bp_id = int.from_bytes(out_buffer.read(4), 'little')
                if bp_id not in self.breakpoints_rdbg:
                    self.breakpoints[cmd_args['id']] = bp_id
                    self.breakpoints_rdbg[bp_id] = (cmd_args['id'], cmd_args['filename'], cmd_args['line'])
                else:
                    print('RDBG: Breakpoint (%i) %s@%i skipped, because it will not get triggered' % (cmd_args['id'], cmd_args['filename'], cmd_args['line']))
                    self.ignore_next_remove_breakpoint = True
                    Editor.RemoveBreakpointById(cmd_args['id'])
                return bp_id
            elif cmd == RDBG_Command.GET_TARGET_STATE:
                return int.from_bytes(out_buffer.read(2), 'little')
            elif cmd == RDBG_Command.ADD_WATCH:
                return int.from_bytes(out_buffer.read(4), 'little')
            elif cmd == RDBG_Command.GET_WINDOW_POS:
                x = int.from_bytes(out_buffer.read(4), 'little')
                y = int.from_bytes(out_buffer.read(4), 'little')
                w = int.from_bytes(out_buffer.read(4), 'little')
                h = int.from_bytes(out_buffer.read(4), 'little')
                is_maximized = bool.from_bytes(out_buffer.read(1), 'little')
                return (x, y, w, h, is_maximized)
            elif cmd == RDBG_Command.GET_IS_SESSION_MODIFIED:
                return bool.from_bytes(out_buffer.read(1), 'little')
            elif cmd == RDBG_Command.GET_SESSION_FILENAME:
                strlen = int.from_bytes(out_buffer.read(2), 'little')
                return out_buffer.read(strlen).decode('utf-8')
            elif cmd == RDBG_Command.GET_BREAKPOINTS:
                num_bps = int.from_bytes(out_buffer.read(2), 'little')
                bps = []
                for i in range(num_bps):
                    uid:int = int.from_bytes(out_buffer.read(4), 'little')
                    enabled:bool = int.from_bytes(out_buffer.read(1), 'little')
                    module_name:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    condition_expr:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    kind:int = int.from_bytes(out_buffer.read(1), 'little')
                    match kind:
                        case RDBG_BreakpointKind.FUNCTION_NAME:
                            function_name:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                            overload_id:int = int.from_bytes(out_buffer.read(4), 'little')

                        case RDBG_BreakpointKind.FILENAME_LINE:
                            filename:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                            line_num:int = int.from_bytes(out_buffer.read(4), 'little')
                            bps.append({'id': uid, 'filename': filename, 'line': line_num})

                        case RDBG_BreakpointKind.ADDRESS:
                            address:int = int.from_bytes(out_buffer.read(8), 'little')

                        case RDBG_BreakpointKind.PROCESSOR:
                            address_expression:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                            num_bytes:int = int.from_bytes(out_buffer.read(1), 'little')
                            access_kind:int = int.from_bytes(out_buffer.read(1), 'little')                    
                return bps  
            elif cmd == RDBG_Command.GET_SESSION_CONFIGS:
                num_configs:int = int.from_bytes(out_buffer.read(2), 'little')
                configs = []
                for session_index in range(0, num_configs):
                    uid:int = int.from_bytes(out_buffer.read(4), 'little')
                    command:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    command_args:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    working_dir:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    env_vars:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    inherit_env_vars_from_parent:bool = int.from_bytes(out_buffer.read(1), 'little')
                    break_at_nominal_entry_point:bool = int.from_bytes(out_buffer.read(1), 'little')
                    name:str = out_buffer.read(int.from_bytes(out_buffer.read(2), 'little')).decode('utf-8')
                    configs.append({'id': uid,
                                    'command': command,
                                    'command_args': command_args,
                                    'working_dir': working_dir,
                                    'env_vars': env_vars,
                                    'inherit_environment_vars_from_parent': inherit_env_vars_from_parent,
                                    'break_at_nominal_entry_point': break_at_nominal_entry_point,
                                    'display_name': name})
                return configs
            elif cmd == RDBG_Command.GET_ACTIVE_SESSION_CONFIG:
                return int.from_bytes(out_buffer.read(4), 'little')
        else:
            # TODO: we have to ignore this error for now. because when RemedyBG is not currently focused, we will get an error
            if cmd == RDBG_Command.BRING_DEBUGGER_TO_FOREGROUND:
                return 1
            
            print('RDBG: ' + str(cmd) + ' failed')
            if result_code == RDBG_CommandResult.FAILED_OPENING_FILE:
                print('RDBG: Error opening file')
            return 0

        return 1
    
    def save_session_ref(self):
        workspace_path:str = Editor.GetAppDataWorkspacePath()
        if os.path.isdir(workspace_path):
            session_list_file = os.path.join(workspace_path, 'rdbg_sessions.json')
            with open(session_list_file, 'w') as f:
                json.dump(self.session_refs, f, indent = 2)

    def load_session_ref(self)->str:
        try:
            workspace_path:str = Editor.GetAppDataWorkspacePath()
            session_list_file = os.path.join(workspace_path, 'rdbg_sessions.json')
            if os.path.isfile(session_list_file):
                with open(session_list_file, 'r') as f:
                    self.session_refs = json.load(f)
        except:
            pass

    def check_session_for_config(self)->str:
        if not self.process or not self.cmd_pipe:
            return None
        
        session_filepath = self.send_command(RDBG_Command.GET_SESSION_FILENAME)
        if session_filepath == 0:
            return None
        
        projname:str = self.active_project
        session_exists:bool = False
        for session_ref in self.session_refs:
            if session_ref['name'] == projname:
                session_exists = True
                if session_ref['session_filepath'] != session_filepath:
                    session_ref['session_filepath'] = session_filepath
                    self.save_session_ref()
                return session_ref['session_filepath']
        
        if not session_exists:
            self.session_refs.append({'name': projname, 'session_filepath': session_filepath })
            self.save_session_ref()

        return None

    def open_existing(self)->bool:
        # first check if we have already spawned the process and it's still alive (poll)
        global gProcessCache
        if self.name not in gProcessCache:
            return False
        self.process = gProcessCache[self.name]
        if self.process.poll() is not None:
            del gProcessCache[self.name]
            return False

        try:
            assert self.cmd_pipe == None
            name = RDBG_PREFIX + self.name
            self.cmd_pipe = win32file.CreateFile(name, win32file.GENERIC_READ|win32file.GENERIC_WRITE, 0, None, win32file.OPEN_EXISTING, 0, None)
            win32pipe.SetNamedPipeHandleState(self.cmd_pipe, win32pipe.PIPE_READMODE_MESSAGE, None, None)
            
            assert self.event_pipe == None
            name = name + '-events'
            self.event_pipe = win32file.CreateFile(name, win32file.GENERIC_READ|256, 0, None, win32file.OPEN_EXISTING, 0, None)
            win32pipe.SetNamedPipeHandleState(self.event_pipe, win32pipe.PIPE_READMODE_MESSAGE, None, None)

            print("RDBG: Connection re-established")

            self.sync_breakpoints(two_way=False)
            return True
        except:
            if self.cmd_pipe:
                win32file.CloseHandle(self.cmd_pipe)
                self.cmd_pipe = None

            if self.event_pipe is not None:
                win32file.CloseHandle(self.event_pipe)
                self.event_pipe = None            
            return False

    def open(self)->bool:
        try:
            self.load_session_ref()
            self.rdbg_current_session_filepath = None
            session_filepath:str = None
            for session_ref in self.session_refs:
                if session_ref['name'] == self.active_project:
                    session_filepath = session_ref['session_filepath']
                    if not os.path.isfile(session_filepath):
                        session_ref['session_filepath'] = ''
                        session_filepath = None
                        self.save_session_ref()
                    break
        
            debug_cmd = Editor.GetDebugCommand().strip()
            debug_args = Editor.GetDebugCommandArgs().strip()
            debug_cwd = Editor.GetDebugCommandCwd().strip()
            # If "WorkingDirectory" is not set, use debug command's directory if it's absolute path, otherwise use workspace's directory
            if not debug_cwd:
                if os.path.isabs(debug_cmd):
                    debug_cwd = os.path.dirname(debug_cmd)
                else:
                    debug_cwd = os.path.dirname(os.path.abspath(Editor.GetWorkspaceFilename()))
            if not os.path.isdir(debug_cwd):
                Editor.ShowMessageBox(RDBG_TITLE, 'Debugger working directory is invalid: "{}"'.format(debug_cwd))
                return False
            
            if not gOptions.executable or not os.path.isfile(gOptions.executable):
                Editor.ShowMessageBox(RDBG_TITLE, 'Invalid RemedyBG debugger path: {}'.format("[Empty]" if not gOptions.executable else gOptions.executable))
                return False


            if session_filepath and os.path.isfile(session_filepath):
                args = gOptions.executable + ' --servername ' + self.name + ' "' + session_filepath + '"'
            else:
                if debug_cmd == '':
                    Editor.ShowMessageBox(RDBG_TITLE, 'Debug command is empty. Perhaps active project is not set in workspace tree?')
                    return False                

                orig_cwd = os.getcwd()
                os.chdir(debug_cwd)
                executable_exists = os.path.isfile(debug_cmd)
                os.chdir(orig_cwd)
                if not executable_exists:
                    Editor.ShowMessageBox(RDBG_TITLE, 'Debugger executable does not exist: "{}" (cwd: "{}")'.format(debug_cmd, debug_cwd))
                    return False

                args = gOptions.executable + ' --servername "' + self.name + '" "' + debug_cmd + '"' + (' ' if debug_args!='' else '') + debug_args

            self.process = subprocess.Popen(args, cwd=debug_cwd)
            time.sleep(0.1)

            assert self.cmd_pipe == None
            name = RDBG_PREFIX + self.name
            
            # for the first pipe:
            # we have to keep trying for some time, because depending on the machine, it might take a while until remedybg creates pipes
            pipe_success:bool = False
            wait_time:float = 0.1
            for retry in range(0, 6):
                try:
                    self.cmd_pipe = win32file.CreateFile(name, win32file.GENERIC_READ|win32file.GENERIC_WRITE, 0, None, win32file.OPEN_EXISTING, 0, None)
                except pywintypes.error:
                    print("RDBG: Retrying debugger connection (%d tries) ..." % (retry+1))
                    time.sleep(wait_time)
                    wait_time = wait_time*2.0
                    continue
                except Exception as e:
                    Editor.ShowMessageBox(RDBG_TITLE, 'Pipe error:' +  str(e))
                    return False
                pipe_success = True
                break

            if not pipe_success:
                Editor.ShowMessageBox(RDBG_TITLE, 'Named pipe could not be opened to remedybg. Make sure remedybg version is above 0.3.8')
                return False
            
            win32pipe.SetNamedPipeHandleState(self.cmd_pipe, win32pipe.PIPE_READMODE_MESSAGE, None, None)

            assert self.event_pipe == None
            name = name + '-events'
            self.cwd_dir = os.path.abspath(debug_cwd)
            self.event_pipe = win32file.CreateFile(name, win32file.GENERIC_READ|256, 0, None, win32file.OPEN_EXISTING, 0, None)
            win32pipe.SetNamedPipeHandleState(self.event_pipe, win32pipe.PIPE_READMODE_MESSAGE, None, None)

            self.save_session_ref()
            if session_filepath:
                print("RDBG: Connection established. Session:", session_filepath)
                self.rdbg_current_session_filepath = session_filepath
                self.sync_breakpoints(two_way=True)
            else:
                print("RDBG: Connection established")
                self.sync_breakpoints(two_way=False)
        except FileNotFoundError as not_found:
            Editor.ShowMessageBox(RDBG_TITLE, str(not_found) + ': ' + gOptions.executable)
            return False
        except pywintypes.error as connection_error:
            Editor.ShowMessageBox(RDBG_TITLE, str(connection_error))
            return False
        except OSError as os_error:
            Editor.ShowMessageBox(RDBG_TITLE, str(os_error))
            return False
        
        return True

    def close(self, ignore_send_command:bool = False):
        if not ignore_send_command and self.process and self.cmd_pipe and self.rdbg_current_session_filepath:
            self.send_command(RDBG_Command.SAVE_SESSION)
            self.rdbg_current_session_filepath = None

        exit_sent:bool = False
        if not ignore_send_command and self.process is not None and self.cmd_pipe:
            exit_sent = self.send_command(RDBG_Command.COMMAND_EXIT_DEBUGGER) == 1

        if self.cmd_pipe:
            win32file.CloseHandle(self.cmd_pipe)
            self.cmd_pipe = None

        if self.event_pipe is not None:
            win32file.CloseHandle(self.event_pipe)
            self.event_pipe = None

        if self.process is not None:
            # Never block the editor's main thread indefinitely: only wait if RemedyBG was asked to exit, and with a timeout
            if exit_sent:
                try:
                    self.process.wait(timeout=5.0)
                    print('RDBG: RemedyBG quit with code: %i' % (self.process.returncode))
                except subprocess.TimeoutExpired:
                    print('RDBG: RemedyBG did not exit in time, leaving it running')
            else:
                print('RDBG: Disconnected from RemedyBG, process is left running')
            self.process = None

        Editor.ClearStatusBarColour()
        Editor.ClearDebuggerStepLine()
        Editor.OnDebuggerStopped()

        self.target_state:RDBG_TargetState = RDBG_TargetState.NONE
        self.first_start = True
        print("RDBG: Connection closed")

    def unbind_session_file(self):
        projname:str = self.active_project
        session_exists:bool = False
        for session_ref in self.session_refs:
            if session_ref['name'] == projname:
                print('RDBG: Unbinding session file from the current config:', session_ref['session_filepath'])
                session_ref['session_filepath'] = ''
                self.save_session_ref()
                return True
        return False

    def run(self):
        global gOptions
        if self.cmd_pipe is not None:
            state:RDBG_TargetState = self.send_command(RDBG_Command.GET_TARGET_STATE)
            if state == RDBG_TargetState.NONE:
                r = self.send_command(RDBG_Command.START_DEBUGGING)
                # For some reason, the first batch of events (TARGET_STARTED) isn't received after running the executable for the first time
                # We have to check it again and set the proper states
                if r and self.first_start:
                    self.first_start = False
                    self.run()
            elif state == RDBG_TargetState.SUSPENDED:
                self.send_command(RDBG_Command.CONTINUE_EXECUTION)
            elif state == RDBG_TargetState.EXECUTING:
                if self.target_state != RDBG_TargetState.EXECUTING:
                    self.on_target_started()
            if gOptions.output_debug_text:
                Editor.ShowOutput()

    def stop(self):
        if self.cmd_pipe is not None:
            state:RDBG_TargetState = gSession.send_command(RDBG_Command.GET_TARGET_STATE)
            if state == RDBG_TargetState.SUSPENDED or state == RDBG_TargetState.EXECUTING:
                gSession.send_command(RDBG_Command.STOP_DEBUGGING)

    def next_breakpoint_ignored(self):
        if self.ignore_next_remove_breakpoint:
            self.ignore_next_remove_breakpoint = False
            return True
        return False

    def update_active_project(self)->bool:
        active_project:str = Editor.GetActiveProject() + ';' + Editor.GetBuildConfig() + ';' + Editor.GetBuildPlatform()
        if active_project != self.active_project:
            self.active_project = active_project
            return True
        return False
    
    def on_target_started(self):
        print('RDBG: Debugging started')
        Editor.OnDebuggerStarted()
        Editor.SetStatusBarColour((34, 66, 83))
        self.target_state = RDBG_TargetState.EXECUTING

        if gOptions.start_debug_command and gOptions.start_debug_command != '':
            print('RDBG: Execute:', gOptions.start_debug_command)
            cmds = gOptions.start_debug_command.split(';')
            for cmd in cmds:
                cmd = cmd.strip()
                if cmd != '':
                    Editor.ExecuteCommand(cmd)

    def update(self)->bool:
        global gOptions
        global gProcessCache

        tm:float = time.time()
 
        # do regular checks (every 3 secs)
        if tm - self.last_poll_time >= 3.0:
            self.last_poll_time = tm

            if self.process is None:
                return False
            
            # Check if the user closed the RemedyBG manually
            if self.process is not None and self.process.poll() is not None:
                print('RDBG: RemedyBG quit with code: %i' % (self.process.poll()))
                self.process = None
                self.close()
                return False
            
            # Check if the active config/project has changed
            if self.update_active_project():
                if gOptions.keep_session:
                    gProcessCache[self.name] = self.process
                    self.process = None
                else:
                    print('RDBG: Active project changed. Closing session...')
                self.close()
                return False
            
            self.check_session_for_config()
            
        # Read events from event_pipe
        if self.process is None or self.event_pipe is None:
            return True
        
        try:
            while True:
                buffer, nbytes, result = win32pipe.PeekNamedPipe(self.event_pipe, 0)
                if nbytes == 0: break

                hr, data = win32file.ReadFile(self.event_pipe, nbytes, None)
                event_buffer = io.BytesIO(data)
                event_type = int.from_bytes(event_buffer.read(2), 'little')
                if event_type == RDBG_EventType.OUTPUT_DEBUG_STRING and gOptions.output_debug_text:
                    text = event_buffer.read(int.from_bytes(event_buffer.read(2), 'little')).decode('utf-8')
                    text = text.strip()
                    if text != '':
                        print('RDBG:', text)
                elif event_type == RDBG_EventType.KIND_BREAKPOINT_RESOLVED:
                    bp_id = int.from_bytes(event_buffer.read(4), 'little')
                    if bp_id in self.breakpoints_rdbg:
                        filename, new_line = self.get_breakpoint(bp_id)
                        id_10x, filename_old, line = self.breakpoints_rdbg[bp_id]

                        if filename != '':
                            self.breakpoints_rdbg[bp_id] = (id_10x, filename_old, new_line)
                            Editor.UpdateBreakpoint(id_10x, new_line)
                        else:
                            self.breakpoints_rdbg.pop(bp_id)
                            self.breakpoints.pop(id_10x)
                            self.ignore_next_remove_breakpoint = True
                            Editor.RemoveBreakpointById(id_10x)
                elif event_type == RDBG_EventType.BREAKPOINT_ADDED:
                    bp_id = int.from_bytes(event_buffer.read(4), 'little')
                    if bp_id not in self.breakpoints_rdbg:
                        filename, line = self.get_breakpoint(bp_id)
                        if filename != '':
                            filename = filename.replace('\\', '/')
                            id_10x:int = Editor.AddBreakpoint(filename, line)
                            self.breakpoints_rdbg[bp_id] = (id_10x, filename, line)
                            self.breakpoints[id_10x] = bp_id
                elif event_type == RDBG_EventType.BREAKPOINT_REMOVED:
                    bp_id = int.from_bytes(event_buffer.read(4), 'little')
                    if bp_id in self.breakpoints_rdbg:
                        id_10x, filename, line = self.breakpoints_rdbg[bp_id]
                        if id_10x in self.breakpoints:
                            self.breakpoints.pop(id_10x)
                        self.breakpoints_rdbg.pop(bp_id)
                        self.ignore_next_remove_breakpoint = True
                        Editor.RemoveBreakpointById(id_10x)
                elif event_type == RDBG_EventType.SOURCE_LOCATION_CHANGED:
                    filename:str = event_buffer.read(int.from_bytes(event_buffer.read(2), 'little')).decode('utf-8')
                    line:int = int.from_bytes(event_buffer.read(4), 'little')
                    reason:RDBG_SourceLocChangedReason = int.from_bytes(event_buffer.read(2), 'little')

                    if reason != RDBG_SourceLocChangedReason.DRIVER:
                        filename_win = filename
                        filename = filename.replace('\\', '/')
                        if reason == RDBG_SourceLocChangedReason.BREAKPOINT_HIT or \
                            reason == RDBG_SourceLocChangedReason.EXCEPTION_HIT or \
                            reason == RDBG_SourceLocChangedReason.STEP_OVER or \
                            reason == RDBG_SourceLocChangedReason.STEP_IN or  \
                            reason == RDBG_SourceLocChangedReason.STEP_OUT or \
                            reason == RDBG_SourceLocChangedReason.NON_USER_BREAKPOINT or \
                            reason == RDBG_SourceLocChangedReason.DEBUG_BREAK:
                            
                            Editor.SetDebuggerStepLine(filename_win, line-1) # convert to index-based
                            
                            if reason != RDBG_SourceLocChangedReason.EXCEPTION_HIT: Editor.SetStatusBarColour((202, 131, 0))
                            else: Editor.SetStatusBarColour((145, 18, 18))
                            
                            self.target_state = RDBG_TargetState.SUSPENDED
                            Editor.OnDebuggerPaused()

                            # Bring to foreground only if we are not stepping
                            if gOptions.bring_to_foreground_on_suspend and \
                                (reason != RDBG_SourceLocChangedReason.STEP_OVER and \
                                    reason != RDBG_SourceLocChangedReason.STEP_IN and \
                                    reason != RDBG_SourceLocChangedReason.STEP_OUT):
                                Editor.SetForegroundWindow()
                                self.send_command(RDBG_Command.BRING_DEBUGGER_TO_FOREGROUND)
                        elif filename:
                            Editor.OpenFile(filename)
                            Editor.SetCursorPos((0, line-1)) # convert to index-based
                elif event_type == RDBG_EventType.EXTERNAL_TEXT_EDITOR_LAUNCHED:
                    filename:str = event_buffer.read(int.from_bytes(event_buffer.read(2), 'little')).decode('utf-8')
                    line:int = int.from_bytes(event_buffer.read(4), 'little')
                    filename = filename.replace('\\', '/')
                    Editor.OpenFile(filename)
                    Editor.SetCursorPos((0, line-1)) # convert to index-based
                elif event_type == RDBG_EventType.BREAKPOINT_MODIFIED:
                    # used for enabling/disabling breakpoints, we don't have that now
                    pass
                elif event_type == RDBG_EventType.EXIT_PROCESS:
                    exit_code:int = int.from_bytes(event_buffer.read(4), 'little')
                    print('RDBG: Debugging terminated with exit code:', exit_code)
                    self.target_state = RDBG_TargetState.NONE
                    Editor.OnDebuggerStopped()
                    Editor.ClearStatusBarColour()
                    Editor.ClearDebuggerStepLine()

                    if gOptions.stop_debug_command and gOptions.stop_debug_command != '':
                        print('RDBG: Execute:', gOptions.stop_debug_command)
                        cmds = gOptions.stop_debug_command.split(';')
                        for cmd in cmds:
                            cmd = cmd.strip()
                            if cmd != '':
                                Editor.ExecuteCommand(cmd)

                elif event_type == RDBG_EventType.TARGET_STARTED:
                    if self.target_state != RDBG_TargetState.EXECUTING:
                        self.on_target_started()
                elif event_type == RDBG_EventType.TARGET_CONTINUED:
                    Editor.ClearDebuggerStepLine()
                    Editor.SetStatusBarColour((34, 66, 83))
                    self.target_state = RDBG_TargetState.EXECUTING
                    Editor.OnDebuggerResumed()

        except win32api.error as pipe_error:
            print('RDBG:', pipe_error)
            self.close()
            return False
            
        return True

def RDBG_StartDebugging(run_after_open = True):
    global gSession
    global gOptions
    global gProcessCache

    if gSession is not None and gSession.update_active_project():
        if gOptions.keep_session:
            gProcessCache[gSession.name] = gSession.process
            gSession.process = None
        else:
            print('RDBG: Project config/platform changed. Restarting RemedyBG ...')

        gSession.close()
        gSession = None

    if gSession is None:
        if Editor.GetWorkspaceFilename() == '':
            Editor.ShowMessageBox(RDBG_TITLE, 'No Workspace is opened for debugging')
            return

        print('RDBG: Workspace: ' + Editor.GetWorkspaceFilename())

        gSession = RDBG_Session()
        if not (gSession.open_existing() or gSession.open()):
            gSession = None
            return

    if run_after_open:
        gSession.run()
    
def RDBG_StopDebugging():
    global gSession
    if gSession is not None:
        gSession.stop()        

def RDBG_Reset():
    global gSession
    
    Editor.ClearStatusBarColour()
    Editor.ClearDebuggerStepLine()

    if gSession is not None:
        gSession.stop()
        gSession.close()
        gSession = None

def RDBG_RestartDebugging():
    global gSession
    if gSession is not None:
        gSession.send_command(RDBG_Command.RESTART_DEBUGGING)	
    else:
        RDBG_StartDebugging()	

def RDBG_RunToCursor():
    global gSession
    if gSession is not None:
        filename:str = Editor.GetCurrentFilename()
        if filename != '':
            gSession.send_command(RDBG_Command.RUN_TO_FILE_AT_LINE, filename=filename, line=Editor.GetCursorPos()[1]+1) # RemedyBG lines are 1-based

def RDBG_GoToCursor():
    global gSession
    if gSession is not None:
        filename:str = Editor.GetCurrentFilename()
        if filename != '':
            gSession.send_command(RDBG_Command.GOTO_FILE_AT_LINE, filename=filename, line=Editor.GetCursorPos()[1]+1) # RemedyBG lines are 1-based

# Stepping without a session opens the debugger first. Opening can fail, so check gSession again instead of retrying.
def RDBG_StepInto():
    global gSession
    if gSession is None:
        RDBG_StartDebugging(run_after_open=False)
    if gSession is not None:
        gSession.send_command(RDBG_Command.STEP_INTO_BY_LINE)

def RDBG_StepOver():
    global gSession
    if gSession is None:
        RDBG_StartDebugging(run_after_open=False)
    if gSession is not None:
        gSession.send_command(RDBG_Command.STEP_OVER_BY_LINE)

def RDBG_StepOut():
    global gSession
    if gSession is not None:
        gSession.send_command(RDBG_Command.STEP_OUT)
    else:
        # Nothing to step out of before the program runs, so start it and step into it instead
        RDBG_StepInto()

def RDBG_Break():
    global gSession
    if gSession is not None:
        gSession.send_command(RDBG_Command.BREAK_EXECUTION)

# Returns the identifier (letters, digits, underscore) under the cursor, or '' if there is none.
# If the cursor sits right after a word (e.g. at its end), that word is used.
def _RDBG_GetWordAtCursor()->str:
    line:str = Editor.GetCurrentLine()
    x:int = Editor.GetCursorPos()[0]
    is_word_char = lambda c: c.isalnum() or c == '_'
    if x >= len(line) or not is_word_char(line[x]):
        if x > 0 and x - 1 < len(line) and is_word_char(line[x - 1]):
            x -= 1
        else:
            return ''
    start:int = x
    while start > 0 and is_word_char(line[start - 1]):
        start -= 1
    end:int = x
    while end < len(line) and is_word_char(line[end]):
        end += 1
    return line[start:end]

def RDBG_AddSelectionToWatch():
    global gSession
    if gSession is not None:
        expr:str = Editor.GetSelection().strip()
        if expr == '':
            expr = _RDBG_GetWordAtCursor()
        if expr != '':
            if gSession.send_command(RDBG_Command.ADD_WATCH, expr=expr):
                Editor.SetStatusBarText('RDBG: Added watch "%s"' % expr)
            else:
                Editor.SetStatusBarText('RDBG: Failed to add watch "%s"' % expr)

def RDBG_OpenDebugger():
    RDBG_StartDebugging(run_after_open=False)

def RDBG_UnbindSession():
    global gSession
    if gSession is not None:
        if gSession.unbind_session_file():
            gSession.close()
            gSession = None
        
def _RDBG_WorkspaceOpened():
    global gSession
    if gSession is not None:
        print('RDBG: Closing previous debug session "%s".' % (gSession.name))
        gSession.close()
        gSession = None

def _RDBG_AddBreakpoint(id, filename, line):
    global gSession
    if gSession is not None:
        gSession.send_command(RDBG_Command.ADD_BREAKPOINT_AT_FILENAME_LINE, id=id, filename=filename, line=line)
        gSession.send_command(RDBG_Command.GOTO_FILE_AT_LINE, filename=filename, line=line)

def _RDBG_RemoveBreakpoint(id, filename, line):
    global gSession
    if gSession is not None and not gSession.next_breakpoint_ignored():
        gSession.send_command(RDBG_Command.DELETE_BREAKPOINT, id=id, filename=filename, line=line)

def _RDBG_UpdateBreakpoint(id, filename, line):
    global gSession
    if gSession is not None:
        gSession.send_command(RDBG_Command.UPDATE_BREAKPOINT_LINE, id=id, line=line)

def _RDBG_Update():
    global gSession

    if gSession is not None:
        if not gSession.update():
            gSession = None

def _RDBG_SettingsChanged():
    global gOptions
    gOptions = RDBG_Options()

def _RDBG_StartDebugging()->bool:
    if gOptions.hook_calls:
        RDBG_StartDebugging()
        return True
    else:
        return False

def _RDBG_StopDebugging()->bool:
    if gOptions.hook_calls:
        RDBG_StopDebugging()
        return True
    else:
        return False

def _RDBG_RestartDebugging()->bool:
    if gOptions.hook_calls:
        RDBG_RestartDebugging()
        return True
    else:
        return False

def _RDBG_ProjectBuild(filename:str)->bool:
    if gOptions.stop_debug_on_build and gSession is not None:
        gSession.stop()        
    return False

def _RDBG_StepOverHit():
    if gOptions.hook_calls:
        RDBG_StepOver()

def _RDBG_StepIntoHit():
    if gOptions.hook_calls:
        RDBG_StepInto()

def _RDBG_StepOutHit():
    if gOptions.hook_calls:
        RDBG_StepOut()

def _RDBG_DebugCommandLineChanged():
    if gSession is not None:
        config_id:int = gSession.send_command(RDBG_Command.GET_ACTIVE_SESSION_CONFIG)
        configs = gSession.send_command(RDBG_Command.GET_SESSION_CONFIGS)
        if not config_id or not isinstance(configs, list):
            return
        for config in configs:
            if config['id'] == config_id:
                config['command'] = os.path.abspath(Editor.GetDebugCommand())
                config['command_args'] = Editor.GetDebugCommandArgs()
                config['working_dir'] = gSession.cwd_dir
                gSession.send_command(RDBG_Command.MODIFY_SESSION_CONFIG, 
                                      config_id=config_id,
                                      command = config['command'],
                                      command_args = config['command_args'],
                                      working_dir = config['working_dir'],
                                      env_vars = config['env_vars'],
                                      inherit_environment_vars_from_parent = config['inherit_environment_vars_from_parent'],
                                      break_at_nominal_entry_point = config['break_at_nominal_entry_point'],
                                      display_name = config['display_name'])
                break
    
def _RDBG_OpenCurrentFileInDebugger(filename, line)->bool:
    if gOptions.hook_calls:
        if gSession is None:
            RDBG_StartDebugging(run_after_open=False)
        if gSession is not None:
            gSession.send_command(RDBG_Command.GOTO_FILE_AT_LINE, filename=filename, line=line[1]+1)
        return True
    else:
        return False

def _RDBG_CheckVersion(version, min_version):
    version_split = version.split('.')
    min_version_split = min_version.split('.')

    major_min = int(min_version_split[0])
    minor_min = int(min_version_split[1])
    patch_min = int(min_version_split[2])

    major = int(version_split[0])
    minor = int(version_split[1])
    patch = int(version_split[2])

    if major < major_min:
        return False
    elif major > major_min:
        return True

    if minor < minor_min:
        return False
    elif minor > minor_min:
        return True

    if (patch < patch_min):
        return False
    else:
        return True
        

def InitialiseRemedy():
    global gOptions
    gOptions = RDBG_Options()

    if not _RDBG_CheckVersion(Editor.GetVersion(), RDBG_MIN_10x_VERSION):
        Editor.ShowMessageBox(RDBG_TITLE, "This version of RemedyBG plugin doesn't meet the minimum version requirement for 10x (v{} < v{})".format(Editor.GetVersion(), RDBG_MIN_10x_VERSION))

    Editor.AddBreakpointAddedFunction(_RDBG_AddBreakpoint)
    Editor.AddBreakpointRemovedFunction(_RDBG_RemoveBreakpoint)
    Editor.AddBreakpointUpdatedFunction(_RDBG_UpdateBreakpoint)

    Editor.AddOnWorkspaceOpenedFunction(_RDBG_WorkspaceOpened)
    Editor.AddUpdateFunction(_RDBG_Update)
    Editor.AddOnSettingsChangedFunction(_RDBG_SettingsChanged)

    Editor.AddStartDebuggingFunction(_RDBG_StartDebugging)
    Editor.AddStopDebuggingFunction(_RDBG_StopDebugging)
    Editor.AddRestartDebuggingFunction(_RDBG_RestartDebugging)

    Editor.AddProjectBuildFunction(_RDBG_ProjectBuild)

    Editor.AddDebugStepOverFunction(_RDBG_StepOverHit)
    Editor.AddDebugStepIntoFunction(_RDBG_StepIntoHit)
    Editor.AddDebugStepOutFunction(_RDBG_StepOutHit)

    Editor.AddDebugCommandLineChangedFunction(_RDBG_DebugCommandLineChanged)
    Editor.AddOpenCurrentFileInDebuggerFunction(_RDBG_OpenCurrentFileInDebugger)

gSession:RDBG_Session = None
gOptions:RDBG_Options = None
gOptionsOverride:bool = False
gProcessCache = {} # key = self.name, value = subprocess.Popen. Only populate this with KeepSessionOnActiveChange setting

Editor.CallOnMainThread(InitialiseRemedy)

