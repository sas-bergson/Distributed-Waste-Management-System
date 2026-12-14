import type { BucketId, RoadId } from '../palette';

/** Interface texts in English (default for tests) and French. */
export type Lang = 'en' | 'fr';

const en = {
  appTitle: 'Group 8 · 40/IMP',
  appSubtitle: 'Operations · Waste map',
  language: 'Language',

  findLocation: 'Find a location',
  locationIdPlaceholder: 'Location id',
  wasteType: 'Waste type',
  any: 'Any',
  spfRequest: 'SPF request',
  noRequest: 'No request',
  requested: 'Requested',
  inProgress: 'In progress',
  collected: 'Collected',
  lastReport: 'Last report',
  anyTime: 'Any time',
  last24h: 'Last 24 hours',
  last3d: 'Last 3 days',
  last7d: 'Last 7 days',
  resetFilters: 'Reset filters',

  wasteAmount: 'Waste amount',
  roadCondition: 'Road condition',
  spfRequested: 'SPF requested',

  mapLabel: 'Waste map',
  count: (shown: number, total: number) => `${shown} of ${total} locations shown`,
  loading: 'Loading…',
  truncated: 'Not every location is shown here. Zoom in to see them all.',
  empty: 'No waste location in this area.',
  sessionEnded: 'Your session has ended. Sign in again to load the map.',
  loadFailed: 'The map data could not be loaded.',
  retry: 'Retry',
  noWebGl: 'This browser cannot draw the map (WebGL is turned off or not supported).',
  streetMap: 'Street map',
  districtsOnly: 'Districts only',
  streetUnavailable: 'The street map could not load (no Internet?). Showing district outlines.',
  describe: (amount: string, road: string, id: string) =>
    `${amount} waste, ${road} road, location ${id}`,

  location: (id: string) => `Location ${id}`,
  closeDetails: 'Close details',
  amount: 'Amount',
  road: 'Road',
  unknown: 'Unknown',
  none: 'None',

  locations: 'Locations',
  shown: 'shown',
  highOrOverflow: 'high or overflow',
  stale: 'stale',
  noMatch: 'No location matches these filters.',
  more: (n: number) => `${n} more: zoom in or filter to see them.`,
  noReportYet: 'no report',
  underAnHour: 'under 1 h ago',
  hoursAgo: (h: number) => `${h} h ago`,
  daysAgo: (d: number) => `${d} days ago`,

  /** English labels come from palette.json. */
  bucket: null as Partial<Record<BucketId, [label: string, range: string]>> | null,
  roadLabel: null as Partial<Record<RoadId, string>> | null,
  wasteTypes: {
    household: 'Household',
    plastic: 'Plastic',
    organic: 'Organic',
    construction: 'Construction',
    electronic: 'Electronic',
    hazardous: 'Hazardous',
    mixed: 'Mixed',
    other: 'Other',
  } as Record<string, string>,
};

export type Messages = typeof en;

const fr: Messages = {
  appTitle: 'Groupe 8 · 40/IMP',
  appSubtitle: 'Exploitation · Carte des déchets',
  language: 'Langue',

  findLocation: 'Rechercher un point',
  locationIdPlaceholder: 'Identifiant du point',
  wasteType: 'Type de déchet',
  any: 'Tous',
  spfRequest: 'Demande SPF',
  noRequest: 'Aucune demande',
  requested: 'Demandée',
  inProgress: 'En cours',
  collected: 'Collectée',
  lastReport: 'Dernier signalement',
  anyTime: 'Toutes dates',
  last24h: 'Dernières 24 heures',
  last3d: '3 derniers jours',
  last7d: '7 derniers jours',
  resetFilters: 'Réinitialiser les filtres',

  wasteAmount: 'Quantité de déchets',
  roadCondition: 'État de la route',
  spfRequested: 'SPF demandé',

  mapLabel: 'Carte des déchets',
  count: (shown, total) => `${shown} points affichés sur ${total}`,
  loading: 'Chargement…',
  truncated: 'Tous les points ne sont pas affichés ici. Zoomez pour les voir tous.',
  empty: 'Aucun point de déchets dans cette zone.',
  sessionEnded: 'Votre session est terminée. Reconnectez-vous pour charger la carte.',
  loadFailed: 'Les données de la carte n’ont pas pu être chargées.',
  retry: 'Réessayer',
  noWebGl: 'Ce navigateur ne peut pas afficher la carte (WebGL désactivé ou non pris en charge).',
  streetMap: 'Plan des rues',
  districtsOnly: 'Arrondissements seuls',
  streetUnavailable:
    'Le plan des rues n’a pas pu se charger (pas d’Internet ?). Affichage des arrondissements.',
  describe: (amount, road, id) => `Déchets : ${amount}, route : ${road}, point ${id}`,

  location: (id) => `Point ${id}`,
  closeDetails: 'Fermer la fiche',
  amount: 'Quantité',
  road: 'Route',
  unknown: 'Inconnu',
  none: 'Aucun',

  locations: 'Points',
  shown: 'affichés',
  highOrOverflow: 'élevés ou débordants',
  stale: 'anciens',
  noMatch: 'Aucun point ne correspond à ces filtres.',
  more: (n) => `${n} de plus : zoomez ou filtrez pour les voir.`,
  noReportYet: 'aucun signalement',
  underAnHour: 'il y a moins d’1 h',
  hoursAgo: (h) => `il y a ${h} h`,
  daysAgo: (d) => `il y a ${d} jours`,

  bucket: {
    empty: ['Vide', '0-10 %'],
    low: ['Faible', '11-40 %'],
    moderate: ['Moyenne', '41-70 %'],
    high: ['Élevée', '71-90 %'],
    overflow: ['Débordement', '> 90 % ou signalé'],
    unknown: ['Inconnue / ancienne', 'pas de signalement récent'],
  },
  roadLabel: {
    good: 'Bonne / goudronnée',
    degraded: 'Dégradée',
    unpaved: 'Non revêtue / piste',
    impassable: 'Impraticable / bloquée',
  },
  wasteTypes: {
    household: 'Ménagers',
    plastic: 'Plastique',
    organic: 'Organiques',
    construction: 'Gravats',
    electronic: 'Électroniques',
    hazardous: 'Dangereux',
    mixed: 'Mélangés',
    other: 'Autres',
  },
};

export const messages: Record<Lang, Messages> = { en, fr };
