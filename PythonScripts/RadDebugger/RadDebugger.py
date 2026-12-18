# MIT License
#
# Copyright (c) 2026 Epic Games, Inc.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#------------------------------------------------------------------------

# This script allows 10x to launch the workspace debug command under RAD Debugger instead of Visual Studio.
# StartDebugging (F5) runs: raddbg --ipc_port:<port> <DebugCommand> <DebugCommandArgs>,
# sends the 10x breakpoints over IPC, then runs the target.
# While that raddbg session is alive, 10x breakpoint adds/removes/moves are mirrored to it,
# and OpenCurrentFileInDebugger shows the current file and line in raddbg.
# When raddbg stops (breakpoint, step, exception), 10x opens the file and shows the debugger step line there.
# StopDebugging (Shift F5) kills the debugged processes, or detaches from processes that were attached to.
# The RadDebuggerAttach command (command panel) attaches raddbg to a running process: give it a pid,
# a process name filter, or nothing to pick from 10x's Attach To Process panel.
# At each stop, 10x's Callstack panel is filled in. Selecting a frame in it selects it in raddbg.
# The Locals panel shows the locals, and 10x's own Watch panel and hover box ask the script for
# values, evaluated in the selected frame.
# 10x 1.1.20+: arrays expand in the Watch and Locals panels, one level. raddbg's IPC eval renders structs positionally,
# without member names, so they don't expand.
# 10x's Debug menu reopens the panels.
# Builds using virtual paths in their PDBs (eg: Unreal Build Accelerator's VFS using Z:/UEVFS/Root/...): breakpoints only bind once
# raddbg maps Z:/UEVFS/Root -> <UE root> and Z:/UEVFS/<Project> -> <project folder>. For an Unreal workspace the script starts raddbg
# with a project file that has those maps (RadDebuggerVfsPathMaps). Other maps go in raddbg's File Path Map (F1). 10x opens the mapped files.
# RAD Debugger > Enabled (or RadDebuggerEnabled = False) goes back to the Visual Studio debugger.
# Needs 10x 1.1.9 or newer.
#------------------------------------------------------------------------
import N10X
import ctypes
import ctypes.wintypes
import os
import queue
import re
import shutil
import socket
import subprocess
import threading
import time
import json
import urllib.request
import zlib

RadDebuggerEnabled = True
RadDebuggerExe = r""	# optional: path to raddbg.exe. Otherwise %RADDBG_PATH%, raddbg.exe on PATH, or the downloaded copy
RadDebuggerFirstPort = 7423
RadDebuggerReleaseUrl = "https://api.github.com/repos/EpicGames/raddebugger/releases/latest"
RadDebuggerDownloadDir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "10x-raddbg")
RadDebuggerShowViews = True	# open 10x's debug panels when a session starts (10x closes them when it stops)
RadDebuggerFocusOnStop = False	# let raddbg bring its window to the front when the target stops
RadDebuggerFocusOnBreak = True	# bring 10x to the front (or flash its taskbar button) when the target stops by itself, not from a step
RadDebuggerPausedStatusBarColour = (230, 145, 85)	# status bar while the target is paused, None to keep the debugging colour
RadDebuggerRunningPollInterval = 0.25	# seconds between polls of raddbg's state while the target runs: how long a breakpoint hit can take to show
RadDebuggerPausedPollInterval = 1.0	# seconds between polls of raddbg's state while paused, and of its breakpoints (steps and continues from 10x poll fast regardless)
RadDebuggerMaxChildren = 256	# 10x 1.1.20+: array elements listed when an array is expanded in the Watch or Locals panel
RadDebuggerVfsPathMaps = True	# Unreal Engine: start raddbg with a project file that maps UBA's virtual paths (RadDebuggerVfsRoot/Root, /<Project>) to the local folders
RadDebuggerVfsRoot = "Z:/UEVFS"	# where Unreal Build Accelerator's virtual file system puts the UE root and the projects in the PDBs
RadDebuggerEnabledFile = os.path.join(RadDebuggerDownloadDir, "Enabled.txt")	# the RAD Debugger > Enabled menu toggle, overrides RadDebuggerEnabled once used

# 10x 1.1.9 added the Locals panel, and a Watch panel that evaluates its own expressions through a callback
_RadDebuggerTenxSupported = hasattr(N10X.Editor, "AddEvaluateDebugExpressionFunction")
# 10x 1.1.20 added expansion: SetEvaluatedDebugExpressionValue takes a has_children flag, and children are asked for by path
_RadDebuggerTenxChildren = hasattr(N10X.Editor, "AddEvaluateDebugExpressionChildrenFunction")

#------------------------------------------------------------------------
def _RadDebuggerFindExe():
	for path in (RadDebuggerExe, os.environ.get("RADDBG_PATH"), shutil.which("raddbg.exe"), os.path.join(RadDebuggerDownloadDir, "raddbg.exe")):
		if path and os.path.isfile(path):
			return path
	return None

