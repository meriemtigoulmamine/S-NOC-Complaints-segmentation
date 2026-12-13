// Generates a French-language analytics report as an A4 PDF using jsPDF
// (executive summary, key metrics, regional performance, escalations,
// success/failure by type, top problematic POS, and operation timeline).
import jsPDF from 'jspdf';
import type {
  AnalyticsData, RegionalData, EscalationAnalytics,
  SuccessFailureData, TopPosData
} from '../types';

// Format a number with thousands separators (en-US locale).
function fmt(n: number) { return n.toLocaleString('en-US'); }

// A4 page geometry in millimeters: margins, page size, and content width.
const M = 20;
const W = 210;
const H = 297;
const CW = W - M * 2;

// Draw a thin horizontal separator line at y (in mm).
function hr(doc: jsPDF, y: number) {
  doc.setDrawColor(200, 200, 200);
  doc.setLineWidth(0.3);
  doc.line(M, y, W - M, y);
}

// Render a bold section title plus separator; returns the next Y position.
function sectionTitle(doc: jsPDF, y: number, title: string) {
  doc.setFontSize(13);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(0, 0, 0);
  doc.text(title, M, y);
  hr(doc, y + 2);
  return y + 9;
}

// Render a bold table header row plus separator; returns the next Y position.
function tableHead(doc: jsPDF, y: number, cols: { label: string; x: number }[]) {
  doc.setFontSize(8);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(0, 0, 0);
  cols.forEach(c => doc.text(c.label, c.x, y));
  hr(doc, y + 1.5);
  return y + 5;
}

// Add the footer (brand line + page X of Y) to every page of the document.
function addFooter(doc: jsPDF, pageCount: number) {
  for (let pg = 1; pg <= pageCount; pg++) {
    doc.setPage(pg);
    hr(doc, H - 14);
    doc.setFontSize(7);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(150, 150, 150);
    doc.text('Plateforme SNOC  ·  Rapport d\'analytics', M, H - 9);
    doc.text(`Page ${pg} sur ${pageCount}`, W - M, H - 9, { align: 'right' });
  }
}

// All data blocks used to build the report sections.
interface AnalyticsPDFData {
  data: AnalyticsData | null;
  regional: RegionalData[];
  escalations: EscalationAnalytics | null;
  successFailure: SuccessFailureData[];
  topPos: TopPosData[];
}

