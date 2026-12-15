/** Registers only the chart types and parts in use, so the bundle stays small. */
import { BarChart, LineChart, PieChart, ScatterChart } from 'echarts/charts';
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';

import { theme, THEME_NAME } from './theme.ts';

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);
echarts.registerTheme(THEME_NAME, theme);

export type { EChartsCoreOption, EChartsType } from 'echarts/core';

export const initChart = (element: HTMLElement) => echarts.init(element, THEME_NAME);
