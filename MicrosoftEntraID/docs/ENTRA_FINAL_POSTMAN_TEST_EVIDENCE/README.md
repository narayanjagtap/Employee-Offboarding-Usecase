# Final Postman, Newman & Live Acceptance Evidence Index

All artifacts in this directory contain **sanitized** execution outputs (`simtok_`, `simsec-`, Admin, and QA keys scrubbed) captured directly from live runs against `http://127.0.0.1:8030`:

- [newman_auth_sanitized.txt](./newman_auth_sanitized.txt) — Newman `6.2.3` run output for `Entra_Authentication_Collection.json` (`4/4` requests, `4/4` assertions passed).
- [newman_e2e_sanitized.txt](./newman_e2e_sanitized.txt) — Newman `6.2.3` run output for `Entra_EndToEnd_Offboarding_Collection.json` (`16/16` requests, `16/16` assertions passed).
- [newman_negative_sanitized.txt](./newman_negative_sanitized.txt) — Newman `6.2.3` run output for `Entra_Negative_Security_Tests.json` (`7/7` requests, `7/7` assertions passed).
- [newman_catalog_sanitized.txt](./newman_catalog_sanitized.txt) — Newman `6.2.3` run output for `Entra_Simulator_Collection.json` (`21/21` OpenAPI endpoints, `21/21` assertions passed).
- [httpx_runner_48_requests.txt](./httpx_runner_48_requests.txt) — Python HTTPX fallback runner across all `4` collections (`48/48` passed).
- [live_33_acceptance_results.txt](./live_33_acceptance_results.txt) — Live HTTP acceptance run across all `33` SupportFlo scenarios (`ENTRA-TST-01`–`33`: `33/33` passed).
- [sanitized_api_samples.json](./sanitized_api_samples.json) — Sanitized representative live JSON responses validated against OpenAPI `3.1.0` schemas.
