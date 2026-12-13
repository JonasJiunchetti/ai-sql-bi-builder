import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  addSampleConnection,
  createConnection,
  deleteConnection,
  getSchema,
  listConnections,
} from './api.ts';

const LIST_KEY = ['connections'];

export function useConnections() {
  return useQuery({ queryKey: LIST_KEY, queryFn: listConnections });
}

export function useSchema(connectionId: number) {
  return useQuery({
    queryKey: ['schema', connectionId],
    queryFn: () => getSchema(connectionId),
  });
}

function useListMutation<Input, Output>(mutationFn: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: LIST_KEY }),
  });
}

export const useCreateConnection = () => useListMutation(createConnection);
export const useAddSample = () => useListMutation(() => addSampleConnection());
export const useDeleteConnection = () => useListMutation(deleteConnection);
