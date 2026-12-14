import { MapView } from './features/map/MapView';
import { LanguageSwitch, useI18n } from './i18n';

export default function App() {
  const { t } = useI18n();
  return (
    <div className="flex h-dvh flex-col">
      <header className="flex items-center gap-3 bg-petrol px-4 py-3 text-white">
        <h1 className="text-lg font-extrabold">{t.appTitle}</h1>
        <span className="text-sm opacity-80">{t.appSubtitle}</span>
        <LanguageSwitch />
      </header>
      <main className="flex min-h-0 flex-1 flex-col">
        <MapView />
      </main>
    </div>
  );
}
