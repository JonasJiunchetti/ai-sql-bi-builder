import { Link } from 'react-router';

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '../../shared/ui/alert-dialog.tsx';
import { Alert, AlertDescription, AlertTitle } from '../../shared/ui/alert.tsx';
import { Button } from '../../shared/ui/button.tsx';
import type { ConnectionUser } from './api.ts';

interface Props {
  name: string;
  dashboards: ConnectionUser[];
  onForce: () => void;
  disabled: boolean;
}

/** The refused delete, the dashboards in the way, and the forced delete after a confirmation. */
export function ConnectionInUse({ name, dashboards, onForce, disabled }: Props) {
  const noun = dashboards.length === 1 ? 'dashboard' : 'dashboards';
  return (
    <Alert variant="destructive">
      <AlertTitle>
        “{name}” is used by {dashboards.length} {noun}, so it was not deleted
      </AlertTitle>
      <AlertDescription className="grid gap-3">
        <ul className="list-disc pl-5">
          {dashboards.map((dashboard) => (
            <li key={dashboard.id}>
              <Link to={`/dashboards/${dashboard.id}`} className="underline">
                {dashboard.name}
              </Link>
            </li>
          ))}
        </ul>
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="destructive" size="sm" className="w-fit" disabled={disabled}>
              Delete the connection and its {noun}
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>
                Delete “{name}” and {dashboards.length} {noun}?
              </AlertDialogTitle>
              <AlertDialogDescription>
                The {noun} and their charts are deleted with the connection. This cannot be undone.
                Nothing changes in the database itself.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Cancel</AlertDialogCancel>
              <AlertDialogAction variant="destructive" onClick={onForce}>
                Delete all
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </AlertDescription>
    </Alert>
  );
}
