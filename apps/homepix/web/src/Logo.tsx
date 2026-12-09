// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePix's logo, the old homepix's as it is (assets/homepix-icon.svg, copied unchanged): a roof with a chimney
// over a camera lens, on a dark circle. In the library's bar in place of the name; as a button it goes home.
import { buzz } from "@home/design";
import logo from "./assets/homepix-icon.svg";

export { logo };

export function HomeButton({ onPress }: { onPress: () => void }) {
  return (
    <button
      type="button"
      className="hp-home"
      aria-label="HomePix"
      onClick={() => {
        buzz();
        onPress();
      }}
    >
      <img src={logo} alt="" width={40} height={40} />
    </button>
  );
}
