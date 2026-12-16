# Webhook returns success, but the message is not in the expected channel

A Slack Incoming Webhook can return HTTP 200 with a body of `ok` while operators cannot find the message in the channel they are inspecting. This usually happens because the application is using a webhook URL bound to a different conversation or workspace, destination configuration is out of sync across environments, or the message was posted into a thread and therefore does not appear as a root message in the channel timeline.

With `SUPPORT_NOTIFICATION_SLACK` on Java/Spring, do not infer the actual channel from a channel name in YAML or from a `channel` field manually added to the payload. Slack binds an Incoming Webhook URL to a specific conversation; modern webhooks do not allow switching the target channel by passing `channel` in the JSON payload. When OAuth issues a webhook, Slack returns metadata such as the channel ID and channel name alongside the URL. The application must store that metadata alongside the secret reference and verify the mapping before sending.

## 1. Understand the exact meaning of a success response

An Incoming Webhook has a different response contract from the Slack Web API:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

A `200` response with body `ok` confirms that Slack accepted the webhook request. It does not return `channel`, `ts`, or a message object for the application to verify the target channel after sending. Therefore, a success result only proves that the request to the webhook endpoint was accepted; it does not prove that the URL belongs to the channel the application intended.

Do not apply Web API `{"ok": true}` response parsing to an Incoming Webhook. Conversely, do not mark a delivery as successful merely because an HTTP client received status 200 from an arbitrary host. The adapter must verify that the endpoint is the configured Slack webhook host, the status is appropriate, and the response body matches the success value defined by Slack.

| Observation | Conclusion you can draw | What cannot yet be concluded |
|---|---|---|
| HTTP 200, body `ok` from the Slack webhook endpoint | Slack accepted the webhook request | Whether the channel matches the intended business destination |
| HTTP 200 from a proxy or unexpected host | An HTTP server responded | Whether Slack received the message |
| HTTP 200, body other than `ok` | Response does not match the success contract | Do not automatically treat as accepted |
| HTTP 4xx/5xx | Request was rejected or the endpoint encountered an error | Must read the specific response before retrying |
| Timeout after sending | Outcome may be indeterminate | Cannot assert that Slack did not create the message |

## 2. The webhook URL is bound to the configured conversation

An Incoming Webhook URL is a credential representing a webhook configuration of a Slack app. When a webhook is issued for a workspace and channel, Slack binds that URL to the target conversation. Payloads posted to the URL are delivered into the configured conversation.

Example payload:

~~~json
{
  "text": "Alert: payment service is experiencing errors."
}
~~~

You cannot use the following payload to tell a modern webhook to route a message to another channel:

~~~json
{
  "channel": "C999OTHER",
  "text": "Alert that needs to go to another channel."
}
~~~

The `channel` field is not a channel routing mechanism for modern Incoming Webhooks. If you need to post to multiple channels, configure and store a separate Slack-issued webhook URL for each destination, or use the Web API `chat.postMessage` with a bot token that has the appropriate scopes to specify the channel in the request.

Do not attempt to modify the URL by replacing a path segment, appending a channel ID to the URL, or deriving the URL from a channel name. The webhook URL must be used verbatim from the credential store.

## 3. Common root causes

| Cause | Symptom | How to verify |
|---|---|---|
| Secret reference points to the wrong webhook URL | Request succeeds, but the message lands in another channel | Check the installation, credential version, and destination metadata of the secret |
| Wrong workspace used | Channels with the same name exist across multiple workspaces | Compare `team_id` and the workspace in the Slack UI |
| Staging profile uses production secret or vice versa | Issue only occurs in one environment/deployment | Check the active Spring profile and the resolved secret reference |
| Stale destination mapping | Channel changed, but the webhook URL was not updated | Compare the configured channel ID with the metadata from OAuth webhook issuance |
| Message is inside a thread | Channel is right, but the message is not visible on the root timeline | Check whether the payload includes `thread_ts` and open the parent message's thread |
| Channel name changed | Searching by the old name finds nothing | Use the stable channel ID and current name |
| Message was deleted or cleaned up by automation | Webhook previously returned `ok`, then the message disappeared | Check audit/logs of workflows or admin apps with deletion permissions |
| HTTP 200 came from a proxy/mock endpoint | Body or host differs from the expected Slack response | Check target host, TLS, response body, and proxy configuration |

In practice, check the destination mapping and webhook secret first. Those are the two places most likely to drift when a single application serves multiple environments or multiple tenants.

## 4. Store destination metadata alongside the webhook secret

When OAuth completes and Slack returns Incoming Webhook information, store the destination metadata together with the secret reference. The OAuth response can provide:

