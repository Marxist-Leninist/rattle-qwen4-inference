# User- or parent-operated native Windows loader smoke test. Not run by the Linux builder.
param([switch]$ConfirmAvxBmi2)
if (-not $ConfirmAvxBmi2) { throw "Check AVX and BMI2 on this host before opting in with -ConfirmAvxBmi2" }
$ErrorActionPreference = 'Stop'
if ([IntPtr]::Size -ne 8) { throw 'Requires a 64-bit Windows PowerShell process' }
$path = (Resolve-Path (Join-Path $PSScriptRoot 'iq4-rattle-win.dll')).Path.Replace('"','""')
$src = @"
using System;
using System.Runtime.InteropServices;
public static class RattleLeafWindows {
    [DllImport(@"$path", EntryPoint="iq4_value_win64", ExactSpelling=true)]
    public static extern float Eval(ulong nibble, float scale);
}
"@
Add-Type -TypeDefinition $src
$code = @(-127,-104,-83,-65,-49,-35,-22,-10,1,13,25,38,53,69,89,113)
for ($i = 0; $i -lt 16; $i++) {
    $value = [RattleLeafWindows]::Eval([ulong]$i,[single]0.5)
    if ($value -ne [single]($code[$i]*0.5)) { throw "Code mismatch at $i" }
}
'PASS 16 native Windows DLL calls'
