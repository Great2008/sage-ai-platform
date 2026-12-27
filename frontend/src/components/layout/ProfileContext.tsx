"use client";

import { createContext, useContext } from "react";

export type ShellProfile = { role: string | null; email: string | null } | null;

export const ProfileContext = createContext<ShellProfile>(null);

export function useShellProfile(): ShellProfile {
  return useContext(ProfileContext);
}
