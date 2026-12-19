import { useEffect, useRef, useState } from "react";
import type { ComponentType, ReactNode } from "react";
import type { ModUiPanelProps } from "Courage.ModUi";

export const title = "Visible Equipment";

const GOLD = "#e8c15a";
const GOLD_SOFT = "#d8bd72";
const TEXT = "#d9cfb2";
const TEXT_ON = "#fffaea";
const TEXT_DIM = "rgba(217, 207, 178, 0.6)";
const EDGE = "rgba(214, 200, 160, 0.5)";
const EDGE_ON = "#f2e6c0";
const PILL = "linear-gradient(180deg, #3d3928 0%, #2b2819 55%, #201d13 100%)";
const PILL_ON = "linear-gradient(180deg, #8a8366 0%, #645e47 50%, #48432f 100%)";
const ROW_GLOW = "linear-gradient(90deg, rgba(232, 193, 90, 0) 0%, rgba(232, 193, 90, 0.17) 16%, rgba(232, 193, 90, 0.08) 82%, rgba(232, 193, 90, 0) 100%)";
const ROW_LINE = "linear-gradient(90deg, rgba(232, 193, 90, 0) 0%, rgba(232, 193, 90, 0.65) 20%, rgba(232, 193, 90, 0.2) 85%, rgba(232, 193, 90, 0) 100%)";

const FONT_BODY = "Raleway-Variable";
const FONT_HEAD = "Inter-Bold";
const FONT_MONO = "GeistMono-Regular";

const ROW_HEIGHT = 60;
const READOUT_WIDTH = 92;
const PILL_WIDTH = 250;
const CONTROL_HEIGHT = 46;
const TEXT_BOOST = 1.45;

let U = (n: number): number => n;

type Box = { left: number; top: number; width: number; height: number };
type HostPanel = ComponentType<{ box: Box; children?: ReactNode }>;

function hostComponent<T>(name: string): T | null {
  const found = (globalThis as { __CR_MOD_UI__?: { components?: Record<string, unknown> } }).__CR_MOD_UI__;
  return (found?.components?.[name] as T | undefined) ?? null;
}

function Text({ children, size = 15, color = TEXT, mono = false, weight = 600 }: { children: ReactNode; size?: number; color?: string; mono?: boolean; weight?: number }) {
  return (
    <text
      style={{
        fontSize: U(size * TEXT_BOOST),
        color,
        fontWeight: weight,
        fontFamily: mono ? FONT_MONO : FONT_BODY,
        whiteSpace: "nowrap",
        textShadow: "0 1px 3px rgba(0, 0, 0, 0.85)",
      }}
    >
      {children}
    </text>
  );
}

let order = 0;

type Slot = { group?: string; press?: (index: number) => void; left?: (index: number) => void; right?: (index: number) => void };

type ModKit = { input?: { handler: ((key: string) => void) | null; reveal: ((ratio: number) => void) | null } };

const kit = (): ModKit => (globalThis as { __CR_MOD_UI__?: ModKit }).__CR_MOD_UI__ ?? {};

let slots: Slot[] = [];
let pass = 0;
let focusIndex = 0;
let setFocusIndex: (index: number) => void = () => undefined;

function takeSlot(actions: Slot): { index: number; focused: boolean; hover: () => void } {
  const mine = useRef({ pass: -1, index: 0 });
  if (mine.current.pass !== pass) {
    mine.current = { pass, index: slots.length };
    slots.push(actions);
  } else {
    slots[mine.current.index] = actions;
  }
  const index = mine.current.index;
  return { index, focused: index === focusIndex, hover: () => setFocusIndex(index) };
}

function useEnter(delay: number, ms: number): number {
  const [p, setP] = useState(0);
  useEffect(() => {
    let raf = 0;
    let start = -1;
    const step = (now: number): void => {
      if (start < 0) start = now;
      const t = Math.min(1, Math.max(0, (now - start - delay) / ms));
      setP(t);
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, []);
  return 1 - Math.pow(1 - p, 3);
}

function useStagger(): number {
  const delay = useRef(Math.min(order++, 14) * 38);
  return useEnter(delay.current, 300);
}

function Header({ label }: { label: string }) {
  const e = useStagger();
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        height: U(52),
        paddingLeft: U(14),
        marginTop: U(14),
        opacity: e,
        transform: `translateX(${U(-14 * (1 - e))}px)`,
      }}
    >
      <text style={{ fontSize: U(16), color: GOLD_SOFT, fontFamily: FONT_HEAD, letterSpacing: U(2) }}>{label.toUpperCase()}</text>
    </div>
  );
}

