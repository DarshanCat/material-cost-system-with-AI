import { useCallback, useEffect, useMemo, useState } from 'react';
import { CheckCircle2, PackageCheck, RefreshCw, X } from 'lucide-react';
import { apiFetch, readApiError } from '../api/client';
import type { UserRole } from '../types';
import { hasPermission } from '../auth/permissions';
import './OmsRejectionsView.css';

interface Reservation {
  id: number;
  oms_wo_id: string;
  oms_wo_number: string | null;
  oar_reference: string | null;
  item_code: string | null;
  item_name: string | null;
  grn_number: string | null;
  pieces: string;
  status: 'RESERVED' | 'ISSUED' | 'CANCELLED';
  issue_slip_number: string | null;
  issued_at: string | null;
  cancel_reason: string | null;
  created_at: string;
}
interface Department { id: number; code: string; name: string }
type Filter = 'RESERVED' | 'ISSUED' | 'CANCELLED' | 'ALL';

interface Props { currentRole: UserRole }

const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString(undefined, { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—');

/** Conversion material the OMS Planner reserved for a work order. Stores issues exactly the reserved pieces from the reserved GRN. */
export function ConversionReservationsView({ currentRole }: Props) {
  const [rows, setRows] = useState<Reservation[]>([]);
  const [depts, setDepts] = useState<Department[]>([]);
  const [filter, setFilter] = useState<Filter>('RESERVED');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');
  const [target, setTarget] = useState<Reservation | null>(null);
  const [deptId, setDeptId] = useState('');
  const [saving, setSaving] = useState(false);

  const canIssue = hasPermission(currentRole, 'issue:create');

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError('');
    try {
      const res = await apiFetch('/api/v1/conversion-reservations');
      if (!res.ok) throw new Error(await readApiError(res, 'Could not load conversion reservations.'));
      setRows(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load conversion reservations.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(true), 30000);   // new reservations from the Planner appear without Refresh
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    apiFetch('/api/v1/departments').then((r) => (r.ok ? r.json() : [])).then(setDepts).catch(() => {});
  }, []);

  const shown = useMemo(() => rows.filter((r) => filter === 'ALL' || r.status === filter), [rows, filter]);
  const waiting = rows.filter((r) => r.status === 'RESERVED').length;

  const issue = async () => {
    if (!target || !deptId || saving) return;
    setSaving(true);
    setError('');
    try {
      const res = await apiFetch(`/api/v1/conversion-reservations/${target.id}/issue`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ receiving_department_id: Number(deptId) }),
      });
      if (!res.ok) throw new Error(await readApiError(res, 'Could not issue.'));
      const done: Reservation = await res.json();
      setToast(`Issued ${Number(done.pieces)} pieces from ${done.grn_number} for ${done.oms_wo_number ?? done.oms_wo_id}. Slip ${done.issue_slip_number}.`);
      setTarget(null);
      await load(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not issue.');
      setTarget(null);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="erp-view">
      <div className="view-header">
        <div>
          <h2 className="module-title">Conversion Reservations</h2>
          <p className="module-subtitle">
            Pieces the OMS Planner reserved for a work order. Issue exactly the reserved pieces from the GRN shown. The issue is posted as a normal
            material issue slip and OMS sees it as issued.
          </p>
        </div>
        <div className="header-actions">
          <button className="erp-btn btn-secondary" onClick={() => void load()} disabled={loading}>
            <RefreshCw size={14} className="btn-icon" /> {loading ? 'Loading…' : 'Refresh'}
          </button>
        </div>
      </div>

      {toast && (
        <div className="omsrej-banner omsrej-banner--ok" role="status">
          <CheckCircle2 size={16} /> <span>{toast}</span>
          <button aria-label="Dismiss" onClick={() => setToast('')}><X size={14} /></button>
        </div>
      )}
      {error && <div className="omsrej-banner omsrej-banner--err" role="alert"><span>{error}</span></div>}

      <div className="omsrej-toolbar">
        <div className="omsrej-pills" role="tablist" aria-label="Filter reservations">
          {(['RESERVED', 'ISSUED', 'CANCELLED', 'ALL'] as Filter[]).map((f) => (
            <button key={f} role="tab" aria-selected={filter === f} className={`omsrej-pill ${filter === f ? 'omsrej-pill--on' : ''}`} onClick={() => setFilter(f)}>
              {f === 'RESERVED' ? `Waiting to issue (${waiting})` : f === 'ISSUED' ? 'Issued' : f === 'CANCELLED' ? 'Cancelled' : 'All'}
            </button>
          ))}
        </div>
      </div>

      <div className="erp-table-container">
        <table className="erp-table omsrej-table">
          <thead>
            <tr><th>Work order</th><th>OAR</th><th>Item</th><th>GRN</th><th>Pieces</th><th>Status</th><th>Issue slip</th><th>Reserved</th><th /></tr>
          </thead>
          <tbody>
            {shown.length === 0 && <tr><td colSpan={9} className="text-muted">Nothing here.</td></tr>}
            {shown.map((r) => (
              <tr key={r.id}>
                <td><b>{r.oms_wo_number ?? r.oms_wo_id}</b></td>
                <td>{r.oar_reference ?? '—'}</td>
                <td>{r.item_name ?? r.item_code}<div className="text-muted">{r.item_code}</div></td>
                <td>{r.grn_number ?? '—'}</td>
                <td>{Number(r.pieces)}</td>
                <td>{r.status === 'RESERVED' ? 'Waiting to issue' : r.status === 'ISSUED' ? 'Issued' : `Cancelled${r.cancel_reason ? `: ${r.cancel_reason}` : ''}`}</td>
                <td>{r.issue_slip_number ?? '—'}</td>
                <td>{fmt(r.created_at)}</td>
                <td>
                  {r.status === 'RESERVED' && canIssue && (
                    <button className="erp-btn btn-sm btn-primary" onClick={() => { setTarget(r); setDeptId(''); }}>
                      <PackageCheck size={14} className="btn-icon" /> Issue
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {target && (
        <div className="modal-backdrop" onClick={() => !saving && setTarget(null)}>
          <div className="modal-content omsrej-modal" role="dialog" aria-modal="true" aria-labelledby="convres-title" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h3 id="convres-title" className="modal-title">Issue {Number(target.pieces)} pieces of {target.item_name}</h3>
                <p className="omsrej-modal-sub">GRN {target.grn_number} · work order {target.oms_wo_number ?? target.oms_wo_id}{target.oar_reference ? ` · OAR ${target.oar_reference}` : ''}</p>
              </div>
              <button type="button" className="modal-close-btn" aria-label="Close" onClick={() => !saving && setTarget(null)}><X size={20} /></button>
            </div>
            <div className="modal-body">
              <div className="omsrej-field">
                <label htmlFor="convres-dept">Issue to department <span className="req">*</span></label>
                <select id="convres-dept" value={deptId} onChange={(e) => setDeptId(e.target.value)}>
                  <option value="">Choose…</option>
                  {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <p className="omsrej-note">Exactly the reserved pieces are issued from this GRN. The slip carries the work order, OAR and GRN.</p>
            </div>
            <div className="modal-footer">
              <button type="button" className="erp-btn btn-secondary" onClick={() => setTarget(null)} disabled={saving}>Cancel</button>
              <button type="button" className="erp-btn btn-primary" onClick={() => void issue()} disabled={!deptId || saving}>{saving ? 'Issuing…' : 'Issue'}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
