import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { apiFetch, readApiError } from '../api/client';
import type { ItemLots, StockLot } from '../types';
import './IssueLotPicker.css';

/** What the form needs from one line's lot picker. Sent to the server as method / override_reason / allocations. */
export interface LotChoice {
  /** The form must not submit while this is true. */
  blocked: boolean;
  message?: string;
  /** Only set when different from the item's master method. */
  method?: 'FIFO' | 'LIFO';
  override_reason?: string;
  /** Only set when Stores edited the takes by hand; otherwise the server proposes the lots when posting. */
  allocations?: { lot_entry_id: number; quantity: string }[];
}

interface Props {
  itemId: number;
  quantity: string;
  /** Bump to reload balances (e.g. after the server said a lot was used by someone else). */
  reloadKey: number;
  onChange: (choice: LotChoice | null) => void;
}

const EPS = 0.00005;
const r4 = (n: number) => Math.round(n * 10000) / 10000;
const num = (s: string | number | null | undefined) => {
  const n = Number(s);
  return Number.isFinite(n) ? n : 0;
};

/** Walk the ordered lots and take min(lot remaining, still needed): the same rule the server uses. */
function propose(lots: StockLot[], qty: number): Map<number, number> {
  const out = new Map<number, number>();
  let need = qty;
  for (const l of lots) {
    if (need <= EPS) break;
    const take = Math.min(num(l.quantity_remaining), need);
    if (take > EPS) {
      out.set(l.lot_entry_id, r4(take));
      need = r4(need - take);
    }
  }
  return out;
}

const sameTakes = (a: Map<number, number>, b: Map<number, number>) => {
  const ids = new Set([...a.keys(), ...b.keys()]);
  for (const id of ids) if (Math.abs((a.get(id) ?? 0) - (b.get(id) ?? 0)) > EPS) return false;
  return true;
};

