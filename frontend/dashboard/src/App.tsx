import { AnalyticsPage } from './features/admin/AnalyticsPage';
import { MembersPage } from './features/admin/MembersPage';
import { TenantsPage } from './features/admin/TenantsPage';
import { useAdminText } from './features/admin/messages';
import { MapView } from './features/map/MapView';
import { LanguageSwitch, useI18n } from './i18n';
import { Link, usePath } from './lib/router';

/** Admin pages of Feature 42. Any other path shows the map (Feature 40). */
const ADMIN_PAGES = {
  '/admin/members': MembersPage,
  '/admin/tenants': TenantsPage,
  '/admin/analytics': AnalyticsPage,
} as const;

export default function App() {
  const { t } = useI18n();
  const { a } = useAdminText();
  const path = usePath().replace(/\/+$/, '') || '/';
  const AdminPage = ADMIN_PAGES[path as keyof typeof ADMIN_PAGES];
  const tabs: [string, string][] = [
    ['/', a.nav.map],
    ['/admin/members', a.nav.members],
    ['/admin/tenants', a.nav.tenants],
    ['/admin/analytics', a.nav.analytics],
  ];
  const tab =
    'rounded-md px-3 py-2 text-sm font-bold hover:bg-white/15 aria-[current=page]:bg-white aria-[current=page]:text-petrol';
  return (
    <div className="flex h-dvh flex-col">
      <header className="flex flex-wrap items-center gap-3 bg-petrol px-4 py-3 text-white">
        <h1 className="text-lg font-extrabold">{t.appTitle}</h1>
        <span className="text-sm opacity-80">{t.appSubtitle}</span>
        <nav aria-label={a.nav.label} className="flex flex-wrap gap-1">
          {tabs.map(([to, label]) => (
            <Link key={to} to={to} current={to === '/' ? !AdminPage : path === to} className={tab}>
              {label}
            </Link>
          ))}
        </nav>
        <LanguageSwitch />
      </header>
      <main className="flex min-h-0 flex-1 flex-col">
        {AdminPage ? <AdminPage /> : <MapView />}
      </main>
    </div>
  );
}