- `incoming_webhook.url`: the credential URL used to post messages.
- `incoming_webhook.channel_id`: the conversation ID bound to the webhook.
- `incoming_webhook.channel`: the channel name at the time of issuance.
- `incoming_webhook.configuration_url`: the administration URL for the webhook configuration.
- `team.id` or enterprise context: the workspace/organization containing the installation.

Store the URL only in a secret manager or encrypted credential store. The business configuration table should hold metadata and a reference to the secret:

~~~sql
CREATE TABLE slack_webhook_destination (
    tenant_id          UUID NOT NULL,
    installation_id    UUID NOT NULL,
    team_id             VARCHAR(40) NOT NULL,
    channel_id          VARCHAR(40) NOT NULL,
    channel_name        VARCHAR(200),
    secret_reference    VARCHAR(300) NOT NULL,
    credential_version  INTEGER NOT NULL,
    environment_name    VARCHAR(40) NOT NULL,
    status              VARCHAR(30) NOT NULL,
    updated_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, installation_id, channel_id, environment_name)
);
~~~

This is an illustrative schema; adjust the primary key to match your tenant model and whether an installation can have multiple webhooks. Do not store plaintext webhook URLs in configuration tables, logs, or message queues. `channel_id` and `team_id` are metadata for cross-checking; the secret reference is the pointer to the actual credential.

When Slack returns metadata during OAuth, do not store only the URL and discard `channel_id`. If metadata is missing from legacy installations, ask an administrator to reconfirm the destination or run a new webhook issuance flow to establish a reliable mapping. Do not guess the channel from the secret name.

## 5. Step-by-step diagnostic procedure

When the webhook returns success but the message is not in the expected channel, perform these steps in order:

1. **Identify the deployment:** record the service instance, environment, Spring profile, and tenant context.
2. **Identify the logical destination:** retrieve the destination key chosen by the notification router, the expected channel ID, and the workspace ID.
3. **Identify the credential reference:** record the resolved secret reference and credential version; do not print the URL.
4. **Verify webhook metadata:** compare the `team_id` and `channel_id` saved at webhook issuance against the expected destination.
5. **Inspect the request:** confirm the payload does not attempt to route via the `channel` field; check whether `thread_ts` is present.
6. **Inspect the HTTP response:** confirm the request went to the Slack webhook host and that the status and body match the contract.
7. **Locate the message in Slack:** select the right workspace, use the channel ID, and search for a unique marker in the content around the send time.
8. **Check threads and automation:** open the relevant thread, and check whether the message was deleted or moved out of the visible stream by automation.
9. **Fix the mapping:** update the secret reference/metadata after confirming the right webhook; do not change the payload to probe random channels.
10. **Send a controlled smoke test:** send an identifiable message to the verified test channel and record the result.

Do not retry just to "see if it lands in the right channel" when the previous attempt returned `ok`. The request may already have created a message in another channel; resending can create duplicates.

## 6. Verify the right workspace and channel in Slack

Channel names are not strong enough identifiers. Two workspaces can both have `#alerts`, and a channel name can change while its ID stays the same. When investigating:

- Open the right workspace using the `team_id` recorded when the installation was issued.
- Look up the channel by ID or compare the ID in channel details, rather than relying solely on display name.
- Check whether the channel's current name differs from the old `channel_name`.
- Confirm the investigator has access to the channel; private channels may not be visible to non-members.
- Check messages inside the thread if the payload contained `thread_ts`.
- Search using a unique marker and a time window close to the send time; do not search only for a generic phrase that could appear in multiple channels.

If the workspace or channel is wrong, the message can still be posted successfully by that webhook URL. This is a destination configuration error; status 200 cannot detect it because the webhook executed the exact configuration bound to the URL.

## 7. Check `thread_ts` and display location

An Incoming Webhook can post a message into a thread when the payload includes `thread_ts` pointing to the parent message's timestamp. In that case, the message is a thread reply and may not appear as a standalone root message on the channel timeline.

Example threaded payload:

~~~json
{
  "text": "Update: processing is still in progress.",
  "thread_ts": "1734000000.000100"
}
~~~

When you suspect the message is inside a thread:

1. Retrieve `thread_ts` from the redacted payload or delivery metadata.
2. Identify the channel bound to the webhook URL.
3. Open the parent message with the corresponding timestamp.
4. Open the thread and check replies around the send time.

Do not use `thread_ts` to change the channel. A thread belongs to the parent message's conversation; it only determines the reply position within the conversation bound to the webhook.

If the business requirement calls for a root message in the channel, omit `thread_ts` from the payload and use a verified destination webhook. If the business requirement calls for a reply, store both the channel ID and the parent timestamp in the delivery record for investigation.

## 8. Check Spring profiles and secret references

An application can have different destinations per profile:

