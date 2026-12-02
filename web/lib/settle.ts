/** Await a promise and return its value or its error message, for pages that show either. */
export type Settled<T> = { ok: true; value: T } | { ok: false; error: string };

export async function settle<T>(promise: Promise<T>): Promise<Settled<T>> {
  try {
    return { ok: true, value: await promise };
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : String(error) };
  }
}
