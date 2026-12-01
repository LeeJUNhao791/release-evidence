# Security

Do not execute smoke scripts from an untrusted artifact. Explicit opt-in authorizes execution
with your current user's privileges; extraction validation and Python `-I` are not isolation.
The helper does not verify authenticity, signatures, provenance, or release approval.

For a suspected vulnerability, use the repository's private vulnerability reporting feature
if enabled. If no private channel is available, open a minimal issue asking for a private
contact without exploit details, secrets or private files. A maintained release/support
policy will be stated when releases exist; this MVP has no published releases.
