/// <reference types="vite/client" />

declare module "@fontsource-variable/fraunces";
declare module "@fontsource-variable/jetbrains-mono";

interface ImportMetaEnv {
  readonly VITE_LANGGRAPH_URL?: string;
  readonly VITE_ASSISTANT_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