def _RadDebuggerDownload(only_if_newer):
	# downloads raddbg.exe from the latest GitHub release into RadDebuggerDownloadDir, returns a status message
	headers = {"User-Agent": "10x-raddbg", "Accept": "application/vnd.github+json"}
	with urllib.request.urlopen(urllib.request.Request(RadDebuggerReleaseUrl, headers=headers), timeout=30) as response:
		release = json.load(response)
	tag = release["tag_name"]
	version_file = os.path.join(RadDebuggerDownloadDir, "version.txt")
	exe = os.path.join(RadDebuggerDownloadDir, "raddbg.exe")
	if only_if_newer and os.path.isfile(exe) and os.path.isfile(version_file) and open(version_file).read().strip() == tag:
		return "raddbg %s is up to date" % tag
	asset = next((a for a in release["assets"] if a["name"].lower() == "raddbg.exe"), None)
	if asset is None:
		raise RuntimeError("release %s has no raddbg.exe" % tag)
	os.makedirs(RadDebuggerDownloadDir, exist_ok=True)
	temp = exe + ".download"
	with urllib.request.urlopen(urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": "10x-raddbg"}), timeout=300) as response, open(temp, "wb") as f:
		shutil.copyfileobj(response, f)
	try:
		os.replace(temp, exe)
	except PermissionError:
		os.remove(temp)
		raise RuntimeError("raddbg.exe is in use: close raddbg and try again")
	open(version_file, "w").write(tag)
	return "downloaded raddbg %s to %s" % (tag, exe)

def _RadDebuggerDownloadInBackground(only_if_newer, then=None):
	if getattr(N10X, "_RadDebuggerDownloading", False):
		print("RadDebugger: raddbg download already in progress")
		return
	N10X._RadDebuggerDownloading = True
	def Download():
		try:
			_RadDebuggerLog(_RadDebuggerDownload(only_if_newer))
			if then is not None:
				_RadDebuggerRunOnMainThread(then)
		except Exception as e:
			_RadDebuggerLog("raddbg download failed: %s" % e)
		finally:
			N10X._RadDebuggerDownloading = False
	threading.Thread(target=Download, daemon=True).start()

#------------------------------------------------------------------------
class _RadDebuggerSession:
	# class-level defaults also cover sessions created before a script reload added these
	Attached = False
	Frames = ()			# [function, address, filename, line] per frame of that thread, inline frames included
	FrameUnwinds = ()	# (unwind_count, inline_depth) per frame, how raddbg selects it
	Frame = 0			# selected frame: watches and hovers evaluate there
	SelectedFrame = 0	# frame selected in 10x, set on the main thread before raddbg selects it (Frame)
	LocalNames = ()		# locals of frame 0, raddbg only names those
	Evaluated = None	# (stop_count, frame, expression) -> (value, type) sent to 10x, None while it's evaluated
	StopShown = True	# False while the last stop's line isn't known yet (symbols still loading)
	FastPollUntil = 0	# time.time() until which the worker polls raddbg every 10 ms instead of 250 ms
	BreakpointsPolled = 0
	LastPoll = 0
	StepSent = 0		# time.time() a step was sent at, 0 once its stop (or the running target) was seen
	LastStop = 0
	FramesStopCount = None	# stop_count Frames were read at
	ViewsQueue = None	# call stack, watch, hover and frame selection jobs, on their own thread so stepping never waits on them
	ViewsLock = threading.Lock()
	PathMaps = ()		# raddbg's file path maps (source, dest), read when a path from the debug info isn't on disk
	PathMapsStopCount = None	# stop_count PathMaps were last read at, so a stop reads them at most once
	PathMapHinted = False
	VfsRoots = None		# Virtual File System root name -> local folder, from the workspace when the session started: the worker threads can't ask 10x
	MapsChecked = None	# virtual folders (lower case) raddbg's file path maps were checked for, so a missing one is hinted once

	def __init__(self):
		self.Process = None
		self.Port = None
		self.BreakpointIds = {}		# 10x breakpoint id -> raddbg breakpoint id
		self.TenxBreakpoints = {}	# 10x breakpoint id -> (filename, line), only touched on the worker thread
		self.RaddbgBreakpoints = None	# location key -> (filename, line) at the last poll
		self.Queue = queue.Queue()	# IPC commands run in order on a worker thread so 10x doesn't stall
		self.StopCount = None		# raddbg stop_count of the last stop shown in 10x
		self.State = "starting"		# what 10x was told about the target: starting, running, paused or stopped

	def IsAlive(self):
		return self.Process is not None and self.Process.poll() is None

	def Ipc(self, *args, until=None, timeout=30):
		# one TCP connection per command, the reply comes back on it after raddbg's next frame. raddbg never
		# closes the connection, so the reply is complete once `until` shows up or IsReplyComplete says so
		command = " ".join(args)
		s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		# close with a reset: a graceful close wedges raddbg's listener and stalls the next command
		s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, bytes([1, 0, 0, 0, 0, 0, 0, 0]))
		try:
			s.settimeout(2)
			s.connect(("127.0.0.1", self.Port))
			s.sendall(command.encode("utf-8"))
			s.settimeout(0.005)
			data = b""
			start = time.time()
			end = start + timeout
			while self.IsAlive() and time.time() < end:
				try:
					chunk = s.recv(65536)
				except socket.timeout:
					# a reply in an unknown format: it's complete once the stream goes quiet
					if data and time.time() - received > 0.05:
						break
					continue
				if not chunk:
					break
				data += chunk
				received = time.time()
				if until and until in data:
					break
				if not until and _RadDebuggerIsReplyComplete(command, data):
					break
			# multi-line replies have a NUL at the start of each line
			return data.replace(b"\0", b"").decode("utf-8", "replace").strip()
		finally:
			s.close()

	def Post(self, fn):
		self.Queue.put(fn)

	def PostView(self, fn):
		with self.ViewsLock:
			if self.ViewsQueue is None:
				self.ViewsQueue = queue.Queue()
				threading.Thread(target=self.ViewsWorker, daemon=True).start()
		self.ViewsQueue.put(fn)

	def ViewsWorker(self):
		while self.IsAlive():
			try:
				fn = self.ViewsQueue.get(timeout=1)
			except queue.Empty:
				continue
			try:
				fn()
			except Exception as e:
				_RadDebuggerLog("IPC failed: %s" % e)
		self.ViewsQueue = None

	def Resume(self, command):
		# step, continue or run: poll quickly for a while so the next stop shows up in 10x right away
		try:
			self.Ipc(command)
		except Exception:
			self.StepSent = 0
			raise
		self.FastPollUntil = time.time() + 2

	def CanStep(self):
		# holding F10 repeats faster than raddbg steps: send the next step once the last one's stop was seen,
		# so steps don't pile up and every stop shows. A step raddbg ignored doesn't block for more than 2 seconds
		return self.State == "paused" and time.time() - self.StepSent > 2

	def Worker(self):
		while True:
			try:
				fn = self.Queue.get(timeout=0.01 if time.time() < self.FastPollUntil else self.PollInterval())
			except queue.Empty:
				fn = self.Poll if self.IsAlive() else None
			if fn is None:
				self.SetState("stopped")
				return
			try:
				fn()
			except Exception as e:
				_RadDebuggerLog("IPC failed: %s" % e)

	def PollInterval(self):
		# a breakpoint can hit any time while the target runs (or starts): poll more often then. While it's paused only
		# something done in the raddbg window changes the state, and each poll costs raddbg a frame
		return RadDebuggerRunningPollInterval if self.State in ("running", "starting") else RadDebuggerPausedPollInterval

	def Poll(self):
		# the worker waits PollInterval between polls, but a worker from before a script reload may not
		if not self.StepSent and time.time() > self.FastPollUntil and time.time() - self.LastPoll < self.PollInterval() - 0.005:
			return
		self.LastPoll = time.time()
		# raddbg runs one IPC message per frame, and a frame takes ~60 ms with a big program loaded: ask for the stop's
		# line along with the state, in one message. Only the head of the state reply is needed, the module list
		# after it can be huge. While the target runs there is no call stack to look up, and raddbg would show an
		# evaluation error in its status bar on every poll: ask for the state alone, a stop then gets its line below
		command = "state" if self.State == "running" else "line_from_vaddr (uint64)query:current_thread.call_stack[0].address ; state"
		reply = self.Ipc(command, until=b"\n modules:", timeout=5)
		lines, _, state = reply.partition("state:")
		fields = dict(re.findall(r"^ (running|stop_count|ip): (\S+)", state, re.M))
		if "running" not in fields:
			return
		has_threads = re.search(r"^ threads:\s*\{\s*\{", state, re.M) is not None
		if not has_threads:
			if self.State in ("running", "paused"):
				self.SetState("stopped")
		elif fields["running"] != "0":
			self.StepSent = 0
			self.SetState("running")
		else:
			if fields["stop_count"] != self.StopCount:
				self.StopCount = fields["stop_count"]
				self.FastPollUntil = 0
				self.Frame = 0
				self.SelectedFrame = 0
				self.Evaluated = {}
				self.LastStop = time.time()
				explanation = re.search(r'^\s*explanation:\s*"([^"]*)"', state, re.M)
				stepped = self.StepSent or (explanation is not None and "completed step" in explanation.group(1))
				if "file_path" not in lines and "ip" in fields:
					# a lookup that fails must not drop the stop: it is never handled again once StopCount is set
					try:
						lines = self.Ipc("line_from_vaddr", fields["ip"], timeout=5)
					except Exception as e:
						_RadDebuggerLog("IPC failed: %s" % e)
				file = re.search(r'file_path:\s*"([^"]*)"', lines)
				line = re.search(r"line_num:\s*(\d+)", lines)
				# a stop without line info (no symbols, e.g. a trap in a module without a PDB) has an empty file_path
				self.StopShown = bool(file and file.group(1) and line)
				if self.StopShown:
					location = (self.LocalPath(file.group(1)), int(line.group(1)))
					_RadDebuggerRunOnMainThread(lambda: _RadDebuggerShowStop(*location))
				if not stepped:
					_RadDebuggerRunOnMainThread(_RadDebuggerBringToFront)
				names = re.search(r"^ locals:\s*\{(.*?)^ \}", state, re.M | re.S)
				self.LocalNames = names.group(1).split() if names else []
				self.StepSent = 0
				stop_count = self.StopCount
				self.PostView(lambda: self.RefreshViews(stop_count))
			self.SetState("paused")

		# breakpoints change rarely: polling them every time would slow down the fast polls after a step
		if not self.StepSent and time.time() > self.FastPollUntil and time.time() - self.LastStop > 0.5 and time.time() - self.BreakpointsPolled > RadDebuggerPausedPollInterval:
			self.BreakpointsPolled = time.time()
			self.PollBreakpoints()

	def SetState(self, state):
		# keep 10x's debugger state (status bar, F5 = continue, F10/F11 = step) in line with raddbg's target
		old, self.State = self.State, state
		if state == old:
			return
		# the call stack and watches are only valid while paused: clear them when the target runs again or exits
		if state in ("running", "stopped") and old == "paused":
			self.Frames = []
			self.PublishCallstack()
			_RadDebuggerRunOnMainThread(lambda: _RadDebuggerSetLocals([]))
		def Notify():
			if old == "paused":
				N10X.Editor.ClearDebuggerStepLine()
			# the colour scheme has a single debugging colour: paused gets its own so it doesn't look like running
			if state == "paused" and RadDebuggerPausedStatusBarColour:
				N10X.Editor.SetStatusBarColour(RadDebuggerPausedStatusBarColour)
			else:
				N10X.Editor.ClearStatusBarColour()
			N10X.Editor.SetStatusBarText("" if state == "stopped" else "RAD Debugger: " + state)
			if state == "stopped":
				N10X.Editor.OnDebuggerStopped()
				return
			if old == "stopped":
				_RadDebuggerNotifyStarted()
			if state == "paused":
				N10X.Editor.OnDebuggerPaused()
			elif state == "running" and old == "paused":
				N10X.Editor.OnDebuggerResumed()
		_RadDebuggerRunOnMainThread(Notify)

	def Continue(self):
		# F5 while a session is open: continue a paused target, relaunch an exited one in the same raddbg
		if self.State == "paused":
			self.Resume("continue")
		elif self.State == "stopped":
			self.SetState("starting")
			self.Resume("run")

	def PollBreakpoints(self):
		# mirror breakpoints added or removed in raddbg since the last poll into 10x
		breakpoints = self.ReadRaddbgBreakpoints()
		if breakpoints is None:
			return
		if self.RaddbgBreakpoints is not None:
			tenx = {_RadDebuggerKey(filename, line): (filename, line) for filename, line in self.TenxBreakpoints.values()}
			for key in breakpoints.keys() - self.RaddbgBreakpoints.keys():
				if key not in tenx:
					filename, line = breakpoints[key]
					_RadDebuggerRunOnMainThread(lambda filename=filename, line=line: N10X.Editor.AddBreakpoint(filename, line))
			for key in self.RaddbgBreakpoints.keys() - breakpoints.keys():
				if key in tenx:
					filename, line = tenx[key]
					_RadDebuggerRunOnMainThread(lambda filename=filename, line=line: N10X.Editor.RemoveBreakpoint(filename, line))
		self.RaddbgBreakpoints = breakpoints

	def ReadRaddbgBreakpoints(self):
		# query:breakpoints is cut at ~512 characters, so read it an entry at a time, a batch per round trip
		breakpoints = {}
		batch = 16
		for first in range(0, 4096, batch):
			reply = self.Ipc("; ".join("eval query:breakpoints[%d]" % i for i in range(first, first + batch)), timeout=5)
			values = re.findall(r'^\s*value:\s*"(.*)"\s*$', reply, re.M)
			if len(values) != batch:
				return None
			for value in values:
				if not value:
					return breakpoints
				# {"", "", "E:/path/file.cpp:12:1", ...}: function and address breakpoints have no file:line
				match = re.search(r'\\"([^"\\]+):(\d+):\d+\\"', value)
				if match:
					filename, line = match.group(1), int(match.group(2))
					breakpoints[_RadDebuggerKey(filename, line)] = (filename, line)
		return breakpoints

	def AddBreakpoint(self, id, filename, line):
		self.TenxBreakpoints[id] = (filename, line)
		# breakpoint lines are 1-based in both 10x and raddbg (unlike 10x cursor positions)
		key = _RadDebuggerKey(filename, line)
		if self.RaddbgBreakpoints is not None and key in self.RaddbgBreakpoints:
			return	# raddbg has it already, e.g. it came from raddbg
		location = "%s:%d" % (filename.replace("\\", "/"), line)
		raddbg_id = self.Ipc("add_breakpoint", location)
		if raddbg_id.startswith("$"):
			self.BreakpointIds[id] = raddbg_id
		if self.RaddbgBreakpoints is not None:
			self.RaddbgBreakpoints[key] = (location.rsplit(":", 1)[0], line)
		try:
			self.HintPathMap(filename)
		except Exception:
			pass	# only a hint

	def HintPathMap(self, filename):
		# a breakpoint in a file of a VFS root (the UE root or a project) never binds without raddbg's file path map for
		# that root, so the hint LocalPath gives at a stop there never comes. A raddbg started by an older version of
		# the script, or one whose project file couldn't be written, doesn't have the maps: say which one to add, once
		source, local = _RadDebuggerVfsMapForFile(filename, self.VfsRoots or {})
		if source is None:
			return
		if self.MapsChecked is None:
			self.MapsChecked = set()
		if source.lower() in self.MapsChecked:
			return
		self.MapsChecked.add(source.lower())
		self.PathMaps = self.ReadPathMaps()
		if not any(_RadDebuggerSamePath(map_source, source) for map_source, _ in self.PathMaps):
			_RadDebuggerLog("raddbg has no file path map for %s. If this build uses UBA's virtual file system, breakpoints in %s won't bind: add %s -> %s in raddbg's File Path Map (F1 > File Path Map)" % (source, local, source, local))

	def RemoveBreakpoint(self, id):
		raddbg_id = self.BreakpointIds.pop(id, None)
		removed = self.TenxBreakpoints.pop(id, None)
		if removed is None:
			return
		filename, line = removed
		key = _RadDebuggerKey(filename, line)
		if self.RaddbgBreakpoints is not None:
			if key not in self.RaddbgBreakpoints:
				return	# raddbg doesn't have it any more, e.g. it was removed there
			del self.RaddbgBreakpoints[key]
		if raddbg_id:
			self.Ipc("remove_breakpoint", raddbg_id)
		else:
			# breakpoints that came from raddbg have no id here
			self.Ipc("toggle_breakpoint", "%s:%d" % (filename.replace("\\", "/"), line))

	def Eval(self, expressions):
		# (value, type, error) per expression. raddbg reads target memory asynchronously, so a first answer can
		# be stale (a pointer reads 0): evaluate again until two rounds agree
		results = None
		for attempt in range(4):
			new_results = self.EvalOnce(expressions)
			if new_results == results:
				break
			results = new_results
			time.sleep(0.02)
		return results

	def EvalOnce(self, expressions):
		def Unescape(match):
			return match.group(1).replace('\\"', '"').replace("\\\\", "\\") if match else ""
		results = []
		first = 0
		while first < len(expressions):
			# raddbg reads a message with a single 4 KB recv
			batch = []
			while first + len(batch) < len(expressions) and len(batch) < 32 and sum(len(e) + 8 for e in batch) < 3000:
				batch.append(expressions[first + len(batch)])
			first += len(batch)
			reply = self.Ipc(" ; ".join("eval " + e for e in batch), timeout=10)
			blocks = re.split(r"^eval:\s*$", reply, flags=re.M)[1:]
			for i in range(len(batch)):
				block = blocks[i] if i < len(blocks) else ""
				error = Unescape(re.search(r'^\s*msgs:\s*"(.*)"\s*$', block, re.M)) if block else "no reply"
				results.append((Unescape(re.search(r'^\s*value:\s*"(.*)"\s*$', block, re.M)), Unescape(re.search(r'^\s*type:\s*"(.*)"\s*$', block, re.M)), error))
		return results

	def IsCurrentStop(self, stop_count):
		# a step on its way makes the stop stale too
		return stop_count == self.StopCount and self.State == "paused" and not self.StepSent

	def RefreshViews(self, stop_count):
		# a newer stop makes this one's views useless: give up on them, that stop refreshes them. Wait a bit first:
		# when F10 is held the next step comes right away, and raddbg runs one IPC message per frame, so a view's
		# message would hold the step back a frame
		time.sleep(0.1)
		if not (self.IsCurrentStop(stop_count) and self.ReadCallstack(stop_count)):
			return
		# right after an attach or a module load raddbg can still be loading the symbols: the stack has bare addresses,
		# or no frames at all while raddbg is still unwinding. Read it again for a few seconds until frame 0 has a
		# line, then show the stop that couldn't be shown
		end = time.time() + 5
		while not (self.Frames and self.Frames[0][2]) and time.time() < end:
			time.sleep(0.25)
			if not (self.IsCurrentStop(stop_count) and self.ReadCallstack(stop_count)):
				return
		if not self.IsCurrentStop(stop_count):
			return
		if not self.StopShown and self.Frames and self.Frames[0][2]:
			self.StopShown = True
			location = tuple(self.Frames[0][2:])
			_RadDebuggerRunOnMainThread(lambda: _RadDebuggerShowStop(*location))
		self.PublishCallstack()
		self.UpdateLocals()

	def ReadCallstack(self, stop_count):
		frames = []
		batch = 16
		for first in range(0, 256, batch):
			if not self.IsCurrentStop(stop_count):
				return False
			expressions = []
			for i in range(first, first + batch):
				# current_thread is the thread that stopped. call_stack has an entry per inline frame too, all at the
				# address of their concrete frame. The address rendered bare names the frame ("[inlined] Get"); through
				# a (void *) it names the concrete function, the fallback for when the bare one doesn't render
				frame = "query:current_thread.call_stack[%d].address" % i
				expressions += [frame, "(void *)" + frame, "(uint64)" + frame]
			results = self.Eval(expressions)
			for i in range(batch):
				(name, _, name_error), (function, _, _), (address, _, error) = results[3 * i:3 * i + 3]
				if error or not address.isdigit():
					break
				if name.strip() and not name_error:
					function = name
				frames.append([" ".join(function.split()) or None, int(address), None, None])
			else:
				continue
			break
		# raddbg selects a frame by its concrete frame (unwind_count) and how many inline frames it is inside of
		# that one (inline_depth): a run of [inlined] frames belongs to the concrete frame that follows it
		unwinds = []
		unwind_count, run = 0, 0
		for i, frame in enumerate(frames):
			run += 1
			if not (frame[0] or "").startswith("[inlined]") or i == len(frames) - 1:
				unwinds += [(unwind_count, run - 1 - k) for k in range(run)]
				unwind_count, run = unwind_count + 1, 0
		# return addresses are looked up a byte back, in the call instruction: the next one can be on the next line.
		# The frames of the first concrete frame (it and its inline frames) are at the stop's address, not a return address
		for first in range(0, len(frames), 32):
			chunk = frames[first:first + 32]
			reply = self.Ipc(" ; ".join("line_from_vaddr 0x%x" % (frame[1] - (1 if unwinds[first + i][0] > 0 else 0)) for i, frame in enumerate(chunk)), timeout=10)
			for frame, block in zip(chunk, re.split(r"^lines:\s*$", reply, flags=re.M)[1:]):
				file = re.search(r'file_path:\s*"([^"]*)"', block)
				line = re.search(r"line_num:\s*(\d+)", block)
				if file and line:
					frame[2], frame[3] = self.LocalPath(file.group(1)), int(line.group(1))
		if not self.IsCurrentStop(stop_count):
			return False
		self.Frames = frames
		self.FrameUnwinds = unwinds
		self.FramesStopCount = stop_count
		return True

	def LocalPath(self, path):
		# line info has the paths the PDB was built with, raddbg's file path maps aren't applied to it. With VFS
		# they're virtual. Map those the way raddbg's File Path Map window (F1) says
		if not path or os.path.isfile(path):
			return path
		mapped = _RadDebuggerMapPath(path, self.PathMaps)
		if not (mapped and os.path.isfile(mapped)) and self.PathMapsStopCount != self.StopCount:
			# a map can be added in raddbg while debugging: read them again, once per stop
			self.PathMapsStopCount = self.StopCount
			self.PathMaps = self.ReadPathMaps()
			mapped = _RadDebuggerMapPath(path, self.PathMaps)
		if mapped and os.path.isfile(mapped):
			return mapped
		# raddbg has no map for it: guess the VFS roots from the workspace, so 10x can show the file at least
		for source, dest in _RadDebuggerGuessVfsMaps(path, self.VfsRoots or {}):
			guess = _RadDebuggerMapPath(path, [(source, dest)])
			if os.path.isfile(guess):
				if not self.PathMapHinted:
					self.PathMapHinted = True
					_RadDebuggerLog("%s isn't mapped in raddbg, so breakpoints in those files won't bind: add %s -> %s in raddbg's File Path Map (F1 > File Path Map)" % (path, source, dest))
				return guess
		return path

	def ReadPathMaps(self):
		maps = []
		batch = 16
		for first in range(0, 256, batch):
			results = self.EvalOnce(["query:file_path_maps[%d]" % i for i in range(first, first + batch)])
			for value, _, error in results:
				# {"Z:/UEVFS/Root", "C:/UE"}
				parts = re.findall(r'"((?:[^"\\]|\\.)*)"', value)
				if error or len(parts) != 2:
					return maps
				if parts[0] and parts[1]:
					maps.append((parts[0], parts[1]))
		return maps

	def PublishCallstack(self):
		# (symbol, address, filename, line) per frame, for 10x's Callstack panel
		items = [(function or "???", address, filename or "", line or 0) for function, address, filename, line in self.Frames]
		frame = self.Frame
		_RadDebuggerRunOnMainThread(lambda: N10X.Editor.SetDebugCallstack(items, frame))

	def EvalValues(self, expressions):
		# (value, type) per expression, the way the Watch and Locals panels show them
		valid = [e for e in expressions if ";" not in e]
		values = dict(zip(valid, self.Eval(valid))) if valid else {}
		def Value(expression):
			if expression not in values:
				return ("!! can't contain ;", "")
			value, type, error = values[expression]
			return ("!! " + error, "") if error else (value, type)
		return [Value(e) for e in expressions]

	def UpdateLocals(self):
		if self.State != "paused" and not self.Frames:
			return
		# 10x asks for its watches itself: only the locals are sent, (name, value, type) for its Locals panel.
		# raddbg only names the locals of the frame it stopped in
		if self.Frame == 0:
			items = [(e,) + value for e, value in zip(self.LocalNames, self.EvalValues(list(self.LocalNames)))]
		else:
			items = [("---- locals", "raddbg only lists them for frame 0", ""), ("query:locals", self.Eval(["query:locals"])[0][0], "")]
		_RadDebuggerRunOnMainThread(lambda: _RadDebuggerSetLocals(items))

	def SelectFrame(self, index):
		if not self.IsCurrentStop(self.FramesStopCount) or index >= len(self.Frames) or index == self.Frame:
			return
		unwind_count, inline_depth = self.FrameUnwinds[index] if index < len(self.FrameUnwinds) else (index, 0)
		self.Ipc("--unwind_count:%d --inline_depth:%d -- select_unwind" % (unwind_count, inline_depth))
		self.Frame = index
		filename, line = self.Frames[index][2:]
		if filename:
			_RadDebuggerRunOnMainThread(lambda: _RadDebuggerShowFrame(filename, line))
		self.UpdateLocals()
		# re-evaluate in that frame what 10x asked for at this stop, in case it doesn't ask again
		stop_count = self.StopCount
		evaluated = list(self.Evaluated or {})
		asked = dict.fromkeys(e for s, f, e in evaluated if s == stop_count)
		self.EvaluateExpressions([e for e in asked if (stop_count, index, e) not in evaluated], stop_count, index)

	def EvaluateExpressions(self, expressions, stop_count, frame):
		# the values of 10x's Watch panel and hover box, in the selected frame
		if not expressions:
			return
		if not self.IsCurrentStop(stop_count) or frame != self.Frame:
			# this stop is gone (or the frame selection didn't go through): 10x asks again at the next one
			for e in expressions:
				self.Evaluated.pop((stop_count, frame, e), None)
			return
		for e, (value, type) in zip(expressions, self.EvalValues(expressions)):
			self.Evaluated[(stop_count, frame, e)] = (value, type)
			_RadDebuggerRunOnMainThread(lambda e=e, value=value, type=type: _RadDebuggerSetEvaluated(e, value, type))

	def EvaluateChildren(self, expression, child_path, stop_count, frame):
		# 10x 1.1.20+: the children of an expanded Watch or Locals item. child_path indexes down from the expression:
		# only arrays have children, so the item at a path is the expression indexed by each of its numbers
		if not self.IsCurrentStop(stop_count) or frame != self.Frame:
			return
		parent = expression
		for index in child_path:
			parent = _RadDebuggerElementExpression(parent, index)
		_, type = self.EvalValues([parent])[0]
		count = _RadDebuggerArrayCount(type)
		elements = [_RadDebuggerElementExpression(parent, i) for i in range(min(count, RadDebuggerMaxChildren))]
		# 10x 1.1.20 drops a children list that has an expandable child in it (the item shows "..." for good), so
		# elements never expand: arrays of arrays only open one level
		children = [("[%d]" % i, element, element_type, False) for i, (element, element_type) in enumerate(self.EvalValues(elements))]
		if count > len(children):
			children.append(("...", "%d more" % (count - len(children)), "", False))
		if self.IsCurrentStop(stop_count) and frame == self.Frame:
			path = list(child_path)
			_RadDebuggerRunOnMainThread(lambda: N10X.Editor.SetEvaluatedDebugExpressionChildren(expression, path, children))

	def SendBreakpoints(self, breakpoints):
		# raddbg keeps breakpoints in its project between sessions: 10x's list is the source of truth
		self.Ipc("clear_breakpoints")
		for id, filename, line in breakpoints:
			try:
				self.AddBreakpoint(id, filename, line)
			except Exception as e:
				_RadDebuggerLog("breakpoint %s:%d not sent: %s" % (filename, line, e))

	def ReadStopCount(self):
		match = re.search(r"^ stop_count: (\S+)", self.Ipc("state", until=b"\n modules:", timeout=5), re.M)
		return match.group(1) if match else None

	def Attach(self, pid, name, breakpoints):
		if breakpoints is not None:
			if not self.WaitForIpc(30):
				_RadDebuggerLog("no IPC on port %d, can't attach" % self.Port)
				return
			self.SendBreakpoints(breakpoints)
		self.Attached = True
		stop_count = self.ReadStopCount()
		self.Ipc("attach", str(pid))
		# attaching breaks into the process: wait for that stop, then let it run
		end = time.time() + 15
		while time.time() < end and self.IsAlive():
			new_stop_count = self.ReadStopCount()
			if new_stop_count is not None and new_stop_count != stop_count:
				self.StopCount = new_stop_count	# not a stop to show in 10x
				self.Ipc("continue")
				_RadDebuggerLog("attached to %s (%d)" % (name, pid))
				return
			time.sleep(0.1)
		_RadDebuggerLog("attaching to %s (%d) didn't stop the process, see the raddbg window" % (name, pid))

	def Detach(self):
		# raddbg leaves its breakpoint int3s in the code when it detaches, and the process dies on the next one it
		# runs into (or right away when it's stopped at one). Take the breakpoints out and let it run first, then
		# put them back. This runs as one job on the worker, so PollBreakpoints never sees them gone
		breakpoints = self.ReadRaddbgBreakpoints()
		if breakpoints is None:
			breakpoints = dict(self.RaddbgBreakpoints or {})
		self.Ipc("clear_breakpoints")
		self.Ipc("continue")
		self.Ipc("detach")
		tenx_ids = {_RadDebuggerKey(filename, line): id for id, (filename, line) in self.TenxBreakpoints.items()}
		self.BreakpointIds = {}
		for key, (filename, line) in breakpoints.items():
			raddbg_id = self.Ipc("add_breakpoint", "%s:%d" % (filename.replace("\\", "/"), line))
			if raddbg_id.startswith("$") and key in tenx_ids:
				self.BreakpointIds[tenx_ids[key]] = raddbg_id
		self.RaddbgBreakpoints = breakpoints

	def WaitForIpc(self, timeout):
		end = time.time() + timeout
		# probing by binding the port could take it while raddbg starts. A connection is fine as long as it's
		# closed with a reset: a graceful close is what wedges raddbg's listener
		while time.time() < end and self.IsAlive():
			s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
			s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, bytes([1, 0, 0, 0, 0, 0, 0, 0]))
			s.settimeout(1)
			try:
				s.connect(("127.0.0.1", self.Port))
				return True
			except OSError:
				time.sleep(0.2)
			finally:
				s.close()
		return False