type RowProps = { label: string; children?: ReactNode | ((lit: boolean) => ReactNode); sub?: string; slot?: Slot };

function Row({ label, sub, slot, children }: RowProps) {
  const e = useStagger();
  const mine = slot ? takeSlot(slot) : null;
  const lit = mine?.focused ?? false;
  return (
    <div
      onClick={slot?.press ? () => slot.press?.(mine?.index ?? 0) : undefined}
      onPointerEnter={mine?.hover}
      style={{
        position: "relative",
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "space-between",
        width: "100%",
        height: U(ROW_HEIGHT),
        opacity: e,
        transform: `translateX(${U(-14 * (1 - e))}px)`,
      }}
    >
      {lit ? <div style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", borderRadius: U(8), background: ROW_GLOW }} /> : null}
      {lit ? <div style={{ position: "absolute", left: 0, top: U(ROW_HEIGHT) - 1, width: "100%", height: 1, background: ROW_LINE }} /> : null}
      <div style={{ display: "flex", flexDirection: "column", paddingLeft: U(16), flexShrink: 1 }}>
        <Text color={lit ? TEXT_ON : TEXT}>{label}</Text>
        {sub ? (
          <Text size={11} color={TEXT_DIM} weight={500}>
            {sub}
          </Text>
        ) : null}
      </div>
      <div style={{ display: "flex", flexDirection: "row", alignItems: "center", justifyContent: "flex-end", paddingRight: U(16), flexShrink: 0 }}>
        {typeof children === "function" ? children(lit) : children}
      </div>
    </div>
  );
}

function Pill({ width, lit, onPress, children }: { width: number; lit?: boolean; onPress?: () => void; children: ReactNode }) {
  const [hover, setHover] = useState(false);
  const on = lit || hover;
  return (
    <div
      onClick={onPress}
      onPointerEnter={() => setHover(true)}
      onPointerLeave={() => setHover(false)}
      style={{
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "center",
        width: U(width),
        height: U(CONTROL_HEIGHT),
        borderRadius: U(6),
        borderWidth: 1,
        borderStyle: "solid",
        borderColor: on ? EDGE_ON : EDGE,
        background: on ? PILL_ON : PILL,
        overflow: "hidden",
        position: "relative",
      }}
    >
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: "100%",
          height: Math.round(U(CONTROL_HEIGHT) * 0.48),
          background: "linear-gradient(180deg, rgba(255, 246, 220, 0.14) 0%, rgba(255, 246, 220, 0) 100%)",
        }}
      />
      {children}
    </div>
  );
}

function Lamp({ on }: { on: boolean }) {
  const size = U(11);
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: size,
        marginRight: U(12),
        borderWidth: 1,
        borderStyle: "solid",
        borderColor: "rgba(20, 16, 8, 0.7)",
        backgroundColor: on ? "#f0cf6a" : "rgba(120, 108, 80, 0.55)",
        boxShadow: on ? "0 0 8px rgba(240, 207, 106, 0.85)" : "none",
      }}
    />
  );
}

function Arrow({ direction, onPress, show = true }: { direction: "left" | "right"; onPress: () => void; show?: boolean }) {
  const size = U(CONTROL_HEIGHT);
  if (!show) return <div style={{ width: size, height: size }} />;
  return (
    <div
      onClick={(e: { stopPropagation?: () => void }) => {
        e.stopPropagation?.();
        onPress();
      }}
      style={{ display: "flex", alignItems: "center", justifyContent: "center", width: size, height: size }}
    >
      <svg viewBox="0 0 10 14" style={{ width: U(13), height: U(18) }}>
        <path d={direction === "left" ? "M 8 1 L 2 7 L 8 13" : "M 2 1 L 8 7 L 2 13"} fill="none" stroke={GOLD} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  );
}

function CycleRow({ label, sub, value, onStep }: { label: string; sub?: string; value: string; onStep: (dir: number) => void }) {
  return (
    <Row label={label} sub={sub} slot={{ press: () => onStep(1), left: () => onStep(-1), right: () => onStep(1) }}>
      {(lit: boolean) => (
        <>
          <Arrow direction="left" show={lit} onPress={() => onStep(-1)} />
          <Pill width={PILL_WIDTH} lit={lit}>
            <Text size={14} color={lit ? TEXT_ON : TEXT}>
              {value}
            </Text>
          </Pill>
          <Arrow direction="right" show={lit} onPress={() => onStep(1)} />
          <div style={{ width: U(READOUT_WIDTH) }} />
        </>
      )}
    </Row>
  );
}

