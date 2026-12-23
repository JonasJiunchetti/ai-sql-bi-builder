import { useEffect, useRef, useSyncExternalStore } from 'react';

import { type EChartsCoreOption, type EChartsType, initChart } from './echarts.ts';
import { CHART_FONT, type ChartTheme } from './theme.ts';

/** A canvas does not redraw when its font arrives, so charts wait for it. A font that fails or is
 * slow does not hold them back: they are drawn with the fallback. jsdom has no `document.fonts`. */
let fontSettled = !('fonts' in document);
const fontWait = fontSettled
  ? Promise.resolve()
  : Promise.race([
      document.fonts.load(`1em "${CHART_FONT}"`).catch(() => undefined),
      new Promise((resolve) => setTimeout(resolve, 3000)),
    ]).then(() => {
      fontSettled = true;
    });

function onFontSettled(listener: () => void) {
  let active = !fontSettled;
  void fontWait.then(() => {
    if (active) listener();
  });
  return () => {
    active = false;
  };
}

/** Draws an option into the returned element and follows its size. */
export function useChart(option: EChartsCoreOption, theme: ChartTheme) {
  const element = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);
  const ready = useSyncExternalStore(onFontSettled, () => fontSettled);

  useEffect(() => {
    if (!element.current || !ready) return;
    const instance = initChart(element.current, theme);
    chart.current = instance;
    const observer =
      typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => instance.resize());
    observer?.observe(element.current);
    return () => {
      observer?.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, [theme, ready]);

  useEffect(() => {
    // notMerge: switching type must not keep axes or series of the previous one.
    chart.current?.setOption(option, { notMerge: true });
    // A new theme or the font makes a new chart above, which needs the option again.
  }, [option, theme, ready]);

  return element;
}
