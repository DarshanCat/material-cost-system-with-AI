import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { CheckCircle2, ClipboardCheck, Clock, PackageCheck, RefreshCw, Search, Send, X } from 'lucide-react';
import { apiFetch, readApiError } from '../api/client';
import type { UserRole } from '../types';
import './OmsRejectionsView.css';

interface RejectionGrn {
  id: number;
  grn_number: string;
  pieces_received: number;
  weight_kg: string;
  remarks: string | null;
  created_by: string;
  created_at: string;
  oms_sync_status: 'PENDING' | 'SENT';
  oms_sync_error: string | null;
}

interface RejectionDecision {
  decision: 'CONVERSION' | 'MELTING';
  decided_by: string;
  decided_at: string | null;
  conversion_wo_number: string | null;
  destination_part_number: string | null;
  remarks: string | null;
}

interface MeltingStock {
  weight_kg: string;
  pieces: number;
  posted_at: string;
  item_code: string | null;
  item_name: string | null;
  ledger_entry_number: string | null;
}

interface OmsNotice {
  id: number;
  mrb_number: string;
  work_order_number: string | null;
  part_number: string | null;
  part_name: string | null;
  heat_number: string | null;
  pieces: number;
  reason: string | null;
  defect_code: string | null;
  reviewed_by: string | null;
  status: 'AWAITING_GRN' | 'GRN_DONE';
  received_at: string;
  grn: RejectionGrn | null;
  decision: RejectionDecision | null;
  melting_stock: MeltingStock | null;
}

type Filter = 'ALL' | 'AWAITING_GRN' | 'GRN_DONE';

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'ALL', label: 'All lots' },
  { key: 'AWAITING_GRN', label: 'Awaiting GRN' },
  { key: 'GRN_DONE', label: 'GRN done' },
];

function fmtDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? '—'
    : d.toLocaleString(undefined, { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function fmtKg(v: string): string {
  const n = Number(v);
  return Number.isFinite(n) ? `${n.toLocaleString(undefined, { maximumFractionDigits: 4 })} kg` : '—';
}

interface Props {
  currentRole: UserRole;
}

/**
 * Lots the OMS quality board rejected, reported to MMS. Stores counts each lot by hand (pieces + weight) and books a rejection GRN.
 * The GRN is a record only: it does not change stock or costing. It is sent to OMS, which shows "GRN done".
 */
export function OmsRejectionsView({ currentRole }: Props) {
  const [rows, setRows] = useState<OmsNotice[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');
  const [filter, setFilter] = useState<Filter>('ALL');
  const [query, setQuery] = useState('');
  const [resending, setResending] = useState(false);

  // GRN dialog
  const [lot, setLot] = useState<OmsNotice | null>(null);
  const [counted, setCounted] = useState('');
  const [weight, setWeight] = useState('');
  const [remarks, setRemarks] = useState('');
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!lot) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !saving) setLot(null); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [lot, saving]);

  const canBook = currentRole === 'Stores';   // the server allows only Stores (not even Admin)

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    setError('');
    try {
      const res = await apiFetch('/api/v1/oms-notices');
      if (!res.ok) throw new Error(await readApiError(res, 'Could not load OMS rejections.'));
      setRows(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load OMS rejections.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = setInterval(() => void load(true), 30000);   // new lots from OMS appear without pressing Refresh
    return () => clearInterval(timer);
  }, [load]);

  const stats = useMemo(() => ({
    total: rows.length,
    awaiting: rows.filter((r) => r.status === 'AWAITING_GRN').length,
    done: rows.filter((r) => r.status === 'GRN_DONE').length,
    notSent: rows.filter((r) => r.grn && r.grn.oms_sync_status !== 'SENT').length,
    meltingKg: rows.reduce((sum, r) => sum + (r.melting_stock ? Number(r.melting_stock.weight_kg) || 0 : 0), 0),
    meltingLots: rows.filter((r) => r.melting_stock).length,
  }), [rows]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows.filter((r) => {
      if (filter !== 'ALL' && r.status !== filter) return false;
      if (!q) return true;
      return [r.mrb_number, r.work_order_number, r.part_number, r.part_name, r.heat_number, r.grn?.grn_number, r.defect_code]
        .some((v) => (v ?? '').toLowerCase().includes(q));
    });
  }, [rows, filter, query]);

  const openDialog = (n: OmsNotice) => {
    setLot(n);
    setCounted('');          // deliberately empty: Stores must count and type it
    setWeight('');
    setRemarks('');
    setFormError('');
  };

  const countedNum = counted.trim() === '' ? NaN : Number(counted);
  const differs = lot !== null && Number.isInteger(countedNum) && countedNum !== lot.pieces;

  const validate = (): string => {
    if (!lot) return 'No lot selected.';
    if (!Number.isInteger(countedNum) || countedNum < 1) return 'Enter the pieces you counted (a whole number, at least 1).';
    if (countedNum > lot.pieces) return `You counted ${countedNum}, but OMS reported only ${lot.pieces}.`;
    const w = Number(weight);
    if (weight.trim() === '' || !Number.isFinite(w) || w <= 0) return 'Enter the weight in kg (more than 0).';
    if (differs && remarks.trim() === '') return `You counted ${countedNum} but OMS reported ${lot.pieces}. Say why in Remarks.`;
    return '';
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!lot || saving) return;
    const problem = validate();
    if (problem) { setFormError(problem); return; }
    setSaving(true);
    setFormError('');
    try {
      const res = await apiFetch(`/api/v1/oms-notices/${lot.id}/grn`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pieces_received: countedNum, weight_kg: weight.trim(), remarks: remarks.trim() || null }),
      });
      if (!res.ok) throw new Error(await readApiError(res, 'Could not create the GRN.'));
      const grn: RejectionGrn = await res.json();
      setLot(null);
      setToast(`GRN ${grn.grn_number} created for ${lot.work_order_number ?? lot.mrb_number}.`);
      await load(true);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Could not create the GRN.');
    } finally {
      setSaving(false);
    }
  };

  const resend = async () => {
    setResending(true);
    setError('');
    try {
      const res = await apiFetch('/api/v1/oms-notices/grn-sync/retry', { method: 'POST' });
      if (!res.ok) throw new Error(await readApiError(res, 'Could not resend to OMS.'));
      const out: { sent: number; enabled: boolean } = await res.json();
      setToast(out.enabled ? (out.sent ? `${out.sent} GRN(s) sent to OMS.` : 'Nothing could be sent to OMS right now. See the reason in the GRN column.') : 'The OMS link is switched off.');
      await load(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend to OMS.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="erp-view">
      <div className="view-header">
        <div>
          <h2 className="module-title">OMS Rejections</h2>
          <p className="module-subtitle">
            Lots the OMS quality board rejected for melting or conversion. Count each lot, then create its rejection GRN.
            The GRN is a record only: it does not change stock or costing. OMS is told automatically.
          </p>
        </div>
        <div className="header-actions">
          {canBook && stats.notSent > 0 && (
            <button className="erp-btn btn-secondary" onClick={() => void resend()} disabled={resending}>
              <Send size={14} className="btn-icon" /> {resending ? 'Sending…' : `Resend to OMS (${stats.notSent})`}
            </button>
          )}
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
      {error && (
        <div className="omsrej-banner omsrej-banner--err" role="alert">
          <span>{error}</span>
          <button aria-label="Dismiss" onClick={() => setError('')}><X size={14} /></button>
        </div>
      )}

      <div className="omsrej-stats">
        <div className="omsrej-stat">
          <div className="omsrej-stat__label">Lots from OMS</div>
          <div className="omsrej-stat__value">{stats.total}</div>
          <div className="omsrej-stat__hint">All rejected lots received</div>
        </div>
        <div className="omsrej-stat omsrej-stat--amber">
          <div className="omsrej-stat__label">Awaiting GRN</div>
          <div className="omsrej-stat__value">{stats.awaiting}</div>
          <div className="omsrej-stat__hint">To count and book</div>
        </div>
        <div className="omsrej-stat omsrej-stat--green">
          <div className="omsrej-stat__label">GRN done</div>
          <div className="omsrej-stat__value">{stats.done}</div>
          <div className="omsrej-stat__hint">Booked by Stores</div>
        </div>
        <div className="omsrej-stat omsrej-stat--amber">
          <div className="omsrej-stat__label">In melting stock</div>
          <div className="omsrej-stat__value">{stats.meltingKg.toLocaleString(undefined, { maximumFractionDigits: 2 })} kg</div>
          <div className="omsrej-stat__hint">{stats.meltingLots} lot{stats.meltingLots === 1 ? '' : 's'} sent by the Planner</div>
        </div>
        <div className={`omsrej-stat ${stats.notSent ? 'omsrej-stat--red' : 'omsrej-stat--blue'}`}>
          <div className="omsrej-stat__label">GRN not yet sent to OMS</div>
          <div className="omsrej-stat__value">{stats.notSent}</div>
          <div className="omsrej-stat__hint">{stats.notSent ? 'Use Resend to OMS' : 'OMS is up to date'}</div>
        </div>
      </div>

      <div className="omsrej-toolbar">
        <div className="omsrej-search">
          <Search size={16} />
          <input
            type="text"
            aria-label="Search rejected lots"
            placeholder="Search work order, MRB, part, heat or GRN…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <div className="omsrej-pills" role="tablist" aria-label="Filter lots">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              role="tab"
              aria-selected={filter === f.key}
              className={`omsrej-pill ${filter === f.key ? 'omsrej-pill--on' : ''}`}
              onClick={() => setFilter(f.key)}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <div className="erp-table-container">
        <table className="erp-table omsrej-table">
          <thead>
            <tr>
              <th>Work order</th>
              <th>Part · Heat</th>
              <th className="num">OMS rejected (pcs)</th>
              <th>Defect / reason</th>
              <th>Status</th>
              <th>Rejection GRN</th>
              <th>Planner decision</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {visible.length === 0 && (
              <tr>
                <td colSpan={8} className="omsrej-empty">
                  {loading ? 'Loading…' : rows.length === 0 ? 'No rejected lots received from OMS yet.' : 'No lots match this filter.'}
                </td>
              </tr>
            )}
            {visible.map((n) => (
              <tr key={n.id}>
                <td>
                  <span className="omsrej-main">{n.work_order_number ?? '—'}</span>
                  <span className="omsrej-sub">{n.mrb_number} · {fmtDate(n.received_at)}</span>
                </td>
                <td>
                  <span className="omsrej-main">{n.part_number ?? '—'}</span>
                  {n.part_name ? <span className="omsrej-sub">{n.part_name}</span> : null}
                  <span className="omsrej-sub">Heat {n.heat_number ?? '—'}</span>
                </td>
                <td className="num"><span className="omsrej-main">{n.pieces}</span></td>
                <td>
                  <span className="omsrej-main">{n.defect_code ?? '—'}</span>
                  {n.reason ? <span className="omsrej-sub">{n.reason}</span> : null}
                  {n.reviewed_by ? <span className="omsrej-sub">Decided by {n.reviewed_by}</span> : null}
                </td>
                <td>
                  {n.status === 'GRN_DONE'
                    ? <span className="omsrej-chip omsrej-chip--green"><PackageCheck size={12} /> GRN done</span>
                    : <span className="omsrej-chip omsrej-chip--amber"><Clock size={12} /> Awaiting GRN</span>}
                </td>
                <td>
                  {n.grn ? (
                    <>
                      <span className="omsrej-grn">{n.grn.grn_number}</span>
                      <span className="omsrej-sub">
                        <strong>{n.grn.pieces_received}</strong> pcs counted
                        {n.grn.pieces_received !== n.pieces ? <span className="omsrej-short"> ({n.pieces - n.grn.pieces_received} short)</span> : null}
                        {' · '}<strong>{fmtKg(n.grn.weight_kg)}</strong>
                      </span>
                      {n.grn.remarks ? <span className="omsrej-sub">{n.grn.remarks}</span> : null}
                      {n.grn.oms_sync_status === 'SENT'
                        ? <span className="omsrej-ok">✓ Sent to OMS</span>
                        : <span className="omsrej-bad" title={n.grn.oms_sync_error ?? ''}>Not yet sent to OMS{n.grn.oms_sync_error ? ` — ${n.grn.oms_sync_error}` : ''}</span>}
                    </>
                  ) : <span className="omsrej-sub">—</span>}
                </td>
                <td>
                  {n.decision?.decision === 'MELTING' ? (
                    <>
                      <span className="omsrej-chip omsrej-chip--amber">Melting</span>
                      {n.melting_stock ? (
                        <span className="omsrej-sub">
                          <strong>{Number(n.melting_stock.weight_kg).toLocaleString(undefined, { maximumFractionDigits: 4 })} kg</strong> in stock
                          {n.melting_stock.item_code ? ` · ${n.melting_stock.item_code}` : ''}
                          {n.melting_stock.ledger_entry_number ? ` · ${n.melting_stock.ledger_entry_number}` : ''}
                        </span>
                      ) : null}
                      <span className="omsrej-sub">Issue it from Material Issue</span>
                    </>
                  ) : n.decision?.decision === 'CONVERSION' ? (
                    <>
                      <span className="omsrej-chip omsrej-chip--green">Conversion</span>
                      <span className="omsrej-sub">Work order {n.decision.conversion_wo_number ?? '—'}{n.decision.destination_part_number ? ` · ${n.decision.destination_part_number}` : ''}</span>
                      <span className="omsrej-sub">Handled in OMS, no stock here</span>
                    </>
                  ) : n.status === 'GRN_DONE' ? (
                    <span className="omsrej-sub">Waiting for the Planner in OMS</span>
                  ) : <span className="omsrej-sub">—</span>}
                  {n.decision ? <span className="omsrej-sub">by {n.decision.decided_by}{n.decision.decided_at ? ` · ${fmtDate(n.decision.decided_at)}` : ''}</span> : null}
                </td>
                <td>
                  {n.status === 'AWAITING_GRN'
                    ? (canBook
                        ? <button className="erp-btn btn-sm btn-primary" onClick={() => openDialog(n)}>
                            <ClipboardCheck size={12} className="btn-icon" /> Create GRN
                          </button>
                        : <span className="omsrej-sub">Stores books this</span>)
                    : <span className="omsrej-sub">{n.grn ? `By ${n.grn.created_by}` : ''}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {lot && (
        <div className="modal-backdrop" onClick={() => !saving && setLot(null)}>
          <div className="modal-content omsrej-modal" role="dialog" aria-modal="true" aria-labelledby="omsrej-title" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h3 id="omsrej-title" className="modal-title">Create rejection GRN</h3>
                <p className="omsrej-modal-sub">{lot.work_order_number ?? '—'} · {lot.mrb_number}</p>
              </div>
              <button type="button" className="modal-close-btn" aria-label="Close" onClick={() => !saving && setLot(null)}><X size={20} /></button>
            </div>
            <form onSubmit={submit} noValidate>
              <div className="modal-body">
                <dl className="omsrej-facts">
                  <div><dt>Part</dt><dd>{lot.part_number ?? '—'}</dd><small>{lot.part_name ?? ''}</small></div>
                  <div><dt>Heat</dt><dd>{lot.heat_number ?? '—'}</dd></div>
                  <div><dt>Defect</dt><dd>{lot.defect_code ?? '—'}</dd></div>
                  <div className="omsrej-facts__key"><dt>OMS rejected</dt><dd>{lot.pieces} pcs</dd></div>
                </dl>

                <div className="omsrej-fields">
                  <div className="omsrej-field">
                    <label htmlFor="grn-counted">Pieces counted <span className="req">*</span></label>
                    <div className="omsrej-input">
                      <input
                        id="grn-counted" type="number" inputMode="numeric" min={1} max={lot.pieces} step={1} autoFocus
                        value={counted} onChange={(e) => setCounted(e.target.value)} placeholder={`1 – ${lot.pieces}`}
                      />
                      <span className="omsrej-input__unit">pcs</span>
                    </div>
                    <small>Count the physical pieces. Not pre-filled.</small>
                  </div>
                  <div className="omsrej-field">
                    <label htmlFor="grn-weight">Weight <span className="req">*</span></label>
                    <div className="omsrej-input">
                      <input
                        id="grn-weight" type="number" inputMode="decimal" min={0} step="0.001"
                        value={weight} onChange={(e) => setWeight(e.target.value)} placeholder="e.g. 125.5"
                      />
                      <span className="omsrej-input__unit">kg</span>
                    </div>
                    <small>Total weight of the counted pieces.</small>
                  </div>
                </div>

                {Number.isInteger(countedNum) && countedNum >= 1 && (
                  <div className={`omsrej-match ${differs ? 'omsrej-match--diff' : 'omsrej-match--ok'}`}>
                    {countedNum > lot.pieces
                      ? `More than OMS reported (${lot.pieces}). Please recount.`
                      : differs
                        ? `${lot.pieces - countedNum} short of the ${lot.pieces} OMS reported. Please explain below.`
                        : `Matches the ${lot.pieces} pieces OMS reported.`}
                  </div>
                )}

                <div className="omsrej-field">
                  <label htmlFor="grn-remarks">Remarks {differs ? <span className="req">*</span> : <span className="opt">(optional)</span>}</label>
                  <textarea
                    id="grn-remarks" rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)}
                    placeholder={differs ? 'Why is the count different from OMS?' : 'Anything Stores should note'}
                  />
                </div>

                {formError && <div className="omsrej-banner omsrej-banner--err" role="alert"><span>{formError}</span></div>}
                <p className="omsrej-note">This GRN is a record only. It does not change stock or costing, and OMS is told automatically.</p>
              </div>
              <div className="modal-footer">
                <button type="button" className="erp-btn btn-secondary" onClick={() => setLot(null)} disabled={saving}>Cancel</button>
                <button type="submit" className="erp-btn btn-primary" disabled={saving}>{saving ? 'Creating…' : 'Create GRN'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
