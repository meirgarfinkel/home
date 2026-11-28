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
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./field.css";

export type SearchFieldProps = Omit<RACSearchFieldProps, "className" | "children"> & {
  label: string;
  placeholder?: string;
  forceState?: ForcedState;
};

export function SearchField({ label, placeholder, forceState, ...props }: SearchFieldProps) {
  return (
    <RACSearchField
      {...props}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className="ds-field ds-search"
    >
      <Label className="ds-field__label">{label}</Label>
      <div className="ds-search__well">
        <Search aria-hidden="true" />
        <Input
          className={classes("ds-field__input ds-search__input", forceStateClass(forceState))}
          placeholder={placeholder}
        />
        <Button className="ds-search__clear" aria-label="Clear search">
          <X aria-hidden="true" />
        </Button>
      </div>
    </RACSearchField>
  );
}