~~~yaml
# application-staging.yml
notifications:
  slack:
    environment: staging
    destinations:
      operations:
        team-id: T_STAGING
        channel-id: C_STAGING
        webhook-secret-ref: secret/slack/staging/operations
~~~

~~~yaml
# application-prod.yml
notifications:
  slack:
    environment: production
    destinations:
      operations:
        team-id: T_PRODUCTION
        channel-id: C_PRODUCTION
        webhook-secret-ref: secret/slack/production/operations
~~~

The IDs and secret references in these examples are placeholders only. Do not put real webhook URLs in YAML. When initializing the sender, resolve the secret from the corresponding reference and verify the destination metadata:

~~~java
public record SlackWebhookDestination(
    String environment,
    String teamId,
    String channelId,
    String secretReference,
    int credentialVersion
) {}

public class SlackWebhookResolver {
    private final DestinationRepository destinations;
    private final SecretProvider secrets;

    public ResolvedWebhook resolve(
        TenantId tenantId,
        String destinationKey,
        String activeEnvironment
    ) {
        SlackWebhookDestination destination = destinations
            .findActive(tenantId, destinationKey, activeEnvironment)
            .orElseThrow(() -> new IllegalStateException(
                "Slack destination is not configured for this environment"
            ));

        String webhookUrl = secrets.read(destination.secretReference());
        return new ResolvedWebhook(destination, webhookUrl);
    }
}
~~~

`ResolvedWebhook` should only exist for the scope needed to send and must not have a `toString()` that prints the URL. Do not cache plaintext secrets longer than necessary. If caching destinations, the cache key must include tenant, environment, destination key, and credential version.

## 9. Log enough to troubleshoot without exposing the webhook URL

Per-delivery logs should record the following fields:

- `tenant_id` and `installation_id`.
- `environment` and Spring profile.
- Destination key, expected `team_id`, and expected `channel_id`.
- Resolved secret reference and credential version, if policy permits logging the reference.
- Whether `thread_ts` is present; parent timestamp may be logged if needed for investigation.
- HTTP status, normalized response body, and outcome.
- Notification ID, correlation ID, and send timestamp.

Do not log:

- The full Incoming Webhook URL.
- URL paths containing credentials or any portion of the URL that could reconstruct the credential.
- Authorization headers, bot tokens, signing secrets, or app-level tokens.
- Full payloads if they contain sensitive customer data.

If you need to compare whether two workloads are using the same credential, you can compute a one-way fingerprint using HMAC with a dedicated diagnostic key and log only a truncated fingerprint. Do not use an unkeyed hash of the URL as a substitute for secret storage; the fingerprint is strictly for comparison and must never be used for authentication.

Example safe log:

~~~json
{
  "event": "slack_webhook_delivery",
  "tenant_id": "tenant-42",
  "installation_id": "install-17",
  "environment": "staging",
  "destination_key": "operations",
  "expected_team_id": "T_STAGING",
  "expected_channel_id": "C_STAGING",
  "credential_version": 4,
  "has_thread_ts": false,
  "http_status": 200,
  "response": "ok",
  "outcome": "accepted"
}
~~~

The values in the log are synthetic data. Do not record the secret reference if internal path names are also considered sensitive in your environment.

## 10. Verify the response in Java/Spring

For Incoming Webhooks, the adapter must check the HTTP status and response body according to the webhook contract, rather than parsing it as Web API JSON:

~~~java
public WebhookResult classify(
    int httpStatus,
    String responseBody
) {
    String body = responseBody == null ? "" : responseBody.trim();

    if (httpStatus == 200 && "ok".equals(body)) {
        return WebhookResult.accepted();
    }

    if (httpStatus == 429) {
        return WebhookResult.rateLimited();
    }

    if (httpStatus >= 500) {
        return WebhookResult.retryable("slack_webhook_server_error");
    }

    return WebhookResult.rejected(
        "unexpected_webhook_response",
        httpStatus
    );
}
~~~

This is a minimal classifier. In a real implementation, read `Retry-After` on status 429, retain a size-bounded response body for diagnostics, and distinguish timeouts/transport failures. Do not log raw responses if they might contain unintended data.

When the classifier returns accepted, persist the logical destination and credential version used:

~~~java
deliveryRepository.markAccepted(
    notificationId,
    destination.teamId(),
    destination.channelId(),
    destination.credentialVersion(),
    acceptedAt
);
~~~

These parameters reflect the destination the application resolved, not a channel confirmed by Slack in the response. Because an Incoming Webhook response does not return a channel ID or message timestamp, name the state `ACCEPTED_BY_SLACK_WEBHOOK` and retain the destination provenance for auditability.

## 11. When should you switch to the Web API?

