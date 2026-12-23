/** The one theme every chart uses. The model never sets colors, and neither do the builders. */

/** What text on the canvas is drawn with. A canvas cannot inherit the page's font. */
export const CHART_FONT = 'Inter Variable';

/** Eight colors in a fixed order. Neighbors stay apart for common color blindness, checked per
 * surface with the dataviz validator (specs/features/019-presentation-ready-look.md). The ninth
 * series and later share a gray: a repeated color would name two of them. */
const LIGHT = {
  colors: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'],
  other: '#64748b',
  text: '#3b4350',
  line: '#e1e5ea',
  pointer: '#8a94a3',
  surface: '#ffffff',
  popup: '#ffffff',
};
const DARK: typeof LIGHT = {
  colors: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'],
  other: '#8a94a3',
  text: '#c9ced6',
  line: '#2e2f35',
  pointer: '#8a94a3',
  surface: '#18181b',
  popup: '#26272c',
};

/** ECharts starts the color list over when it ends, so the gray fills a full result's worth. */
const OTHERS = 1000;

export function chartTheme(dark: boolean, fontSize: number) {
  const { colors, other, text, line, pointer, surface, popup } = dark ? DARK : LIGHT;
  const label = { color: text, fontSize };
  return {
    darkMode: dark,
    color: [...colors, ...Array<string>(OTHERS).fill(other)],
    backgroundColor: 'transparent',
    textStyle: { fontFamily: `"${CHART_FONT}", sans-serif`, ...label },
    categoryAxis: {
      axisLine: { lineStyle: { color: line } },
      axisTick: { show: false },
      axisLabel: { ...label, hideOverlap: true },
      splitLine: { show: false },
    },
    valueAxis: {
      axisLine: { show: false },
      axisLabel: { ...label, hideOverlap: true },
      nameTextStyle: label,
      splitLine: { lineStyle: { color: line } },
    },
    legend: {
      textStyle: label,
      pageTextStyle: label,
      pageIconColor: text,
      pageIconInactiveColor: line,
    },
    tooltip: {
      backgroundColor: popup,
      borderColor: line,
      // No font here: ECharts draws canvas tooltips in the system's sans-serif, whatever is set.
      textStyle: { color: text, fontSize: Math.max(fontSize, 13) },
      axisPointer: {
        lineStyle: { color: pointer },
        shadowStyle: { color: pointer, opacity: 0.12 },
      },
    },
    line: { symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 } },
    bar: { barMaxWidth: 48, itemStyle: { borderRadius: 2 } },
    scatter: { symbolSize: 10 },
    pie: {
      label,
      labelLine: { lineStyle: { color: pointer } },
      itemStyle: { borderColor: surface, borderWidth: 2 },
    },
  };
}

export type ChartTheme = ReturnType<typeof chartTheme>;
