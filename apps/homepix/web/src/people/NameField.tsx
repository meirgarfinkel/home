// SPDX-License-Identifier: AGPL-3.0-or-later
// A name to type (the old homepix's name picker): the names already given that match what's typed are under the
// field as buttons (those starting with it first), a tap takes one; Enter goes on with what's typed.
import { Button, TextField } from "@home/design";

const SHOWN = 6;

export function matching(names: string[], typed: string): string[] {
  const t = typed.trim().toLowerCase();
  if (!t) return [];
  const starts = names.filter((n) => n.toLowerCase().startsWith(t));
  const within = names.filter((n) => !n.toLowerCase().startsWith(t) && n.toLowerCase().includes(t));
  return [...starts, ...within].filter((n) => n !== typed.trim()).slice(0, SHOWN);
}

type Props = {
  names: string[];
  value: string;
  onChange: (name: string) => void;
  onEnter?: () => void;
  /** a name tapped under the field (it's also put in the field) */
  onPick?: (name: string) => void;
  autoFocus?: boolean;
  /** in a bar: the label is read out, the field shows it */
  inline?: boolean;
};

export function NameField({ names, value, onChange, onEnter, onPick, autoFocus, inline }: Props) {
  const offered = matching(names, value);
  return (
    <div className={inline ? "hp-name-field hp-name-field--inline" : "hp-name-field"}>
      <TextField
        label="Their name"
        placeholder={inline ? "Their name" : undefined}
        value={value}
        onChange={onChange}
        autoFocus={autoFocus}
        autoComplete="off"
        onKeyDown={(e) => {
          if (e.key === "Enter") onEnter?.();
        }}
      />
      {offered.length > 0 && (
        <div className="hp-name-matches">
          {offered.map((n) => (
            <Button
              key={n}
              onPress={() => {
                onChange(n);
                onPick?.(n);
              }}
            >
              {n}
            </Button>
          ))}
        </div>
      )}
    </div>
  );
}