#------------------------------------------------------------------------
_RadDebuggerBlockCommands = ("eval", "line_from_vaddr", "state")

def _RadDebuggerIsReplyComplete(command, data):
	# eval, line_from_vaddr and state reply with a "name:\n{ ... }\n" block each, its } alone at the start of
	# a line. The other commands reply with a single "done" or "$id", in one write
	commands = [c.split("--")[-1].split() for c in command.split(";")]
	blocks = sum(1 for c in commands if c and c[0] in _RadDebuggerBlockCommands)
	if blocks == 0:
		return True
	return blocks == len(commands) and data.endswith(b"}\n") and len(re.findall(rb"^\0?}$", data, re.M)) >= blocks

#------------------------------------------------------------------------
def _RadDebuggerKey(filename, line):
	return (filename.replace("\\", "/").lower(), line)

def _RadDebuggerMapPath(path, maps):
	# the dest of the longest source that's a leading part of the path (whole folder names, any case), else None
	parts = [p for p in path.replace("\\", "/").split("/") if p]
	best = None
	for source, dest in maps:
		source_parts = [p for p in source.replace("\\", "/").split("/") if p]
		if len(source_parts) <= len(parts) and [p.lower() for p in parts[:len(source_parts)]] == [p.lower() for p in source_parts]:
			if best is None or len(source_parts) > best[0]:
				best = (len(source_parts), "/".join([dest.replace("\\", "/").rstrip("/")] + parts[len(source_parts):]))
	return best[1] if best else None

