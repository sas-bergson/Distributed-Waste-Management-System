import { useI18n, type Lang } from '../../i18n';

/** Texts of the admin pages (Feature 42), in English and French. */
const en = {
  nav: {
    label: 'Sections',
    map: 'Map',
    members: 'Members',
    tenants: 'Districts',
    analytics: 'Analytics',
  },

  loading: 'Loading…',
  retry: 'Retry',
  cancel: 'Cancel',
  confirm: 'Confirm',
  save: 'Save',
  close: 'Close',
  accessDenied: 'Access denied',
  accessDeniedBody: 'Your role does not give access to this page. Ask an admin of your district.',
  sessionEnded: 'Your session has ended. Sign in again to continue.',
  loadFailed: 'This information could not be loaded.',
  noMembership: 'Your account is not a member of any district yet.',

  roles: {
    platform_admin: 'Platform admin',
    admin: 'Admin',
    supervisor: 'Supervisor',
    operator: 'Operator',
    field_agent: 'Field agent',
    reporter: 'Reporter',
    citizen: 'Citizen',
  } as Record<string, string>,

  errors: {
    last_admin: 'A district must always keep at least one admin.',
    tenant_conflict:
      'Someone else changed this district first. The list now shows its current status.',
    forbidden: 'Your role does not allow this action.',
    not_found: 'This item no longer exists. The list has been reloaded.',
    invalid: 'The server refused these values. Check them and try again.',
    rate_limited: 'Too many requests. Wait a moment and try again.',
    network: 'The server could not be reached. Check the connection and try again.',
    generic: 'The change could not be saved.',
  },

  membersTitle: 'Members and roles',
  membersIntro: (district: string) => `People who belong to ${district}, and their role.`,
  user: 'User',
  role: 'Role',
  memberSince: 'Member since',
  you: 'you',
  roleOf: (user: string) => `Role of ${user}`,
  readOnly: 'Read only: only an admin of this district can change roles.',
  roleSaved: (user: string, role: string) => `${user} is now ${role}.`,
  noMembers: 'No members yet.',

  tenantsTitle: 'Districts',
  tenantsIntro: 'Districts (tenants) and their status.',
  tenantsIntroOwn: 'Your district. Only a platform admin can suspend or delete a district.',
  name: 'Name',
  slug: 'Short name',
  status: 'Status',
  actions: 'Actions',
  statuses: { active: 'Active', suspended: 'Suspended', deleted: 'Deleted' } as Record<
    string,
    string
  >,
  reasonShown: (reason: string) => `Reason: ${reason}`,
  rename: 'Rename',
  suspend: 'Suspend',
  reactivate: 'Reactivate',
  remove: 'Delete',
  renameTitle: (name: string) => `Rename ${name}`,
  newName: 'New name',
  suspendTitle: (name: string) => `Suspend ${name}`,
  suspendBody: 'Its members can no longer use the platform until it is reactivated.',
  reason: 'Reason (optional, kept in the audit trail)',
  deleteTitle: (name: string) => `Delete ${name}`,
  deleteBody:
    'The district disappears from the platform. Its records are kept (soft delete), but this cannot be undone from the dashboard.',
  noTenants: 'No district to show.',

  analyticsTitle: 'Waste volume',
  analyticsIntro: 'Locations and reports per waste-amount bucket, from the analytics service.',
  district: 'District',
  myDistrict: (name: string) => `${name} (mine)`,
  dataAsOf: 'Data as of',
  lagNote: 'Analytics can lag a little behind the live map.',
  period: (from: string, to: string) => `Period: ${from} to ${to}`,
  bucket: 'Amount',
  locations: 'Locations',
  reports: 'Reports',
  total: 'Total',
  overflowShare: 'Locations in overflow',
  analyticsUnavailable: 'The analytics service is not available right now.',
};

export type AdminMessages = typeof en;

