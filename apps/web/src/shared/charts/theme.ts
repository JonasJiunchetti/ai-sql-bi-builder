/** The one theme every chart uses. The model never sets colors. */
export const THEME_NAME = 'bibuilder';

const text = '#3f3f46';
const line = '#e4e4e7';

export const theme = {
  // Distinguishable for common color blindness (Okabe-Ito order, adjusted for white).
  color: [
    '#2563eb',
    '#ea580c',
    '#16a34a',
    '#9333ea',
    '#0891b2',
    '#ca8a04',
    '#db2777',
    '#475569',
    '#65a30d',
    '#dc2626',
    '#4f46e5',
    '#0d9488',
  ],
  backgroundColor: 'transparent',
  textStyle: { fontFamily: 'inherit', color: text },
  categoryAxis: {
    axisLine: { lineStyle: { color: line } },
    axisTick: { show: false },
    axisLabel: { color: text, hideOverlap: true },
    splitLine: { show: false },
  },
  valueAxis: {
    axisLine: { show: false },
    axisLabel: { color: text },
    splitLine: { lineStyle: { color: line } },
  },
  legend: { textStyle: { color: text } },
  line: { symbolSize: 6, lineStyle: { width: 2 } },
  bar: { barMaxWidth: 48 },
};