Incoming Webhooks fit when each destination has a statically bound URL and the application only needs to post messages into that conversation. If the business logic needs to select channels dynamically by tenant, service, severity, or routing rule, the Web API is usually a better fit:

| Requirement | Incoming Webhook | Web API `chat.postMessage` |
|---|---|---|
| Post to a fixed destination | Suitable | Suitable |
| Select channel per request | Must select a URL bound to that channel | Pass the channel ID in the request |
| Verify channel from response | Response does not return channel/message reference | Success response can return `channel` and `ts` |
| Requires bot token and OAuth scopes | Uses webhook credential | Requires bot token and appropriate scopes |
| Post reply into a thread | Can use `thread_ts` | Can use `thread_ts` |
| Track/update message after sending | More limited | Can use message reference and appropriate API methods |

With the Web API, once `response.isOk()` is true, compare `response.getChannel()` with the expected channel ID and store `response.getTs()`. If Slack accepts the request into a channel different from the internal mapping, raise a configuration alert and halt subsequent deliveries to that destination. Keep in mind that `ok=true` still does not prove a user read the message.

Do not switch to the Web API merely to mask mapping bugs. First determine whether the actual requirement is fixed destinations or dynamic routing, then choose the appropriate transport and permissions.

## 12. Test destination errors using a test workspace

Write tests using two test workspaces or two test channels with easily confused names to prove the application does not rely on display names:

1. Issue a webhook for channel A and store A's `team_id`/`channel_id` metadata.
2. Configure the expected logical destination to be channel B.
3. Mock the resolver returning A's webhook; confirm pre-send validation detects the mismatch against B and does not send.
4. Send a valid webhook to channel A in an integration test; confirm Slack returns a success response.
5. Send a message with `thread_ts`; confirm the message appears in the thread rather than the root timeline.
6. Rename the channel while keeping the channel ID; confirm ID-based mapping still works.
7. Point a staging profile to a production secret reference; confirm policy blocks the mismatch.
8. Confirm logs record only destination metadata and credential version, not the URL.

A mock HTTP server can verify the status/body contract, but only a real Slack test workspace confirms which channel a real URL is bound to. Never send test probes into production channels to discover destinations.

## 13. Mistakes to avoid when fixing incidents

| Wrong approach | Why it is dangerous | Right approach |
|---|---|---|
| Adding `channel` to the webhook payload to switch channels | Modern webhooks do not use this field to override the destination | Pick the webhook URL bound to the right channel or use the Web API |
| Storing only the URL without channel/team metadata | Impossible to cross-check the expected destination | Store channel ID, team ID, and secret reference together |
| Using channel name as the key | Names can collide or change | Use channel ID and workspace identity |
| Sharing webhook secrets between staging and production | Can send test data into real channels | Separate secret references per environment |
| Logging the full webhook URL for debugging | Leaks credentials capable of posting messages | Log secret reference/version and a one-way fingerprint if needed |
| Retrying after an `ok` response because the message wasn't found where expected | Can create duplicates in the channel the webhook is actually bound to | Check workspace, channel, thread, and automation first |
| Treating HTTP 200 from any host as Slack accepted | Proxies or mock servers can also return 200 | Verify host, TLS, and body contract |
| Ignoring `thread_ts` | Message may be inside a thread | Store and inspect the parent timestamp |

## 14. Checklist before concluding a webhook sent to the wrong channel

- Verified the correct environment, Spring profile, and tenant context.
- The destination router selected the right destination key.
- Expected `team_id` and `channel_id` come from verified configuration.
- The secret reference points to the webhook URL of the right installation.
- Webhook metadata from OAuth issuance has a channel ID and workspace identity matching the destination.
- Not relying on the `channel` field in the webhook payload for routing.
- Checked `thread_ts` and the parent message if the message does not appear on the timeline.
- Searched in the right workspace and by channel ID, not only by channel name.
- Response host, HTTP status, and body match the Incoming Webhook contract.
- Logs do not contain credential URLs or tokens.
- Did not retry a request already confirmed `ok` by Slack merely because the message was not yet found.
- If dynamic channel selection is needed, evaluated switching to the Web API `chat.postMessage`.
- Smoke tests use a test workspace/channel and include a recognizable marker.

An Incoming Webhook returning `ok` while the message is missing from the expected channel is usually a mapping issue between the logical destination and the Slack-issued webhook URL. Cross-check the workspace, channel ID, installation, environment, and secret reference; also inspect `thread_ts` if the message landed in a thread. Because webhook responses do not return a channel or message timestamp, store destination metadata as soon as the credential is issued. If the application must choose channels dynamically and verify the channel from the response, use the Web API `chat.postMessage` with a bot token and appropriate scopes.
