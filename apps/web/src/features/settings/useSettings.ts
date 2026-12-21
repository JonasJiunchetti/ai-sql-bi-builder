import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { listSettings } from './api.ts';

export const SETTINGS_KEY = ['settings'];

export const useSettings = () => useQuery({ queryKey: SETTINGS_KEY, queryFn: listSettings });

/** Any write changes what the page shows (value and source), so the list reloads. */
export function useSettingsMutation<Input, Output>(mutationFn: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: SETTINGS_KEY }),
  });
}
