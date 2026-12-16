# Workspace, Enterprise organization, and app installation scope

In a Slack notification system for Java/Spring applications, choosing the right channel is only part of the routing problem. The application must also know which workspace that channel belongs to, which Enterprise organization that workspace resides in, and at what scope the Slack app has been installed. This model determines which token is used, which channels can receive notifications, and which configurations need to be stored separately.

This section lays the foundation for the `SUPPORT_NOTIFICATION_SLACK` service: sending notifications using Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit; routing to a channel or thread; protecting credentials; and handling rate limits, retries, and delivery failures. Understanding workspace and organization boundaries helps the system send alerts to the right recipients without accidentally leaking data from one workspace into another.

## 1. Workspace and Enterprise organization are two different levels

### Workspace

A workspace is the Slack collaboration space that members use every day. A workspace has its own members, channels, conversations, installed apps, and settings. For example, a company might have a `support` workspace where the support team operates channels such as `#support-alerts` and `#incident-response`.

In the Slack API, a workspace is typically identified by `team_id`. A channel is identified by `channel_id`. When storing a delivery destination, you should keep both values because channel names can change, can collide across workspaces, and are insufficient to uniquely identify a destination in a multi-workspace system.

### Enterprise organization

With Slack Enterprise Grid, an Enterprise organization is the administrative level that groups multiple workspaces together. Organization administrators can manage policies, permissions, and app usage across workspaces belonging to the organization. A workspace still retains its own channels and members, even when managed within the same organization.

For example, an enterprise might organize the `engineering`, `customer-support`, and `operations` workspaces under the same Enterprise organization. All three share certain organization-level policies, but the `#alerts` channel in `engineering` and the `#alerts` channel in `operations` remain two distinct delivery destinations.

In Slack data, `enterprise_id` identifies the organization when the API context provides this field. `team_id` identifies the workspace. Not every payload or installation type includes both fields, so handler code must allow `enterprise_id` to be absent and must not infer `team_id` from the organization name.

```mermaid
flowchart TB
    E[Enterprise organization\nenterprise_id = E123]
    E --> W1[Workspace engineering\nteam_id = T001]
    E --> W2[Workspace support\nteam_id = T002]
    E --> W3[Workspace operations\nteam_id = T003]
    W1 --> C1[#alerts\nchannel_id = C101]
    W2 --> C2[#support-alerts\nchannel_id = C201]
    W3 --> C3[#alerts\nchannel_id = C301]
```

The diagram illustrates an important boundary: one organization can manage multiple workspaces, and each workspace has its own channels. Having the same channel name does not mean it is the same channel.

## 2. Slack app installation scope

A Slack app is an application configured with features, OAuth scopes, and credentials to interact with Slack. Installation scope answers the question of which workspace or under which organization's administration the app is authorized to operate. This scope is a separate dimension from the OAuth scopes that the app requests.

### Installing to a single workspace

When an app is installed into a single workspace, the grant applies to that workspace. The OAuth flow generates installation details bound to the workspace, including the token and approved scopes. A bot token typically has the `xoxb-...` format; the application must store the token together with the corresponding workspace identifier.

If the same app needs to operate across three workspaces, each workspace must have its own valid installation context. You must not take the token from the `support` workspace and use it as though it automatically has permission to post to channels in the `engineering` workspace.

### Installing at the organization level

In Enterprise Grid, administrators can allow or perform app installation at the organization level according to organization policy. This deployment model enables centralized app management across multiple workspaces. Depending on administrative configuration, the app can be made available to all or a subset of workspaces; actual usage permissions remain subject to the organization's policies and settings.

Organization-level installation does not turn every channel in the organization into a single shared channel, nor does it automatically grant all API permissions. The application still needs to verify the target workspace, granted scopes, installation status, and channel access permissions. A private channel may still require the bot to be a member; administrative policies may also restrict which workspaces are allowed to use the app.

### Installation scope is not synonymous with OAuth scopes

These two concepts must be verified separately:

| Concept | Question answered | Example |
|---|---|---|
| Installation scope | Where is the app installed or made available? | A single workspace or an Enterprise organization in Enterprise Grid |
| OAuth scopes | Which API actions is the app permitted to perform? | `chat:write` to post messages using a bot token; `incoming-webhook` to use Incoming Webhooks |
| Token type | Under which identity is the action performed? | Bot token or user token |

Do not infer permissions from the app name, workspace name, or token prefix. Cross-check the token against the installation record, actual granted scopes, and the workspace the token belongs to. When scopes change, the app may need re-approval from an administrator or installer for the new permissions to take effect.

## 3. What changes for Incoming Webhooks and the Web API?

### Incoming Webhooks: URL bound to destination configuration

