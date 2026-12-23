import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/** A device whose color scheme the test can switch. */
function mockDevice(dark: boolean) {
  const device = Object.assign(new EventTarget(), { matches: dark });
  vi.stubGlobal('matchMedia', () => device);
  return (next: boolean) => {
    device.matches = next;
    act(() => void device.dispatchEvent(new Event('change')));
  };
}

const isDarkPage = () => document.documentElement.classList.contains('dark');

beforeEach(() => {
  // The module reads the storage and the device once, when the app starts.
  vi.resetModules();
  localStorage.clear();
  document.documentElement.className = '';
});
afterEach(() => vi.unstubAllGlobals());

describe('the theme choice', () => {
  it('follows the device by default, also when it changes', async () => {
    const setDevice = mockDevice(true);
    const { useIsDark, useThemeChoice } = await import('./theme.ts');
    const { result } = renderHook(() => [useThemeChoice(), useIsDark()]);
    expect(result.current).toEqual(['system', true]);
    setDevice(false);
    expect(result.current).toEqual(['system', false]);
    expect(isDarkPage()).toBe(false);
  });

  it('keeps an explicit choice across visits and against the device', async () => {
    const setDevice = mockDevice(false);
    const first = await import('./theme.ts');
    first.setThemeChoice('dark');
    expect(isDarkPage()).toBe(true);
    setDevice(false);
    expect(isDarkPage()).toBe(true);

    vi.resetModules();
    const { useIsDark } = await import('./theme.ts');
    expect(renderHook(() => useIsDark()).result.current).toBe(true);
  });

  it('follows a choice made in another tab', async () => {
    mockDevice(false);
    const { useIsDark } = await import('./theme.ts');
    const { result } = renderHook(() => useIsDark());
    localStorage.setItem('askboard-theme', 'dark');
    act(() => void window.dispatchEvent(new StorageEvent('storage', { key: 'askboard-theme' })));
    expect(result.current).toBe(true);
    expect(isDarkPage()).toBe(true);
  });

  it('works when storage is blocked', async () => {
    mockDevice(false);
    vi.stubGlobal('localStorage', {
      getItem: () => {
        throw new Error('blocked');
      },
      setItem: () => {
        throw new Error('blocked');
      },
    });
    const { setThemeChoice } = await import('./theme.ts');
    setThemeChoice('dark');
    expect(isDarkPage()).toBe(true);
  });
});
