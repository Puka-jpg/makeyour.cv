"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { AiUsage, Profile } from "@/lib/types";

export const profileKey = ["profile"] as const;
export const usageKey = ["ai-usage"] as const;

export function useProfile(enabled: boolean) {
  return useQuery({
    queryKey: profileKey,
    queryFn: () => api<Profile>("/api/profile"),
    enabled,
  });
}

export function useAiUsage(enabled: boolean) {
  return useQuery({
    queryKey: usageKey,
    queryFn: () => api<AiUsage>("/api/ai/usage"),
    enabled,
  });
}

export function useThemes(enabled: boolean) {
  return useQuery({
    queryKey: ["themes"],
    queryFn: () => api<{ themes: string[] }>("/api/resume/themes"),
    enabled,
    staleTime: Infinity,
  });
}

export function useRefreshProfile() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: profileKey });
}

export function useRefreshUsage() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: usageKey });
}

export function isProfileEmpty(p: Profile | undefined) {
  if (!p) return true;
  return (
    !p.personal_info &&
    !p.summary &&
    [
      p.education,
      p.experiences,
      p.projects,
      p.technical_skills,
      p.certifications,
      p.publications,
      p.custom_sections,
    ].every((list) => !list?.length)
  );
}
