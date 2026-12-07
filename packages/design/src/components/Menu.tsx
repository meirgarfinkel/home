// SPDX-License-Identifier: Apache-2.0
// A menu on layer 2, opened from a trigger. Each row can carry a second line of visible text. Rows can come in
// sections, set apart by a line; a note under them is plain text (what's going on), never a row to press.
import type { ReactElement } from "react";
import { MenuItem, MenuSection, MenuTrigger, Popover, Menu as RACMenu, Separator, Text } from "react-aria-components";
import "./menu.css";

export type MenuItemSpec = { id: string; label: string; description?: string; isDisabled?: boolean };
export type MenuSectionSpec = { id: string; items: MenuItemSpec[] };

export type MenuProps = {
  label: string;
  trigger: ReactElement;
  /** rows in one list; or `sections` */
  items?: MenuItemSpec[];
  sections?: MenuSectionSpec[];
  /** lines of plain text under the rows */
  note?: string[];
  onAction: (id: string) => void;
};

function Row({ item }: { item: MenuItemSpec }) {
  return (
    <MenuItem id={item.id} textValue={item.label} className="ds-menu__row">
      <Text slot="label">{item.label}</Text>
      {item.description && (
        <Text slot="description" className="ds-menu__description">
          {item.description}
        </Text>
      )}
    </MenuItem>
  );
}

export function Menu({ label, trigger, items, sections, note, onAction }: MenuProps) {
  const groups = (sections ?? [{ id: "items", items: items ?? [] }]).filter((s) => s.items.length > 0);
  const all = groups.flatMap((s) => s.items);
  return (
    <MenuTrigger>
      {trigger}
      <Popover className="ds-menu__popover" placement="bottom end" offset={8}>
        <RACMenu
          aria-label={label}
          className="ds-menu"
          disabledKeys={all.filter((i) => i.isDisabled).map((i) => i.id)}
          onAction={(key) => onAction(String(key))}
        >
          {groups.map((s, n) => [
            n > 0 && <Separator key={`line-${s.id}`} id={`line-${s.id}`} className="ds-menu__line" />,
            <MenuSection key={`section-${s.id}`} id={`section-${s.id}`} className="ds-menu__section">
              {s.items.map((item) => (
                <Row key={item.id} item={item} />
              ))}
            </MenuSection>,
          ])}
        </RACMenu>
        {note && note.length > 0 && (
          <div className="ds-menu__note">
            {note.map((line) => (
              <p key={line}>{line}</p>
            ))}
          </div>
        )}
      </Popover>
    </MenuTrigger>
  );
}