An Incoming Webhook provides a secret URL for sending payloads to the Slack conversation selected during webhook configuration/authorization. This URL carries a specific installation and destination context. Therefore, if the application sends notifications to multiple workspaces or multiple channels, it must store and manage the webhook corresponding to each granted destination.

For example, a service might have one webhook for `#support-alerts` in the `support` workspace and another webhook for `#ops-alerts` in the `operations` workspace. The two URLs cannot be swapped just because the channel names look similar. When reconfiguring the app or creating a new webhook, you must update the corresponding destination record and manage the lifecycle of the old URL.

A webhook URL is an authentication secret. Do not place the URL in source code, committed configuration files, logs, error messages, or telemetry data. Store only a reference to the secret manager in application configuration; when sending, load the secret value from protected storage.

### Web API: token and channel must belong to the same context

With the Web API, the application typically calls `chat.postMessage` with a bot token and passes `channel_id` as the destination. The token must belong to an installation with access to the workspace containing that channel, and must have the appropriate scope, such as `chat:write`. The bot also needs permission to join or access the target conversation according to Slack rules. For private channels, having `chat:write` does not replace the requirement for the bot to be added to the channel.

The Web API is appropriate when you need to select channels by event type, post to multiple channels, manage threads, or process API responses. When posting to a thread, pass the `thread_ts` of the parent message in that same channel. Never reuse `thread_ts` across different workspaces or channels.

### Block Kit does not change permission scope

Block Kit defines how message content is structured using blocks such as section, context, divider, and actions. Block Kit can be used with Incoming Webhooks or Web API methods that support blocks. Having valid blocks in a payload does not elevate the app's permissions and does not change which workspaces or channels the credentials are allowed to target.

## 4. Routing data model for Java/Spring applications

A system supporting multiple workspaces should store installation records and destination records separately. An installation record describes the app's credentials in a workspace; a destination record describes the channel or thread that a notification type should use.

Core fields may include:

| Field | Meaning | Rules |
|---|---|---|
| `enterpriseId` | Organization containing the workspace, if any | May be empty for non-Enterprise Grid installations or when not provided by the payload |
| `teamId` | Target workspace | Required in records routing to a workspace |
| `channelId` | Target channel | Use the Slack-assigned ID; do not use the display name as a key |
| `threadTs` | Timestamp of the parent message in a thread | Use only with the corresponding channel and workspace |
| `credentialRef` | Reference to the bot token or webhook URL in the secret manager | Do not store secret values directly in business records |
| `deliveryMode` | Delivery mechanism | For example, `WEB_API` or `INCOMING_WEBHOOK` |

Illustrative configuration example:

```yaml
slack:
  installations:
    - enterprise-id: E123
      team-id: T002
      bot-token-secret-ref: secret/slack/T002/bot-token
    - enterprise-id: E123
      team-id: T003
      bot-token-secret-ref: secret/slack/T003/bot-token
  destinations:
    support-alerts:
      team-id: T002
      channel-id: C201
      delivery-mode: WEB_API
    operations-alerts:
      team-id: T003
      channel-id: C301
      delivery-mode: INCOMING_WEBHOOK
      webhook-secret-ref: secret/slack/T003/operations-alerts-webhook
```

This is an example structure showing how to separate workspace, channel, and secret; key names can be adjusted to match your project's configuration conventions. Never place real tokens or webhook URLs in YAML committed to the repository.

You can represent a delivery destination using a Java record:

```java
public record SlackDestination(
    String enterpriseId,
    String teamId,
    String channelId,
    String threadTs,
    DeliveryMode deliveryMode,
    String credentialRef
) {}

public enum DeliveryMode {
    WEB_API,
    INCOMING_WEBHOOK
}
```

When receiving a business event, the service should execute sequentially: determine the tenant or workspace key from the event; look up the configured destination; verify the corresponding installation record; retrieve the secret via `credentialRef`; then invoke the appropriate delivery method. If the event cannot identify a workspace or the destination record does not match the installation, stop delivery and record an actionable configuration error instead of guessing a channel by name.

```mermaid
flowchart TD
    A[Event from Spring application] --> B[Determine tenant / team_id]
    B --> C[Look up destination]
    C --> D{Valid installation exists?}
    D -- No --> E[Record configuration error]
    D -- Yes --> F[Retrieve secret by credentialRef]
    F --> G{deliveryMode}
    G -- WEB_API --> H[Slack Web API with token and channel_id]
    G -- INCOMING_WEBHOOK --> I[POST to destination-bound webhook URL]
    H --> J[Record delivery result]
    I --> J
```

With the Slack SDK for Java, the integration layer can use `MethodsClient` for the Web API and the Incoming Webhook client for webhooks. Selection of the installation and credential should be isolated in a dedicated component, such as `SlackInstallationRegistry` or `SlackDestinationResolver`, so business services do not hold tokens or assemble channels themselves.

