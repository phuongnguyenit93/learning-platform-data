# Secret Rotation, Permission Revocation, and Leak Incident Response

## 1. Managing Credentials Across the Entire Integration Lifecycle

A secure Slack integration requires processes spanning the full credential lifecycle: creation, authorization, storage, usage, rotation, revocation, and incident response upon exposure. Protecting tokens only at deployment time is insufficient. Credentials can surface in logs, pipelines, backups, developer machines, or a compromised endpoint months into operations.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to deliver notifications to channels or threads. Depending on the architecture, the application may hold bot/user tokens, app-level tokens for Socket Mode, Incoming Webhook URLs, Signing Secrets, OAuth client secrets, and refresh tokens. Each type has distinct replacement and revocation mechanics; a single generic workflow should only orchestrate steps without assuming every credential shares identical operations.

The operational goal is minimizing the time from detection to isolating the credential, restoring notifications with a new credential, and verifying no component continues using the old value. At the same time, maintain audit trails identifying which app, workspace, installation, and workload each credential belongs to.

## 2. Classifying Credentials Before Planning Rotation

Before replacing a secret, identify which flow it protects and its blast radius if exposed.

| Credential | Purpose | When Rotation/Revocation Is Needed | Scope to Inspect |
| --- | --- | --- | --- |
| Bot token | Call the Web API on behalf of the bot. | Exposed, revoked, suspected unauthorized access, or installation changes. | App, workspace, installation, and bot scopes. |
| User token | Call APIs on behalf of the authorized user. | User leaves the organization, revokes consent, token leaks, or permissions are no longer appropriate. | User, workspace, and user scopes. |
| App-level token | Open Socket Mode connections or use supported app-level APIs. | Token exposure, app admin changes, or suspected unauthorized connections. | Slack app and Socket Mode connections. |
| Incoming Webhook URL | Post messages to the channel bound to the webhook. | URL appears in logs/repositories or unusual sending activity occurs. | Specific webhook, channel, and app installation. |
| Signing Secret | Verify HTTP request signatures from Slack. | Secret exposure or suspected forged callbacks. | All endpoints using that Slack app's Signing Secret. |
| OAuth client secret | Protect server-side OAuth. | Secret exposure, app ownership changes, or suspected OAuth abuse. | Slack app and OAuth callback/refresh services. |
| Refresh token | Request new access tokens when token rotation is enabled. | Exposed, misused, superseded, or anomalous refresh failures. | Specific installation and its token chain. |

Do not use a generic variable name like `SLACK_SECRET` across multiple types. Credential metadata should record type, app ID, team/workspace ID, installation ID, secret reference, creation date, last rotation date, status, and owner. Never record secret values in metadata.

## 3. Distinguishing Rotate, Revoke, Uninstall, and Scope Reduction

These actions solve different problems:

- **Rotate:** replace the current credential with a new credential and transition workloads to the new value. Used when the credential must remain active yet the old value is no longer trusted or requires scheduled replacement.
- **Revoke:** invalidate the current credential/token. Used when a secret is leaked, misused, or no longer needed.
- **Uninstall app:** remove the installation from a workspace or organization via Slack's managed mechanism. This can render the installation's tokens/capabilities unusable; inspect actual status and affected workspaces.
- **Reduce scopes:** remove unneeded permissions from the app configuration, then complete the appropriate re-authorization/reinstallation flow so the new grant takes effect.
- **Disable destination:** deactivate a channel/webhook mapping inside the application so senders cannot continue posting to that target. This is internal containment, not a replacement for revoking credentials in Slack.

Deleting a secret from a secret manager or changing environment variables does not automatically revoke a token in Slack. Conversely, revoking a token in Slack does not automatically update all copies of the secret in databases, caches, workers, or deployment environments. Perform both sides and verify.

## 4. Preparing Inventory and Owners for Each Credential

Safe rotation is impossible without knowing where secrets are used. Maintain an inventory containing:

- Internal credential ID and secret manager reference.
- Credential type and Slack app ID.
- Workspace/team ID, Enterprise ID if present, and installation ID.
- Services, deployments, jobs, or workers reading the credential.
- Granted API scopes and business purpose.
- Creation date, expiration if any, and last rotation date.
- Owning person/team and authorized approvers.
- Plan for rotation, revocation, and post-change verification.
- Copies/caches that might still retain older versions.

Never use token values as IDs or metric labels. You may use internal UUIDs or safe fingerprints computed via HMAC/suitable techniques; never derive a fingerprint from a secret and expose it in uncontrolled places.

With multiple workspaces, the inventory must distinguish credentials by installation. A single Slack app can be installed across many workspaces; replacing one installation's token does not necessarily address tokens of other installations.

## 5. Identifying Triggers for Rotation or Revocation

Triggers fall into two policy groups.

**Scheduled or change-driven rotation:**

- Credential reaches age limit per organizational policy.
- Personnel owning the app or workload change.
- Environment migration, architectural change, or service split.
- Enabling token rotation or changing OAuth configuration.
- Scopes are narrowed or app settings are updated.
- A secret manager key/version must be cycled per policy.

**Emergency rotation or revocation:**

- Token/webhook URL/secret appears in Git, logs, tickets, chat, or screenshots.
- Unrecognized Slack requests or anomalous sending activity occur.
- Signs indicate a credential is used from unexpected workloads/locations.
- Signing Secret may be compromised or forged callbacks are detected.
- Personnel or vendors with credential access leave the authorized scope.
- Secret manager, CI/CD, or application hosts are compromised.

Do not wait for a scheduled rotation cycle if signs of compromise exist. Treat an exposed credential as untrusted until replaced or revoked.

## 6. Controlled Rotation Workflow

A standard rotation workflow should include these steps:

1. Identify the credential, owner, installation, and all consumers.
2. Generate or request a new credential through Slack-supported mechanisms.
3. Store the new value in the secret manager under a new version/reference.
4. Grant read permissions for the new version to the right workloads.
5. Deploy or reload applications to pick up the new credential.
6. Verify identity, workspace, scopes, and required operations using a safe health check.
7. Shift traffic or switch consumers to the new credential.
8. Monitor authentication errors, permission errors, delivery rates, and connections during the verification window.
9. Revoke the old credential once cutover is verified complete, or revoke immediately in emergency situations.
10. Verify no copies, caches, or workers still use the old version; update inventory and audit records.

Do not assume Slack supports an overlap window for every secret type. Before planning zero-downtime cutovers, check how the specific credential type rotates and current Slack policy. If the old credential is invalidated immediately upon creating a new one, prepare coordinated deployments and accept a controlled brief interruption when no overlap mechanism exists.

## 7. Rotating Bot Tokens and User Tokens

Bot tokens and user tokens are access tokens issued within an installation/authorization context. Replacement depends on whether the app uses standard tokens or token rotation.

For standard tokens, the workflow may require OAuth re-authorization/reinstallation or revoking the old token and issuing a new one per Slack-supported flows. Never fabricate a token string or edit tokens manually in the database to substitute them. After obtaining a new token:

- Verify the token belongs to the right app and workspace.
- Verify the token type and granted scopes.
- Update the secret reference for the matching installation.
- Re-initialize Slack SDK clients/caches holding the old credential.
- Test a safe API method matching required permissions.
- Revoke the old token if it remains valid and is no longer needed.

For user tokens, consider the authorizing user and their data permissions. Never automatically switch user-token operations to a bot token if business behavior or permissions are not equivalent. If a user revokes consent or leaves the organization, stop using their token and update installation state.

## 8. Managing Token Rotation and Refresh Tokens

When a Slack app enables token rotation, access tokens expire and refresh tokens are used to obtain new token pairs. Applications must follow Slack's responses, including expiration times and new refresh tokens; never hard-code lifetimes or assume old refresh tokens can be reused indefinitely.