def _RadDebuggerVfsRoots():
	# Unreal Engine specific (no-op for other projects): UBA's VFS roots (UnrealBuildTool CppRootPaths) -> local folders.
	# Root is the UE root: the folder with Engine/Build/Build.version above the debug command or the workspace.
	# A project is the folder of its .uproject in the debug arguments, otherwise the folder of that name in the UE root
	roots = {}
	for start in (N10X.Editor.GetDebugCommand(), N10X.Editor.GetWorkspaceFilename()):
		folder = os.path.dirname(os.path.abspath(start)) if start else ""
		while folder and "Root" not in roots:
			if os.path.isfile(os.path.join(folder, "Engine", "Build", "Build.version")):
				roots["Root"] = folder.replace("\\", "/")
			parent = os.path.dirname(folder)
			folder = parent if parent != folder else ""
	args = N10X.Editor.GetDebugCommandArgs() or ""
	for uproject in re.findall(r'"([^"]+\.uproject)"|(\S+\.uproject)', args):
		uproject = uproject[0] or uproject[1]
		roots[os.path.splitext(os.path.basename(uproject))[0]] = os.path.dirname(os.path.abspath(uproject)).replace("\\", "/")
	# a project can also be given by its name alone ("UnrealEditor.exe MyGame"): the folder of that name in the UE root
	if "Root" in roots:
		for name in re.findall(r'(?<!\S)"?([A-Za-z_]\w*)"?(?!\S)', args):
			if name not in roots and os.path.isfile(os.path.join(roots["Root"], name, name + ".uproject")):
				roots[name] = roots["Root"] + "/" + name
	return roots