## 5. Choosing installation and delivery approach by need

| Need | Suitable implementation approach | What to verify |
|---|---|---|
| Single workspace, single fixed alert channel | Incoming Webhook | URL belongs to the right workspace/channel; secret is protected |
| Multiple workspaces with separate configurations | Per-workspace installation records; Web API or separate webhook per destination | Token/URL, `team_id`, and `channel_id` must match |
| Dynamic routing by event type or tenant | Web API with bot token and channel ID | `chat:write`, channel access permissions, and bot membership |
| Centralized app administration in Enterprise Grid | Organization-level installation or approval per governance policy | Which workspaces are allowed to use the app and which permissions are granted |
| Updating an existing thread | Web API with the appropriate `thread_ts`; webhook can be used when a supported thread context exists | Thread belongs to the right channel and installation |

No option automatically solves all access permissions. Centralized installation helps manage the app, while the application still must determine the right workspace and destination for each notification.

## 6. Managing installations and permissions in enterprise environments

Before deploying to Enterprise Grid, the development team needs to coordinate with Slack administrators to align on how the app is distributed, which workspaces have the app enabled, who is permitted to install it, and the scope approval process. This is especially important for support, incident, or customer data notifications because a wrong channel can expose information across teams.

When installing or reinstalling the app, the system must persist the state and identifiers of the new installation. If the app is uninstalled from a workspace, its token is revoked, or its permissions are changed, subsequent deliveries must reflect that state. Do not keep retrying a revoked token indefinitely; mark the installation as needing attention and route the error to the appropriate operational mechanism.

Key operational principles:

- Apply the principle of least privilege: request only the scopes needed for notification functionality.
- Store credentials per installation or per destination; restrict which services and people have permission to read secrets.
- Do not use workspace/channel names as unique identifiers. Store IDs and update mappings when administrators change configurations.
- When switching workspaces, changing channels, or reinstalling the app, re-verify `team_id`, `channel_id`, scopes, and secrets before enabling routing.
- Log the IDs needed for traceability, while masking tokens, webhook URLs, and sensitive content.
- For centrally managed apps, track which workspaces are enabled and which installations are active to support controlled credential revocation or rotation.

## 7. Testing workspace and organization boundaries

Testing must verify that routing preserves boundaries even when multiple workspaces share identical naming structures. You can use two simulated workspaces within the same organization, each containing a channel named `#alerts` but with distinct `team_id` and `channel_id` values.

Important scenarios include:

1. **Single workspace:** events for workspace `T002` are sent using installation and destination `T002/C201`.
2. **Multiple workspaces in the same organization:** events for `T003` are not sent using credentials from `T002`, even though both have a channel named `#alerts`.
3. **Missing installation:** the workspace is present in the event but has no valid credential; the service returns a configuration error and does not fall back to a default workspace.
4. **Mismatched channel or workspace:** the destination's `team_id` does not match the installation; the resolver refuses to send.
5. **Bot lacks channel access:** Slack returns a permission or channel error; the service records an actionable error rather than retrying continuously like a transient network error.
6. **Revoked token or webhook:** the credential is no longer valid; mark the installation as requiring re-authorization.
7. **Invalid thread:** `thread_ts` does not belong to the target channel; do not automatically redirect the notification to another channel.
8. **Organization installation:** only workspaces permitted by administrators are considered available installations in the application's registry.

In integration tests, verify both Block Kit content and routing metadata. A well-formatted message sent to the wrong workspace is still a serious bug. In unit tests, you can mock `SlackDestinationResolver`, `SlackInstallationRegistry`, and the delivery client to verify credentials are selected by the exact `team_id`.

## 8. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| An Enterprise organization is one giant workspace | An organization in Enterprise Grid manages multiple workspaces; each workspace still has its own channels and members |
| Installing an app at the organization level means it can post to any channel | It still depends on which workspaces have the app enabled, scopes, membership, and channel access permissions |
| `chat:write` allows a bot to post to any workspace | Scopes only describe action types; a token remains bound to a specific installation context and access permissions |
| Channels with the same name are the same destination | Destinations must be identified by workspace and channel ID |
| One webhook URL can be shared across all workspaces | Each URL has its own installation context and target conversation; store the right URL per configuration |
| `thread_ts` can be used in another workspace | A thread timestamp is meaningful only within the context of the channel containing that thread |

When designing a Slack notification system, treat the organization as the administrative layer, the workspace as the collaboration boundary, and the installation as the app's authorization context. From there, all routing decisions rely on a valid installation along with `team_id` and `channel_id`; Incoming Webhooks or the Web API are simply two transport mechanisms within that established context.
