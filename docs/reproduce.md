# Reproducing the SCAPS-1D runs (Windows)

1. **Generate the files**
   ```bash
   python scaps/generate_devices.py
   python scaps/make_batch_scripts.py          # 0–1.4 V sweep
   ```

2. **Put SCAPS where it can write.** Copy the SCAPS folder out of `Program Files`, for example to `C:\Scaps3312`, and create `C:\Scaps3312\results`.

3. **Copy files into SCAPS's own folders.** SCAPS script commands take bare file names only.
   - all `scaps/generated/def/aligned/*.def` and `scaps/generated/def/other/*.def` → `C:\Scaps3312\def`
   - `scaps/generated/scripts/*.script` → `C:\Scaps3312\script`

4. **Save the IV action list once.** Load any `.def`, tick only I-V, set V1 = 0, V2 = 1.4, increment 0.02, tick *stop after Voc*, 300 K, AM1.5G 1 sun, and save the action list as `A3BX3_iv.act` in `C:\Scaps3312\def`. Save a second one with V2 = 1.8 as `A3BX3_iv_wide.act`.

5. **Run.** Action panel → *Script set-up* → `run_test.script` → *Execute script*. Check that three `.iv` files appear in `C:\Scaps3312\results`. Then run `run_aligned.script` and `run_other_1` … `run_other_5`. SCAPS does not respond to clicks while a script runs.

6. **Rerun cut-off curves.** Devices with a Sr or Ca top absorber can have Voc above 1.4 V. Find them after parsing (`Voc_V` ≥ 1.38), and rerun them with `A3BX3_iv_wide.act`:
   ```bash
   python scaps/make_batch_scripts.py --wide
   ```

7. **Collect and analyse.**
   ```bash
   python scaps/parse_iv.py C:/Scaps3312/results
   python ml/train_ml.py
   python analysis/make_summary.py
   ```

Runtime on one desktop PC: about 35 devices/min for Ba/Ba devices and 3–30 devices/min for Sr/Ca devices; the full set took roughly 15 hours including the rerun.

## Monitoring a running script (PowerShell)

```powershell
$s="C:\Scaps3312\script\run_aligned.script"; $n=(Select-String -Path $s -Pattern '^save results\.iv (.+)$').Matches | % { $_.Groups[1].Value }; $t0=Get-Date; $d0=$null
while ($true) { $d=($n | ? { Test-Path "C:\Scaps3312\results\$_" }).Count; if ($d0 -eq $null) {$d0=$d}; $m=((Get-Date)-$t0).TotalMinutes; $r=if($m -gt 0.5){($d-$d0)/$m}else{0}; Clear-Host; "{0} / {1} done ({2:N1}%)   speed {3:N1}/min   left ~{4} min" -f $d,$n.Count,(100*$d/$n.Count),$r,$(if($r -gt 0){[math]::Round(($n.Count-$d)/$r)}else{'?'}); if ($d -ge $n.Count) {'FINISHED'; break}; Start-Sleep 30 }
```
