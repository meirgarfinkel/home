// SPDX-License-Identifier: Apache-2.0
// A search field: a well with a search icon and a clear button; Escape clears it too. With `grows`, a long entry
// wraps onto more lines and the well gets taller (for questions), Enter still submits; it is then controlled
// (value and onChange).
import { Search, X } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useLayoutEffect, useRef } from "react";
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
  /** A control inside the field at its end, after the ✕ (HomeDocs' send button). */
  end?: ReactNode;
};

export function SearchField({ label, placeholder, forceState, grows, end, ...props }: SearchFieldProps) {
  if (grows) return <GrowingSearchField label={label} placeholder={placeholder} end={end} {...props} />;
  return (
    <RACSearchField
      {...props}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-field ds-search", end ? "ds-search--has-end" : undefined)}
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
        {end && <span className="ds-search__end">{end}</span>}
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
  end,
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
      className={classes("ds-field ds-search ds-search--grows", end ? "ds-search--has-end" : undefined)}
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
        {end && <span className="ds-search__end">{end}</span>}
      </div>
    </RACTextField>
  );
}
