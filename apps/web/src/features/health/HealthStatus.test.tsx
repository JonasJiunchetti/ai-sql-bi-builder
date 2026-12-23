import { act, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { HealthStatus } from './HealthStatus.tsx';

function mockFetch(response: Response) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('HealthStatus', () => {
  it('shows nothing while everything works', async () => {
    mockFetch(Response.json({ status: 'ok', database: 'ok' }));

    const { container } = render(<HealthStatus />);

    await waitFor(() => expect(fetch).toHaveBeenCalledWith('/api/health', expect.anything()));
    await act(() => Promise.resolve());
    expect(container).toBeEmptyDOMElement();
  });

  it('shows which part is not working', async () => {
    mockFetch(Response.json({ status: 'degraded', database: 'error' }));

    render(<HealthStatus />);

    expect(await screen.findByText('API: degraded · database: error')).toBeInTheDocument();
  });

  it('shows that the API is unavailable when the request fails', async () => {
    mockFetch(new Response(null, { status: 503 }));

    render(<HealthStatus />);

    expect(await screen.findByText('API unavailable')).toBeInTheDocument();
  });
});
