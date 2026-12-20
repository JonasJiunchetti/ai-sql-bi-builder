import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { DASHBOARDS_KEY } from '../dashboards/useDashboards.ts';
import { changeRole, createUser, deleteUser, listUsers, resetPassword } from './api.ts';

export const USERS_KEY = ['users'];

export const useUsers = () => useQuery({ queryKey: USERS_KEY, queryFn: listUsers });

/** Users and dashboard owners change together (hand-over), so both lists reload. */
function useUsersMutation<Input, Output>(mutationFn: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: async () => {
      await queryClient.invalidateQueries({ queryKey: USERS_KEY });
      await queryClient.invalidateQueries({ queryKey: DASHBOARDS_KEY });
    },
  });
}

export const useCreateUser = () => useUsersMutation(createUser);
export const useChangeRole = () =>
  useUsersMutation(
    ({
      id,
      role,
      receiverId,
    }: {
      id: number;
      role: Parameters<typeof changeRole>[1];
      receiverId: number | null;
    }) => changeRole(id, role, receiverId),
  );
export const useResetPassword = () =>
  useUsersMutation(({ id, password }: { id: number; password: string }) =>
    resetPassword(id, password),
  );
export const useDeleteUser = () =>
  useUsersMutation(({ id, receiverId }: { id: number; receiverId: number | null }) =>
    deleteUser(id, receiverId),
  );
