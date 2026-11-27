// SPDX-License-Identifier: Apache-2.0
// A search field: a well with a search icon and a clear button; Escape clears it too.
import { Search, X } from "lucide-react";
import {
  Button,
  Input,
  Label,
  SearchField as RACSearchField,
  type SearchFieldProps as RACSearchFieldProps,
} from "react-aria-components";
import "./field.css";

export type SearchFieldProps = Omit<RACSearchFieldProps, "className" | "children"> & {
  label: string;
  placeholder?: string;
};

export function SearchField({ label, placeholder, ...props }: SearchFieldProps) {
  return (
    <RACSearchField {...props} className="ds-field ds-search">
      <Label className="ds-field__label">{label}</Label>
      <div className="ds-search__well">
        <Search aria-hidden="true" />
        <Input className="ds-field__input ds-search__input" placeholder={placeholder} />
        <Button className="ds-search__clear" aria-label="Clear search">
          <X aria-hidden="true" />
        </Button>
      </div>
    </RACSearchField>
  );
}
