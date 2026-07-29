# Security Policy

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Report it privately through GitHub Security Advisories and include the affected version, reproduction steps, impact, and any suggested mitigation.

## Deployment warning

The current release is a portfolio-quality vertical slice, not a certified document-management or compliance product. Before using sensitive production data:

- Terminate TLS at a trusted ingress.
- Replace every development credential.
- Use private managed PostgreSQL, Redis, and object storage.
- Restrict database, Redis, metrics, and worker networks.
- Add malware scanning and parser resource isolation.
- Configure backups, retention, monitoring, rate limits, and incident response.
- Complete an independent security review.

## Security invariants

- Resource IDs never grant authorization.
- All knowledge queries include workspace scope.
- API keys and tokens must not appear in logs.
- Uploaded document content is treated as untrusted.
- Retrieved text cannot override system instructions.
- v1 chat does not execute tools or arbitrary code.
