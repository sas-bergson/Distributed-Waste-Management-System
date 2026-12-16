import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { bucketOf, roadOf } from '../palette';
import { messages, type Lang, type Messages } from './messages';

export type { Lang } from './messages';

const KEY = 'dwms.lang';

/** Saved choice, else the browser language: French for any `fr-*`, English otherwise. */
export function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === 'fr' || saved === 'en') return saved;
  } catch {
    // Storage can be unavailable (private mode, file pages); the browser language still works.
  }
  return typeof navigator !== 'undefined' && navigator.language?.toLowerCase().startsWith('fr')
    ? 'fr'
    : 'en';
}

export interface I18n {
  lang: Lang;
  t: Messages;
  setLang: (l: Lang) => void;
  bucketLabel: (id: string) => string;
  bucketRange: (id: string) => string;
  roadLabel: (id: string | null) => string;
  wasteType: (id: string | null) => string;
}

function make(lang: Lang, setLang: (l: Lang) => void): I18n {
  const t = messages[lang];
  return {
    lang,
    t,
    setLang,
    bucketLabel: (id) => {
      const b = bucketOf(id);
      return t.bucket?.[b.id]?.[0] ?? b.label;
    },
    bucketRange: (id) => {
      const b = bucketOf(id);
      return t.bucket?.[b.id]?.[1] ?? b.range_label;
    },
    roadLabel: (id) => {
      const r = id ? roadOf(id) : undefined;
      return r ? (t.roadLabel?.[r.id] ?? r.label) : t.unknown;
    },
    wasteType: (id) => (id ? (t.wasteTypes[id] ?? id) : t.unknown),
  };
}

/** English without a provider, so components and tests work on their own. */
const Context = createContext<I18n>(make('en', () => {}));

export function I18nProvider({ initial, children }: { initial?: Lang; children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => initial ?? initialLang());
  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = `${messages[lang].appTitle} · ${messages[lang].appSubtitle}`;
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      // Not saved: the choice lasts until the page is closed.
    }
  }, [lang]);
  const value = useMemo(() => make(lang, setLang), [lang]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export const useI18n = () => useContext(Context);

export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  const button =
    'min-h-9 rounded-md px-3 text-sm font-bold aria-pressed:bg-white aria-pressed:text-petrol';
  return (
    <div role="group" aria-label={t.language} className="ml-auto flex gap-1">
      {(['fr', 'en'] as const).map((l) => (
        <button
          key={l}
          type="button"
          data-testid={`lang-${l}`}
          aria-pressed={lang === l}
          lang={l}
          className={button}
          onClick={() => setLang(l)}
        >
          {l === 'fr' ? 'FR' : 'EN'}
        </button>
      ))}
    </div>
  );
}
