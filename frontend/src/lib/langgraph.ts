import { Client } from "@langchain/langgraph-sdk";

const url = import.meta.env.VITE_LANGGRAPH_URL ?? "http://127.0.0.1:2024";

export const ASSISTANT_ID = import.meta.env.VITE_ASSISTANT_ID ?? "finagent";

// Single client across the app. The SDK manages its own pooling internally.
export const client = new Client({ apiUrl: url });