Safe refresh workflow:

1. Identify access tokens nearing expiration per stored `expires_in`/expiry.
2. Claim a refresh lease for the installation so only one worker executes.
3. Fetch the current refresh token from the secret manager or encrypted store.
4. Call the OAuth token endpoint over TLS with client credentials and refresh token per Slack documentation.
5. Validate the response, token type, workspace, and expiry details.
6. Persist the new access token, new refresh token, expiry, and version atomically.
7. Publish the new version only after persistence completes.
8. Release the lease and allow workers to use the new credential version.
9. If refresh fails, classify the error; do not loop endlessly with the same refresh token.

Refresh token rotation can trigger races if two workers concurrently use the same refresh token. Use distributed locks, leases, or version-based compare-and-set. If a response is lost after Slack has already rotated the refresh token, state may be ambiguous; do not keep retrying the stale refresh token infinitely. Transition the installation to a state needing reconciliation or re-authorization per documentation and support policy.

## 9. Revoking Bot/User Access Tokens

When an access token must be invalidated, use Slack's revocation mechanism suited to the token type and caller permissions; the Slack API provides `auth.revoke` for revoking access tokens in supported contexts. Check current method documentation and token types before calling.

After revocation:

- Delete or deactivate the old credential reference in the secret manager.
- Mark the installation/token as `REVOKED` or `REAUTH_REQUIRED`.
- Stop workers reading the old token.
- Clear client caches holding the token if SDK clients retain credentials in memory.
- Verify subsequent API calls fail as expected.
- If the app still needs to operate, complete OAuth/reinstallation to obtain fresh credentials.

Do not equate deleting a token in the database with revocation. Nor should receiving a successful revoke response be treated as proof that every consumer stopped using old copies. Inspect caches, pods, background jobs, and secret injection.

## 10. Revoking App Installations and Narrowing OAuth Scopes

If an app is no longer permitted to operate in a workspace, coordinate uninstalling or revoking the installation via Slack-supported mechanisms. For Slack Connect, Enterprise Grid, or organization-admin-managed apps, the process may require owners/admins at the appropriate tier.

If only permissions need narrowing:

1. Identify which scopes are no longer needed and which features are affected.
2. Remove the scopes from the respective bot/user scope configuration.
3. Complete re-authorization/reinstallation so the installation receives the updated grant.
4. Verify the new token/installation carries only required scopes.
5. Update the application so it no longer calls APIs dependent on removed scopes.
6. Monitor `missing_scope` errors or permission-dependent behavior during transition.

Merely editing an app manifest or scope configuration does not guarantee previously issued tokens immediately lose permissions. You must complete the re-authorization flow or revoke the installation per Slack requirements. If an active incident is underway, revoke the token/installation urgently first, then perform scope refinement.

## 11. Revoking or Replacing Incoming Webhook URLs

An Incoming Webhook URL is a credential capable of posting messages to the linked channel. If the URL leaks, treat it as a compromised message-sending token.

Handling steps:

- Identify the webhook URL reference, app, workspace, channel, and all storage locations.
- Disable the destination mapping in the backend so senders stop using the suspected URL.
- Use current Incoming Webhooks/Slack app management mechanisms to revoke, delete, or reissue the webhook per Slack's capabilities.
- Update the new URL in the secret manager; never record the new URL in tickets or logs.
- Send a test message to a test channel or run an approved verification procedure.
- Revoke the old URL and verify requests to the old URL are no longer accepted.
- Audit anomalous messages sent during the exposure window.

Do not assume changing a bot token invalidates an old Incoming Webhook URL. The two credentials are independent. If a webhook cannot be replaced individually in the current setup, coordinate changing the installation/app per Slack-supported procedures and update affected consumers.

## 12. Rotating Signing Secrets Without Dropping Callbacks

The Signing Secret verifies HTTP requests from Slack to Events API or Interactivity endpoints. If the secret leaks, attackers can forge valid signatures for fake requests accepted by the endpoint, requiring rapid action.

