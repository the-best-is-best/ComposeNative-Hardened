#requires -Version 7.4
# Run only the sample we just built. Guard pointer clicks by window ownership and hit-test, then restore cursor position.
param([ValidateSet('debugExecutable','releaseExecutable')][string]$Variant = 'debugExecutable')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/..").Path
$bin = "$root/sample/build/bin/mingwX64/$Variant"
$pin = Get-Content -Raw "$root/sources.lock.json" | ConvertFrom-Json
$program = @(Get-ChildItem $bin -Filter *.exe)
if ($program.Count -ne 1) { throw 'Expected one Native executable.' }
$work = (New-Item -Type Directory "$root/build/smoke-$Variant-$([guid]::NewGuid())").FullName
$log = "$work/events.log"

if (!('CanvasCheck' -as [type])) {
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class CanvasCheck {
    [StructLayout(LayoutKind.Sequential)] public struct Point { public int X,Y; }
    [DllImport("user32")] public static extern bool ShowWindow(IntPtr hwnd, int mode);
    [DllImport("user32")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32")] public static extern bool ClientToScreen(IntPtr hwnd, ref Point p);
    [DllImport("user32")] public static extern IntPtr WindowFromPoint(Point p);
    [DllImport("user32")] public static extern bool GetCursorPos(out Point p);
    [DllImport("user32")] public static extern bool SetCursorPos(int x,int y);
    [DllImport("user32")] public static extern void mouse_event(uint flags,uint x,uint y,uint data,IntPtr extra);
    [DllImport("user32")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32")] public static extern bool PostMessageW(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32")] public static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x, int y, int width, int height, uint flags);
    [DllImport("user32")] public static extern bool GetClientRect(IntPtr hwnd, out Rect rect);
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int X,Y,W,H; }

    // Inspect file mapping names in this child only. ICU is mapped data, not a PE module.
    [StructLayout(LayoutKind.Sequential)] struct Region {
        public IntPtr Address, Base;
        public uint ProtectAtAllocation;
        public ushort Partition;
        public UIntPtr Size;
        public uint State, Protect, Type;
    }
    [DllImport("kernel32")] static extern UIntPtr VirtualQueryEx(IntPtr process, IntPtr address, out Region region, UIntPtr size);
    [DllImport("kernel32", CharSet=CharSet.Unicode)] static extern uint QueryDosDeviceW(string drive, StringBuilder name, int size);
    [DllImport("psapi", CharSet=CharSet.Unicode)] static extern uint GetMappedFileNameW(IntPtr proc, IntPtr address, StringBuilder name, int size);

    public static bool MappedIcu(IntPtr process, string expected) {
        var name = new StringBuilder(4096);
        if (QueryDosDeviceW(expected.Substring(0,2), name, name.Capacity)==0) throw new Exception("Volume unavailable");
        string target = name.ToString() + expected.Substring(2);
        int matches = 0;
        Region r;
        long at = 0;
        while (VirtualQueryEx(process, (IntPtr)at, out r, (UIntPtr)Marshal.SizeOf<Region>()) != UIntPtr.Zero) {
            long next = r.Address.ToInt64() + (long)r.Size.ToUInt64();
            if (next <= at) throw new Exception("Invalid mapping range");
            at = next;
            if (r.Type != 0x40000 || r.State != 0x1000 || r.Base != r.Address) continue;
            name.Clear();
            if (GetMappedFileNameW(process, r.Address, name, name.Capacity)==0) continue;
            string mapped = name.ToString();
            if (!mapped.EndsWith(@"\icudtl.dat", StringComparison.OrdinalIgnoreCase)) continue;
            if (!mapped.Equals(target, StringComparison.OrdinalIgnoreCase)) return false;
            ++matches;
        }
        return matches > 0;
    }
}
'@
}

