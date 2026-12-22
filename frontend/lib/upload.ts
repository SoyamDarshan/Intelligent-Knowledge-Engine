// Sends one file to the book store and follows the loading job to its end.

import { API } from "./chat";

// Loading a whole book can take minutes; the backend runs it as a job.
export async function uploadBook(file: File): Promise<boolean> {
  const formData = new FormData();
  formData.append("file", file);
  try {
    const res = await fetch(`${API}/ingest/`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) return false;
    const { job_id } = await res.json();
    let job = { status: "queued" };
    while (job.status === "queued" || job.status === "loading") {
      await new Promise((resolve) => setTimeout(resolve, 2000));
      const poll = await fetch(`${API}/ingest/${job_id}`);
      if (!poll.ok) break;
      job = await poll.json();
    }
    return job.status === "done";
  } catch (e) {
    console.error(e);
    return false;
  }
}
