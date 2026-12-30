DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers CASCADE;
CREATE TABLE customers (id SERIAL PRIMARY KEY, name TEXT, phone TEXT, do_not_call BOOLEAN DEFAULT FALSE);
CREATE TABLE technicians (id SERIAL PRIMARY KEY, name TEXT);
CREATE TABLE visits (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, visit_date DATE, slot TEXT, status TEXT);
CREATE TABLE waiting_list (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, preferred_slot TEXT, priority INT);
CREATE TABLE call_responses (id SERIAL PRIMARY KEY, visit_id INT REFERENCES visits, response TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE schedule (id SERIAL PRIMARY KEY, visit_id INT REFERENCES visits, technician_id INT REFERENCES technicians,
  visit_date DATE, slot TEXT, status TEXT DEFAULT 'booked', reason TEXT);
CREATE UNIQUE INDEX one_job_per_slot ON schedule (technician_id, visit_date, slot) WHERE status <> 'cancelled';
CREATE UNIQUE INDEX one_slot_per_visit ON schedule (visit_id) WHERE status <> 'cancelled';
