// SPDX-License-Identifier: Apache-2.0
// The style page: every base component in every state, day and night.
import { ArrowLeft, FolderOpen, Menu as MenuIcon, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  applyTheme,
  Bar,
  Button,
  Checkbox,
  Dialog,
  Menu,
  Pebble,
  ProgressLine,
  SearchField,
  SegmentedControl,
  Setup,
  Slider,
  Switch,
  TextField,
  type ThemeChoice,
} from "../src/index.ts";
import { PhotoStrip, Section, Specimen, STATES } from "./specimens.tsx";
import "./style-page.css";

type View = "timeline" | "folders" | "people";
const VIEWS: { id: View; label: string }[] = [
  { id: "timeline", label: "Timeline" },
  { id: "folders", label: "Folders" },
  { id: "people", label: "People" },
];

const MENU_ITEMS = [
  { id: "organize", label: "Organize", description: "Rename into year folders" },
  { id: "declutter", label: "Declutter" },
  { id: "settings", label: "Settings" },
];

function ThemeChooser() {
  const [theme, setTheme] = useState<ThemeChoice>("system");
  return (
    <SegmentedControl
      label="Theme"
      options={[
        { id: "day", label: "Day" },
        { id: "night", label: "Night" },
        { id: "system", label: "System" },
      ]}
      selected={theme}
      onChange={(t) => {
        setTheme(t);
        applyTheme(t);
      }}
    />
  );
}

function InlineMenu({ hovered, disabled }: { hovered?: boolean; disabled?: boolean }) {
  return (
    <div className="ds-menu__popover sp-inline">
      <div className={hovered ? "ds-menu__row is-hovered" : "ds-menu__row"}>
        <span>Organize</span>
        <span className="ds-menu__description">Rename into year folders</span>
      </div>
      <div className="ds-menu__row" data-disabled={disabled || undefined}>
        <span>Declutter</span>
      </div>
      <div className="ds-menu__row">
        <span>Settings</span>
      </div>
      <hr className="ds-menu__line" />
      <div className="ds-menu__row">
        <span>Undo</span>
        <span className="ds-menu__description">Deleted IMG_1.jpg</span>
      </div>
      <div className="ds-menu__note">
        <p>Up to date</p>
      </div>
    </div>
  );
}

function InlineDialog() {
  return (
    <div className="ds-dialog ds-dialog__surface sp-inline sp-dialog">
      <h3 className="ds-dialog__title">Organize 1,204 photos?</h3>
      <div className="ds-dialog__body">They're renamed by date and moved into year folders. Undo puts them back.</div>
      <div className="ds-dialog__actions">
        <Button>Cancel</Button>
        <Button variant="primary">Organize</Button>
      </div>
    </div>
  );
}

