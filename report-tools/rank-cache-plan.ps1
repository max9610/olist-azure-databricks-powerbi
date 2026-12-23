# Activity 2.07: cache fria / caliente y planes de consulta de Dynamic Sales Rank (original).
# Uso: rank-cache-plan.ps1 -Port <puerto local> -PlanFile <salida .txt>. Solo lectura; requiere DAX Studio.
param([int]$Port, [string]$PlanFile)
$ErrorActionPreference = 'Stop'
$bin = 'C:\Program Files\DAX Studio\bin'
$amo = "$bin\Microsoft.AnalysisServices.dll"
$core = "$bin\Microsoft.AnalysisServices.Core.dll"
$tab = "$bin\Microsoft.AnalysisServices.Tabular.dll"
foreach ($d in $core, $amo, $tab, "$bin\Microsoft.AnalysisServices.AdomdClient.dll") { [void][Reflection.Assembly]::LoadFrom($d) }

Add-Type -ReferencedAssemblies $core, $tab, 'System.dll', 'System.Core.dll', 'System.Xml.dll' -TypeDefinition @'
using System;
using System.Collections.Generic;
using Microsoft.AnalysisServices;
using Microsoft.AnalysisServices.Tabular;
public class Collector {
    public class Ev { public string Cls, Sub, Session, Request, Text; public long Duration; }
    readonly List<Ev> events = new List<Ev>();
    Trace trace;
    static string S(TraceEventArgs e, TraceColumn c) { try { return e[c]; } catch { return null; } }
    static long L(TraceEventArgs e, TraceColumn c) { long v; return long.TryParse(S(e, c), out v) ? v : 0; }
    public void Start(Server server, bool plans) {
        trace = server.Traces.Add("tmp_rank_cache_" + Guid.NewGuid().ToString("N"));
        Add(TraceEventClass.QueryEnd, true);
        Add(TraceEventClass.VertiPaqSEQueryEnd, true);
        Add(TraceEventClass.VertiPaqSEQueryCacheMatch, false);
        if (plans) Add(TraceEventClass.DAXQueryPlan, false);
        trace.OnEvent += (o, e) => { lock (events) events.Add(new Ev {
            Cls = e.EventClass.ToString(), Sub = S(e, TraceColumn.EventSubclass), Session = S(e, TraceColumn.SessionID),
            Request = S(e, TraceColumn.RequestID), Text = S(e, TraceColumn.TextData), Duration = L(e, TraceColumn.Duration) }); };
        trace.Update();
        trace.Start();
    }
    void Add(TraceEventClass cls, bool timed) {
        var ev = trace.Events.Add(cls);
        ev.Columns.Add(TraceColumn.EventClass);
        ev.Columns.Add(TraceColumn.EventSubclass);
        ev.Columns.Add(TraceColumn.SessionID);
        ev.Columns.Add(TraceColumn.RequestID);
        ev.Columns.Add(TraceColumn.TextData);
        if (timed) ev.Columns.Add(TraceColumn.Duration);
    }
    public Ev[] Snapshot() { lock (events) return events.ToArray(); }
    public void Stop() { if (trace != null) { try { trace.Stop(); } catch {} trace.Drop(); trace = null; } }
}
'@

$p = "'``commercial`` ``gold`` ``dim_product``'"
$d = "'``commercial`` ``gold`` ``dim_date``'"
$query = @"
DEFINE MEASURE '_Measures'[Rank Benchmark] =
  VAR CurrentSales = [Merchandise Value]
  RETURN SWITCH ( TRUE (),
    ISBLANK ( CurrentSales ), BLANK (),
    ISINSCOPE ( $p[product_id] ),
      VAR ProductsInCategory = CALCULATETABLE ( VALUES ( $p[product_id] ), ALLSELECTED ( $p ), VALUES ( $p[product_category_name_english] ) )
      RETURN RANKX ( ProductsInCategory, [Merchandise Value], CurrentSales, DESC, SKIP ),
    ISINSCOPE ( $p[product_category_name_english] ),
      RANKX ( ALLSELECTED ( $p[product_category_name_english] ), [Merchandise Value], CurrentSales, DESC, SKIP ),
    BLANK () )
EVALUATE SUMMARIZECOLUMNS ( $p[product_id],
  TREATAS ( { "bed_bath_table" }, $p[product_category_name_english] ),
  FILTER ( ALL ( $d[date] ), $d[date] >= DATE ( 2018, 1, 1 ) && $d[date] <= DATE ( 2018, 8, 31 ) ),
  "Rank", [Rank Benchmark] )