function Wait-CanvasEvent([string]$Pattern) {
    for ($i=0; $i -lt 200; $i++) {
        $hit = Select-String -LiteralPath $log -Pattern "^CANVAS $Pattern" | Select-Object -Last 1
        if ($hit) { return $hit.Line }
        if ($child.HasExited) { throw "Early exit $($child.ExitCode)" }
        Start-Sleep -Milliseconds 75
    }
    throw "Missing event $Pattern"
}

function Send-CanvasMessage([uint32]$Message, [int]$W, [int]$L) {
    [uint32]$owner = 0
    [void][CanvasCheck]::GetWindowThreadProcessId($handle, [ref]$owner)
    if ($owner -ne $child.Id -or $child.HasExited) { throw 'Unexpected window owner.' }
    if (![CanvasCheck]::PostMessageW($handle,$Message,$W,$L)) { throw 'Window message failed.' }
}

function Invoke-CanvasButton([string]$Name) {
    Start-Sleep -Milliseconds 350
    $point = (Wait-CanvasEvent "TARGET $Name ").Split(' ')
    $draw = (Wait-CanvasEvent 'DRAW ').Split(' ')
    $rect = [CanvasCheck+Rect]::new()
    if (![CanvasCheck]::GetClientRect($handle,[ref]$rect)) { throw 'No client rectangle.' }
    $x = [int]([double]$point[3]*$rect.W/[double]$draw[-2])
    $y = [int]([double]$point[4]*$rect.H/[double]$draw[-1])
    $p = [CanvasCheck+Point]::new()
    $p.X = $x
    $p.Y = $y
    $old = [CanvasCheck+Point]::new()
    if (![CanvasCheck]::GetCursorPos([ref]$old) -or ![CanvasCheck]::ClientToScreen($handle,[ref]$p)) { throw 'Cursor unavailable.' }
    [void][CanvasCheck]::SetForegroundWindow($handle)
    Start-Sleep -Milliseconds 350
    [uint32]$owner = 0
    [void][CanvasCheck]::GetWindowThreadProcessId($handle, [ref]$owner)
    if ($child.HasExited -or $owner -ne $child.Id -or [CanvasCheck]::WindowFromPoint($p) -ne $handle) {
        throw 'Test window unavailable or obscured.'
    }
    try {
        [void][CanvasCheck]::SetCursorPos($p.X,$p.Y)
        Start-Sleep -Milliseconds 150
        $now = [CanvasCheck+Point]::new()
        [void][CanvasCheck]::SetForegroundWindow($handle)
        Start-Sleep -Milliseconds 150
        if (![CanvasCheck]::GetCursorPos([ref]$now) -or [CanvasCheck]::WindowFromPoint($now) -ne $handle -or
            $now.X -ne $p.X -or $now.Y -ne $p.Y) { throw 'Focus or cursor moved.' }
        [CanvasCheck]::mouse_event(2,0,0,0,0)
        Start-Sleep -Milliseconds 75
        [CanvasCheck]::mouse_event(4,0,0,0,0)
        Start-Sleep -Milliseconds 170
    } finally { [void][CanvasCheck]::SetCursorPos($old.X,$old.Y) }
}

function Test-CanvasModules {
    $child.Refresh()
    $modules = @($child.Modules)
    if ($modules.ModuleName -match '^(jvm|jli|java|awt)\.dll$') { throw 'Unexpected JVM runtime.' }
    $dll = @($modules | Where-Object ModuleName -EQ 'skiko-windows-x64.dll')
    $icu = (Resolve-Path "$bin/icudtl.dat").Path
    if ($dll.Count -ne 1 -or $dll[0].FileName -ne (Resolve-Path "$bin/skiko-windows-x64.dll").Path -or
        (Get-FileHash $dll[0].FileName).Hash -ne $pin.expectedDll) { throw 'Wrong loaded Skiko DLL.' }
    if ((Get-FileHash $icu).Hash -ne $pin.expectedIcu -or ![CanvasCheck]::MappedIcu($child.Handle,$icu)) {
        throw 'Wrong or absent ICU data mapping.'
    }
}

