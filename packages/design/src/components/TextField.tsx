// SPDX-License-Identifier: Apache-2.0
// A text field: its label as visible text above a well cut into the paper.
import {
  Input,
  Label,
  Text,
  TextField as RACTextField,
  type TextFieldProps as RACTextFieldProps,
} from "react-aria-components";
import "./field.css";

export type TextFieldProps = Omit<RACTextFieldProps, "className" | "children"> & {
  label: string;
  placeholder?: string;
  description?: string;
};

export function TextField({ label, placeholder, description, ...props }: TextFieldProps) {
  return (
    <RACTextField {...props} className="ds-field">
      <Label className="ds-field__label">{label}</Label>
      <Input className="ds-field__input" placeholder={placeholder} />
      {description && (
        <Text slot="description" className="ds-field__description">
          {description}
        </Text>
      )}
    </RACTextField>
  );
}