function ToggleRow({ label, sub, value, onChange }: { label: string; sub?: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <Row label={label} sub={sub} slot={{ press: () => onChange(!value), left: () => onChange(false), right: () => onChange(true) }}>
      {(lit: boolean) => (
        <>
          <Arrow direction="left" show={lit} onPress={() => onChange(false)} />
          <Pill width={PILL_WIDTH} lit={lit} onPress={() => onChange(!value)}>
            <Lamp on={value} />
            <Text size={14} color={lit ? TEXT_ON : TEXT}>
              {value ? "On" : "Off"}
            </Text>
          </Pill>
          <Arrow direction="right" show={lit} onPress={() => onChange(true)} />
          <div style={{ width: U(READOUT_WIDTH) }} />
        </>
      )}
    </Row>
  );
}

type State = {
  enabled: boolean;
  bow: boolean;
  quiver: boolean;
  lantern: boolean;
  mirrorBow: boolean;
  quiverType: number;
};

const SIZE_LABELS = ["Auto", "Small", "Big", "Giant"];

function readState(raw: Record<string, unknown>): State {
  const flag = (v: unknown, d: boolean): boolean => (typeof v === "boolean" ? v : d);
  const size = typeof raw.quiverType === "number" && raw.quiverType >= 0 && raw.quiverType <= 3 ? Math.floor(raw.quiverType) : 0;
  return {
    enabled: flag(raw.enabled, true),
    bow: flag(raw.bow, true),
    quiver: flag(raw.quiver, true),
    lantern: flag(raw.lantern, true),
    mirrorBow: flag(raw.mirrorBow, true),
    quiverType: size,
  };
}

export default function Panel({ state, emit }: ModUiPanelProps) {
  const scale = (globalThis as { __CR_MOD_UI__?: { layout?: { scale?: number } } }).__CR_MOD_UI__?.layout?.scale ?? 1;
  U = (n: number): number => Math.round(n * scale * 100) / 100;
  order = 0;
  slots = [];
  pass += 1;
  const [focus, setFocus] = useState(0);
  focusIndex = focus;
  setFocusIndex = (index: number) => setFocus(Math.max(0, Math.min(Math.max(0, slots.length - 1), index)));

  const s = readState(state);
  const input = kit().input;
  if (input) {
    input.handler = (key: string) => {
      const current = Math.max(0, Math.min(slots.length - 1, focus));
      if (key === "up") setFocus(current <= 0 ? slots.length - 1 : current - 1);
      else if (key === "down") setFocus(current >= slots.length - 1 ? 0 : current + 1);
      else if (key === "left") slots[current]?.left?.(current);
      else if (key === "right") slots[current]?.right?.(current);
      else if (key === "confirm") slots[current]?.press?.(current);
    };
  }
  useEffect(
    () => () => {
      const live = kit().input;
      if (live) live.handler = null;
    },
    [],
  );

  const set = (key: string) => (v: boolean) => emit("setOption", { key, value: v });
  const stepSize = (dir: number): void => emit("setOption", { key: "quiverType", value: (s.quiverType + dir + SIZE_LABELS.length) % SIZE_LABELS.length });

  const layout = (globalThis as { __CR_MOD_UI__?: { layout?: { width: number; height: number } } }).__CR_MOD_UI__?.layout;
  const width = layout?.width ?? 780;
  const height = layout?.height ?? 560;
  const Frame = hostComponent<HostPanel>("Panel");
  const panelBox = { left: 0, top: U(8), width, height: Math.max(U(200), height - U(16)) };
  const content = (
    <div style={{ display: "flex", flexDirection: "column", width: "100%", fontFamily: FONT_BODY }}>
      <ToggleRow label="Visible Equipment" sub="Show Link's gear on his body" value={s.enabled} onChange={set("enabled")} />
      <ToggleRow label="Hero's Bow" sub="Show the bow on Link's back" value={s.bow} onChange={set("bow")} />
      <ToggleRow label="Quiver" sub="Show the quiver" value={s.quiver} onChange={set("quiver")} />
      <ToggleRow label="Lantern" sub="Show the lantern on Link's belt" value={s.lantern} onChange={set("lantern")} />
      <ToggleRow label="Mirror bow" sub="Flip the bow to the other side of the back" value={s.mirrorBow} onChange={set("mirrorBow")} />
      <CycleRow label="Quiver size" sub="Auto follows your arrow capacity" value={SIZE_LABELS[s.quiverType]} onStep={stepSize} />
    </div>
  );

  return <div style={{ position: "relative", width, height }}>{Frame ? <Frame box={panelBox}>{content}</Frame> : content}</div>;
}
