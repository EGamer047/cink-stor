/** Keep a status link bound to its own run, even when the next run has started. */
export function liveRunProgress(id:string, progress?:Record<string,unknown>) {
  if (progress && (!progress.run_id || String(progress.run_id) === id)) {
    return {...progress,run_id:id};
  }
  // The run may have ended between requests. ProgressDetails checks its history.
  return {run_id:id};
}