def _RadDebuggerSamePath(a, b):
	return a.replace("\\", "/").rstrip("/").lower() == b.replace("\\", "/").rstrip("/").lower()

def _RadDebuggerVfsMapForFile(filename, roots):
	# (virtual folder, local folder) of the VFS root a local file is in, the innermost one, or (None, None)
	path = filename.replace("\\", "/").lower()
	best = (None, None)
	for name, folder in roots.items():
		if path.startswith(folder.lower().rstrip("/") + "/") and (best[1] is None or len(folder) > len(best[1])):
			best = (RadDebuggerVfsRoot + "/" + name, folder)
	return best

def _RadDebuggerProjectFile(exe, roots, workspace):
	# Unreal Engine specific: the raddbg project file for this workspace, with a file path map per VFS root, or None.
	# raddbg can't be given a map over IPC (add_file_path_map makes an empty one, set_file_replacement_path takes
	# its two paths from one string), but it reads the maps of its project file as well as the user's.
	# raddbg rewrites the file, and things saved to the project in raddbg are in it: only missing maps are added
	if not RadDebuggerVfsPathMaps or not roots or not workspace:
		return None
	workspace = os.path.abspath(workspace)
	name = "%s_%08x.raddbg_project" % (os.path.splitext(os.path.basename(workspace))[0], zlib.crc32(workspace.lower().encode("utf-8")))
	path = os.path.join(RadDebuggerDownloadDir, "Projects", name)
	try:
		text = ""
		if os.path.isfile(path):
			with open(path, encoding="utf-8") as f:
				text = f.read()
		if not text.startswith("// raddbg"):
			# the first line has the version the file is parsed as: older than 0.9.16 is another format
			version = None
			if exe and _RadDebuggerSamePath(os.path.dirname(exe), RadDebuggerDownloadDir):
				try:
					with open(os.path.join(RadDebuggerDownloadDir, "version.txt")) as f:
						version = re.search(r"\d+\.\d+\.\d+", f.read())
				except OSError:
					pass
			text = "// raddbg %s project file\n\n" % (version.group(0) if version else "0.9.16")
		sources = re.findall(r'^file_path_map:\s*\{[^}]*?\bsource:\s*"((?:[^"\\]|\\.)*)"', text, re.M)
		added = ""
		for map_name, folder in roots.items():
			source = RadDebuggerVfsRoot + "/" + map_name
			if '"' in folder or any(_RadDebuggerSamePath(s.replace("\\\\", "/"), source) for s in sources):
				continue
			added += 'file_path_map:\n{\n  source: "%s"\n  dest: "%s"\n}\n' % (source, folder.replace("\\", "/"))
		if added:
			os.makedirs(os.path.dirname(path), exist_ok=True)
			with open(path, "w", encoding="utf-8", newline="\n") as f:
				f.write(text + ("" if text.endswith("\n") else "\n") + added)
		return path
	except OSError as e:
		print("RadDebugger: couldn't write %s, raddbg starts without the VFS file path maps: %s" % (path, e))
		return None