$processArgs = @{
    FilePath = $program[0].FullName
    WorkingDirectory = $bin
    ArgumentList = '--smoke'
    WindowStyle = 'Hidden'
    Environment = @{ LOCALAPPDATA = $work; APPDATA = $work; USERPROFILE = $work }
    RedirectStandardOutput = $log
    RedirectStandardError = "$work/stderr.log"
}
$child = Start-Process @processArgs -PassThru
[void]$child.Handle
try {
    [void](Wait-CanvasEvent 'SVG PNG OK')
    $initial = Wait-CanvasEvent 'DRAW LTR LIGHT 1.0 0 '
    $child.Refresh()
    $handle = $child.MainWindowHandle
    if (!$handle -or !$child.Responding) { throw 'Window unavailable.' }
    if ($child.MainWindowTitle -ne 'Native Canvas') {throw 'Wrong main window.'}
    [void][CanvasCheck]::ShowWindow($handle,9)
    [void][CanvasCheck]::SetWindowPos($handle,-1,32,32,0,0,65)
    [void][CanvasCheck]::SetForegroundWindow($handle)
    Start-Sleep -Milliseconds 550
    Test-CanvasModules
    Write-Output "Verified DLL, mapped ICU and native runtime for $Variant"
    $first = (Wait-CanvasEvent 'TARGET language ').Split(' ')
    Invoke-CanvasButton language
    [void](Wait-CanvasEvent 'TEXT Rtl ')
    [void](Wait-CanvasEvent 'DRAW RTL LIGHT 1.0 0 ')
    $second = (Wait-CanvasEvent 'TARGET language ').Split(' ')
    if ([int]$first[3] -ge [int]$second[3]) { throw 'RTL did not move the leading action.' }
    Invoke-CanvasButton theme
    [void](Wait-CanvasEvent 'DRAW RTL DARK 1.0 0 ')
    Invoke-CanvasButton scale
    $before = Wait-CanvasEvent 'DRAW RTL DARK 1.25 0 '
    if (![CanvasCheck]::SetWindowPos($handle,0,0,0,910,710,6)) { throw 'Resize request failed.' }
    Start-Sleep -Milliseconds 550
    $after = Wait-CanvasEvent 'DRAW RTL DARK 1.25 0 '
    if ($after -eq $before) { throw 'No layout change after resize.' }
    Invoke-CanvasButton input
    Start-Sleep -Milliseconds 250
    foreach ($code in 0x0645,0x0631,0x062D,0x0628,0x0627) { Send-CanvasMessage 0x102 $code 1 }
    [void](Wait-CanvasEvent 'DRAW RTL DARK 1.25 5 ')
    Test-CanvasModules
    Send-CanvasMessage 16 0 0
    if (!$child.WaitForExit(10000) -or $child.ExitCode -ne 0) { throw 'Unclean exit.' }
    [void](Wait-CanvasEvent 'CLOSE')
    [void](Wait-CanvasEvent 'EXIT')
    $result = [ordered]@{
        variant = $Variant
        executableSha256 = (Get-FileHash $program[0].FullName).Hash.ToLowerInvariant()
        dataKresSha256 = (Get-FileHash "$bin/data.kres").Hash.ToLowerInvariant()
        loadedDll = $pin.expectedDll
        mappedIcu = $pin.expectedIcu
        jvmModulesObserved = $false
        initialDraw = $initial
        beforeResize = $before
        afterResize = $after
        rtlActionX = @([int]$first[3], [int]$second[3])
        finalDraw = Wait-CanvasEvent 'DRAW RTL DARK 1.25 5 '
        exitCode = $child.ExitCode
    }
    $result | ConvertTo-Json | Set-Content "$root/build/$Variant-check.json" -Encoding utf8NoBOM
    Write-Output "Passed $Variant SVG, PNG, RTL, theme, density, resize, input and shutdown"
} finally {
    if (!$child.HasExited) { $child.Kill() }
    Get-Content $log -Tail 16
    Get-Content "$work/stderr.log" -Tail 5
}
