// SPDX-License-Identifier: Apache-2.0
// A search field: a well with a search icon and a clear button; Escape clears it too. With `grows`, a long entry
// wraps onto more lines and the well gets taller (for questions), Enter still submits; it is then controlled
// (value and onChange).
import { Search, X } from "lucide-react";
import { type KeyboardEvent, useLayoutEffect, useRef } from "react";
import {
  Button,
  Input,
  Label,
  SearchField as RACSearchField,
  type SearchFieldProps as RACSearchFieldProps,
  TextField as RACTextField,
  TextArea,
} from "react-aria-components";
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./field.css";

export type SearchFieldProps = Omit<RACSearchFieldProps, "className" | "children"> & {
  label: string;
  placeholder?: string;
  forceState?: ForcedState;
  grows?: boolean;
};

export function SearchField({ label, placeholder, forceState, grows, ...props }: SearchFieldProps) {
  if (grows) return <GrowingSearchField label={label} placeholder={placeholder} {...props} />;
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

function GrowingSearchField({
  label,
  placeholder,
  value = "",
  onChange,
  onSubmit,
  onClear,
  isDisabled,
  autoFocus,
}: Omit<SearchFieldProps, "grows" | "forceState">) {
  const area = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = value ? `${el.scrollHeight}px` : ""; // (as tall as its lines: no sideways scrolling)
  }, [value]);
  const clear = () => {
    onChange?.("");
    onClear?.();
  };
  const keys = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      onSubmit?.(value);
    } else if (e.key === "Escape" && value) {
      e.preventDefault();
      clear();
    }
  };
  return (
    <RACTextField
      value={value}
      onChange={onChange}
      isDisabled={isDisabled}
      autoFocus={autoFocus}
      className="ds-field ds-search ds-search--grows"
      data-empty={value === "" || undefined}
    >
      <Label className="ds-field__label">{label}</Label>
      <div className="ds-search__well">
        <Search aria-hidden="true" />
        <TextArea
          ref={area}
          rows={1}
          role="searchbox"
          enterKeyHint="search"
          className="ds-field__input ds-search__input"
          placeholder={placeholder}
          onKeyDown={keys}
        />
        <Button
          className="ds-search__clear"
          aria-label="Clear search"
          onPress={() => {
            clear();
            area.current?.focus();
          }}
        >
          <X aria-hidden="true" />
        </Button>
      </div>
    </RACTextField>
  );
}
