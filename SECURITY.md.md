# Security Policy (CaseCompiler v18.2.0-Sovereign-Tribunal)

## Reporting a Vulnerability
If you discover a security vulnerability, parser evasion vector (`G01-ARMOR`), FNS INN / Chinese USCC (`GB 32100-2015`) oracle spoofing vector, or cryptographic issue in **CaseCompiler v18.2.0**, **CaseGate-MCP**, or **MAKROS-OS v11.1**, please report it privately to the author rather than opening a public issue:
- **Security Contact:** `polutshe@mail.ru`
- **Subject Line:** `[SECURITY] CaseCompiler v18.2.0 Vulnerability Report`

## Production Deployment Hardening Checklist
1. **Never use default development keys:** Always set strong, unique values for `CASE_FILTER_API_KEY`, `CASE_FILTER_SIGNING_KEY`, and `CASE_FILTER_GOST_KEY` in `.env` or your secrets manager.
2. **Use Asymmetric Ed25519 / GOST / SM3 Keys in Multi-Party Clearing:** Install `cryptography>=42.0.0` (and optionally `pygost` / `pycades`) and mount a dedicated PEM private key via `CASE_FILTER_ED25519_PEM` with restricted permissions (`chmod 600`).
3. **Secure 1C / EDO Reality Oracle Credentials:** Pass `CASE_FILTER_EDO_URL` and `CASE_FILTER_EDO_TOKEN` exclusively via encrypted environment variables over TLS (`https://`).
4. **Protect Persistent Volumes:** Ensure `merkle_ledger_state.json` and `audit_log.jsonl` reside on an append-only or access-controlled volume so historical Merkle roots cannot be truncated.
5. **Keep `G01-ARMOR`, Negation Guard, and Tribunal Escalation Strict:** Never disable input verification (`check_input=True`) when exposing autonomous AI agents or MCP tools to untrusted user input, and require human Keyholder sign-off whenever Tribunal Contour Divergence exceeds `30%`.
