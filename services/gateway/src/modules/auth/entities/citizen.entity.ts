export interface Citizen {
  id: string;
  full_name: string;
  email: string;
  password_hash: string;
  created_at: Date;
}

export interface CreateCitizenInput {
  full_name: string;
  email: string;
  password_hash: string;
}
