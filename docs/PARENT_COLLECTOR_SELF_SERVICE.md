# Parent collector self-service

Parents and guardians can request a temporary collector authorisation for a child actively linked to their READS account.

- The parent enters the collector's READS User ID.
- The parent chooses an expiry and one to twenty permitted handovers; the authorisation expires within thirty days.
- The generated credential is shown once and stored only as a hash.
- The school must approve the request before the collector can use it.
- Parents can list and revoke their own authorisations.
- Staff verify the credential and child identity, then separately confirm handover.
- Each confirmed handover consumes one use; the authorisation becomes exhausted at its limit.
- Unlinking a guardian from a child automatically revokes that guardian's pending and active collector authorisations.

KNOVA receives collector status and revocation through the signed SAGE integration contract. These routes verify the shared central SAGE identity and HMAC request before reading or changing authorisations.
