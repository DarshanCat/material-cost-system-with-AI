import React, { useEffect, useMemo, useRef, useState } from 'react';

interface ComboItem {
  id: number;
  item_code: string;
  name: string;
  category?: string;
}

interface ItemComboboxProps {
  items: ComboItem[];
  value: string | number;
  onChange: (id: string) => void;
  placeholder?: string;
  required?: boolean;
  className?: string;
  showCategory?: boolean;
}

const MAX_RESULTS = 100;

/** Type-to-search item picker: matches item code or name, prefix matches first. */
const ItemCombobox: React.FC<ItemComboboxProps> = ({
  items, value, onChange, placeholder = 'Type to search item...', required, className = 'form-control text-xs', showCategory,
}) => {
  const label = (it: ComboItem) =>
    `${it.item_code} - ${it.name}${showCategory && it.category ? ` (${it.category})` : ''}`;
  const selected = items.find((it) => String(it.id) === String(value));
  const [text, setText] = useState<string>(selected ? label(selected) : '');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [typing, setTyping] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!typing) setText(selected ? label(selected) : '');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, selected?.id, typing]);

  const results = useMemo(() => {
    const q = (typing ? text : '').trim().toLowerCase();
    if (!q) return items.slice(0, MAX_RESULTS);
    const starts: ComboItem[] = [];
    const contains: ComboItem[] = [];
    for (const it of items) {
      const code = (it.item_code || '').toLowerCase();
      const name = (it.name || '').toLowerCase();
      if (code.startsWith(q) || name.startsWith(q)) starts.push(it);
      else if (code.includes(q) || name.includes(q)) contains.push(it);
    }
    return [...starts, ...contains].slice(0, MAX_RESULTS);
  }, [items, text, typing]);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
        setTyping(false);
      }
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, []);

  const pick = (it: ComboItem) => {
    onChange(String(it.id));
    setText(label(it));
    setTyping(false);
    setOpen(false);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, results.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === 'Enter' && open) {
      e.preventDefault();
      if (results[active]) pick(results[active]);
    } else if (e.key === 'Escape') {
      setOpen(false);
      setTyping(false);
    }
  };

  return (
    <div ref={wrapRef} style={{ position: 'relative' }}>
      <input
        type="text"
        className={className}
        style={{ width: '100%' }}
        placeholder={placeholder}
        value={text}
        autoComplete="off"
        onFocus={(e) => { setOpen(true); e.currentTarget.select(); }}
        onChange={(e) => {
          setText(e.target.value);
          setTyping(true);
          setOpen(true);
          setActive(0);
          if (value !== '') onChange('');
        }}
        onKeyDown={onKeyDown}
      />
      {required && (
        <input
          tabIndex={-1}
          aria-hidden="true"
          required
          value={String(value ?? '')}
          onChange={() => undefined}
          style={{ position: 'absolute', opacity: 0, height: 1, width: 1, left: 0, bottom: 0, pointerEvents: 'none' }}
        />
      )}
      {open && (
        <ul
          role="listbox"
          style={{
            position: 'absolute', zIndex: 50, left: 0, right: 0, top: '100%', maxHeight: 240, overflowY: 'auto',
            margin: 0, padding: 0, listStyle: 'none', background: '#fff', border: '1px solid #cbd5e1',
            borderRadius: 4, boxShadow: '0 4px 12px rgba(0,0,0,0.12)',
          }}
        >
          {results.length === 0 && (
            <li style={{ padding: '6px 8px', fontSize: 12, color: '#64748b' }}>No matching item</li>
          )}
          {results.map((it, i) => (
            <li
              key={it.id}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); pick(it); }}
              onMouseEnter={() => setActive(i)}
              style={{
                padding: '6px 8px', fontSize: 12, cursor: 'pointer',
                background: i === active ? '#e0f2fe' : 'transparent',
              }}
            >
              {label(it)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default ItemCombobox;
