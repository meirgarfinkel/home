// SPDX-License-Identifier: Apache-2.0
// A dialog on layer 3, named by its title; its buttons sit on layer 4. Escape closes it.
import type { ReactNode } from "react";
import { Dialog as RACDialog, Heading, Modal, ModalOverlay } from "react-aria-components";
import "./dialog.css";

export type DialogProps = {
  title: string;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
  actions: ReactNode;
};

export function Dialog({ title, isOpen, onOpenChange, children, actions }: DialogProps) {
  return (
    <ModalOverlay isOpen={isOpen} onOpenChange={onOpenChange} isDismissable className="ds-dialog__overlay">
      <Modal className="ds-dialog__modal">
        <RACDialog className="ds-dialog ds-dialog__surface">
          <Heading slot="title" className="ds-dialog__title">
            {title}
          </Heading>
          <div className="ds-dialog__body">{children}</div>
          <div className="ds-dialog__actions">{actions}</div>
        </RACDialog>
      </Modal>
    </ModalOverlay>
  );
}
