ALTER TABLE ingress_enrollments ADD COLUMN broker_provisioned_at timestamptz;

UPDATE ingress_enrollments SET broker_provisioned_at = clock_timestamp();
