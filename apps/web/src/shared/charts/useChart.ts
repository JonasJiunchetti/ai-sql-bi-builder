import { useEffect, useRef } from 'react';

import { type EChartsCoreOption, type EChartsType, initChart } from './echarts.ts';

/** Draws an option into the returned element and follows its size. */
export function useChart(option: EChartsCoreOption) {
  const element = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);

  useEffect(() => {
    if (!element.current) return;
    const instance = initChart(element.current);
    chart.current = instance;
    const observer =
      typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => instance.resize());
    observer?.observe(element.current);
    return () => {
      observer?.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    // notMerge: switching type must not keep axes or series of the previous one.
    chart.current?.setOption(option, { notMerge: true });
  }, [option]);

  return element;
}
