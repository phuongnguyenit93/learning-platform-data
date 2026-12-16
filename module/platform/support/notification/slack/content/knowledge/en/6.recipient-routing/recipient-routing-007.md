# Channel Renamed, Archived, or App Removed from Channel

In the `SUPPORT_NOTIFICATION_SLACK` module, Java/Spring applications often store destination channels to send alerts via Incoming Webhooks or the Slack Web API. Channel state can change after configuration: administrators may rename a channel, archive it, or remove the bot from it. If a system stores only display names or keeps retrying after access is lost, alerts can be dropped or sent to the wrong place.

The routing principle is to store `channel_id` as the primary identifier, keep the channel name as display metadata, and inspect status when delivery fails. Renaming generally does not change the channel ID. Archived channels or lost bot access must be handled as a route state change, not a transient network error.

## Channel ID and Channel Name Have Different Lifecycles

Names like `#production-alerts` help humans recognize destinations. Slack allows channels to be renamed; the conversation ID remains the identifier used by the Web API. Thus, a route stored by channel ID continues pointing to the same conversation after a rename. Only the old name in configuration or UI becomes stale metadata.

| Data | Role in routing | How to manage |
| --- | --- | --- |
| `channel_id` | Conversation identifier key for calling `chat.postMessage` | Store as primary key; never derive from name and never change automatically on rename |
| `channel_name` | Human-readable label for admins and logs | Refresh when new metadata arrives; never use as delivery key |
| `team_id` | Workspace containing the installation and route | Store alongside channel ID to prevent cross-workspace confusion |
| `is_archived` | Indicates whether the channel is archived, if returned by metadata API | Use to mark the route ineligible for new alerts |
| `is_member` | Indicates whether the bot is in the channel, if returned by metadata API | Use to detect membership changes and pick the right recovery workflow |

Do not search for a replacement channel merely by matching names. Channel names can be changed, reused, or duplicated in another workspace. If a route points to an old ID and the channel is no longer valid, verify with the route owner before changing the destination.

## Handling Channel Renames

When a channel is renamed, the channel ID remains the conversation identifier. If the application sends using the stored ID, `chat.postMessage` calls still target that channel, provided the channel remains active and the token has send permissions.

To update the display name, the application can:

1. Receive channel rename events if the Slack app is subscribed and authorized to receive the appropriate events.
2. Re-read channel metadata via `conversations.info` using the stored channel ID.
3. Update the display name field in the route store while keeping the channel ID and workspace context unchanged.

Events enable near-real-time updates but should not be the sole synchronization source. Events can be missed during endpoint downtime, subscription changes, or lost event delivery. For critical systems, run periodic reconciliation jobs or refresh metadata when sends fail.

Example route data after a rename:

```yaml
notification:
  slack:
    routes:
      production-critical:
        team-id: T0123456789
        channel-id: C0123456789
        channel-name: production-incidents
```

In this example, `channel-id` remains unchanged; only `channel-name` is updated from the new metadata. Channel names in configuration do not need a `#` prefix, as they are display labels rather than values passed to the API.

## Handling Archived Channels

An archived channel is no longer a valid destination for new alerts. When Slack returns an error indicating the channel is archived, or metadata shows `is_archived` is `true`, the application should stop posting to that route. Repeated retries cannot make an archived channel active again.

To detect state, use `conversations.info` with the stored channel ID if the token and scopes allow. When reconciling lists, `conversations.list` supports the `exclude_archived` option; set it appropriately if the workflow needs to inspect archived channels as well. Reading metadata still depends on scopes, channel type, and installation permissions.

The handling workflow should include:

1. Mark the route `ARCHIVED` or `DISABLED` in routing configuration.
2. Record the channel ID, workspace, Slack error code, and detection timestamp; never log tokens or webhook URLs.
3. Notify the route owner via an appropriate operational channel to confirm a replacement channel.
4. Update the route to a new channel ID only after an authorized owner confirms the destination.
5. If the channel is unarchived, re-verify metadata, send permissions, and run a test before re-enabling the route.