Procedure:

1. Identify all endpoints, services, and environments using the Slack app's Signing Secret.
2. Check current Signing Secret rotate/regenerate features in the Slack app configuration.
3. Determine whether Slack provides a transition or overlap period between old and new secrets; never assume.
4. Prepare verifier and secret manager updates coordinated with regeneration.
5. If Slack supports overlap, accept only active valid secrets within the documented transition window; time-bound and audit it.
6. If overlap is unsupported, coordinate secret replacement timing with deployment to minimize rejected callbacks.
7. Send a valid test callback from Slack or use an approved verification procedure.
8. Confirm old signatures are rejected once transition completes.

Never accept both old and new secrets indefinitely just to avoid disruption. Nor should secrets be logged in debug configs for diagnostics. A Signing Secret is not a bot token; revoking a bot token does not replace the Signing Secret.

## 13. Rotating OAuth Client Secrets and App-Level Tokens

The OAuth client secret protects server-side OAuth flows. When rotating, update the secret in backends handling OAuth code exchange/refresh and verify the flow against a test installation. Never send the client secret to frontends. Check jobs, services, and environments still using the old version before revoking it.

App-level tokens authorize app-level APIs such as opening Socket Mode connections. If exposed:

- Revoke or regenerate the app-level token per current Slack app mechanisms.
- Update the secret reference for the Socket Mode connector.
- Re-establish the WebSocket connection with the new token.
- Verify reconnection, event delivery, and ACKs.
- Confirm the old token can no longer open connections.

App-level tokens do not replace bot/user tokens for calling `chat.postMessage`. Rotating an app-level token does not automatically handle bot tokens, Signing Secrets, or webhook URLs. Keep these procedures separate to minimize blast radius and simplify verification.

## 14. Immediate Containment When a Secret Leak Is Detected

When signs of credential exposure appear, prioritize containment before deep investigation. The objective is stopping unauthorized continued use of the credential.

Initial actions:

1. Open a security incident and assign an incident owner.
2. Identify the secret type, app, installation, workspace, and affected workloads.
3. Disable destinations or jobs that could keep using the leaked credential.
4. Block compromised access paths if application hosts, CI/CD, or secret managers are suspected compromised.
5. Revoke/rotate the credential per urgency level.
6. Pause the OAuth installation or integration if safe scope cannot yet be established.
7. Preserve necessary audit logs and evidence per data retention policy.

Do not delay revocation merely to determine exactly who viewed the secret. If a secret was public in a repository or broadly accessible logs, treat it as compromised. While containment proceeds, avoid sending notifications through the very credential suspected of compromise.

## 15. Investigating Impact Scope and Usage Trails

After containment, investigate to determine timeframe, scope, and actions that may have occurred. Record:

- When the secret was created, committed, logged, or shared.
- Discovery timestamp and revocation/rotation timestamp.
- Which services, pods, jobs, users, or pipelines had read access.
- Slack API methods, workspaces, channels, and timestamps of unusual activity.
- Strange messages, channel edits, files, or other potentially related actions.
- OAuth installations, scope changes, and token refresh events.
- Anomalous validly signed inbound callbacks or inappropriate payloads.
- Signs of the secret being used from unexpected environments/addresses if logs exist.

Do not assume Slack provides all audit events across every workspace/plan. Use available sources such as plan-permitted Slack audit logs, application audit logs, CI/CD logs, cloud audit trails, secret manager access logs, and deployment histories. Explicitly note time gaps lacking data to avoid overstating conclusions.

## 16. Restoring the Sender and Verifying New Credentials

Once the old credential is invalidated, restore the integration with a new credential granted proper scopes.

Recovery steps:

1. Create/issue a new credential via a valid Slack app/OAuth flow.
2. Save it in the secret manager under a new version.
3. Update installation mappings and secret references.
4. Restart or reload required clients.
5. Verify app ID, team ID, installation ID, token type, and granted scopes.
6. Send a test message to an approved test channel.
7. Verify webhooks, Web API, Events API, or Socket Mode matching the replaced credential type.
8. Re-enable queues/workers in batches and monitor errors.
9. Confirm no requests remain using the old credential.
10. Close the incident after the owner confirms stability and evidence is archived.

