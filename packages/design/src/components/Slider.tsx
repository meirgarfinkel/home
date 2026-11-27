// SPDX-License-Identifier: Apache-2.0
// A slider (zoom and the like): a track cut into the paper, the filled part in the accent, a round thumb.
import {
  Label,
  Slider as RACSlider,
  SliderOutput,
  SliderThumb,
  SliderTrack,
  type SliderProps as RACSliderProps,
} from "react-aria-components";
import { classes, forceStateClass, type ForcedState } from "./forceState.ts";
import "./slider.css";

export type SliderProps = Omit<RACSliderProps<number>, "className" | "children"> & {
  label: string;
  forceState?: ForcedState;
};

export function Slider({ label, forceState, ...props }: SliderProps) {
  return (
    <RACSlider
      {...props}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-slider", forceStateClass(forceState))}
    >
      <div className="ds-slider__header">
        <Label>{label}</Label>
        <SliderOutput className="ds-slider__value" />
      </div>
      <SliderTrack className="ds-slider__track">
        {({ state }) => (
          <>
            <span className="ds-slider__fill" style={{ width: `${state.getThumbPercent(0) * 100}%` }} />
            <SliderThumb className="ds-slider__thumb" />
          </>
        )}
      </SliderTrack>
    </RACSlider>
  );
}