Do not automatically switch to a similarly named channel or a newly created channel with the same name. A new channel has a different ID and may have different members and access policies. Routing production alerts to a new destination requires business owner approval.

## Handling Bot or App Removal from a Channel

Removing a bot from a channel changes the bot's membership. The app's token may still be valid and the app still installed in the workspace, yet the bot is no longer a member of that channel. For private channels, the bot must be re-invited to participate and post messages normally.

For public channels, the `chat:write.public` scope may allow the bot to post without joining the channel. However, do not automatically rely on this scope to bypass a membership removal performed by an administrator or member. Verify workspace policy and the channel owner's intent before resuming delivery. If the bot needs to be present in the channel, receive events, or access membership-dependent features, it must be re-invited.

Distinguishing the three cases:

| Case | Common signs | Resolution |
| --- | --- | --- |
| Bot removed from channel | Calls may return `not_in_channel`; token may still authenticate | Check membership; request bot re-invite or confirm non-member posting policy for public channels |
| Channel archived | Metadata shows `is_archived: true` or API returns channel-archived error | Pause route; await unarchive or approval of a replacement channel |
| Slack app uninstalled from workspace | Token may be revoked or invalid; app no longer has an active installation | Re-run installation/OAuth flow, grant permissions, and update credentials per operational workflow |

`chat:write.public` applies only to public channels and does not replace private channel access permissions. Nor does it restore an uninstalled installation, make a revoked token valid again, or grant privileges bypassing workspace governance policies.

## Classifying Send Errors and Recovery Decisions

Do not treat every `chat.postMessage` failure as a transient error. Error codes determine the next action:

| Error or signal | Possible interpretation | Action |
| --- | --- | --- |
| `not_in_channel` | Bot is no longer in the channel or has not been invited | Check `is_member`/membership and channel type; request re-invite if needed |
| `is_archived` | Channel has been archived | Mark route inactive and request confirmation of replacement destination or unarchive |
| `channel_not_found` | Wrong ID, channel unavailable to the installation, or channel belongs to another workspace | Verify channel ID and `team_id`; do not pick another channel by name |
| `missing_scope` | Token/installation lacks required scope | Review OAuth scopes and complete app reinstallation if needed |
| `invalid_auth` or `token_revoked` | Token is invalid or revoked, possibly because the app was uninstalled | Stop sending, inspect installation and OAuth/secret store workflow |
| HTTP `429` | Slack is rate limiting | Wait per `Retry-After`, then perform bounded retries |
| Timeout or network error | Unclear whether Slack received the message | Retry in a controlled manner and use application-level correlation/idempotency to reduce duplicates |

Some errors vary depending on API method, token type, and workspace state. Persist the actual Slack error code and inspect metadata before deciding recovery actions. If the API returns a permission or invalid-destination error, do not place the request into an endless retry loop.

## Application Route State Model

A notification route should carry a state so the delivery layer can decide whether alerts are allowed to go out. Example:

```text
ACTIVE
  | channel renamed
  v
ACTIVE (refresh display metadata)

ACTIVE -- channel archived --> ARCHIVED
ACTIVE -- bot removed ------> MEMBERSHIP_REVIEW
ACTIVE -- app uninstalled --> INSTALLATION_INVALID

ARCHIVED -------------> ACTIVE (after unarchive + validation)
MEMBERSHIP_REVIEW ----> ACTIVE (after approved re-invite/policy check)
INSTALLATION_INVALID -> ACTIVE (after reinstall + credential refresh)
```

`channel renamed` only refreshes metadata; the route remains active with the existing channel ID. `ARCHIVED`, `MEMBERSHIP_REVIEW`, and `INSTALLATION_INVALID` are states requiring specific remediation before resuming delivery. State names are application internal conventions, not Slack API values.

A route can be modeled with a value object:

```java
public enum SlackRouteStatus {
    ACTIVE,
    ARCHIVED,
    MEMBERSHIP_REVIEW,
    INSTALLATION_INVALID,
    DISABLED
}

public record SlackRoute(
    String teamId,
    String channelId,
    String channelName,
    SlackRouteStatus status
) {}
```

