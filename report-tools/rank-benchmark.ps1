param([int]$Port)
$ErrorActionPreference = 'Stop'
$bin = 'C:\Program Files\DAX Studio\bin'
$amo = "$bin\Microsoft.AnalysisServices.dll"
$core = "$bin\Microsoft.AnalysisServices.Core.dll"
$tab = "$bin\Microsoft.AnalysisServices.Tabular.dll"
$adomd = "$bin\Microsoft.AnalysisServices.AdomdClient.dll"
foreach ($d in $core, $amo, $tab, $adomd) { [void][Reflection.Assembly]::LoadFrom($d) }

# Recolector de eventos de traza (los eventos llegan en otro hilo).
Add-Type -ReferencedAssemblies $core, $tab, 'System.dll', 'System.Core.dll', 'System.Xml.dll' -TypeDefinition @'
using System;
using System.Collections.Generic;
using Microsoft.AnalysisServices;
using Microsoft.AnalysisServices.Tabular;
public class Collector {
    public class Ev { public string Cls, Sub, Session, Request, Text; public long Duration, Cpu; }
    public readonly List<Ev> Events = new List<Ev>();
    Trace trace;
    static string S(TraceEventArgs e, TraceColumn c) { try { return e[c]; } catch { return null; } }
    static long L(TraceEventArgs e, TraceColumn c) { long v; return long.TryParse(S(e, c), out v) ? v : 0; }
    public void Start(Server server) {
        trace = server.Traces.Add("tmp_rank_bench_" + Guid.NewGuid().ToString("N"));
        Add(TraceEventClass.QueryEnd, true);
        Add(TraceEventClass.VertiPaqSEQueryEnd, true);
        Add(TraceEventClass.VertiPaqSEQueryCacheMatch, false);
        trace.OnEvent += (o, e) => { lock (Events) Events.Add(new Ev {
            Cls = e.EventClass.ToString(), Sub = S(e, TraceColumn.EventSubclass), Session = S(e, TraceColumn.SessionID),
            Request = S(e, TraceColumn.RequestID), Text = S(e, TraceColumn.TextData),
            Duration = L(e, TraceColumn.Duration), Cpu = L(e, TraceColumn.CpuTime) }); };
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
        if (timed) { ev.Columns.Add(TraceColumn.Duration); ev.Columns.Add(TraceColumn.CpuTime); }
    }
    public Ev[] Snapshot() { lock (Events) return Events.ToArray(); }
    public void Stop() { if (trace != null) { try { trace.Stop(); } catch {} trace.Drop(); } }
}
'@

