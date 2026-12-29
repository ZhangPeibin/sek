-- Mudi 0063ee4, MIT. See MUDI-LICENSE.
CREATE TABLE operation_tasks (
    task_id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    source_provider TEXT NOT NULL,
    source_session_id TEXT NOT NULL,
    source_record_path TEXT NOT NULL,
    source_working_directory TEXT NOT NULL,
    successor_provider TEXT,
    successor_executable TEXT,
    created_at_ms INTEGER NOT NULL,
    state_changed_at_ms INTEGER NOT NULL,
    worker_pid INTEGER,
    worker_started_at_ms INTEGER,
    provider_pid INTEGER,
    provider_started_at_ms INTEGER,
    prompt_sent_at_ms INTEGER,
    provider_exited_at_ms INTEGER,
    provider_exit_code INTEGER,
    running_deadline_ms INTEGER,
    cancellation_requested_at_ms INTEGER,
    termination_requested_at_ms INTEGER,
    retry_of_task_id TEXT,
    retry_ready_at_ms INTEGER,
    artifact_path TEXT,
    plan_provider TEXT,
    plan_working_directory TEXT,
    plan_executable TEXT,
    plan_arguments_json TEXT,
    plan_artifact_path TEXT,
    successor_launch_requested_at_ms INTEGER,
    successor_launch_failed_at_ms INTEGER,
    successor_launch_failure_code TEXT,
    successor_pid INTEGER,
    successor_process_started_at_ms INTEGER,
    successor_started_at_ms INTEGER,
    successor_exited_at_ms INTEGER,
    successor_exit_code INTEGER,
    successor_session_id TEXT,
    successor_linked_at_ms INTEGER,
    failure_code TEXT,
    acknowledged_at_ms INTEGER,
    end_current_run_authorized INTEGER NOT NULL DEFAULT 0,
    source_process_pid INTEGER,
    source_process_started_at_ms INTEGER,
    waiting_reason TEXT,
    waiting_deadline_ms INTEGER,
    control_used_at_ms INTEGER,
    deletion_requested_at_ms INTEGER,
    deletion_failure_code TEXT
);

CREATE UNIQUE INDEX one_non_terminal_task_per_session
ON operation_tasks(source_provider, source_session_id)
WHERE state IN ('queued', 'waiting', 'running');

CREATE TABLE managed_launch_registrations (
    registration_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    provider TEXT NOT NULL,
    working_directory BLOB NOT NULL,
    session_alias TEXT NOT NULL,
    description TEXT,
    tmux_socket_name TEXT NOT NULL,
    tmux_session_name TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL,
    launched_at_ms INTEGER,
    tmux_pane_id TEXT,
    provider_pid INTEGER,
    provider_started_at_ms INTEGER,
    terminal_opened_at_ms INTEGER,
    terminal_error TEXT,
    binding_error TEXT,
    binding_initializer INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE binding_receipts (
    receipt_id TEXT PRIMARY KEY,
    registration_id TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    source_path BLOB NOT NULL,
    source_format TEXT NOT NULL,
    provider_pid INTEGER NOT NULL,
    provider_started_at_ms INTEGER NOT NULL,
    issued_at_ms INTEGER NOT NULL
);

CREATE TABLE managed_sessions (
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    working_directory BLOB NOT NULL,
    session_alias TEXT NOT NULL,
    description TEXT,
    binding_receipt_id TEXT NOT NULL UNIQUE
        REFERENCES binding_receipts(receipt_id) ON DELETE RESTRICT,
    PRIMARY KEY (provider, native_session_id)
);

CREATE TABLE managed_current_runs (
    run_id TEXT PRIMARY KEY,
    opaque_ref TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    provider_pid INTEGER NOT NULL,
    provider_started_at_ms INTEGER NOT NULL,
    tmux_socket_name TEXT NOT NULL,
    tmux_session_name TEXT NOT NULL,
    binding_receipt_id TEXT NOT NULL UNIQUE
        REFERENCES binding_receipts(receipt_id) ON DELETE RESTRICT
);

CREATE TABLE managed_resume_registrations (
    registration_id TEXT PRIMARY KEY
        REFERENCES managed_launch_registrations(registration_id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    prior_run_id TEXT NOT NULL
        REFERENCES managed_current_runs(run_id) ON DELETE RESTRICT,
    UNIQUE (provider, native_session_id)
);

CREATE TABLE managed_metadata_syncs (
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    PRIMARY KEY (provider, native_session_id),
    FOREIGN KEY (provider, native_session_id)
        REFERENCES managed_sessions(provider, native_session_id) ON DELETE CASCADE
);

CREATE TABLE managed_launch_title_associations (
    registration_id TEXT PRIMARY KEY
        REFERENCES managed_launch_registrations(registration_id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL
);

CREATE TABLE session_metadata (
    provider TEXT NOT NULL,
    native_session_id TEXT NOT NULL,
    alias TEXT,
    description TEXT,
    disposition TEXT CHECK (
        disposition IS NULL OR disposition IN ('hidden', 'permanently_excluded')
    ),
    PRIMARY KEY (provider, native_session_id),
    CHECK (
        disposition != 'permanently_excluded'
        OR (alias IS NULL AND description IS NULL)
    )
);
PRAGMA user_version=1;
