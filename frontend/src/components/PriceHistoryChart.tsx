import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import type { PurchasePriceHistory } from '../types';

const W = 820;
const H = 240;
const PAD = { l: 56, r: 16, t: 16, b: 34 };

const fmt = (n: number) => n.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Per-kg purchase price of a material at every order (approved GRN), as a line graph plus a table. */
export const PriceHistoryChart: React.FC<{ materialItemId: number }> = ({ materialItemId }) => {
  const [data, setData] = useState<PurchasePriceHistory | null>(null);
  const [error, setError] = useState<string>('');
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    let live = true;
    setData(null);
    setError('');
    apiFetch(`/api/v1/ledger/price-history/${materialItemId}`)
      .then(async (res) => {
        if (!live) return;
        if (res.ok) setData(await res.json());
        else setError('Could not load the price history.');
      })
      .catch(() => live && setError('Could not load the price history.'));
    return () => {
      live = false;
    };
  }, [materialItemId]);

  if (error) return <div className="p-4 text-center text-red-700">{error}</div>;
  if (!data) return <div className="p-4 text-center">Loading price history...</div>;
  if (data.points.length === 0) {
    return <div className="p-4 text-center text-slate-500">No approved receipts for this material yet.</div>;
  }

  const priced = data.points
    .map((p, i) => ({ p, i, v: p.rate_per_kg === null || p.rate_per_kg === undefined ? null : Number(p.rate_per_kg) }))
    .filter((x): x is { p: PurchasePriceHistory['points'][number]; i: number; v: number } => x.v !== null);

  const n = data.points.length;
  const xAt = (i: number) => PAD.l + (n === 1 ? (W - PAD.l - PAD.r) / 2 : (i * (W - PAD.l - PAD.r)) / (n - 1));
  const vals = priced.map((x) => x.v);
  const lo = vals.length ? Math.min(...vals) : 0;
  const hi = vals.length ? Math.max(...vals) : 1;
  const span = hi - lo || Math.max(hi * 0.1, 1);
  const yMin = lo - span * 0.15;
  const yMax = hi + span * 0.15;
  const yAt = (v: number) => PAD.t + ((yMax - v) / (yMax - yMin)) * (H - PAD.t - PAD.b);
  const path = priced.map((x, k) => `${k === 0 ? 'M' : 'L'}${xAt(x.i)},${yAt(x.v)}`).join(' ');
  const ticks = [0, 1, 2, 3].map((k) => yMin + ((yMax - yMin) * k) / 3);
  const active = hover !== null ? data.points[hover] : null;

  return (
    <div className="price-chart">
      <div className="price-chart-kpis">
        <span>Latest: <strong>{data.latest_rate_per_kg != null ? `Rs ${fmt(Number(data.latest_rate_per_kg))}/kg` : '—'}</strong></span>
        <span>Lowest: <strong>{data.min_rate_per_kg != null ? `Rs ${fmt(Number(data.min_rate_per_kg))}` : '—'}</strong></span>
        <span>Highest: <strong>{data.max_rate_per_kg != null ? `Rs ${fmt(Number(data.max_rate_per_kg))}` : '—'}</strong></span>
        <span>Orders: <strong>{n}</strong></span>
      </div>
      {priced.length === 0 ? (
        <div className="p-4 text-center text-slate-500">No per-kg price is recorded on these receipts.</div>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} className="price-chart-svg" role="img" aria-label="Purchase price per kg by order date">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={yAt(t)} y2={yAt(t)} stroke="#e2e8f0" />
              <text x={PAD.l - 6} y={yAt(t) + 4} textAnchor="end" fontSize="11" fill="#64748b">{fmt(t)}</text>
            </g>
          ))}
          <path d={path} fill="none" stroke="#2563eb" strokeWidth="2" />
          {priced.map((x) => (
            <circle
              key={x.p.grn_id + '-' + x.i}
              cx={xAt(x.i)}
              cy={yAt(x.v)}
              r={hover === x.i ? 6 : 4}
              fill="#2563eb"
              onMouseEnter={() => setHover(x.i)}
              onMouseLeave={() => setHover(null)}
            />
          ))}
          {[0, Math.floor((n - 1) / 2), n - 1]
            .filter((v, k, a) => a.indexOf(v) === k)
            .map((i) => (
              <text key={i} x={xAt(i)} y={H - 10} textAnchor="middle" fontSize="11" fill="#64748b">
                {data.points[i].receipt_date}
              </text>
            ))}
        </svg>
      )}
      {active && (
        <div className="price-chart-tip">
          {active.receipt_date} · {active.grn_number} · {active.vendor_name || 'No vendor'} · Rs {active.rate_per_kg != null ? fmt(Number(active.rate_per_kg)) : '—'}/kg
        </div>
      )}
      <div className="erp-table-container max-h-64 overflow-y-auto">
        <table className="erp-table text-xs">
          <thead>
            <tr>
              <th>Date</th>
              <th>GRN #</th>
              <th>Vendor</th>
              <th>PO / Ref</th>
              <th>Qty</th>
              <th>Rate / UOM</th>
              <th>Rate / kg</th>
            </tr>
          </thead>
          <tbody>
            {[...data.points].reverse().map((p, i) => (
              <tr key={p.grn_id + '-' + i}>
                <td>{p.receipt_date}</td>
                <td className="font-mono font-medium">{p.grn_number}</td>
                <td>{p.vendor_name || '—'}</td>
                <td>{p.po_reference || '—'}</td>
                <td className="font-mono">{p.quantity} {p.uom_code}</td>
                <td className="font-mono">{p.rate_per_uom != null ? fmt(Number(p.rate_per_uom)) : '—'}</td>
                <td className="font-mono font-semibold">{p.rate_per_kg != null ? fmt(Number(p.rate_per_kg)) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
