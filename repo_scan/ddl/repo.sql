-- Create repo table
CREATE TABLE repo
(
    repo_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    time_added           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    download_url         TEXT,
    repo                 TEXT,
    git_commit           TEXT,
    directory            TEXT,
    file                 TEXT,
    serialization_method TEXT,
    result               BLOB,
    error_code           INTEGER,
    error_msg            JSON
);