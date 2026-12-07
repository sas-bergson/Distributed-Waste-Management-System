/**
 * Create the password_reset_tokens table for single-use password reset flows.
 *
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
export const up = (pgm) => {
  pgm.createTable('password_reset_tokens', {
    id: {
      type: 'uuid',
      primaryKey: true,
      notNull: true,
      default: pgm.func('gen_random_uuid()'),
    },
    citizen_id: {
      type: 'uuid',
      notNull: true,
      references: 'citizens(id)',
      onDelete: 'CASCADE',
    },
    token_hash: {
      type: 'varchar(64)',
      notNull: true,
    },
    expires_at: {
      type: 'timestamptz',
      notNull: true,
    },
    used_at: {
      type: 'timestamptz',
      notNull: false,
      default: null,
    },
    created_at: {
      type: 'timestamptz',
      notNull: true,
      default: pgm.func('current_timestamp'),
    },
  });

  pgm.createIndex('password_reset_tokens', 'token_hash', {
    unique: true,
    name: 'password_reset_tokens_token_hash_unique',
  });

  pgm.createIndex('password_reset_tokens', 'citizen_id', {
    name: 'password_reset_tokens_citizen_id_idx',
  });
};

/**
 * Roll back the password_reset_tokens table migration.
 *
 * @param {import('node-pg-migrate').MigrationBuilder} pgm
 */
export const down = (pgm) => {
  pgm.dropTable('password_reset_tokens');
};
