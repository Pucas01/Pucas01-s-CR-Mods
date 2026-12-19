import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const mod = path.resolve(here, "..");
const uiRoot = path.resolve(process.argv[2] ?? "");
const require = createRequire(path.join(uiRoot, "package.json"));
const esbuild = require("esbuild");
const id = "visible_equipment";
const targets = [{ entry: "panel", register: "__cr_mod_register" }];

const reactShim = `
const R = globalThis.__CREACT_REACT__;
export const useState = R.useState;
export const useEffect = R.useEffect;
export const useLayoutEffect = R.useLayoutEffect;
export const useRef = R.useRef;
export const useMemo = R.useMemo;
export const useCallback = R.useCallback;
export const createElement = R.createElement;
export const Fragment = R.Fragment;
export default R;
`;

const jsxShim = `
import { createElement } from "react";
export const Fragment = Symbol.for("react.fragment");
export function jsx(type, props, key) {
  return key === undefined ? createElement(type, props) : createElement(type, { ...props, key });
}
export function jsxs(type, props, key) {
  const { children, ...rest } = props;
  return createElement(type, key === undefined ? rest : { ...rest, key }, ...children);
}
`;

const shims = {
  name: "creact-shims",
  setup(build) {
    build.onResolve({ filter: /^react(\/jsx-runtime)?$/ }, (args) => ({ path: args.path, namespace: "shim" }));
    build.onLoad({ filter: /.*/, namespace: "shim" }, (args) => ({
      contents: args.path === "react" ? reactShim : jsxShim,
      loader: "js",
      resolveDir: uiRoot,
    }));
  },
};

for (const target of targets) {
  await esbuild.build({
    stdin: {
      contents: `
import Panel, * as meta from "./${target.entry}.tsx";
globalThis.${target.register}?.("${id}", { Panel, title: meta.title ?? "${id}" });
`,
      resolveDir: path.join(mod, "creact"),
      loader: "tsx",
    },
    bundle: true,
    format: "iife",
    jsx: "automatic",
    jsxImportSource: "react",
    plugins: [shims],
    outfile: path.join(mod, "creact", `${target.entry}.bundle.js`),
    logLevel: "info",
  });
}
