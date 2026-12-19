(() => {
  // shim:react
  var R = globalThis.__CREACT_REACT__;
  var useState = R.useState;
  var useEffect = R.useEffect;
  var useLayoutEffect = R.useLayoutEffect;
  var useRef = R.useRef;
  var useMemo = R.useMemo;
  var useCallback = R.useCallback;
  var createElement = R.createElement;
  var Fragment = R.Fragment;

  // shim:react/jsx-runtime
  var Fragment2 = /* @__PURE__ */ Symbol.for("react.fragment");
  function jsx(type, props, key) {
    return key === void 0 ? createElement(type, props) : createElement(type, { ...props, key });
  }
  function jsxs(type, props, key) {
    const { children, ...rest } = props;
    return createElement(type, key === void 0 ? rest : { ...rest, key }, ...children);
  }

  // creact/panel.tsx
  var title = "Visible Equipment";
  var GOLD = "#e8c15a";
  var TEXT = "#d9cfb2";
  var TEXT_ON = "#fffaea";
  var TEXT_DIM = "rgba(217, 207, 178, 0.6)";
  var EDGE = "rgba(214, 200, 160, 0.5)";
  var EDGE_ON = "#f2e6c0";
  var PILL = "linear-gradient(180deg, #3d3928 0%, #2b2819 55%, #201d13 100%)";
  var PILL_ON = "linear-gradient(180deg, #8a8366 0%, #645e47 50%, #48432f 100%)";
  var ROW_GLOW = "linear-gradient(90deg, rgba(232, 193, 90, 0) 0%, rgba(232, 193, 90, 0.17) 16%, rgba(232, 193, 90, 0.08) 82%, rgba(232, 193, 90, 0) 100%)";
  var ROW_LINE = "linear-gradient(90deg, rgba(232, 193, 90, 0) 0%, rgba(232, 193, 90, 0.65) 20%, rgba(232, 193, 90, 0.2) 85%, rgba(232, 193, 90, 0) 100%)";
  var FONT_BODY = "Raleway-Variable";
  var FONT_MONO = "GeistMono-Regular";
  var ROW_HEIGHT = 60;
  var READOUT_WIDTH = 92;
  var PILL_WIDTH = 250;
  var CONTROL_HEIGHT = 46;
  var TEXT_BOOST = 1.45;
  var U = (n) => n;
  function hostComponent(name) {
    const found = globalThis.__CR_MOD_UI__;
    return found?.components?.[name] ?? null;
  }
  function Text({ children, size = 15, color = TEXT, mono = false, weight = 600 }) {
    return /* @__PURE__ */ jsx(
      "text",
      {
        style: {
          fontSize: U(size * TEXT_BOOST),
          color,
          fontWeight: weight,
          fontFamily: mono ? FONT_MONO : FONT_BODY,
          whiteSpace: "nowrap",
          textShadow: "0 1px 3px rgba(0, 0, 0, 0.85)"
        },
        children
      }
    );
  }
  var order = 0;
  var kit = () => globalThis.__CR_MOD_UI__ ?? {};
  var slots = [];
  var pass = 0;
  var focusIndex = 0;
  var setFocusIndex = () => void 0;
  function takeSlot(actions) {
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
  function useEnter(delay, ms) {
    const [p, setP] = useState(0);
    useEffect(() => {
      let raf = 0;
      let start = -1;
      const step = (now) => {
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
  function useStagger() {
    const delay = useRef(Math.min(order++, 14) * 38);
    return useEnter(delay.current, 300);
  }
  function Row({ label, sub, slot, children }) {
    const e = useStagger();
    const mine = slot ? takeSlot(slot) : null;
    const lit = mine?.focused ?? false;
    return /* @__PURE__ */ jsxs(
      "div",
      {
        onClick: slot?.press ? () => slot.press?.(mine?.index ?? 0) : void 0,
        onPointerEnter: mine?.hover,
        style: {
          position: "relative",
          display: "flex",
          flexDirection: "row",
          alignItems: "center",
          justifyContent: "space-between",
          width: "100%",
          height: U(ROW_HEIGHT),
          opacity: e,
          transform: `translateX(${U(-14 * (1 - e))}px)`
        },
        children: [
          lit ? /* @__PURE__ */ jsx("div", { style: { position: "absolute", left: 0, top: 0, width: "100%", height: "100%", borderRadius: U(8), background: ROW_GLOW } }) : null,
          lit ? /* @__PURE__ */ jsx("div", { style: { position: "absolute", left: 0, top: U(ROW_HEIGHT) - 1, width: "100%", height: 1, background: ROW_LINE } }) : null,
          /* @__PURE__ */ jsxs("div", { style: { display: "flex", flexDirection: "column", paddingLeft: U(16), flexShrink: 1 }, children: [
            /* @__PURE__ */ jsx(Text, { color: lit ? TEXT_ON : TEXT, children: label }),
            sub ? /* @__PURE__ */ jsx(Text, { size: 11, color: TEXT_DIM, weight: 500, children: sub }) : null
          ] }),
          /* @__PURE__ */ jsx("div", { style: { display: "flex", flexDirection: "row", alignItems: "center", justifyContent: "flex-end", paddingRight: U(16), flexShrink: 0 }, children: typeof children === "function" ? children(lit) : children })
        ]
      }
    );
  }
  function Pill({ width, lit, onPress, children }) {
    const [hover, setHover] = useState(false);
    const on = lit || hover;
    return /* @__PURE__ */ jsxs(
      "div",
      {
        onClick: onPress,
        onPointerEnter: () => setHover(true),
        onPointerLeave: () => setHover(false),
        style: {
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
          position: "relative"
        },
        children: [
          /* @__PURE__ */ jsx(
            "div",
            {
              style: {
                position: "absolute",
                left: 0,
                top: 0,
                width: "100%",
                height: Math.round(U(CONTROL_HEIGHT) * 0.48),
                background: "linear-gradient(180deg, rgba(255, 246, 220, 0.14) 0%, rgba(255, 246, 220, 0) 100%)"
              }
            }
          ),
          children
        ]
      }
    );
  }
  function Lamp({ on }) {
    const size = U(11);
    return /* @__PURE__ */ jsx(
      "div",
      {
        style: {
          width: size,
          height: size,
          borderRadius: size,
          marginRight: U(12),
          borderWidth: 1,
          borderStyle: "solid",
          borderColor: "rgba(20, 16, 8, 0.7)",
          backgroundColor: on ? "#f0cf6a" : "rgba(120, 108, 80, 0.55)",
          boxShadow: on ? "0 0 8px rgba(240, 207, 106, 0.85)" : "none"
        }
      }
    );
  }
  function Arrow({ direction, onPress, show = true }) {
    const size = U(CONTROL_HEIGHT);
    if (!show) return /* @__PURE__ */ jsx("div", { style: { width: size, height: size } });
    return /* @__PURE__ */ jsx(
      "div",
      {
        onClick: (e) => {
          e.stopPropagation?.();
          onPress();
        },
        style: { display: "flex", alignItems: "center", justifyContent: "center", width: size, height: size },
        children: /* @__PURE__ */ jsx("svg", { viewBox: "0 0 10 14", style: { width: U(13), height: U(18) }, children: /* @__PURE__ */ jsx("path", { d: direction === "left" ? "M 8 1 L 2 7 L 8 13" : "M 2 1 L 8 7 L 2 13", fill: "none", stroke: GOLD, strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" }) })
      }
    );
  }
  function CycleRow({ label, sub, value, onStep }) {
    return /* @__PURE__ */ jsx(Row, { label, sub, slot: { press: () => onStep(1), left: () => onStep(-1), right: () => onStep(1) }, children: (lit) => /* @__PURE__ */ jsxs(Fragment2, { children: [
      /* @__PURE__ */ jsx(Arrow, { direction: "left", show: lit, onPress: () => onStep(-1) }),
      /* @__PURE__ */ jsx(Pill, { width: PILL_WIDTH, lit, children: /* @__PURE__ */ jsx(Text, { size: 14, color: lit ? TEXT_ON : TEXT, children: value }) }),
      /* @__PURE__ */ jsx(Arrow, { direction: "right", show: lit, onPress: () => onStep(1) }),
      /* @__PURE__ */ jsx("div", { style: { width: U(READOUT_WIDTH) } })
    ] }) });
  }
  function ToggleRow({ label, sub, value, onChange }) {
    return /* @__PURE__ */ jsx(Row, { label, sub, slot: { press: () => onChange(!value), left: () => onChange(false), right: () => onChange(true) }, children: (lit) => /* @__PURE__ */ jsxs(Fragment2, { children: [
      /* @__PURE__ */ jsx(Arrow, { direction: "left", show: lit, onPress: () => onChange(false) }),
      /* @__PURE__ */ jsxs(Pill, { width: PILL_WIDTH, lit, onPress: () => onChange(!value), children: [
        /* @__PURE__ */ jsx(Lamp, { on: value }),
        /* @__PURE__ */ jsx(Text, { size: 14, color: lit ? TEXT_ON : TEXT, children: value ? "On" : "Off" })
      ] }),
      /* @__PURE__ */ jsx(Arrow, { direction: "right", show: lit, onPress: () => onChange(true) }),
      /* @__PURE__ */ jsx("div", { style: { width: U(READOUT_WIDTH) } })
    ] }) });
  }
  var SIZE_LABELS = ["Auto", "Small", "Big", "Giant"];
  function readState(raw) {
    const flag = (v, d) => typeof v === "boolean" ? v : d;
    const size = typeof raw.quiverType === "number" && raw.quiverType >= 0 && raw.quiverType <= 3 ? Math.floor(raw.quiverType) : 0;
    return {
      enabled: flag(raw.enabled, true),
      bow: flag(raw.bow, true),
      quiver: flag(raw.quiver, true),
      lantern: flag(raw.lantern, true),
      mirrorBow: flag(raw.mirrorBow, true),
      quiverType: size
    };
  }
  function Panel({ state, emit }) {
    const scale = globalThis.__CR_MOD_UI__?.layout?.scale ?? 1;
    U = (n) => Math.round(n * scale * 100) / 100;
    order = 0;
    slots = [];
    pass += 1;
    const [focus, setFocus] = useState(0);
    focusIndex = focus;
    setFocusIndex = (index) => setFocus(Math.max(0, Math.min(Math.max(0, slots.length - 1), index)));
    const s = readState(state);
    const input = kit().input;
    if (input) {
      input.handler = (key) => {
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
      []
    );
    const set = (key) => (v) => emit("setOption", { key, value: v });
    const stepSize = (dir) => emit("setOption", { key: "quiverType", value: (s.quiverType + dir + SIZE_LABELS.length) % SIZE_LABELS.length });
    const layout = globalThis.__CR_MOD_UI__?.layout;
    const width = layout?.width ?? 780;
    const height = layout?.height ?? 560;
    const Frame = hostComponent("Panel");
    const panelBox = { left: 0, top: U(8), width, height: Math.max(U(200), height - U(16)) };
    const content = /* @__PURE__ */ jsxs("div", { style: { display: "flex", flexDirection: "column", width: "100%", fontFamily: FONT_BODY }, children: [
      /* @__PURE__ */ jsx(ToggleRow, { label: "Visible Equipment", sub: "Show Link's gear on his body", value: s.enabled, onChange: set("enabled") }),
      /* @__PURE__ */ jsx(ToggleRow, { label: "Hero's Bow", sub: "Show the bow on Link's back", value: s.bow, onChange: set("bow") }),
      /* @__PURE__ */ jsx(ToggleRow, { label: "Quiver", sub: "Show the quiver", value: s.quiver, onChange: set("quiver") }),
      /* @__PURE__ */ jsx(ToggleRow, { label: "Lantern", sub: "Show the lantern on Link's belt", value: s.lantern, onChange: set("lantern") }),
      /* @__PURE__ */ jsx(ToggleRow, { label: "Mirror bow", sub: "Flip the bow to the other side of the back", value: s.mirrorBow, onChange: set("mirrorBow") }),
      /* @__PURE__ */ jsx(CycleRow, { label: "Quiver size", sub: "Auto follows your arrow capacity", value: SIZE_LABELS[s.quiverType], onStep: stepSize })
    ] });
    return /* @__PURE__ */ jsx("div", { style: { position: "relative", width, height }, children: Frame ? /* @__PURE__ */ jsx(Frame, { box: panelBox, children: content }) : content });
  }

  // <stdin>
  globalThis.__cr_mod_register?.("visible_equipment", { Panel, title: title ?? "visible_equipment" });
})();