def _RadDebuggerGuessVfsMaps(path, roots):
	# Unreal Engine specific: (Z:/UEVFS/<name>, local folder) for a path in UBA's VFS, when the folder is known
	match = re.match(r"(?:[A-Za-z]:)?/UEVFS/([^/]+)(?=/)", path.replace("\\", "/"))
	if not match:
		return []
	name = match.group(1)
	local = roots.get(name) or (roots["Root"] + "/" + name if "Root" in roots else None)
	return [(match.group(0), local)] if local else []

#------------------------------------------------------------------------
def _RadDebuggerIsPortFree(port):
	s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
	try:
		s.bind(("0.0.0.0", port))
		return True
	except OSError:
		return False
	finally:
		s.close()

def _RadDebuggerFindFreePort():
	# a raddbg that's still open keeps its port: use the next free one so IPC reaches the new session
	for port in range(RadDebuggerFirstPort, RadDebuggerFirstPort + 32):
		if _RadDebuggerIsPortFree(port):
			return port
	return RadDebuggerFirstPort

#------------------------------------------------------------------------
# The worker thread must not call into N10X: CallOnMainThread from another thread can deadlock with
# the main thread running Python (the worker holds the GIL while waiting on 10x, the main thread waits
# for the GIL). It queues the work instead, and an update function drains the queue on the main thread.
if not hasattr(N10X, "_RadDebuggerUiQueue"):
	N10X._RadDebuggerUiQueue = queue.Queue()

def _RadDebuggerRunOnMainThread(fn):
	# 10x calls update functions even while it's idle, no need to wake it
	N10X._RadDebuggerUiQueue.put(fn)

def _RadDebuggerLog(message):
	_RadDebuggerRunOnMainThread(lambda: print("RadDebugger: " + message))

def _RadDebuggerUpdate():
	try:
		_RadDebuggerUpdateDetachMenuItem()
	except Exception as e:
		print("RadDebugger: %s" % e)
	while True:
		try:
			fn = N10X._RadDebuggerUiQueue.get_nowait()
		except queue.Empty:
			return
		try:
			fn()
		except Exception as e:
			print("RadDebugger: %s" % e)

#------------------------------------------------------------------------
def _RadDebuggerOpenSource(filename, line):
	N10X.Editor.OpenFile(filename)
	# 10x cursor positions and step lines are 0-based, unlike its breakpoint lines and raddbg's
	N10X.Editor.SetCursorPos((0, line - 1))
	N10X.Editor.ScrollCursorIntoView()

def _RadDebuggerShowStop(filename, line):
	_RadDebuggerOpenSource(filename, line)
	N10X.Editor.SetDebuggerStepLine(filename, line - 1)

class _RadDebuggerFlashInfo(ctypes.Structure):
	_fields_ = [
		("cbSize", ctypes.wintypes.UINT),
		("hwnd", ctypes.wintypes.HWND),
		("dwFlags", ctypes.wintypes.DWORD),
		("uCount", ctypes.wintypes.UINT),
		("dwTimeout", ctypes.wintypes.DWORD),
	]

def _RadDebuggerIsForeground():
	user32 = ctypes.windll.user32
	pid = ctypes.wintypes.DWORD()
	user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
	return pid.value == os.getpid()

def _RadDebuggerBringToFront():
	# a breakpoint or an exception, usually while the target's window has the focus
	if not RadDebuggerFocusOnBreak or _RadDebuggerIsForeground():
		return
	N10X.Editor.SetForegroundWindow()
	if _RadDebuggerIsForeground():
		return
	# Windows can refuse the focus to a background process: flash the taskbar button until 10x is focused instead
	user32 = ctypes.windll.user32
	@ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
	def Flash(hwnd, lparam):
		pid = ctypes.wintypes.DWORD()
		user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
		if pid.value == os.getpid() and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):	# GW_OWNER
			info = _RadDebuggerFlashInfo(ctypes.sizeof(_RadDebuggerFlashInfo), hwnd, 3 | 12, 0, 0)	# FLASHW_ALL | FLASHW_TIMERNOFG
			user32.FlashWindowEx(ctypes.byref(info))
		return True
	user32.EnumWindows(Flash, 0)

def _RadDebuggerShowFrame(filename, line):
	# selected in the Callstack panel: show the source.
	# 10x has a single step line, so it follows the selected frame (frame 0 puts it back on the stop)
	_RadDebuggerOpenSource(filename, line)
	N10X.Editor.SetDebuggerStepLine(filename, line - 1)

#------------------------------------------------------------------------
def _RadDebuggerOpenViews():
	N10X.Editor.ExecuteCommand("OpenDebugPanels")

def _RadDebuggerNotifyStarted():
	N10X.Editor.OnDebuggerStarted()
	if RadDebuggerShowViews:
		_RadDebuggerOpenViews()

def _RadDebuggerSetLocals(items):
	if _RadDebuggerTenxChildren:
		# 1.1.20 reads a has_children flag from every item, and crashes on items without one
		N10X.Editor.SetDebugLocals([(name, value, type, _RadDebuggerArrayCount(type) > 0) for name, value, type in items])
	else:
		N10X.Editor.SetDebugLocals(items)

def _RadDebuggerCallstackIndexChanged(index):
	session = _RadDebuggerActiveSession()
	if session is not None and session.State == "paused":
		# expressions 10x evaluates from now on are for that frame: the views worker selects it before evaluating them
		session.SelectedFrame = index
		session.PostView(lambda: session.SelectFrame(index))

def _RadDebuggerEvaluateExpression(expression):
	# 10x's Watch panel and hover box. The answer comes back through SetEvaluatedDebugExpressionValue,
	# right away when it's known, otherwise once the views worker has evaluated it
	session = _RadDebuggerActiveSession()
	if session is None:
		return False
	if session.State != "paused":
		_RadDebuggerSetEvaluated(expression, "", "")
		return True
	if session.Evaluated is None:
		session.Evaluated = {}
	stop_count, frame = session.StopCount, session.SelectedFrame
	key = (stop_count, frame, expression)
	if session.Evaluated.get(key) is not None:
		_RadDebuggerSetEvaluated(expression, *session.Evaluated[key])
	elif key not in session.Evaluated:
		session.Evaluated[key] = None
		session.PostView(lambda: session.EvaluateExpressions([expression], stop_count, frame))
	return True

def _RadDebuggerEvaluateExpressionChildren(expression, child_path):
	# 10x 1.1.20+: an item of the Watch panel was expanded. The answer comes back through SetEvaluatedDebugExpressionChildren
	session = _RadDebuggerActiveSession()
	if session is None or session.State != "paused":
		return
	stop_count, frame = session.StopCount, session.SelectedFrame
	session.PostView(lambda: session.EvaluateChildren(expression, list(child_path), stop_count, frame))

def _RadDebuggerSetEvaluated(expression, value, type):
	if _RadDebuggerTenxChildren:
		N10X.Editor.SetEvaluatedDebugExpressionValue(expression, value, type, _RadDebuggerArrayCount(type) > 0)
	else:
		N10X.Editor.SetEvaluatedDebugExpressionValue(expression, value, type)

def _RadDebuggerArrayCount(type):
	# raddbg names array types "int32 [4]", and "int32 [2][3]" for arrays of arrays: the first number is the count
	count = re.search(r"\[(\d+)\](?:\[\d+\])*$", type or "")
	return int(count.group(1)) if count else 0

