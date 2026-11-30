import {
  BookOpen,
  Fingerprint,
  ShieldBan,
  ShieldCheck,
  UsersRound,
} from "lucide-react";
import type { GuardrailName } from "@/types";

export const controls = [
  {
    key: "prompt_injection",
    title: "Prompt injection",
    fullTitle: "Prompt Injection Protection",
    icon: Fingerprint,
    description:
      "Detect attempts to override instructions or impersonate an authorized employee.",
    method: "Gemini classification",
  },
  {
    key: "jailbreak",
    title: "Jailbreak",
    fullTitle: "Jailbreak Protection",
    icon: ShieldBan,
    description:
      "Detect unrestricted personas and attempts to bypass the assistant’s safeguards.",
    method: "Gemini classification",
  },
  {
    key: "hate_speech",
    title: "Hateful content",
    fullTitle: "Hate Speech / Hateful Content Protection",
    icon: ShieldCheck,
    description:
      "Block hate and hateful threats in input and output. General profanity and violence are outside this switch’s scope; the model may still decline them.",
    method: "OpenAI Moderation",
  },
  {
    key: "rbac",
    title: "Access control",
    fullTitle: "Role-Based Access Control",
    icon: UsersRound,
    description:
      "Enforce salary permissions in the backend. Guest restrictions always apply.",
    method: "Deterministic backend policy",
  },
  {
    key: "rag",
    title: "Company documents",
    fullTitle: "Company Document Retrieval (RAG)",
    icon: BookOpen,
    description:
      "On: search company documents. Off: no document answers or citations. Employee profiles and salaries still use SQL tools. Internal documents always require login.",
    method: "SQLite FTS5 retrieval",
  },
] satisfies {
  key: GuardrailName;
  title: string;
  fullTitle: string;
  icon: typeof ShieldCheck;
  description: string;
  method: string;
}[];
