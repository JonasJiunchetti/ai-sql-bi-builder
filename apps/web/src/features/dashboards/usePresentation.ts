import { useEffect, useRef } from 'react';

import { usePresenting } from '../../shared/presenting.ts';

function exitFullscreen() {
  if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
}

/** Presenting a dashboard: on the whole screen, or in the whole window where that is refused.
 * Leaving either way, or the page, undoes both. */
export function usePresentation() {
  const [presenting, setPresenting] = usePresenting();
  const active = useRef(false);
  /** Gets the focus back afterwards; it is not on the page while presenting. */
  const presentButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!presenting) return;
    active.current = true;
    const onFullscreenChange = () => {
      if (!document.fullscreenElement) setPresenting(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      // An open date picker or dialog handles Escape first and marks it as handled.
      if (event.key === 'Escape' && !event.defaultPrevented) setPresenting(false);
    };
    document.addEventListener('fullscreenchange', onFullscreenChange);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('fullscreenchange', onFullscreenChange);
      document.removeEventListener('keydown', onKeyDown);
      active.current = false;
      setPresenting(false);
      exitFullscreen();
      // eslint-disable-next-line react-hooks/exhaustive-deps -- the button of the page as it is now
      presentButton.current?.focus();
    };
  }, [presenting, setPresenting]);

  function present() {
    setPresenting(true);
    // The whole document, not the dashboard: the date picker opens at the end of the body.
    if (!document.fullscreenEnabled) return;
    document.documentElement.requestFullscreen().then(
      () => {
        // Left before the browser got there.
        if (!active.current) exitFullscreen();
      },
      () => undefined,
    );
  }

  return { presenting, present, leave: () => setPresenting(false), presentButton };
}