def _RadDebuggerElementExpression(expression, index):
	# a[1] for a plain variable or member chain, (a + b)[1] otherwise
	if re.fullmatch(r"[A-Za-z_]\w*(?:(?:\.|->|::)[A-Za-z_]\w*|\[\w+\])*", expression):
		return "%s[%d]" % (expression, index)
	return "(%s)[%d]" % (expression, index)

def _RadDebuggerActiveSession():
	session = getattr(N10X, "_RadDebuggerSession", None)
	if session is None or not session.IsAlive():
		return None
	# a session from before a script reload gets the reloaded class's methods
	if not isinstance(session, _RadDebuggerSession):
		session.__class__ = _RadDebuggerSession
	if session.VfsRoots is None:
		session.VfsRoots = _RadDebuggerVfsRoots()
	return session

#------------------------------------------------------------------------
def _RadDebuggerStart():
	if not RadDebuggerEnabled:
		return False
	exe = _RadDebuggerFindExe()
	if exe is None:
		print("RadDebugger: raddbg.exe not found, downloading the latest release from GitHub...")
		_RadDebuggerDownloadInBackground(False, then=_RadDebuggerStart)
		return True

	# with the raddbg window still open, F5 continues or relaunches in it (sessions from before a script reload may lack Continue).
	# a session that attached has nothing to relaunch once its process is gone, so F5 launches the debug command instead
	session = _RadDebuggerActiveSession()
	if session is not None and hasattr(session, "Continue") and not (getattr(session, "Attached", False) and session.State == "stopped"):
		session.Post(session.Continue)
		return True

	command = N10X.Editor.GetDebugCommand()
	if not command:
		print("RadDebugger: no debug command set for the workspace")
		return False

	# raddbg doesn't find the exe from a forward slash path
	command = os.path.normpath(command)
	args = N10X.Editor.GetDebugCommandArgs()
	cwd = N10X.Editor.GetDebugCommandCwd()
	cwd = os.path.normpath(cwd) if cwd and os.path.isdir(cwd) else os.path.dirname(command)

	old_session = getattr(N10X, "_RadDebuggerSession", None)
	if old_session is not None:
		old_session.Post(None)

	session = _RadDebuggerSession()
	session.Port = _RadDebuggerFindFreePort()
	session.VfsRoots = _RadDebuggerVfsRoots()
	command_line = '"%s" --ipc_port:%d%s "%s" %s' % (exe, session.Port, _RadDebuggerFlags(exe, session.VfsRoots), command, args)
	print("RadDebugger: " + command_line)
	session.Process = subprocess.Popen(command_line, cwd=cwd, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
	N10X._RadDebuggerSession = session

	# breakpoints go in before the target runs, so early startup breakpoints hit
	breakpoints = N10X.Editor.GetBreakpoints()
	def Launch():
		if session.WaitForIpc(30):
			session.SendBreakpoints(breakpoints)
		else:
			_RadDebuggerLog("no IPC on port %d, breakpoints not sent" % session.Port)
		session.Ipc("run")
	session.Post(Launch)
	threading.Thread(target=session.Worker, daemon=True).start()
	_RadDebuggerNotifyStarted()
	return True

def _RadDebuggerFlags(exe, roots):
	# without it, raddbg takes the focus from 10x at every stop, including each step from 10x
	flags = "" if RadDebuggerFocusOnStop else " --no_focus_on_stop"
	project = _RadDebuggerProjectFile(exe, roots, N10X.Editor.GetWorkspaceFilename())
	if project:
		flags += ' "--project:%s"' % project.replace("\\", "/")
	return flags

#------------------------------------------------------------------------
def _RadDebuggerRestart():
	session = _RadDebuggerActiveSession()
	if session is None or not hasattr(session, "Continue"):
		return False
	if getattr(session, "Attached", False):
		print("RadDebugger: can't restart a process that was attached to")
		return True
	session.Post(lambda: session.Resume("restart"))
	return True

def _RadDebuggerStep(command):
	session = _RadDebuggerActiveSession()
	if session is not None and session.CanStep():
		session.StepSent = time.time()
		session.Post(lambda: session.Resume(command))

#------------------------------------------------------------------------
def _RadDebuggerStop():
	# a session started before RAD Debugger was disabled in the menu still stops here
	session = _RadDebuggerActiveSession()
	if not RadDebuggerEnabled and session is None:
		return False

	# processes that were attached to keep running, the way Visual Studio leaves them
	if session is not None:
		session.Post(session.Detach if getattr(session, "Attached", False) else lambda: session.Ipc("kill_all"))
	return True

#------------------------------------------------------------------------
def _RadDebuggerBreakpointAdded(id, filename, line):
	session = _RadDebuggerActiveSession()
	if session is not None:
		session.Post(lambda: session.AddBreakpoint(id, filename, line))

def _RadDebuggerBreakpointRemoved(id, filename, line):
	session = _RadDebuggerActiveSession()
	if session is not None:
		session.Post(lambda: session.RemoveBreakpoint(id))

def _RadDebuggerBreakpointUpdated(id, filename, line):
	session = _RadDebuggerActiveSession()
	if session is not None:
		session.Post(lambda: (session.RemoveBreakpoint(id), session.AddBreakpoint(id, filename, line)))

#------------------------------------------------------------------------
def _RadDebuggerOpenCurrentFile(filename, pos):
	session = _RadDebuggerActiveSession()
	if session is None:
		return False
	location = "%s:%d" % (filename.replace("\\", "/"), pos[1] + 1)
	session.Post(lambda: session.Ipc("find_code_location", location))
	return True

#------------------------------------------------------------------------
class _RadDebuggerProcessEntry(ctypes.Structure):
	_fields_ = [
		("dwSize", ctypes.wintypes.DWORD),
		("cntUsage", ctypes.wintypes.DWORD),
		("th32ProcessID", ctypes.wintypes.DWORD),
		("th32DefaultHeapID", ctypes.c_size_t),
		("th32ModuleID", ctypes.wintypes.DWORD),
		("cntThreads", ctypes.wintypes.DWORD),
		("th32ParentProcessID", ctypes.wintypes.DWORD),
		("pcPriClassBase", ctypes.c_long),
		("dwFlags", ctypes.wintypes.DWORD),
		("szExeFile", ctypes.c_wchar * 260),
	]

def _RadDebuggerListProcesses():
	# (pid, exe name) of the running processes, without the system ones, 10x and raddbg
	kernel32 = ctypes.windll.kernel32
	kernel32.CreateToolhelp32Snapshot.restype = ctypes.wintypes.HANDLE
	snapshot = kernel32.CreateToolhelp32Snapshot(2, 0)	# TH32CS_SNAPPROCESS
	if snapshot in (None, ctypes.wintypes.HANDLE(-1).value):
		return []
	processes = []
	try:
		entry = _RadDebuggerProcessEntry()
		entry.dwSize = ctypes.sizeof(entry)
		ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
		while ok:
			pid, name = entry.th32ProcessID, entry.szExeFile
			if pid > 4 and pid != os.getpid() and name.lower() not in ("raddbg.exe", "system", "registry"):
				processes.append((pid, name))
			ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
	finally:
		kernel32.CloseHandle(snapshot)
	# the workspace's debug exe first, then by name
	command = os.path.basename(N10X.Editor.GetDebugCommand() or "").lower()
	processes.sort(key=lambda p: (p[1].lower() != command, p[1].lower(), p[0]))
	return processes

def _RadDebuggerAttach(pid, name):
	if not RadDebuggerEnabled:
		print("RadDebugger: RadDebuggerEnabled is off")
		return
	exe = _RadDebuggerFindExe()
	if exe is None:
		print("RadDebugger: raddbg.exe not found, downloading the latest release from GitHub...")
		_RadDebuggerDownloadInBackground(False, then=lambda: _RadDebuggerAttach(pid, name))
		return

	# attach in the open raddbg window if there is one, it keeps its breakpoints
	session = _RadDebuggerActiveSession()
	if session is not None:
		session.Post(lambda: session.Attach(pid, name, None))
		return

	old_session = getattr(N10X, "_RadDebuggerSession", None)
	if old_session is not None:
		old_session.Post(None)

	session = _RadDebuggerSession()
	session.Port = _RadDebuggerFindFreePort()
	session.VfsRoots = _RadDebuggerVfsRoots()
	command_line = '"%s" --ipc_port:%d%s' % (exe, session.Port, _RadDebuggerFlags(exe, session.VfsRoots))
	print("RadDebugger: %s, attaching to %s (%d)" % (command_line, name, pid))
	session.Process = subprocess.Popen(command_line, cwd=os.path.dirname(exe), creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
	N10X._RadDebuggerSession = session
	breakpoints = N10X.Editor.GetBreakpoints()
	session.Post(lambda: session.Attach(pid, name, breakpoints))
	threading.Thread(target=session.Worker, daemon=True).start()
	_RadDebuggerNotifyStarted()

def _RadDebuggerMatches(processes, filter):
	# every word of the filter has to be in the name or the pid
	words = filter.lower().split()
	return [p for p in processes if all(w in ("%s %d" % (p[1].lower(), p[0])) for w in words)]

def _RadDebuggerAttachCommand(filter):
	# RadDebuggerAttach <pid> attaches to that process. A name filter with a single match is attached to
	# straight away, otherwise 10x's Attach To Process panel lists the processes
	processes = _RadDebuggerListProcesses()
	if filter.isdigit():
		_RadDebuggerAttachPid(int(filter), processes)
		return
	matches = _RadDebuggerMatches(processes, filter) if filter else []
	if len(matches) == 1:
		_RadDebuggerAttach(matches[0][0], matches[0][1])
		return
	if filter and not matches:
		print("RadDebugger: no running process matches '%s'" % filter)
	N10X.Editor.ExecuteCommand("OpenAttachDebuggerPanel")

def _RadDebuggerAttachPid(pid, processes=None):
	# also the Attach To Process panel's callback, which returns True when it attaches
	if not RadDebuggerEnabled:
		return False
	if processes is None:
		processes = _RadDebuggerListProcesses()
	_RadDebuggerAttach(pid, next((name for p, name in processes if p == pid), "pid"))
	return True

#------------------------------------------------------------------------
# Python functions 10x can run by name, from the command panel (Ctrl+Shift+X), a key mapping or the RAD Debugger menu
def RadDebuggerAttach(filter=""):
	_RadDebuggerAttachCommand(str(filter).strip())

def RadDebuggerDetach():
	session = _RadDebuggerActiveSession()
	if session is None or not session.Attached or session.State == "stopped":
		print("RadDebugger: not attached to a process")
		return
	session.Post(session.Detach)

def _RadDebuggerUpdateDetachMenuItem():
	# Detach is only in the menu while attached to a live process
	session = _RadDebuggerActiveSession()
	attached = session is not None and session.Attached and session.State != "stopped"
	if attached != getattr(N10X, "_RadDebuggerDetachShown", False):
		N10X._RadDebuggerDetachShown = attached
		if attached:
			N10X.Editor.AddMenuItem("RAD Debugger", "Detach", "RadDebuggerDetach()", 1)
		else:
			N10X.Editor.RemoveMenuItem("RAD Debugger", "Detach")

def RadDebuggerUpdate():
	print("RadDebugger: checking for a newer raddbg release...")
	_RadDebuggerDownloadInBackground(True)

def RadDebuggerToggleEnabled():
	# a running raddbg session carries on either way, only the next F5 or attach changes debugger
	global RadDebuggerEnabled
	N10X.Editor.RemoveMenuItem("RAD Debugger", _RadDebuggerEnabledMenuItem())
	RadDebuggerEnabled = not RadDebuggerEnabled
	N10X.Editor.AddMenuItem("RAD Debugger", _RadDebuggerEnabledMenuItem(), "RadDebuggerToggleEnabled()")
	try:
		os.makedirs(RadDebuggerDownloadDir, exist_ok=True)
		with open(RadDebuggerEnabledFile, "w") as f:
			f.write("1" if RadDebuggerEnabled else "0")
	except OSError as e:
		print("RadDebugger: couldn't save the Enabled setting: %s" % e)
	print("RadDebugger: " + ("debugging with RAD Debugger" if RadDebuggerEnabled else "disabled, debugging with Visual Studio"))

def _RadDebuggerEnabledMenuItem():
	# 10x menus have no check state: the item's name carries the check mark
	return ("\u2713 " if RadDebuggerEnabled else "") + "Enabled"

def _RadDebuggerLoadEnabled():
	global RadDebuggerEnabled
	try:
		with open(RadDebuggerEnabledFile) as f:
			RadDebuggerEnabled = f.read().strip() != "0"
	except OSError:
		pass

def _RadDebuggerCommandPanel(command):
	# also takes the names without parentheses, any case, with an argument after a space: "raddebuggerattach myapp"
	words = command.strip().split(None, 1)
	if not words:
		return False
	name = words[0].rstrip("()").lower()
	argument = words[1].strip() if len(words) > 1 else ""
	if name == "raddebuggerattach":
		RadDebuggerAttach(argument)
	elif name == "raddebuggerdetach":
		RadDebuggerDetach()
	elif name == "raddebuggerupdate":
		RadDebuggerUpdate()
	elif name == "raddebuggertoggleenabled":
		RadDebuggerToggleEnabled()
	else:
		return False
	return True

#------------------------------------------------------------------------
# a reload makes 10x forget the debugger is active (status bar loses its debugging colour):
# tell it again about a session that's still going
def _RadDebuggerRestoreState():
	session = _RadDebuggerActiveSession()
	if session is None or session.State == "stopped":
		return
	N10X.Editor.OnDebuggerStarted()
	N10X.Editor.SetStatusBarText("RAD Debugger: " + session.State)
	if session.State == "paused":
		N10X.Editor.OnDebuggerPaused()
		if RadDebuggerPausedStatusBarColour:
			N10X.Editor.SetStatusBarColour(RadDebuggerPausedStatusBarColour)

# 10x drops a script's callbacks when it reloads the script (e.g. on save), so register on every load.
# The session lives on N10X so a reload keeps tracking the running raddbg.
if not _RadDebuggerTenxSupported:
	print("RadDebugger: needs 10x 1.1.9 or newer, F5 debugs with Visual Studio")
else:
	N10X.Editor.AddUpdateFunction(_RadDebuggerUpdate)
	N10X.Editor.AddCommandPanelHandlerFunction(_RadDebuggerCommandPanel)
	N10X.Editor.AddStartDebuggingFunction(_RadDebuggerStart)
	N10X.Editor.AddStopDebuggingFunction(_RadDebuggerStop)
	N10X.Editor.AddRestartDebuggingFunction(_RadDebuggerRestart)
	N10X.Editor.AddDebugStepOverFunction(lambda: _RadDebuggerStep("step_over_line"))
	N10X.Editor.AddDebugStepIntoFunction(lambda: _RadDebuggerStep("step_into_line"))
	N10X.Editor.AddDebugStepOutFunction(lambda: _RadDebuggerStep("step_out"))
	N10X.Editor.AddBreakpointAddedFunction(_RadDebuggerBreakpointAdded)
	N10X.Editor.AddBreakpointRemovedFunction(_RadDebuggerBreakpointRemoved)
	N10X.Editor.AddBreakpointUpdatedFunction(_RadDebuggerBreakpointUpdated)
	N10X.Editor.AddOpenCurrentFileInDebuggerFunction(_RadDebuggerOpenCurrentFile)
	N10X.Editor.AddCallstackIndexChangedFunction(_RadDebuggerCallstackIndexChanged)
	N10X.Editor.AddAttachDebuggerFunction(_RadDebuggerAttachPid)
	N10X.Editor.AddEvaluateDebugExpressionFunction(_RadDebuggerEvaluateExpression)
	if _RadDebuggerTenxChildren:
		N10X.Editor.AddEvaluateDebugExpressionChildrenFunction(_RadDebuggerEvaluateExpressionChildren)
	_RadDebuggerRestoreState()

	# the menu outlives a script reload: replace it rather than adding a second copy
	N10X.Editor.RemoveMenu("RAD Debugger")
	N10X.Editor.AddMenu("RAD Debugger")
	N10X._RadDebuggerDetachShown = False	# the update function adds Detach back if still attached
	N10X.Editor.AddMenuItem("RAD Debugger", "Attach to Process...", "RadDebuggerAttach()")
	N10X.Editor.AddMenuItem("RAD Debugger", "Update raddbg", "RadDebuggerUpdate()")
	_RadDebuggerLoadEnabled()
	N10X.Editor.AddMenuItem("RAD Debugger", _RadDebuggerEnabledMenuItem(), "RadDebuggerToggleEnabled()")
