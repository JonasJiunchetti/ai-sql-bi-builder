/** Runs at most `size` tasks at once; the others wait in the order they came. */
export function createLimiter(size: number) {
  let running = 0;
  const waiting: (() => void)[] = [];

  return async function limit<T>(task: () => Promise<T>): Promise<T> {
    if (running >= size) await new Promise<void>((resolve) => waiting.push(resolve));
    running += 1;
    try {
      return await task();
    } finally {
      running -= 1;
      waiting.shift()?.();
    }
  };
}

/** F006: at most 4 tile queries run at the same time, across the whole app. */
export const limitTileRuns = createLimiter(4);
