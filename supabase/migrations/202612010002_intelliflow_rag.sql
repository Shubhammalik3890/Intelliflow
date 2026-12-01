alter table public.knowledge_documents
  add column if not exists ingestion_status text not null default 'Pending',
  add column if not exists ingestion_error text,
  add column if not exists chunk_count integer not null default 0;

create index if not exists knowledge_documents_org_status_idx
  on public.knowledge_documents(organization_id, ingestion_status);
