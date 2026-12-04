import React, { useEffect, useState } from 'react';
import { apiFetch, readApiError } from '../api/client';
import type { HeatGrnTrace as HeatGrnTraceData } from '../types';
import './IssueLotPicker.css';

interface Props {
  /** Heat number as stored on the issue slips, e.g. H-5001 (the H- prefix is optional). */
  heat: string;
}

const inr = (v: string | number) => Number(v).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** For one furnace heat: the GRN lots (supplier, invoice, rate) behind every kg of material issued to it. Read only. */
export const HeatGrnTrace: React.FC<Props> = ({ heat }) => {
  const [data, setData] = useState<HeatGrnTraceData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    apiFetch(`/api/v1/issues/heat-trace?heat=${encodeURIComponent(heat)}`)
      .then(async (res) => {
        if (cancelled) return;
        if (!res.ok) setError(await readApiError(res, 'Could not load the GRN trace'));
        else setData((await res.json()) as HeatGrnTraceData);
      })
      .catch((e: Error) => { if (!cancelled) setError(`Network error: ${e.message}`); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [heat]);

  return (
    <div className="lots-trace">
      <div className="lots-trace__head">
        <strong>Material source: GRN trace</strong>
        <span className="lots-sub">Which GRN, supplier and invoice each kg issued to this heat came from</span>
      </div>
      {loading ? (
        <div className="lots-empty">Loading the GRN trace…</div>
      ) : error ? (
        <div className="lots-note lots-note--err">{error}</div>
      ) : !data || (data.rows.length === 0 && data.untraced.length === 0) ? (
        <div className="lots-empty">No material has been issued to this heat yet.</div>
      ) : (
        <>
          {data.rows.length > 0 && (
            <div className="lots-trace__scroll">
              <table className="lots-table">
                <thead>
                  <tr>
                    <th>Material</th><th>GRN / source</th><th>Supplier</th><th>Invoice</th><th>Received</th>
                    <th className="num">Qty</th><th className="num">Rate</th><th className="num">Value (₹)</th><th>Issue slip</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((r) => (
                    <tr key={`${r.issue_id}-${r.line_number}-${r.lot_entry_id}`}>
                      <td>{r.item_code}<span className="lots-oms">{r.item_name}</span></td>
                      <td className="lots-grn">
                        {r.lot_number}
                        {r.lot_source_type !== 'GRN' && <span className="lots-oms">{r.lot_source_type === 'OMS_REJECTION' ? 'rejected castings (remelt)' : r.lot_source_type.toLowerCase().replace(/_/g, ' ')}</span>}
                        {r.is_deviation && <span className="lots-badge lots-badge--dev">DEVIATION</span>}
                      </td>
                      <td>{r.supplier || <span className="lots-sub">—</span>}</td>
                      <td>{r.vendor_invoice_no || <span className="lots-sub">—</span>}</td>
                      <td>{r.received_date}</td>
                      <td className="num">{Number(r.quantity)} {r.uom_code}</td>
                      <td className="num">{r.rate_ex_gst ? inr(r.rate_ex_gst) : <span className="lots-sub">no rate</span>}</td>
                      <td className="num">{r.lot_value ? inr(r.lot_value) : <span className="lots-sub">—</span>}</td>
                      <td className="font-mono">{r.issue_slip_number}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data.rows.length > 0 && (
            <div className="lots-foot">
              <span className="lots-sum">Lot value of material traced: ₹ {inr(data.traced_value)}</span>
              {data.rows_without_rate > 0 && <span className="lots-sub">{data.rows_without_rate} line(s) have no GRN rate and are not valued.</span>}
              <span className="lots-sub">GRN-rate view for traceability; the official heat cost still follows the current costing method.</span>
            </div>
          )}
          {data.untraced.length > 0 && (
            <div className="lots-note lots-note--warn">
              Issued to this heat but no GRN recorded yet (issued before lot tracking; the history backfill assigns them):{' '}
              {data.untraced.map((u) => `${u.issue_slip_number} · ${u.item_code} ${Number(u.quantity)} ${u.uom_code ?? ''}`).join('; ')}
            </div>
          )}
        </>
      )}
    </div>
  );
};