export const IssueLotPicker: React.FC<Props> = ({ itemId, quantity, reloadKey, onChange }) => {
  const [master, setMaster] = useState<ItemLots | null>(null);
  const [alt, setAlt] = useState<ItemLots | null>(null);
  const [method, setMethod] = useState<'FIFO' | 'LIFO'>('FIFO');
  const [manual, setManual] = useState<Record<number, string> | null>(null);
  const [reason, setReason] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [localReload, setLocalReload] = useState(0);

  const load = useCallback(async (m?: 'FIFO' | 'LIFO'): Promise<ItemLots | null> => {
    const res = await apiFetch(`/api/v1/items/${itemId}/lots${m ? `?method=${m}` : ''}`);
    if (!res.ok) throw new Error(await readApiError(res, 'Could not load the GRN lots'));
    return (await res.json()) as ItemLots;
  }, [itemId]);

  // (Re)load the master-method lots when the item changes or a reload is asked for.
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    setManual(null);
    setReason('');
    setAlt(null);
    load()
      .then((d) => { if (!cancelled && d) { setMaster(d); setMethod(d.master_method); } })
      .catch((e: Error) => { if (!cancelled) setLoadError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [load, reloadKey, localReload]);

  // Lots in the other method's order, only when Stores switches method.
  useEffect(() => {
    if (!master || method === master.master_method) { setAlt(null); return; }
    let cancelled = false;
    load(method).then((d) => { if (!cancelled) setAlt(d); }).catch((e: Error) => { if (!cancelled) setLoadError(e.message); });
    return () => { cancelled = true; };
  }, [master, method, load]);

  const qty = r4(num(quantity));
  const lots: StockLot[] = master ? (method === master.master_method ? master.lots : (alt?.lots ?? [])) : [];
  const masterProposal = useMemo(() => propose(master?.lots ?? [], qty), [master, qty]);
  const methodProposal = useMemo(() => propose(lots, qty), [lots, qty]);
  const takes: Map<number, number> = useMemo(() => {
    if (!manual) return methodProposal;
    const m = new Map<number, number>();
    for (const [id, v] of Object.entries(manual)) m.set(Number(id), r4(num(v)));
    return m;
  }, [manual, methodProposal]);

  const sum = r4([...takes.values()].reduce((a, b) => a + b, 0));
  const available = r4(lots.reduce((a, l) => a + num(l.quantity_remaining), 0));
  const deviation = !!master && (method !== master.master_method || !sameTakes(takes, masterProposal));
  const overTake = lots.some((l) => (takes.get(l.lot_entry_id) ?? 0) - num(l.quantity_remaining) > EPS);

  let message: string | undefined;
  if (loading || !master || (method !== master.master_method && !alt)) message = 'Loading GRN lots…';
  else if (qty <= 0) message = 'Enter the quantity to fill the takes.';
  else if (available + EPS < qty) message = `GRN lots hold only ${available} of the ${qty} requested.`;
  else if (manual && Math.abs(sum - qty) > EPS) message = `The takes add up to ${sum}, but the quantity is ${qty}.`;
  else if (overTake) message = 'A take is more than the lot has left.';
  else if (deviation && !reason.trim()) message = 'The lots differ from the item\'s ' + master.master_method + ' proposal: give a reason.';

  const choice: LotChoice | null = useMemo(() => {
    if (!master || !master.lots_required) return null;
    return {
      blocked: !!message,
      message,
      method: method !== master.master_method ? method : undefined,
      override_reason: deviation ? reason.trim() || undefined : undefined,
      allocations: manual
        ? [...takes.entries()].filter(([, q]) => q > EPS).map(([id, q]) => ({ lot_entry_id: id, quantity: String(q) }))
        : undefined,
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [master, method, deviation, reason, manual, takes, message]);

  useEffect(() => { onChange(choice); }, [choice]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onChange(null), []); // eslint-disable-line react-hooks/exhaustive-deps

  if (loadError) {
    return <div className="lots-picker"><div className="lots-note lots-note--err">{loadError} <button type="button" className="lots-link" onClick={() => setLocalReload((n) => n + 1)}>Try again</button></div></div>;
  }
  if (master && !master.lots_required) return null;       // lot selection is not switched on: the form works as before

  const editTake = (id: number, value: string) => {
    const base: Record<number, string> = manual ?? Object.fromEntries([...methodProposal.entries()].map(([k, v]) => [k, String(v)]));
    setManual({ ...base, [id]: value });
  };

  return (
    <div className="lots-picker">
      <div className="lots-head">
        <span className="lots-title">GRN lots</span>
        <span className="lots-sub">Master method (set by Management): <b>{master?.master_method ?? '…'}</b></span>
        <span className="lots-method" role="group" aria-label="How to choose the lots for this line">
          {(['FIFO', 'LIFO'] as const).map((m) => (
            <button key={m} type="button" className={!manual && method === m ? 'is-on' : ''} onClick={() => { setMethod(m); setManual(null); }}>{m}</button>
          ))}
          <button type="button" className={manual ? 'is-on' : ''} onClick={() => setManual({})}>Manual</button>
        </span>
        <span className="lots-spacer" />
        {manual && <button type="button" className="lots-link" onClick={() => setManual(null)}>Back to {method}</button>}
        <button type="button" className="lots-link" onClick={() => setLocalReload((n) => n + 1)}>Reload lots</button>
      </div>

      <div className="lots-hint">
        {manual
          ? 'Manual: type how much to take from each GRN. The takes must add up to the quantity; a reason is needed if it differs from the master method.'
          : `${method}: the system fills the takes from the ${method === 'FIFO' ? 'oldest' : 'newest'} GRN first. Switch to Manual to choose GRNs yourself.`}
      </div>
      {lots.length === 0 ? (
        <div className="lots-empty">{loading ? 'Loading GRN lots…' : 'No GRN lot has stock left for this item.'}</div>
      ) : (
        <table className="lots-table">
          <thead>
            <tr><th>GRN / source</th><th>Received</th><th className="num">Left</th><th className="num">Rate</th><th>QA</th><th className="num">Take</th></tr>
          </thead>
          <tbody>
            {lots.map((l) => {
              const take = takes.get(l.lot_entry_id) ?? 0;
              const changed = Math.abs(take - (masterProposal.get(l.lot_entry_id) ?? 0)) > EPS;
              const bad = take - num(l.quantity_remaining) > EPS;
              return (
                <tr key={l.lot_entry_id} className={changed ? 'is-changed' : ''}>
                  <td className="lots-grn">
                    {l.source_document_number}
                    {l.oms && (
                      <span className="lots-oms">
                        {l.oms.mrb_number}{l.oms.work_order_number ? ` · WO ${l.oms.work_order_number}` : ''}
                        {l.oms.part_number ? ` · ${l.oms.part_number}` : ''}{l.oms.heat_number ? ` · heat ${l.oms.heat_number}` : ''} · {l.oms.pieces} pcs
                      </span>
                    )}
                  </td>
                  <td>{l.received_date}</td>
                  <td className="num">{num(l.quantity_remaining)}</td>
                  <td className="num">{l.rate_ex_gst ? num(l.rate_ex_gst).toFixed(2) : <span className="lots-sub">no rate</span>}</td>
                  <td>{l.qa_warning ? <span className="lots-qa-warn">Conditional</span> : l.qa_result ? <span className="lots-qa-ok">{l.qa_result === 'PASSED' ? 'Passed' : l.qa_result}</span> : <span className="lots-sub">—</span>}</td>
                  <td className="num">
                    <input
                      className={`lots-take${bad ? ' is-bad' : ''}`}
                      type="number" step="any" min="0"
                      aria-label={`Quantity to take from ${l.source_document_number}`}
                      value={manual ? (manual[l.lot_entry_id] ?? '') : (take > 0 ? String(take) : '')}
                      placeholder="0"
                      onChange={(e) => editTake(l.lot_entry_id, e.target.value)}
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      <div className="lots-foot">
        <span className={`lots-sum ${qty > 0 && Math.abs(sum - qty) <= EPS ? 'is-ok' : 'is-bad'}`}>Sum of takes: {sum} of {qty || 0}</span>
        {deviation && <span className="lots-badge lots-badge--dev">DEVIATION</span>}
        {master && master.lots.some((l) => l.qa_warning) && <span className="lots-sub">Conditionally accepted lots can be used, with care.</span>}
      </div>

      {master && !master.lots_match_balance && (
        <div className="lots-note lots-note--warn">
          Earlier issues are not assigned to lots yet, so lot balances ({num(master.lots_remaining_total)}) can be higher than the real stock ({num(master.item_balance)}). Ask for the history backfill before relying on them.
        </div>
      )}
      {deviation && (
        <div className="lots-reason">
          <label htmlFor={`lots-reason-${itemId}`}>Reason for not using the {master?.master_method} proposal *</label>
          <textarea id={`lots-reason-${itemId}`} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why these lots? Recorded with the slip and shown in the deviation report." />
        </div>
      )}
      {message && !message.startsWith('Loading') && qty > 0 && <div className="lots-note lots-note--err">{message}</div>}
    </div>
  );
};
