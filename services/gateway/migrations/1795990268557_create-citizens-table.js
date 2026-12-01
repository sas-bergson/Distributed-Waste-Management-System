/**
 * Create the citizens table.
 *
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
export const up = (pgm) => {
  pgm.createTable('citizens', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()'),
    },
    full_name: {
      type: 'varchar(120)',
      notNull: true,
    },
    email: {
      type: 'varchar(254)',
      notNull: true,
    },
    password_hash: {
      type: 'text',
      notNull: true,
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('current_timestamp'),
    },
  });

  // Enforce case-insensitive email uniqueness at database level.
  pgm.createIndex(
    'citizens',
    pgm.func('lower(email)'),
    {
      unique: true,
      name: 'citizens_email_lower_unique',
    },
  );
};

/**
 * Roll back the citizens table migration.
 *
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
export const down = (pgm) => {
  pgm.dropTable('citizens');
};
