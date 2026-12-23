import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ChevronDownIcon, MonitorIcon, MoonIcon, SunIcon, UserIcon } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { Button } from '../../shared/ui/button.tsx';
import { Popover, PopoverContent, PopoverTrigger } from '../../shared/ui/popover.tsx';
import { setThemeChoice, THEME_CHOICES, useThemeChoice } from '../../shared/theme.ts';
import { signOut } from './api.ts';
import { setSignedInUser, useSignedInUser } from './useMe.ts';

const ROLE_LABELS = { viewer: 'Viewer', builder: 'Builder', admin: 'Admin' } as const;
const THEMES = {
  light: ['Light', SunIcon],
  dark: ['Dark', MoonIcon],
  system: ['System', MonitorIcon],
} as const;

export function UserMenu() {
  const me = useSignedInUser();
  const [open, setOpen] = useState(false);
  const theme = useThemeChoice();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const mutation = useMutation({
    mutationFn: signOut,
    onSettled: () => {
      // Whatever the answer, this browser forgets the user and everything it loaded for them.
      setSignedInUser(queryClient, null);
      void navigate('/sign-in', { replace: true });
    },
  });
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="sm" aria-label={`User menu: ${me.name}`}>
          <UserIcon aria-hidden />
          <span className="max-w-40 truncate">{me.name}</span>
          <ChevronDownIcon aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="grid w-64 gap-3">
        <div className="grid gap-0.5 text-sm">
          <p className="font-medium">{me.name}</p>
          <p className="truncate text-muted-foreground">{me.email}</p>
          <p className="text-muted-foreground">{ROLE_LABELS[me.role]}</p>
        </div>
        <div role="group" aria-label="Theme" className="grid grid-cols-3 gap-1">
          {THEME_CHOICES.map((choice) => {
            const [label, Icon] = THEMES[choice];
            return (
              <Button
                key={choice}
                variant={choice === theme ? 'secondary' : 'ghost'}
                size="xs"
                aria-pressed={choice === theme}
                onClick={() => setThemeChoice(choice)}
              >
                <Icon aria-hidden />
                {label}
              </Button>
            );
          })}
        </div>
        <nav aria-label="Account" className="grid gap-1">
          <Button variant="ghost" size="sm" className="justify-start" asChild>
            <Link to="/password" onClick={() => setOpen(false)}>
              Change password
            </Link>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="justify-start"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate()}
          >
            Sign out
          </Button>
        </nav>
      </PopoverContent>
    </Popover>
  );
}
