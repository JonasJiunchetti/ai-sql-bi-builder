import { Alert, AlertDescription } from './alert.tsx';

/** Shows a failed request. API messages are written for the user, so they are shown as they are. */
export function ErrorMessage({ error }: { error: Error }) {
  return (
    <Alert variant="destructive">
      <AlertDescription>{error.message}</AlertDescription>
    </Alert>
  );
}
