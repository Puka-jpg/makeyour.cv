import { ApiError } from "@/lib/api";

export function aiErrorMessage(err: unknown) {
  if (err instanceof ApiError) {
    if (err.status === 429) return "You have used all of today's AI uses. They reset tomorrow.";
    if (err.status === 400 || err.status === 413 || err.status === 422) return err.detail;
    // 502 is the backend saying the AI failed; it saved nothing and refunded the use
    if (err.status === 502) return "The AI could not finish this time. Nothing was changed, try again.";
  }
  // timeouts and dropped connections: the server may still have finished
  return "Something went wrong. Check your sections before you try again.";
}
