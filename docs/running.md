# Running it every day

One command does the whole day. Run it after the US market closes (4 PM Eastern), because it uses the latest price.

```
.venv\Scripts\smm run --publish
```

It finds new merger filings, reads them, records paper forecasts, suggests paper trades, grades finished deals, and
sends the record to the `records` branch. Running it twice does no harm. A missed day is picked up on the next run.

## Put it on a schedule (Windows)

Run this once in PowerShell, from the project folder. It runs on weekdays at 3:45 PM on this PC's clock (6:45 PM Eastern on
a PC set to Pacific time), only while you are signed in. It wakes the PC if it is
asleep, runs on battery, and catches up if the PC was off.

```powershell
$here = (Get-Location).Path
$command = "Set-Location '$here'; .venv\Scripts\smm.exe run --publish *>> state\daily.log"
$action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -Command `"$command`""
$when = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 3:45PM
$when.StartBoundary = (Get-Date).AddDays(1).ToString('yyyy-MM-dd') + 'T15:45:00'  # local time, so it stays 3:45 all year
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName StockMarketModel_Daily -Action $action -Trigger $when -Settings $settings
```

Check it the next day: `state\last_run.json` shows what happened, and `state\daily.log` has the full output.
To stop it: `Unregister-ScheduledTask StockMarketModel_Daily`.

## When it asks for a person

| It says | Do this |
|---|---|
| A suggestion is waiting | `smm waiting`, then `smm answer ID yes` or `no` within three days. Or use [phone alerts](alerts.md) |
| "a person should check" | Open the filing it names, then `smm settle ID closed`, `broke` or `void`, with the reason and a link |
| "the record is damaged" | Stop. Don't edit it. Compare `records/ledger.jsonl` with the `records` branch on GitHub |
