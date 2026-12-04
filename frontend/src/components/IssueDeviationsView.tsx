import React, { useCallback, useEffect, useState } from 'react';
import { Download, RefreshCw } from 'lucide-react';
import { apiFetch, readApiError } from '../api/client';
import type { IssueDeviationReport, UserRole } from '../types';
import './IssueLotPicker.css';

interface Props {
  currentRole: UserRole;
}

const csvCell = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;

/** Report: material issues where the GRN lots differ from the item's FIFO/LIFO proposal. Management and Admin. */
export const IssueDeviationsView: React.FC<Props> = () => {
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [report, setReport] = useState<IssueDeviationReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (from) qs.set('date_from', from);
      if (to) qs.set('date_to', to);
      const res = await apiFetch(`/api/v1/issues/deviations${qs.toString() ? `?${qs}` : ''}`);
      if (!res.ok) {
        setError(await readApiError(res, 'Could not load the deviation report'));
        setReport(null);
      } else {
        setReport((await res.json()) as IssueDeviationReport);
      }
    } catch (e: any) {
      setError(`Network error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }, [from, to]);

  useEffect(() => { void load(); }, [load]);

  const downloadCsv = () => {
    if (!report) return;
    const head = ['Issue date', 'Slip', 'Status', 'Issued by', 'Line', 'Item code', 'Item', 'UOM', 'GRN / lot', 'Quantity', 'Method used', 'Item method', 'Reason', 'Recorded at'];
    const lines = report.rows.map((r) => [r.issue_date, r.issue_slip_number, r.status, r.issued_by, r.line_number, r.item_code, r.item_name, r.uom_code, r.lot_number, r.quantity, r.method_applied, r.master_method, r.reason, r.recorded_at].map(csvCell).join(','));
    const blob = new Blob([[head.map(csvCell).join(','), ...lines].join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `issue-deviations-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  return (
    <div className="erp-view">
      <div className="view-header">
        <div>
          <h2>Issue Deviations</h2>
          <p className="subtitle">Material issued from GRN lots other than the item's FIFO / LIFO proposal: who, which item, which GRN, and why.</p>
        </div>
        <div className="header-actions">
          <button className="erp-btn btn-secondary" onClick={() => void load()}><RefreshCw size={14} className="btn-icon" /> Refresh</button>
          <button className="erp-btn btn-secondary" onClick={downloadCsv} disabled={!report || report.rows.length === 0}><Download size={14} className="btn-icon" /> Download CSV</button>
        </div>
      </div>

      <div className="lots-filters">
        <div><label htmlFor="dev-from">From (issue date)</label><input id="dev-from" type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></div>
        <div><label htmlFor="dev-to">To</label><input id="dev-to" type="date" value={to} onChange={(e) => setTo(e.target.value)} /></div>
        {(from || to) && <button className="erp-btn btn-secondary" onClick={() => { setFrom(''); setTo(''); }}>Clear dates</button>}
      </div>

      {error && <div className="erp-alert alert-danger" role="alert">{error}</div>}

      {report && (
        <div className="lots-report-stats">
          <div className="lots-report-stat"><b>{report.slips}</b><span>Issue slips</span></div>
          <div className="lots-report-stat"><b>{report.lines}</b><span>Lines with a deviation</span></div>
          <div className="lots-report-stat"><b>{Number(report.total_quantity)}</b><span>Quantity from deviating lots</span></div>
        </div>
      )}
      {report?.truncated && <div className="erp-alert alert-danger" role="status">Showing the first {report.rows.length} rows; narrow the dates to see the rest.</div>}

      <div className="erp-table-container">
        <table className="erp-table">
          <thead>
            <tr><th>Date</th><th>Slip</th><th>Item</th><th>GRN / lot</th><th>Qty</th><th>Method</th><th>Reason</th><th>Issued by</th></tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={8} className="text-center p-4">Loading…</td></tr>
            ) : !report || report.rows.length === 0 ? (
              <tr><td colSpan={8} className="text-center p-4">No deviations in this period.</td></tr>
            ) : report.rows.map((r) => (
              <tr key={`${r.issue_id}-${r.line_number}-${r.lot_entry_id}`}>
                <td>{r.issue_date}</td>
                <td className="font-mono font-medium">{r.issue_slip_number}{r.status === 'REVERSED' && <> <span className="lots-badge lots-badge--rev">REVERSED</span></>}</td>
                <td>{r.item_code} — {r.item_name}</td>
                <td className="lots-grn">{r.lot_number}</td>
                <td className="font-mono">{Number(r.quantity)} {r.uom_code}</td>
                <td>{r.method_applied || r.master_method} <span className="lots-sub">(item: {r.master_method})</span></td>
                <td className="lots-reason-text">{r.reason || '—'}</td>
                <td>{r.issued_by}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
