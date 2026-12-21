import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router';

import { Allowed } from '../features/auth/Allowed.tsx';
import { PasswordPage } from '../features/auth/PasswordPage.tsx';
import { RequireAuth } from '../features/auth/RequireAuth.tsx';
import { SignInPage } from '../features/auth/SignInPage.tsx';
import { ME_KEY, setSignedInUser } from '../features/auth/useMe.ts';
import { ConnectionPage } from '../features/connections/ConnectionPage.tsx';
import { ConnectionsPage } from '../features/connections/ConnectionsPage.tsx';
import { DashboardPage } from '../features/dashboards/DashboardPage.tsx';
import { DashboardsPage } from '../features/dashboards/DashboardsPage.tsx';
import { SettingsPage } from '../features/settings/SettingsPage.tsx';
import { UsersPage } from '../features/users/UsersPage.tsx';
import { setSessionProblemHandler } from '../shared/api/client.ts';
import { Layout } from './Layout.tsx';

export function App() {
  // Errors here are explained by the API and rarely transient, so they show at once.
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
      }),
  );
  useEffect(() => {
    // A session that ended (signed out elsewhere, expired, user deleted) leads to sign-in;
    // a temporary password leads to the new-password page. The route guard does both.
    setSessionProblemHandler((code) => {
      if (code === 'not_signed_in') {
        setSignedInUser(queryClient, null);
      } else {
        void queryClient.invalidateQueries({ queryKey: ME_KEY });
      }
    });
  }, [queryClient]);
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/sign-in" element={<SignInPage />} />
          <Route element={<RequireAuth />}>
            <Route element={<Layout />}>
              <Route index element={<Navigate to="/dashboards" replace />} />
              <Route element={<Allowed action="useConnections" />}>
                <Route path="/connections" element={<ConnectionsPage />} />
                <Route path="/connections/:id" element={<ConnectionPage />} />
              </Route>
              <Route path="/dashboards" element={<DashboardsPage />} />
              <Route path="/dashboards/:id" element={<DashboardPage />} />
              <Route element={<Allowed action="manageUsers" />}>
                <Route path="/users" element={<UsersPage />} />
              </Route>
              <Route element={<Allowed action="manageSettings" />}>
                <Route path="/settings" element={<SettingsPage />} />
              </Route>
              <Route path="/password" element={<PasswordPage />} />
              <Route path="*" element={<p>Page not found.</p>} />
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
