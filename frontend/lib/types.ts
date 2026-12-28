import type { components } from "@/lib/api-types";

// generated from the backend's OpenAPI spec: run `pnpm gen:api` after API changes
type S = components["schemas"];

export type Profile = S["ProfileSchema"];
export type Suggestion = S["SuggestionSchema"];
export type Requirement = S["RequirementSchema"];
export type AiUsage = S["AiUsageSchema"];
export type User = { id: string; email: string; first_name: string; last_name: string };
