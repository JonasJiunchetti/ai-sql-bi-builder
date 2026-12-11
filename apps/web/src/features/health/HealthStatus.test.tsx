import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { HealthStatus } from './HealthStatus.tsx';

function mockFetch(response: Response) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response));
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('HealthStatus', () => {
  it('shows API and database status from /api/health', async () => {
    mockFetch(Response.json({ status: 'ok', database: 'ok' }));

    render(<HealthStatus />);

    expect(await screen.findByText('API: ok · database: ok')).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith('/api/health', expect.anything());
  });

  it('shows that the API is unavailable when the request fails', async () => {
    mockFetch(new Response(null, { status: 503 }));

    render(<HealthStatus />);

    expect(await screen.findByText('API unavailable')).toBeInTheDocument();
  });
});
