# AI Safety & Prompt Injection Defense — OpsSentinel AI

- Treats all logs, comments, and external text as untrusted data.
- `sanitize_untrusted_text()` redacts credentials (`redact_sensitive_text`) and strips prompt-injection directives (`[UNTRUSTED_INSTRUCTION_STRIPPED]`).
- Strictly read-only: cannot execute shell commands, mutate data, or bypass Phase 6 approvals.