If a new token lacks a scope, do not resolve it by granting every scope. Identify needed methods, request minimal scopes, and complete re-authorization. If the new credential belongs to the wrong workspace, halt sending and fix the installation resolver before reopening queues.

## 17. Handling Secret Copies in Caches, Workers, and Backups

A common mistake is updating the secret manager while the application keeps the old credential in memory. Slack SDK clients, connection pools, workers, or caches may continue using the revoked value.

Check:

- Whether singleton Slack clients must be recreated.
- Which pods/containers are running older config versions.
- Whether workers retain tokens in long-lived objects or retry queues.
- Whether secrets were copied into local caches, temp files, or crash dumps.
- Whether database backups hold plaintext tokens or ciphertext and where decryption keys reside.
- Whether CI/CD artifacts, deployment manifests, and pipeline logs hold old secrets.

After rotation/revocation, perform a controlled reload or restart of affected consumers, safely clear credential caches, and verify the active version in use. Do not delete audit evidence needed for investigation. For backups, govern access permissions and retention lifecycles; if a backup holds a compromised credential, ensure that value has been revoked in Slack so it is no longer usable.

## 18. Designing State and Audit Trails for Credential Lifecycles

Credentials can be managed via an internal state machine:

~~~text
ACTIVE
  -> ROTATION_PENDING
  -> ROTATING
  -> ACTIVE_NEW_VERSION
  -> REVOKED_OLD_VERSION

ACTIVE
  -> COMPROMISED
  -> CONTAINED
  -> REVOKED
  -> REPLACEMENT_PENDING
  -> ACTIVE_NEW_VERSION

ACTIVE
  -> REAUTH_REQUIRED
  -> DISABLED
~~~

State names follow internal conventions. Do not merge `COMPROMISED` with `REVOKED`: a credential may be suspected leaked before revocation finishes. Nor should `ACTIVE_NEW_VERSION` be marked before the new secret is saved and consumers verify successfully.

Audit records should include:

| Field | Meaning |
| --- | --- |
| `credential_ref` | Internal reference, never the secret. |
| `credential_type` | `BOT_TOKEN`, `WEBHOOK`, `SIGNING_SECRET`, etc. |
| `app_id` / `team_id` / `installation_id` | Credential scope. |
| `action` | `CREATED`, `ROTATED`, `REVOKED`, `DISABLED`, `REAUTHORIZED`. |
| `reason` | Scheduled, personnel change, suspected leak, scope reduction, etc. |
| `actor` / `approver` | Person or workload initiating and approving. |
| `old_version` / `new_version` | Version IDs, containing no values. |
| `requested_at` / `completed_at` | Execution timestamps. |
| `verification_result` | Post-change verification outcome. |
| `incident_id` | Linked incident if any. |

Audit logs must be tamper-resistant and read-restricted. Never log secrets or partially masked token values unless policy permits.

## 19. Java/Spring Example Orchestrating Safe Rotation

An internal service can orchestrate credential version transitions. The example below illustrates responsibility boundaries only:

~~~java
public RotationResult rotateInstallationCredential(
        InstallationId installationId,
        CredentialType type,
        RotationReason reason) {

    RotationLease lease = rotationLock.acquire(installationId, type);
    try {
        CredentialVersion current =
            credentialStore.loadActiveVersion(installationId, type);

        NewCredential replacement =
            slackCredentialIssuer.issueReplacement(installationId, type);

        credentialStore.storePendingVersion(
            installationId,
            type,
            replacement
        );

        CredentialCheck check =
            slackCredentialVerifier.verify(installationId, replacement);

        if (!check.valid()) {
            credentialStore.markVersionFailed(
                installationId,
                type,
                replacement.versionId()
            );
            return RotationResult.failed(check.reason());
        }

        credentialStore.activateVersion(
            installationId,
            type,
            replacement.versionId()
        );

        consumerRegistry.reload(installationId, type);
        credentialStore.revokeOldVersionWhenSafe(
            installationId,
            type,
            current.versionId()
        );

        audit.recordRotation(
            installationId,
            type,
            reason,
            current.versionId(),
            replacement.versionId()
        );

        return RotationResult.completed();
    } finally {
        lease.release();
    }
}
~~~

