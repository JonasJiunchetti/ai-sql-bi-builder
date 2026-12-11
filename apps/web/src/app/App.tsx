import { HealthStatus } from '../features/health/HealthStatus.tsx';

export function App() {
  return (
    <main>
      <h1>ai-sql-bi-builder</h1>
      <p>Ask questions about your data in natural language.</p>
      <HealthStatus />
    </main>
  );
}
