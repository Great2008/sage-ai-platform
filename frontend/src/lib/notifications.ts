import { sageApiFetch } from "@/lib/api";

export type SageNotification = {
  id: string;
  type: string;
  title: string;
  message: string;
  action_url: string | null;
  read_at: string | null;
  created_at: string | null;
};

export function getNotifications(limit = 50) {
  return sageApiFetch<{ notifications: SageNotification[]; unread_count: number }>(
    `/api/v1/notifications?limit=${limit}`,
  );
}

export function markNotificationRead(id: string) {
  return sageApiFetch<{ notification: SageNotification }>(
    `/api/v1/notifications/${encodeURIComponent(id)}/read`,
    { method: "PATCH" },
  );
}

export function markAllNotificationsRead() {
  return sageApiFetch<{ updated: number }>("/api/v1/notifications/read-all", { method: "POST" });
}