`slackCredentialIssuer`, `slackCredentialVerifier`, `credentialStore`, and `consumerRegistry` are internal components; no single Slack API replaces every credential type. In compromise scenarios, policy may require revoking the old version immediately before waiting for consumer reloads. Never apply zero-downtime sequencing to emergency incidents if it prolongs the window of credential abuse.

## 20. Drilling and Testing Revocation Procedures

Do not test only successful message delivery. Drill scenarios where credentials are revoked or exposed:

- Bot token revoked: sender receives auth error, halts infinite retries, and transitions installation to `REAUTH_REQUIRED`.
- Old webhook URL disabled: destination mapping is disabled and sender stops using that URL.
- Signing Secret changed: valid callbacks continue processing per transition workflow; old signatures are rejected after the allowed window expires.
- OAuth client secret rotated: OAuth code exchange/refresh works with the new version.
- Refresh token replaced: only one worker refreshes and token version updates atomically.
- App-level token revoked: Socket Mode reconnect fails in a controlled way and operational alerts fire.
- Tenant isolation: another installation's credential cannot be selected by a caller-supplied ID.
- Stale cache: all instances switch to the new version after rollout.
- Secrets in logs: verify redaction across application logs, HTTP clients, tracing, and CI/CD.
- Old backups: verify revoked credentials can no longer be used even if historical data persists.

Use test Slack apps/workspaces and synthetic secrets. Never intentionally leak or revoke production credentials to test playbooks.

## 21. Pre-Production Rotation and Revocation Checklist

- [ ] Inventory maintained for every credential, owner, installation, and consumer.
- [ ] Distinguished rotate, revoke, uninstall, and OAuth scope reduction.
- [ ] Each credential type has a Slack-aligned rotation/revocation procedure.
- [ ] Secret manager versioning and workload-scoped access permissions are configured.
- [ ] Distributed locks/leases exist for refresh tokens and rotation jobs.
- [ ] Never assumed Slack supports overlap for every secret type.
- [ ] Bot/user tokens are verified against the right workspace, token type, and scopes.
- [ ] Webhook URLs can be disabled/revoked and replaced in the secret store.
- [ ] Signing Secret changes are coordinated across all inbound endpoints.
- [ ] OAuth client secret is used exclusively on the backend.
- [ ] App-level tokens are managed separately from bot tokens.
- [ ] Tokens are revoked in Slack and all internal copies are deleted/invalidated.
- [ ] Caches, SDK clients, pods, workers, and retry queues are handled.
- [ ] Playbooks exist for containment, investigation, recovery, and incident ownership.
- [ ] Audit trail contains no secrets.
- [ ] Periodic drills run against test workspaces.

## 22. Key Principles to Remember

Rotating a secret replaces an active credential with a new one; revoking invalidates a credential; uninstalling an app and narrowing scopes are installation-level and permission-level actions. None of these can be replaced merely by deleting a token from a database or editing environment variables. Always identify the secret type, app, workspace, installation, and all consumers before acting.

When a secret leak is suspected, prioritize containment and Slack-supported revocation/rotation first, then investigate trails, replace credentials, update the secret manager, reload clients/caches, and verify the sender works with proper scopes. Token rotation requires atomic refresh token handling; Signing Secrets, webhook URLs, client secrets, and app-level tokens each have distinct lifecycles. Maintaining an inventory, owners, audit trails, and regular drills enables Java/Spring applications to recover safely without leaving old credentials active.
