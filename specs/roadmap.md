# Roadmap

| ID | Feature | Milestone | Priority | Dependencies | Status | Specification |
|---|---|---|---|---|---|---|
| F000 | Project scaffold | — | High | — | done | [foundations §14](../docs/foundations.md) |
| F001 | Sample database | M1 | High | F000 | done | [F001](features/001-sample-database.md) |
| F002 | Connect a database | M1 | High | F001 | done | [F002](features/002-connect-a-database.md) |
| F003 | Run safe SQL | M1 | High | F002 | done | [F003](features/003-run-safe-sql.md) |
| F004 | Ask in plain language | M1 | High | F003 | done | [F004](features/004-ask-in-plain-language.md) |
| F005 | Chart the answer | M1 | High | F004 | done | [F005](features/005-chart-the-answer.md) |
| F006 | Save and open dashboards | M2 | High | F003, F005 | done | [F006](features/006-save-and-open-dashboards.md) |
| F007 | Arrange a dashboard | M2 | High | F006 | done | [F007](features/007-arrange-a-dashboard.md) |
| F008 | Filter a dashboard by date | M2 | Medium | F006 | done | [F008](features/008-filter-a-dashboard-by-date.md) |
| F009 | End-to-end tests in CI | small feature | High | F002, F004, F006 | done | [F009](features/009-end-to-end-tests-in-ci.md) |
| F010 | Sign in | M3 | High | F006, F009 | done | [F010](features/010-sign-in.md) |
| F011 | Manage users | M3 | High | F010 | done | [F011](features/011-manage-users.md) |
| F012 | Roles and permissions | M3 | High | F010, F011 | done | [F012](features/012-roles-and-permissions.md) |
| F013 | Share dashboards | M3 | High | F010, F012 | done | [F013](features/013-share-dashboards.md) |
| F014 | Encryption key rotation | M4 | High | F002 | done | [F014](features/014-encryption-key-rotation.md) |
| F015 | Runtime settings store | M4 | High | F014, F003, F004, F010 | done | [F015](features/015-runtime-settings-store.md) |
| F016 | Settings page | M4 | High | F015, F012 | done | [F016](features/016-settings-page.md) |
| F017 | Production deploy | small feature | High | F010, F014 | in-progress | [F017](features/017-production-deploy.md) |
| F018 | Backups and restore | small feature | High | F017 | proposed | [F018](features/018-backups-and-restore.md) |
| F019 | Presentation-ready look | small feature | High | F005, F007, F008 | done | [F019](features/019-presentation-ready-look.md) |

Delivery order from here:

1. README refresh with screenshots of the new look (no spec yet).
2. F018, before the app holds real client data.
3. App polish: sidebar, dashboard list, loading states, image export (no spec yet).
4. M5, after the first client presentations.

Shared technical decisions: [architecture](../docs/architecture.md).