const fr: AdminMessages = {
  nav: {
    label: 'Rubriques',
    map: 'Carte',
    members: 'Membres',
    tenants: 'Arrondissements',
    analytics: 'Statistiques',
  },

  loading: 'Chargement…',
  retry: 'Réessayer',
  cancel: 'Annuler',
  confirm: 'Confirmer',
  save: 'Enregistrer',
  close: 'Fermer',
  accessDenied: 'Accès refusé',
  accessDeniedBody:
    'Votre rôle ne donne pas accès à cette page. Adressez-vous à un admin de votre arrondissement.',
  sessionEnded: 'Votre session est terminée. Reconnectez-vous pour continuer.',
  loadFailed: 'Ces informations n’ont pas pu être chargées.',
  noMembership: 'Votre compte n’est encore membre d’aucun arrondissement.',

  roles: {
    platform_admin: 'Admin plateforme',
    admin: 'Admin',
    supervisor: 'Superviseur',
    operator: 'Opérateur',
    field_agent: 'Agent de terrain',
    reporter: 'Signaleur',
    citizen: 'Citoyen',
  },

  errors: {
    last_admin: 'Un arrondissement doit toujours garder au moins un admin.',
    tenant_conflict:
      'Quelqu’un d’autre a modifié cet arrondissement avant vous. La liste affiche maintenant son état réel.',
    forbidden: 'Votre rôle ne permet pas cette action.',
    not_found: 'Cet élément n’existe plus. La liste a été rechargée.',
    invalid: 'Le serveur a refusé ces valeurs. Vérifiez-les et réessayez.',
    rate_limited: 'Trop de requêtes. Patientez un instant puis réessayez.',
    network: 'Le serveur est injoignable. Vérifiez la connexion et réessayez.',
    generic: 'La modification n’a pas pu être enregistrée.',
  },

  membersTitle: 'Membres et rôles',
  membersIntro: (district) => `Les personnes de ${district} et leur rôle.`,
  user: 'Utilisateur',
  role: 'Rôle',
  memberSince: 'Membre depuis',
  you: 'vous',
  roleOf: (user) => `Rôle de ${user}`,
  readOnly: 'Lecture seule : seul un admin de cet arrondissement peut changer les rôles.',
  roleSaved: (user, role) => `${user} est maintenant ${role}.`,
  noMembers: 'Aucun membre pour l’instant.',

  tenantsTitle: 'Arrondissements',
  tenantsIntro: 'Les arrondissements (tenants) et leur état.',
  tenantsIntroOwn:
    'Votre arrondissement. Seul un admin plateforme peut suspendre ou supprimer un arrondissement.',
  name: 'Nom',
  slug: 'Nom court',
  status: 'État',
  actions: 'Actions',
  statuses: { active: 'Actif', suspended: 'Suspendu', deleted: 'Supprimé' },
  reasonShown: (reason) => `Motif : ${reason}`,
  rename: 'Renommer',
  suspend: 'Suspendre',
  reactivate: 'Réactiver',
  remove: 'Supprimer',
  renameTitle: (name) => `Renommer ${name}`,
  newName: 'Nouveau nom',
  suspendTitle: (name) => `Suspendre ${name}`,
  suspendBody: 'Ses membres ne peuvent plus utiliser la plateforme jusqu’à sa réactivation.',
  reason: 'Motif (facultatif, conservé dans le journal d’audit)',
  deleteTitle: (name) => `Supprimer ${name}`,
  deleteBody:
    'L’arrondissement disparaît de la plateforme. Ses données sont conservées (suppression logique), mais le tableau de bord ne permet pas de l’annuler.',
  noTenants: 'Aucun arrondissement à afficher.',

  analyticsTitle: 'Volume de déchets',
  analyticsIntro:
    'Points et signalements par niveau de quantité de déchets, d’après le service de statistiques.',
  district: 'Arrondissement',
  myDistrict: (name) => `${name} (le mien)`,
  dataAsOf: 'Données au',
  lagNote: 'Les statistiques peuvent avoir un léger retard sur la carte en direct.',
  period: (from, to) => `Période : du ${from} au ${to}`,
  bucket: 'Quantité',
  locations: 'Points',
  reports: 'Signalements',
  total: 'Total',
  overflowShare: 'Points en débordement',
  analyticsUnavailable: 'Le service de statistiques n’est pas disponible pour le moment.',
};

export const adminMessages: Record<Lang, AdminMessages> = { en, fr };

/** Admin texts in the language chosen in the header. */
export function useAdminText() {
  const i18n = useI18n();
  return { ...i18n, a: adminMessages[i18n.lang] };
}
