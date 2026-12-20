import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  addChart,
  createDashboard,
  deleteDashboard,
  getDashboard,
  listDashboards,
  listDateColumns,
  type DateColumn,
  type NewChart,
  removeChart,
  renameDashboard,
  saveLayout,
  setDateColumn,
  type TileUpdate,
} from './api.ts';

export const DASHBOARDS_KEY = ['dashboards'];

export function useDashboards() {
  return useQuery({ queryKey: DASHBOARDS_KEY, queryFn: listDashboards });
}

export function useDashboard(id: number) {
  return useQuery({ queryKey: [...DASHBOARDS_KEY, id], queryFn: () => getDashboard(id) });
}

function useDashboardsMutation<Input, Output>(mutationFn: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: DASHBOARDS_KEY }),
  });
}

export interface SaveInput {
  /** An existing dashboard, or the name of a new one on `connectionId`. */
  target: { id: number } | { name: string; connectionId: number };
  chart: NewChart;
}

/** A new dashboard is created first, then the chart is added to it. */
export const useSaveChart = () =>
  useDashboardsMutation(async ({ target, chart }: SaveInput) => {
    const id =
      'id' in target ? target.id : (await createDashboard(target.name, target.connectionId)).id;
    await addChart(id, chart);
    return id;
  });

export const useRenameDashboard = () =>
  useDashboardsMutation(({ id, name }: { id: number; name: string }) => renameDashboard(id, name));
export const useDeleteDashboard = () => useDashboardsMutation(deleteDashboard);
export const useRemoveChart = () =>
  useDashboardsMutation(({ id, chartId }: { id: number; chartId: number }) =>
    removeChart(id, chartId),
  );

/** The saved dashboard replaces the cached one at once, so the grid does not jump back while
 * it is fetched again. */
export function useSaveLayout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, charts }: { id: number; charts: TileUpdate[] }) => saveLayout(id, charts),
    onSuccess: (saved) => queryClient.setQueryData([...DASHBOARDS_KEY, saved.id], saved),
    onSettled: () => queryClient.invalidateQueries({ queryKey: DASHBOARDS_KEY }),
  });
}

export const useSetDateColumn = () =>
  useDashboardsMutation(
    ({ id, chartId, dateColumn }: { id: number; chartId: number; dateColumn: DateColumn | null }) =>
      setDateColumn(id, chartId, dateColumn),
  );

/** The date and timestamp columns of the tables the SQL reads. */
export const useDateColumns = (connectionId: number, sql: string) =>
  useQuery({
    queryKey: ['date-columns', connectionId, sql],
    queryFn: ({ signal }) => listDateColumns(connectionId, sql, signal),
  });