export function StylePage() {
  const [view, setView] = useState<View>("timeline");
  const [dialogOpen, setDialogOpen] = useState(false);

  return (
    <main className="sp-page">
      <header className="sp-header">
        <h1>Design system</h1>
        <ThemeChooser />
      </header>

      <Section name="Button">
        {STATES.map((s) => (
          <Specimen key={s.name} state={s.name}>
            <Button variant="primary" forceState={s.force}>
              Organize
            </Button>
            <Button forceState={s.force}>Cancel</Button>
            <Button icon={<FolderOpen />} forceState={s.force}>
              Folders
            </Button>
          </Specimen>
        ))}
        <Specimen state="long label">
          <Button>Rename everything into year folders</Button>
        </Specimen>
      </Section>

      <Section name="Pebble">
        {STATES.map((s) => (
          <Specimen key={s.name} state={s.name}>
            <Pebble label="Back" icon={<ArrowLeft />} forceState={s.force} />
            <Pebble label="Menu" icon={<MenuIcon />} forceState={s.force} />
            <Pebble label="Move to Trash" icon={<Trash2 />} forceState={s.force} />
          </Specimen>
        ))}
      </Section>

      <Section name="Segmented control">
        <Specimen state="rest">
          <SegmentedControl label="View" options={VIEWS} selected={view} onChange={setView} />
        </Specimen>
        <Specimen state="hover · pressed · focus · disabled">
          <div className="ds-segmented" role="presentation">
            <span className="ds-segmented__option" data-selected="true">
              Timeline
            </span>
            <span className="ds-segmented__option is-hovered">hover</span>
            <span className="ds-segmented__option is-pressed">pressed</span>
            <span className="ds-segmented__option is-focus-visible">focus</span>
            <span className="ds-segmented__option" data-disabled="true">
              disabled
            </span>
          </div>
        </Specimen>
      </Section>

      <Section name="Switch">
        {STATES.map((s) => (
          <Specimen key={s.name} state={s.name}>
            <Switch forceState={s.force}>Off</Switch>
            <Switch defaultSelected forceState={s.force}>
              On
            </Switch>
          </Specimen>
        ))}
      </Section>

      <Section name="Checkbox">
        {STATES.map((s) => (
          <Specimen key={s.name} state={s.name}>
            <Checkbox forceState={s.force}>Include videos</Checkbox>
            <Checkbox defaultSelected forceState={s.force}>
              Include photos
            </Checkbox>
          </Specimen>
        ))}
      </Section>

      <Section name="Slider">
        {STATES.map((s) => (
          <Specimen key={s.name} state={s.name}>
            <Slider label="Size" defaultValue={40} forceState={s.force} />
          </Specimen>
        ))}
      </Section>

      <Section name="Text field">
        <Specimen state="rest">
          <TextField label="Name" placeholder="Dad's phone" description="Shown in the status line" />
        </Specimen>
        <Specimen state="focus">
          <TextField label="Name" defaultValue="Dad's phone" forceState="focus-visible" />
        </Specimen>
        <Specimen state="disabled">
          <TextField label="Name" defaultValue="Dad's phone" forceState="disabled" />
        </Specimen>
      </Section>

      <Section name="Search field">
        <Specimen state="rest">
          <SearchField label="Search" placeholder="dog on the beach" />
        </Specimen>
        <Specimen state="focus">
          <SearchField label="Search" defaultValue="snow at night" forceState="focus-visible" />
        </Specimen>
        <Specimen state="disabled">
          <SearchField label="Search" placeholder="dog on the beach" forceState="disabled" />
        </Specimen>
      </Section>

      <Section name="Progress line">
        <Specimen state="rest">
          <ProgressLine label="Indexing 312 of 1,204" value={312} maxValue={1204} />
        </Specimen>
        <Specimen state="indeterminate">
          <ProgressLine label="Checking for changes" />
        </Specimen>
      </Section>

      <Section name="Bar">
        <Specimen state="rest">
          <Bar label="homepix">
            <Pebble label="Back" icon={<ArrowLeft />} />
            <SegmentedControl label="View" options={VIEWS} selected={view} onChange={setView} />
            <Menu
              label="More"
              trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
              items={MENU_ITEMS}
              onAction={() => {}}
            />
          </Bar>
        </Specimen>
      </Section>

      <Section name="Menu">
        <Specimen state="rest">
          <InlineMenu />
        </Specimen>
        <Specimen state="hover">
          <InlineMenu hovered />
        </Specimen>
        <Specimen state="disabled">
          <InlineMenu disabled />
        </Specimen>
        <Specimen state="live">
          <Menu label="More" trigger={<Button>Open the menu</Button>} items={MENU_ITEMS} onAction={() => {}} />
        </Specimen>
      </Section>

      <Section name="Dialog">
        <Specimen state="rest">
          <InlineDialog />
        </Specimen>
        <Specimen state="live">
          <Button onPress={() => setDialogOpen(true)}>Open the dialog</Button>
          <Dialog
            title="Organize 1,204 photos?"
            isOpen={dialogOpen}
            onOpenChange={setDialogOpen}
            actions={
              <>
                <Button onPress={() => setDialogOpen(false)}>Cancel</Button>
                <Button variant="primary" onPress={() => setDialogOpen(false)}>
                  Organize
                </Button>
              </>
            }
          >
            They're renamed by date and moved into year folders. Undo puts them back.
          </Dialog>
        </Specimen>
      </Section>

      <Section name="Setup">
        <Specimen state="step 1: Auto start">
          <Setup
            app="HomePix"
            icon="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 48 48%27%3E%3Crect width=%2748%27 height=%2748%27 rx=%2712%27 fill=%27%23888%27/%3E%3C/svg%3E"
            setAutoStart={() => Promise.resolve()}
            getPhone={() => new Promise(() => {})}
            lastTitle="Your photos"
            onFinished={() => {}}
          >
            {() => null}
          </Setup>
        </Specimen>
      </Section>

      <Section name="Layers">
        <div className="sp-layers">
          <Bar label="Layer 1">
            <span>Layer 1: bar</span>
            <Button>Layer 2: control</Button>
          </Bar>
          <InlineMenu hovered />
          <InlineDialog />
        </div>
        <Specimen state="the photo grid: no styling">
          <PhotoStrip />
        </Specimen>
      </Section>
    </main>
  );
}