"@

$server = New-Object Microsoft.AnalysisServices.Tabular.Server
$server.Connect("Data Source=localhost:$Port")
$db = $server.Databases[0]
$cn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port;Initial Catalog=$($db.Name)")
$cn.Open()

function Invoke-Rows([string]$text) {
  $cmd = $cn.CreateCommand(); $cmd.CommandText = $text; $cmd.CommandTimeout = 600
  $r = $cmd.ExecuteReader(); $n = 0; while ($r.Read()) { $n++ }; $r.Close(); $n
}
function Clear-EngineCache {
  $cmd = $cn.CreateCommand()
  $cmd.CommandText = "<ClearCache xmlns=`"http://schemas.microsoft.com/analysisservices/2003/engine`"><Object><DatabaseID>$($db.ID)</DatabaseID></Object></ClearCache>"
  [void]$cmd.ExecuteNonQuery()
  [void](Invoke-Rows 'EVALUATE ROW ( "x", 1 )')
}
# Ejecuta la consulta y devuelve los eventos de su RequestID.
function Measure-Query($collector) {
  $isMine = { $_.Cls -eq 'QueryEnd' -and $_.Text -like '*Rank Benchmark*' }
  $seen = @($collector.Snapshot() | Where-Object $isMine).Count
  $rows = Invoke-Rows $query
  foreach ($i in 1..100) {
    $new = @($collector.Snapshot() | Where-Object $isMine | Select-Object -Skip $seen)
    if ($new.Count) { break }; Start-Sleep -Milliseconds 100
  }
  if ($new.Count -ne 1) { throw "Se esperaba 1 QueryEnd y llegaron $($new.Count)" }
  Start-Sleep -Milliseconds 700
  [pscustomobject]@{ Rows = $rows; End = $new[0]; Events = @($collector.Snapshot() | Where-Object Request -eq $new[0].Request) }
}

$timing = New-Object Collector
$planner = New-Object Collector
try {
  $timing.Start($server, $false); Start-Sleep -Seconds 2
  $runs = foreach ($pair in 1..3) {
    Clear-EngineCache
    foreach ($mode in 'Cold', 'Warm') {
      $m = Measure-Query $timing
      $scans = @($m.Events | Where-Object { $_.Cls -eq 'VertiPaqSEQueryEnd' -and $_.Sub -eq '0' })
      $batch = @($m.Events | Where-Object { $_.Cls -eq 'VertiPaqSEQueryEnd' -and $_.Sub -eq '5' })
      $hits = @($m.Events | Where-Object Cls -eq 'VertiPaqSEQueryCacheMatch')
      $se = [long]($scans | Measure-Object Duration -Sum).Sum
      $queries = $scans.Count + $batch.Count
      [pscustomobject]@{ Par = $pair; Cache = $mode; Total = $m.End.Duration; FE = $m.End.Duration - $se; SE = $se
        SEQueries = $queries; Scans = $scans.Count; Batch = $batch.Count; CacheHits = $hits.Count
        CachePct = if ($queries) { [math]::Round(100 * $hits.Count / $queries, 1) } else { 0 }; Filas = $m.Rows }
    }
  }
  $timing.Stop()
  'RUNS'; $runs | Format-Table -AutoSize | Out-String -Width 200

  $planner.Start($server, $true); Start-Sleep -Seconds 2
  Clear-EngineCache
  $m = Measure-Query $planner
  $plans = @($m.Events | Where-Object Cls -eq 'DAXQueryPlan')
  "Eventos DAXQueryPlan: $($plans.Count); subtipos: $(($plans | ForEach-Object Sub) -join ', '); Total con traza de planes: $($m.End.Duration) ms"
  $out = foreach ($e in $plans) { "===== DAXQueryPlan subtipo $($e.Sub) (1 = logico, 2 = fisico) ====="; $e.Text }
  [IO.File]::WriteAllLines($PlanFile, [string[]]$out, (New-Object Text.UTF8Encoding($false)))
}
finally {
  $timing.Stop(); $planner.Stop(); $cn.Close()
  $server.Refresh(); "Trazas temporales restantes: $(@($server.Traces | Where-Object Name -like 'tmp_rank_*').Count)"
  $server.Disconnect()
}
