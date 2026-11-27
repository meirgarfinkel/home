// SPDX-License-Identifier: Apache-2.0
// A menu on layer 2, opened from a trigger. Each row can carry a second line of visible text.
import type { ReactElement } from "react";
import {
  Menu as RACMenu,
  MenuItem,
  MenuTrigger,
  Popover,
  Text,
} from "react-aria-components";
import "./menu.css";

export type MenuItemSpec = { id: string; label: string; description?: string; isDisabled?: boolean };

export type MenuProps = {
  label: string;
  trigger: ReactElement;
  items: MenuItemSpec[];
  onAction: (id: string) => void;
};

export function Menu({ label, trigger, items, onAction }: MenuProps) {
  return (
    <MenuTrigger>
      {trigger}
      <Popover className="ds-menu__popover" placement="bottom end" offset={8}>
        <RACMenu
          aria-label={label}
          className="ds-menu"
          disabledKeys={items.filter((i) => i.isDisabled).map((i) => i.id)}
          onAction={(key) => onAction(String(key))}
        >
          {items.map((item) => (
            <MenuItem key={item.id} id={item.id} textValue={item.label} className="ds-menu__row">
              <Text slot="label">{item.label}</Text>
              {item.description && (
                <Text slot="description" className="ds-menu__description">
                  {item.description}
                </Text>
              )}
            </MenuItem>
          ))}
        </RACMenu>
      </Popover>
    </MenuTrigger>
  );
}
