// SPDX-License-Identifier: Apache-2.0
// A text field: its label as visible text above a well cut into the paper.
import {
  Input,
  Label,
  TextField as RACTextField,
  type TextFieldProps as RACTextFieldProps,
  Text,
} from "react-aria-components";
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./field.css";

export type TextFieldProps = Omit<RACTextFieldProps, "className" | "children"> & {
  label: string;
  placeholder?: string;
  forceState?: ForcedState;
  description?: string;
};

export function TextField({ label, placeholder, description, forceState, ...props }: TextFieldProps) {
  return (
    <RACTextField {...props} isDisabled={props.isDisabled || forceState === "disabled"} className="ds-field">
      <Label className="ds-field__label">{label}</Label>
      <Input className={classes("ds-field__input", forceStateClass(forceState))} placeholder={placeholder} />
      {description && (
        <Text slot="description" className="ds-field__description">
          {description}
        </Text>
      )}
    </RACTextField>
  );
}