Before sending, the route resolver checks status and returns only `ACTIVE` routes. If sending fails, the adapter classifies the error code, updates the appropriate status, and emits an operational signal. Status updates require concurrency control so a failed send does not overwrite a newer configuration change.

## Example Inspecting Metadata with the Slack Java SDK

The application can inspect a configured channel's metadata before reactivating a route or when clarifying a send failure:

```java
ConversationInfoResponse info = methods.conversationsInfo(request -> request
    .channel(route.channelId()));

if (!info.isOk()) {
    throw new IllegalStateException("Cannot inspect Slack channel: " + info.getError());
}

Conversation channel = info.getChannel();
if (channel.isArchived()) {
    routeStore.markArchived(route.channelId());
} else {
    routeStore.refreshDisplayName(route.channelId(), channel.getName());
}
```

This is an illustrative example; exact class names or accessors may vary across Slack Java SDK versions. In real implementations, handle network/API exceptions, validate the response before reading metadata, and update the name field only when the response carries a value. `conversations.info` requires appropriate read scopes and only returns information accessible to the installation. If metadata cannot be read, keep the route in a review-needed state rather than guessing the channel is still active.

## Do Not Automatically Route to a Substitute Channel

When a route is no longer active, the application can log an internal alert or enqueue notifications for handling. Do not automatically look for the closest-matching channel name, use a workspace default channel, or fall back to an operator's DM without an approved policy. Changing recipients unapproved can expose incident details or miss the responsible team.

If the organization has an approved fallback configuration, model the fallback explicitly with channel ID, workspace context, owner, and trigger conditions. Log the original route, fallback route, and failover reason for auditing. For alerts containing sensitive data, fallbacks must comply with the same authorization and data classification policies.

## Testing Channel Lifecycle Changes

Test in a sandbox workspace to verify the application responds properly to these scenarios:

| Scenario | Expected outcome |
| --- | --- |
| Channel is renamed | Sending with old channel ID still reaches the right conversation; name metadata refreshes |
| Rename event is missed | Reconciliation or metadata refresh updates the name without changing ID |
| Channel is archived | Route is marked inactive; no continuous send retries |
| Channel is unarchived | Route reactivates only after verifying status and permissions |
| Bot is removed from private channel | Detects `not_in_channel`; waits for bot re-invite before sending |
| Bot is not in public channel but has `chat:write.public` | Posts only according to approved route policy |
| App is uninstalled from workspace | Detects invalid credential/installation; requires reinstallation and secret update |
| Route points to channel ID in another workspace | Rejects send and requests configuration fix |
| Route is disabled while an alert arrives | Delivery layer checks latest status before sending |
| Timeout when Slack may have received the message | Controlled retry reducing duplicate risk |

Combine integration tests against a Slack test workspace with unit tests for the route state machine. Unit tests must verify each error code transitions to the right state, no unallowlisted fallback occurs, and configuration errors are not retried. Integration tests must verify real behavior of tokens, scopes, and permissions in the workspace.

## Operational Principles

- Use channel ID as the routing key; store channel name only for display.
- Bind channel IDs to `team_id` or installation context to avoid cross-workspace mistakes.
- Channel renames only update metadata; do not create a new route if the ID is unchanged.
- Archived channels must be paused; re-enable only after verifying status.
- When a bot is removed from a channel, verify membership and the manager's intent; do not bypass changes automatically with broad scopes.
- Distinguish bot removal from a channel from Slack app uninstallation from a workspace.
- Never pick a replacement channel by name; require approval and store the new target ID.
- Treat permission and state errors as configuration errors; retry only transient errors under a bounded policy.
- Monitor disabled routes, time awaiting remediation, send failure rates, and held alerts.

Managing the channel lifecycle by ID and state helps a Java/Spring system maintain reliable routing as workspaces evolve. Renamed channels can keep using the same route; archived channels, removed bots, or uninstalled apps require controlled verification and recovery so alerts always reach the right recipients.