// Build the document page by page and save it as a downloaded file.
export function generateAnalyticsPDF({
  data, regional, escalations, successFailure, topPos
}: AnalyticsPDFData) {
  // New portrait A4 document, coordinates in millimeters.
  const doc = new jsPDF('p', 'mm', 'a4');
  const today = new Date();
  const dateStr = today.toLocaleDateString('fr-FR', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
  const timeStr = today.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  const dateRange = data?.date_range_label || 'N/A';

  // ════════════════════ PAGE 1 ════════════════════
  doc.setFontSize(22);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(0, 0, 0);
  doc.text('Rapport d\'analytics SNOC', M, 16);
  doc.setFontSize(9);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(100, 100, 100);
  doc.text(`${dateStr}  ·  Période : ${dateRange}  ·  Généré à ${timeStr}`, M, 23);
  hr(doc, 28);

  let y = 36;

  // ── Résumé exécutif ──
  y = sectionTitle(doc, y, 'Résumé exécutif');
  const totalOps = data?.total_operations || 0;
  const escRate = data?.escalation_rate || 0;
  const aiRate = data?.ai_resolution_rate || 0;
  const avgTime = data?.avg_response_time || '0.0s';
  const peakHour = data?.peak_hour || 'N/A';
  const totalEsc = escalations?.total_escalations || 0;
  const resolvedPct = escalations?.resolved_pct || 0;
  const regionCount = regional.filter(r => r.success + r.failed > 0).length;

  const body =
    `Durant la période de rapport (${dateRange}), l'agent IA SNOC a traité ${fmt(totalOps)} opérations. ` +
    `Le taux de résolution IA est de ${aiRate}% avec un temps de réponse moyen de ${avgTime}. ` +
    `${totalEsc} escalation(s) s'est produite(s) (taux de ${escRate}%), dont ${resolvedPct}% résolue(s). ` +
    `L'activité de pointe se situe à ${peakHour}. Les données couvrent ${regionCount} région(s).`;
  doc.setFontSize(9.5);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(40, 40, 40);
  const lines = doc.splitTextToSize(body, CW);
  doc.text(lines, M, y);
  y += lines.length * 4.5 + 8;

  // ── Indicateurs clés ──
  y = sectionTitle(doc, y, 'Indicateurs clés');
  const metrics = [
    { label: 'Temps de réponse moyen', value: avgTime },
    { label: 'Heure de pointe', value: peakHour },
    { label: 'Total des opérations', value: fmt(totalOps) },
    { label: 'Taux d\'escalade', value: `${escRate}%` },
  ];
  const colW = (CW - 12) / 4;
  metrics.forEach((m, i) => {
    const bx = M + i * (colW + 4);
    doc.setDrawColor(200, 200, 200);
    doc.setLineWidth(0.3);
    doc.rect(bx, y, colW, 20);
    doc.setFontSize(18);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(0, 0, 0);
    doc.text(m.value, bx + colW / 2, y + 10, { align: 'center' });
    doc.setFontSize(7.5);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(100, 100, 100);
    doc.text(m.label.toUpperCase(), bx + colW / 2, y + 16.5, { align: 'center' });
  });
  y += 28;

  // ── Performance IA ──
  y = sectionTitle(doc, y, 'Performance de l\'IA');
  doc.setFontSize(9);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(40, 40, 40);
  doc.text(`Taux de résolution IA : ${aiRate}%`, M, y);
  doc.text(`Tendance : ${data?.ai_trend || 'N/A'}`, M + 80, y);
  y += 10;

  // ════════════════════ PAGE 2 ════════════════════
  doc.addPage();
  let p2 = 20;

  // ── Performance régionale ──
  p2 = sectionTitle(doc, p2, 'Performance régionale');
  const filteredRegional = regional.filter(r => r.success + r.failed > 0);
  if (filteredRegional.length > 0) {
    p2 = tableHead(doc, p2, [
      { label: 'RÉGION', x: M },
      { label: 'TOTAL', x: M + 35 },
      { label: 'SUCCÈS', x: M + 65 },
      { label: 'ÉCHEC', x: M + 100 },
      { label: 'TAUX DE SUCCÈS', x: M + 130 },
    ]);
    filteredRegional.forEach((r, i) => {
      if (i % 2 === 1) {
        doc.setFillColor(245, 245, 245);
        doc.rect(M, p2 - 2, CW, 6, 'F');
      }
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(0, 0, 0);
      doc.text(r.region, M, p2 + 1);
      doc.text(String(r.total), M + 35, p2 + 1);
      doc.text(String(r.success), M + 65, p2 + 1);
      doc.text(String(r.failed), M + 100, p2 + 1);
      doc.text(`${r.success_rate}%`, M + 130, p2 + 1);
      p2 += 6;
    });
  } else {
    doc.setFontSize(9);
    doc.setFont('helvetica', 'italic');
    doc.setTextColor(150, 150, 150);
    doc.text('Aucune donnée régionale disponible.', M, p2);
  }
  p2 += 10;

  // ── Analyse des escalades ──
  p2 = sectionTitle(doc, p2, 'Analyse des escalades');
  if (escalations) {
    const escStats = [
      { label: 'Total des escalades', value: String(escalations.total_escalations) },
      { label: 'Taux d\'escalade', value: `${escalations.escalation_rate}%` },
      { label: 'Résolu', value: `${escalations.resolved_pct}%` },
      { label: 'Temps moyen de résolution', value: `${escalations.avg_resolution_hours}h` },
    ];
    const escColW = (CW - 12) / 4;
    escStats.forEach((s, i) => {
      const bx = M + i * (escColW + 4);
      doc.setDrawColor(200, 200, 200);
      doc.setLineWidth(0.3);
      doc.rect(bx, p2, escColW, 14);
      doc.setFontSize(12);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(0, 0, 0);
      doc.text(s.value, bx + escColW / 2, p2 + 6, { align: 'center' });
      doc.setFontSize(7);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(100, 100, 100);
      doc.text(s.label.toUpperCase(), bx + escColW / 2, p2 + 11, { align: 'center' });
    });
    p2 += 20;

    // Principales raisons d'escalade
    if (escalations.reasons.length > 0) {
      doc.setFontSize(10);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(0, 0, 0);
      doc.text('Principales raisons d\'escalade', M, p2);
      p2 += 5;
      p2 = tableHead(doc, p2, [
        { label: 'RAISON', x: M },
        { label: 'NOMBRE', x: M + 100 },
        { label: 'POURCENTAGE', x: M + 130 },
      ]);
      const totalReasons = escalations.reasons.reduce((s, r) => s + r.count, 0);
      escalations.reasons.forEach((r, i) => {
        const pctVal = totalReasons > 0 ? Math.round((r.count / totalReasons) * 100) : 0;
        if (i % 2 === 1) {
          doc.setFillColor(245, 245, 245);
          doc.rect(M, p2 - 2, CW, 6, 'F');
        }
        doc.setFontSize(9);
        doc.setFont('helvetica', 'normal');
        doc.setTextColor(0, 0, 0);
        doc.text(r.reason, M, p2 + 1);
        doc.text(String(r.count), M + 100, p2 + 1);
        doc.text(`${pctVal}%`, M + 130, p2 + 1);
        p2 += 6;
      });
    }
  } else {
    doc.setFontSize(9);
    doc.setFont('helvetica', 'italic');
    doc.setTextColor(150, 150, 150);
    doc.text('Aucune donnée d\'escalade disponible.', M, p2);
  }
  p2 += 10;

  // ════════════════════ PAGE 3 ════════════════════
  doc.addPage();
  let p3 = 20;

  // ── Succès vs échec par type ──
  p3 = sectionTitle(doc, p3, 'Succès vs échec par type');
  if (successFailure.length > 0) {
    p3 = tableHead(doc, p3, [
      { label: 'TYPE D\'OPÉRATION', x: M },
      { label: 'SUCCÈS', x: M + 55 },
      { label: 'ÉCHEC', x: M + 85 },
      { label: 'ESCALADE', x: M + 115 },
      { label: 'TOTAL', x: M + 150 },
    ]);
    successFailure.forEach((sf, i) => {
      const total = sf.success + sf.failed + sf.escalated;
      if (i % 2 === 1) {
        doc.setFillColor(245, 245, 245);
        doc.rect(M, p3 - 2, CW, 6, 'F');
      }
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(0, 0, 0);
      doc.text(sf.type, M, p3 + 1);
      doc.text(String(sf.success), M + 55, p3 + 1);
      doc.text(String(sf.failed), M + 85, p3 + 1);
      doc.text(String(sf.escalated), M + 115, p3 + 1);
      doc.text(String(total), M + 150, p3 + 1);
      p3 += 6;
    });
  } else {
    doc.setFontSize(9);
    doc.setFont('helvetica', 'italic');
    doc.setTextColor(150, 150, 150);
    doc.text('Aucune donnée succès/échec disponible.', M, p3);
  }
  p3 += 10;

  // ── Principaux POS problématiques ──
  p3 = sectionTitle(doc, p3, 'Principaux POS problématiques');
  if (topPos.length > 0) {
    p3 = tableHead(doc, p3, [
      { label: '#', x: M },
      { label: 'CODE POS', x: M + 10 },
      { label: 'NOM', x: M + 40 },
      { label: 'RÉGION', x: M + 90 },
      { label: 'PLAINTES', x: M + 120 },
      { label: 'OPÉRATIONS RÉCENTES', x: M + 155 },
    ]);
    topPos.forEach((pos, i) => {
      if (i % 2 === 1) {
        doc.setFillColor(245, 245, 245);
        doc.rect(M, p3 - 2, CW, 6, 'F');
      }
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(0, 0, 0);
      doc.text(String(i + 1), M, p3 + 1);
      doc.text(pos.pos_code, M + 10, p3 + 1);
      doc.text(pos.pos_name, M + 40, p3 + 1);
      doc.text(pos.region, M + 90, p3 + 1);
      doc.text(String(pos.complaint_count), M + 120, p3 + 1);
      doc.text(String(pos.recent_operations), M + 155, p3 + 1);
      p3 += 6;
    });
  } else {
    doc.setFontSize(9);
    doc.setFont('helvetica', 'italic');
    doc.setTextColor(150, 150, 150);
    doc.text('Aucune donnée POS disponible.', M, p3);
  }
  p3 += 10;

  // ── Chronologie des opérations ──
  if (data?.chart_data && data.chart_data.length > 0) {
    p3 = sectionTitle(doc, p3, 'Chronologie des opérations');
    p3 = tableHead(doc, p3, [
      { label: 'PÉRIODE', x: M },
      { label: 'OPÉRATIONS', x: M + 80 },
    ]);
    data.chart_data.forEach((d, i) => {
      if (i % 2 === 1) {
        doc.setFillColor(245, 245, 245);
        doc.rect(M, p3 - 2, CW, 6, 'F');
      }
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(0, 0, 0);
      doc.text(d.label, M, p3 + 1);
      doc.text(String(d.value), M + 80, p3 + 1);
      p3 += 6;
    });
  }

  // ── Add footers ──
  const pageCount = doc.getNumberOfPages();
  addFooter(doc, pageCount);

  doc.save(`SNOC_Analytics_${dateRange.replace(/[^a-zA-Z0-9]/g, '_')}_${today.toISOString().split('T')[0]}.pdf`);
}