$p = "'``commercial`` ``gold`` ``dim_product``'"
$d = "'``commercial`` ``gold`` ``dim_date``'"
function Get-Query([string]$variant, [string]$currency, [string]$tag) {
  $rankProducts = if ($variant -eq 'Original') {
    'RANKX ( ProductsInCategory, [Merchandise Value], CurrentSales, DESC, SKIP )'
  } else {
    'IF ( [Selected Currency] = "USD", RANKX ( ProductsInCategory, [Merchandise Value USD], CurrentSales, DESC, SKIP ), RANKX ( ProductsInCategory, [Merchandise Value BRL], CurrentSales, DESC, SKIP ) )'
  }
  $cur = if ($currency) { "TREATAS ( { `"$currency`" }, Currency[Currency] )," } else { '' }
@"
// $tag
DEFINE MEASURE '_Measures'[Rank Benchmark] =
  VAR CurrentSales = [Merchandise Value]
  RETURN SWITCH ( TRUE (),
    ISBLANK ( CurrentSales ), BLANK (),
    ISINSCOPE ( $p[product_id] ),
      VAR ProductsInCategory = CALCULATETABLE ( VALUES ( $p[product_id] ), ALLSELECTED ( $p ), VALUES ( $p[product_category_name_english] ) )
      RETURN $rankProducts,
    ISINSCOPE ( $p[product_category_name_english] ),
      RANKX ( ALLSELECTED ( $p[product_category_name_english] ), [Merchandise Value], CurrentSales, DESC, SKIP ),
    BLANK () )
EVALUATE SUMMARIZECOLUMNS ( $p[product_id],
  TREATAS ( { "bed_bath_table" }, $p[product_category_name_english] ),
  $cur
  FILTER ( ALL ( $d[date] ), $d[date] >= DATE ( 2018, 1, 1 ) && $d[date] <= DATE ( 2018, 8, 31 ) ),
  "Rank", [Rank Benchmark] )
"@
}

$server = New-Object Microsoft.AnalysisServices.Tabular.Server
$server.Connect("Data Source=localhost:$Port")
$dbId = $server.Databases[0].ID
$cn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port;Initial Catalog=$($server.Databases[0].Name)")
$cn.Open()

function Invoke-Rows([string]$query) {
  $cmd = $cn.CreateCommand(); $cmd.CommandText = $query; $cmd.CommandTimeout = 600
  $r = $cmd.ExecuteReader(); $rows = @{}
  while ($r.Read()) { $rows[[string]$r.GetValue(0)] = if ($r.FieldCount -gt 1) { [string]$r.GetValue(1) } else { '' } }
  $r.Close(); $rows
}
function Clear-EngineCache {
  $cmd = $cn.CreateCommand()
  $cmd.CommandText = "<ClearCache xmlns=`"http://schemas.microsoft.com/analysisservices/2003/engine`"><Object><DatabaseID>$dbId</DatabaseID></Object></ClearCache>"
  [void]$cmd.ExecuteNonQuery()
  [void](Invoke-Rows 'EVALUATE ROW ( "x", 1 )')  # igual que DAX Studio: recarga metadatos antes de medir
}

$collector = New-Object Collector
try {
  $collector.Start($server)
  Start-Sleep -Seconds 2
  $runs = @(); $ranks = @{}
  foreach ($pair in 1..5) {
    foreach ($variant in 'Original', 'Optimizada') {
      $tag = "bench-$variant-$pair-$([guid]::NewGuid().ToString('N'))"
      Clear-EngineCache
      # La traza elimina los comentarios: se identifica la consulta nueva por orden y por su texto.
      $seen = @($collector.Snapshot() | Where-Object { $_.Cls -eq 'QueryEnd' -and $_.Text -like '*Rank Benchmark*' }).Count
      $watch = [Diagnostics.Stopwatch]::StartNew()
      $rows = Invoke-Rows (Get-Query $variant '' $tag)
      $watch.Stop()
      $end = $null
      foreach ($i in 1..100) {
        $new = @($collector.Snapshot() | Where-Object { $_.Cls -eq 'QueryEnd' -and $_.Text -like '*Rank Benchmark*' } | Select-Object -Skip $seen)
        if ($new.Count) { break }; Start-Sleep -Milliseconds 100
      }
      if ($new.Count -ne 1) { throw "Se esperaba 1 QueryEnd y llegaron $($new.Count)" }
      $end = $new[0]
      $isOptimized = $end.Text -like '*Selected Currency*'
      if ($end.Text -notlike '*Rank Benchmark*' -or $isOptimized -ne ($variant -eq 'Optimizada')) { throw "La traza no corresponde a la variante $variant" }
      Start-Sleep -Milliseconds 500
      $mine = $collector.Snapshot() | Where-Object { $_.Request -eq $end.Request }
      $scans = @($mine | Where-Object { $_.Cls -eq 'VertiPaqSEQueryEnd' -and ($_.Sub -eq '0' -or $_.Sub -eq 'VertiPaqScan') })
      $hits = @($mine | Where-Object { $_.Cls -eq 'VertiPaqSEQueryCacheMatch' })
      $se = [long]($scans | Measure-Object Duration -Sum).Sum
      $runs += [pscustomobject]@{ Par = $pair; Variante = $variant; Total = $end.Duration; FE = $end.Duration - $se; SE = $se; CPU = $end.Cpu
        SEQueries = $scans.Count; CacheHits = $hits.Count; Cliente = $watch.ElapsedMilliseconds; Filas = $rows.Count }
      $ranks["$variant-$pair"] = $rows
    }
  }
  'RUNS'; $runs | Format-Table -AutoSize | Out-String -Width 200

  'STATS (pares 2-5)'
  $stats = foreach ($variant in 'Original', 'Optimizada') {
    foreach ($metric in 'Total', 'FE', 'SE', 'CPU', 'Cliente') {
      $v = @($runs | Where-Object { $_.Variante -eq $variant -and $_.Par -gt 1 } | ForEach-Object { $_.$metric } | Sort-Object)
      [pscustomobject]@{ Variante = $variant; Metrica = $metric; Mediana = ($v[1] + $v[2]) / 2; Min = $v[0]; Max = $v[-1] }
    }
  }
  $stats | Format-Table -AutoSize | Out-String -Width 200

  function Compare-Ranks($a, $b) {
    $keys = @($a.Keys) + @($b.Keys) | Sort-Object -Unique
    [pscustomobject]@{ Productos = @($keys).Count; Diferencias = @($keys | Where-Object { -not $a.ContainsKey($_) -or -not $b.ContainsKey($_) -or $a[$_] -ne $b[$_] }).Count }
  }
  'VALIDACION'
  $all = foreach ($k in $ranks.Keys) { (Compare-Ranks $ranks['Original-1'] $ranks[$k]).Diferencias }
  "Todas las ejecuciones del benchmark vs Original-1 (sin filtro de moneda): max diferencias = $(($all | Measure-Object -Maximum).Maximum)"
  $byCurrency = @{}
  foreach ($currency in 'BRL', 'USD') {
    $o = Invoke-Rows (Get-Query 'Original' $currency "val-o-$currency")
    $n = Invoke-Rows (Get-Query 'Optimizada' $currency "val-n-$currency")
    $c = Compare-Ranks $o $n
    "$currency : productos=$($c.Productos) diferencias=$($c.Diferencias)"
    $byCurrency[$currency] = $o
  }
  "Productos cuyo ranking cambia entre BRL y USD: $((Compare-Ranks $byCurrency['BRL'] $byCurrency['USD']).Diferencias)"

  'SUBTIPOS DE TRAZA'; $collector.Snapshot() | Group-Object Cls, Sub | ForEach-Object { "$($_.Name) : $($_.Count)" }
  'CONTEXTO'
  $ctx = $cn.CreateCommand()
  $ctx.CommandText = "EVALUATE ROW ( `"productos_categoria`", CALCULATE ( COUNTROWS ( $p ), $p[product_category_name_english] = `"bed_bath_table`" ) )"
  $r = $ctx.ExecuteReader(); [void]$r.Read(); "Productos en dim_product para bed_bath_table: $($r.GetValue(0))"; $r.Close()
  $collector.Snapshot() | Where-Object { $_.Cls -eq 'VertiPaqSEQueryEnd' -and ($_.Sub -eq '0' -or $_.Sub -eq 'VertiPaqScan') } | Select-Object -Last 9 |
    ForEach-Object { "SE {0} ms: {1}" -f $_.Duration, ($_.Text -replace '\s+', ' ' -replace '`commercial` `gold` ', '').Substring(0, [Math]::Min(150, ($_.Text -replace '\s+', ' ' -replace '`commercial` `gold` ', '').Length)) }
}
finally {
  $collector.Stop(); $cn.Close()
  $server.Refresh(); "Trazas temporales restantes: $(@($server.Traces | Where-Object Name -like 'tmp_rank_bench_*').Count)"
  $server.Disconnect()
}
