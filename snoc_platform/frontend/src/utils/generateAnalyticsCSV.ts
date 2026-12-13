// Generates a French-language CSV analytics report and triggers a browser
// download. Builds rows for header, summary, metrics, regional performance,
// escalations, success/failure and top-POS sections from the passed data.
import type {
  AnalyticsData, RegionalData, EscalationAnalytics,
  SuccessFailureData, TopPosData
} from '../types';

// All data blocks used to build the report sections.
interface AnalyticsCSVData {
  data: AnalyticsData | null;
  regional: RegionalData[];
  escalations: EscalationAnalytics | null;
  successFailure: SuccessFailureData[];
  topPos: TopPosData[];
}

// Quote a cell when it contains commas, quotes, or newlines so the CSV stays
// valid (embedded quotes are doubled, per the CSV spec).
function escapeCSV(value: string): string {
  if (value.includes(',') || value.includes('"') || value.includes('\n')) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

// Format a number with thousands separators (en-US locale).
function fmt(n: number): string {
  return n.toLocaleString('en-US');
}

export function generateAnalyticsCSV({
  data, regional, escalations, successFailure, topPos
}: AnalyticsCSVData) {
  const today = new Date();
  const dateStr = today.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
  const dateRange = data?.date_range_label || 'N/A';

  const totalOps = data?.total_operations || 0;
  const escRate = data?.escalation_rate || 0;
  const aiRate = data?.ai_resolution_rate || 0;
  const avgTime = data?.avg_response_time || '0.0s';
  const peakHour = data?.peak_hour || 'N/A';
  const totalEsc = escalations?.total_escalations || 0;
  const resolvedPct = escalations?.resolved_pct || 0;
  const avgResolutionHours = escalations?.avg_resolution_hours || 0;
  const regionCount = regional.filter(r => r.success + r.failed > 0).length;

  const rows: string[][] = [];

  // Section: Report Header
  rows.push(['RAPPORT D\'ANALYTICS SNOC', '']);
  rows.push(['Date du rapport', dateStr]);
  rows.push(['Période', dateRange]);
  rows.push(['Généré à', today.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })]);
  rows.push([]);

  // Section: Executive Summary
  rows.push(['RÉSUMÉ EXÉCUTIF', '']);
  rows.push(['Pendant la période de raport (' + dateRange + '), l\'agent IA SNOC a traité ' + fmt(totalOps) + ' opérations.', '']);
  rows.push(['Le taux de résolution IA est de ' + aiRate + '% avec un temps de réponse moyen de ' + avgTime + '.', '']);
  rows.push([totalEsc + ' escalation(s) s\'est produite (' + escRate + '% de taux), avec ' + resolvedPct + '% résolue(s).', '']);
  rows.push(['L\'activité de pointe se produit à ' + peakHour + '. Les données couvrent ' + regionCount + ' région(s).', '']);
  rows.push([]);

  // Section: Key Metrics
  rows.push(['INDICATEURS CLÉS', '']);
  rows.push(['Indicateur', 'Valeur', 'Description']);
  rows.push(['Temps de réponse moyen', avgTime, 'Objectif : inférieur à 3.0s']);
  rows.push(['Heure de pointe', peakHour, 'Période d\'activité maximale']);
  rows.push(['Total des opérations', fmt(totalOps), 'Nombre total d\'opérations traitées']);
  rows.push(['Taux d\'escalade', `${escRate}%`, escRate > 10 ? 'Au-dessus de l\'objectif' : escRate > 5 ? 'Proche de l\'objectif' : 'Conforme à l\'objectif']);
  rows.push([]);

  // Section: AI Performance
  rows.push(['PERFORMANCE DE L\'IA', '']);
  rows.push(['Métrique', 'Valeur']);
  rows.push(['Taux de résolution IA', `${aiRate}%`]);
  rows.push(['Tendance IA', data?.ai_trend || 'N/A']);
  rows.push([]);

  // Section: Regional Performance
  rows.push(['PERFORMANCE RÉGIONALE', '']);
  rows.push(['Région', 'Total', 'Succès', 'Échec', 'Taux de succès']);
  const filteredRegional = regional.filter(r => r.success + r.failed > 0);
  filteredRegional.forEach(r => {
    rows.push([r.region, String(r.total), String(r.success), String(r.failed), `${r.success_rate}%`]);
  });
  rows.push([]);

  // Section: Escalation Analysis
  rows.push(['ANALYSE DES ESCALADES', '']);
  rows.push(['Métrique', 'Valeur']);
  rows.push(['Total des escalades', String(totalEsc)]);
  rows.push(['Taux d\'escalade', `${escalations?.escalation_rate || 0}%`]);
  rows.push(['Résolu', `${resolvedPct}%`]);
  rows.push(['Temps moyen de résolution', `${avgResolutionHours}h`]);
  rows.push([]);

  // Section: Top Escalation Reasons
  if (escalations && escalations.reasons.length > 0) {
    rows.push(['PRINCIPALES RAISONS D\'ESCALADE', '']);
    rows.push(['Raison', 'Nombre', 'Pourcentage']);
    const totalReasons = escalations.reasons.reduce((s, r) => s + r.count, 0);
    escalations.reasons.forEach(r => {
      const pctVal = totalReasons > 0 ? Math.round((r.count / totalReasons) * 100) : 0;
      rows.push([r.reason, String(r.count), `${pctVal}%`]);
    });
    rows.push([]);
  }

  // Section: Success vs Failure by Type
  if (successFailure.length > 0) {
    rows.push(['SUCCÈS VS ÉCHEC PAR TYPE', '']);
    rows.push(['Type d\'opération', 'Succès', 'Échec', 'Escalade', 'Total']);
    successFailure.forEach(sf => {
      const total = sf.success + sf.failed + sf.escalated;
      rows.push([sf.type, String(sf.success), String(sf.failed), String(sf.escalated), String(total)]);
    });
    rows.push([]);
  }

  // Section: Top Problematic POS
  if (topPos.length > 0) {
    rows.push(['PRINCIPAUX POS PROBLÉMATIQUES', '']);
    rows.push(['#', 'Code POS', 'Nom', 'Région', 'Plaintes', 'Opérations récentes']);
    topPos.forEach((pos, i) => {
      rows.push([String(i + 1), pos.pos_code, pos.pos_name, pos.region, String(pos.complaint_count), String(pos.recent_operations)]);
    });
    rows.push([]);
  }

  // Section: Operations Timeline
  if (data?.chart_data && data.chart_data.length > 0) {
    rows.push(['CHRONOLOGIE DES OPÉRATIONS', '']);
    rows.push(['Période', 'Opérations']);
    data.chart_data.forEach(d => {
      rows.push([d.label, String(d.value)]);
    });
  }

  // Build CSV content
  // Join every cell with commas and every row with newlines.
  const csvContent = rows.map(row =>
    row.map(cell => escapeCSV(cell)).join(',')
  ).join('\n');

  // Trigger download
  // The BOM (\uFEFF) prefix makes Excel detect UTF-8 encoding correctly.
  // The file is created as a blob, clicked through a temporary <a> element,
  // then cleaned up (object URL revoked).
  const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `SNOC_Analytics_${dateRange.replace(/[^a-zA-Z0-9]/g, '_')}_${today.toISOString().split('T')[0]}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
