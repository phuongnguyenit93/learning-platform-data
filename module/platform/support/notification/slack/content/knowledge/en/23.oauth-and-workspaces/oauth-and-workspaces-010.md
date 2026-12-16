# Admin policies, Slack Connect, and app distribution limits

A Slack app that runs smoothly in a development workspace may fail to install in a customer's workspace or behave unexpectedly in Enterprise Grid and Slack Connect. Organizations can require app approval, restrict installation sources, install apps at the workspace or Enterprise organization level, and control which channels may use an app. When a channel is shared with external partners, outsiders can see bot messages without automatically becoming authorized users of your app's installation.

This lesson belongs to the **OAuth and Multi-Workspace** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build Slack notification systems for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—including routing to channels or threads, protecting tokens, handling rate limits, retries, delivery failures, and testing. The focus here is understanding app governance policies, multi-workspace installation models, Slack Connect, and limitations when distributing internal, unlisted, or Slack Marketplace apps.

After this lesson, you will be able to:

- Distinguish undistributed apps, unlisted apps, and Slack Marketplace-reviewed apps.
- Understand app approval workflows at both workspace and Enterprise organization levels.
- Design an OAuth installation store for multi-workspace and org-level installations.
- Identify the right tokens, scopes, and tenant context for each installation.
- Handle shared channels and external users in Slack Connect.
- Select the right token via `authorized_users` and avoid exposing internal data to partners.
- Use the Conversations API, shared-channel events, and Slack Connect scopes appropriately.
- Evaluate SSL requirements, Marketplace review rules, least privilege, and distribution limits.
- Test apps across multiple workspaces, Enterprise Grid, and shared channels before claiming compatibility.

Content was verified against Slack Developer Docs and the Slack Help Center on **13/12/2026**. Governance policies, Marketplace requirements, and API behavior can evolve; before release, re-verify the official documentation linked at the end of this lesson.

## 1. Why do governance policies affect app architecture?

In a test workspace, members can install an app and the bot token works immediately. In enterprise deployments, the workflow is often very different:

- Workspace Owners require apps to be approved before members can install them.
- Organizations permit only Slack Marketplace-reviewed apps or internally built apps.
- Enterprise Org Admins want to install an app once at the organization level and select which workspaces can use it.
- Security teams restrict who may interact with an app or which channels an app may join.
- A Slack Connect channel contains both internal employees and external partners; bot messages are visible to every member of the channel.
- A partner installs their own app in a separate workspace; your app does not automatically receive tokens or permissions from that installation.

Consequently, the architecture cannot rely on a single global `SLACK_BOT_TOKEN` variable and a static channel list. An application distributed to multiple customers must identify installations, persist tokens per installation, understand Enterprise context, detect external users, and enforce data-sharing policies per destination.

## 2. Three app types by distribution model

Slack distinguishes apps by where they are installed and their Marketplace status:

| Type | Scope | Installation method | When appropriate |
|---|---|---|---|
| Undistributed/internal | Origin workspace or Enterprise org where the app was created | Installed directly in the linked workspace/org | Internal tools or testing within the app-owning organization |
| Unlisted distributed | Workspaces/orgs outside where the app was created, not listed on Marketplace | Enable public distribution and implement OAuth 2.0 so each installer grants access | Pilots or limited distribution to early customers |
| Marketplace app | Multiple workspaces/orgs, passed Slack Marketplace review and listed | Users install via Marketplace or direct install per listing | Commercial products distributed at scale |

A single app can be **internal** inside the org that created it and **unlisted** in external organizations. Thus, "distribution enabled" does not mean Slack classifies every installation of that app identically. Certain features and limits depend on the installation type in the workspace/org calling the API.

Undistributed apps operate only in their origin workspace and cannot be distributed to other workspaces. To install in other workspaces, the app must enable public distribution and implement OAuth. Slack recommends submitting commercially distributed apps for Marketplace review; unlisted distribution is better suited for pilots and early customer trials. <https://docs.slack.dev/app-management/distribution/>

## 3. Workspace app approval and admin permissions

By default, workspace members can install apps. A Workspace Owner can enable app approval so members must submit install requests for administrator review before an app can be used.

Common administrative controls:

- **Pre-approve:** allows members to install a previously reviewed app.
- **Restrict:** blocks installation or requests for a specific app.
- **Allow app requests:** allows members to submit requests for apps that are neither approved nor restricted.
- **Only allow apps from Slack Marketplace:** restricts external apps to those reviewed on the Slack Marketplace.
- **Manage who can use an app:** restricts who can initiate interactions with an app to everyone, no one, or specific user groups.
- **Manage channel access:** in eligible workspaces as the feature rolls out, restricts where an app can appear to all channels, selected channels, or all channels except an exclusion list.

The "Only allow apps from Slack Marketplace" policy still does not prevent members from creating and installing internal apps built by their own organization. Therefore, never interpret that setting as a ban on all custom apps. <https://slack.com/help/articles/1500009181142-Manage-app-settings-and-permissions>

When approving an app, administrators also approve the OAuth scopes it requests. If developers add new scopes later, organizations may require re-review or re-approval. This is why apps should request minimal scopes and clearly explain each permission during onboarding.

### Typical approval workflow

```text
Member clicks Add to Slack
          |
          v
Slack checks app approval policy
          |
          +---- app is pre-approved ----> Allow installation to proceed
          |
          +---- not yet approved -------> Submit installation request
                                           |
                                           v
                                    Workspace Owner reviews scopes
                                           |
                              +------------+------------+
                              |                         |
                              v                         v
                           Approve                   Restrict/Deny
                              |                         |
                              v                         v
                         OAuth continues             Cannot install
```

When an app is restricted after already being installed, restricting it does not necessarily uninstall existing installations automatically. Administrators must uninstall/remove active apps via Slack's removal workflow if they want to revoke running installations. <https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace>

## 4. App governance at the Enterprise organization level

Enterprise Grid can contain multiple workspaces under a single organization. Slack allows certain apps to be installed at the organization level and then added to selected workspaces. This gives administrators centralized app control, though it does not mean every ordinary bot app is automatically added to every workspace.

Admin roles to distinguish:

| Role | Org-level app management permissions per Slack Help Center |
|---|---|
| Org Owner | Can view, manage, install, approve, or restrict org-level apps |
| Org Admin | Can view, manage, install, approve, or restrict org-level apps |
| Integrations Admin | Can view and manage apps in the Integrations area, but cannot install, approve, or restrict org-level apps |
| Workspace Owner | Manages apps in their own workspace under org/workspace policies |

Org-level installation proceeds in two phases:

1. An Org Owner or Org Admin installs the app at the Enterprise organization level and grants org permissions.
2. Administrators choose one or more workspaces to add the app to, and can set it as default for new workspaces if policies permit.

Apps can be marked `Approved`, `Restricted`, or `Set by workspace policy`. This status determines whether workspaces within the org may install the app. The admin dashboard also shows whether an app comes from the Marketplace, was built internally, or is developer-distributed without Marketplace review. <https://slack.com/help/articles/360000281563-Manage-apps-in-an-Enterprise-organization>

One exception to understand accurately: apps using Admin APIs, Discovery APIs, or SCIM APIs can access org-wide data after being installed at the org level; they do not need to be added to individual workspaces like standard bot apps. These permissions are broad and require careful review by administrators.

## 5. Preparing an app for Enterprise organization installation

Slack requires apps to opt in for org-level installation. Under current Enterprise guidelines, the app needs at least one bot scope in OAuth & Permissions, followed by enabling opt-in under Org Level Apps. The corresponding manifest includes:

```yaml
settings:
  org_deploy_enabled: true
```

Once opted in, the app can be prepared for private distribution within an Enterprise organization. An Org Admin receives the install request and grants org permissions; administrators then choose which workspaces receive the app. <https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/>

Org-level installations have a different context than single-workspace installations. In the `oauth.v2.access` response:

- Workspace installations contain `team.id`.
- Organization-level installations contain `team: null`, `enterprise.id`, and `is_enterprise_install: true`.

Never require `team.id` to be non-null in every scenario. For org-level installations, `team` can be null. The backend must store `enterprise_id` and `is_enterprise_install` to distinguish installation types.

## 6. OAuth 2.0 for multiple workspaces and organizations

Slack uses the OAuth v2 authorization code flow to install apps into workspaces or organizations. During authorization, the app requests bot scopes via `scope` and user scopes via `user_scope`. The installer reviews and approves permissions before Slack returns an authorization code.

General flow:

1. The backend builds `/oauth/v2/authorize` with `client_id`, scopes, an HTTPS `redirect_uri`, and a random `state`.
2. An administrator or authorized installer signs into Slack and approves scopes.
3. Slack redirects to the callback URL with authorization `code` and `state`.
4. The backend compares `state` against the stored value to prevent CSRF.
5. The backend exchanges the code for an access token via `oauth.v2.access` with client credentials.
6. The backend identifies the installation from the actual response and stores tokens per installation.

Authorization codes are short-lived, expiring in at most 10 minutes. The redirect URI must use HTTPS and match the configured URL. If `redirect_uri` is sent in the authorize step, the exact same value must be sent in the access step. The `team` parameter is only a hint for the target workspace, not a guarantee that Slack will install into that workspace; treat the `oauth.v2.access` response as the source of truth. <https://docs.slack.dev/authentication/installing-with-oauth/>

Illustrative authorize URL example:

```text
https://slack.com/oauth/v2/authorize
  ?client_id=YOUR_CLIENT_ID
  &scope=chat:write,channels:read
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fslack%2Foauth%2Fcallback
  &state=RANDOM_CSRF_VALUE
```

Never place `client_secret`, bot tokens, or refresh tokens in URLs. `state` must be unpredictable, bound to the pending install session, and single-use. Callbacks must verify `state` before exchanging the code.

## 7. Storing installations by the right tenant key

An installation represents the permissions granted to an app inside a workspace or organization. One customer can install the app in multiple workspaces; the same user can also have different identities across different workspaces. Never store a single token for all tenants.

Reference storage model:

```sql
CREATE TABLE slack_installation (
    id                      UUID PRIMARY KEY,
    app_id                  VARCHAR(32) NOT NULL,
    installation_type       VARCHAR(20) NOT NULL,
    workspace_id            VARCHAR(32),
    enterprise_id           VARCHAR(32),
    is_enterprise_install   BOOLEAN NOT NULL DEFAULT false,
    bot_user_id             VARCHAR(32),
    bot_token_ciphertext    TEXT,
    bot_refresh_ciphertext  TEXT,
    bot_expires_at          TIMESTAMPTZ,
    granted_bot_scopes      TEXT[] NOT NULL DEFAULT '{}',
    installed_by_user_id    VARCHAR(32),
    status                  VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    installed_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_installation_type
        CHECK (installation_type IN ('WORKSPACE', 'ENTERPRISE_ORG')),
    CONSTRAINT ck_installation_context
        CHECK (
            (installation_type = 'WORKSPACE'
                AND workspace_id IS NOT NULL
                AND is_enterprise_install = false)
            OR
            (installation_type = 'ENTERPRISE_ORG'
                AND enterprise_id IS NOT NULL
                AND is_enterprise_install = true)
        )
);

CREATE UNIQUE INDEX uq_slack_workspace_install
    ON slack_installation (app_id, workspace_id)
    WHERE installation_type = 'WORKSPACE';

CREATE UNIQUE INDEX uq_slack_enterprise_install
    ON slack_installation (app_id, enterprise_id)
    WHERE installation_type = 'ENTERPRISE_ORG';
```

This is a sample schema; if the app uses user tokens, store user authorizations in a separate table with `authed_user.id`, scopes, and corresponding tokens. Never mix user tokens and bot tokens in the same column without a token type.

Storage principles:

- Key workspace installations by `app_id + workspace_id`.
- Key org-level installations by `app_id + enterprise_id`.
- Never require `workspace_id` to always be non-null.
- Store actual scopes returned by Slack, not just scopes requested by code.
- Encrypt access tokens and refresh tokens using KMS/secret manager or a managed encryption layer.
- Never write tokens, refresh tokens, or OAuth codes to logs.
- Store statuses like `ACTIVE`, `UNINSTALLED`, `REVOKED`, or `REAUTH_REQUIRED` to halt use of invalidated tokens.
- Upon receiving `app_uninstalled` or revoked-token errors, update the installation and stop dispatching to that workspace.

## 8. Never trust the `team` parameter in the authorize URL

Slack supports the `team` parameter to suggest a workspace for installation. However, Slack may ignore that parameter if the current login session lacks access to that workspace or the user switches workspaces on the authorization screen.

After exchanging the code, determine installation type from the response:

```json
{
  "ok": true,
  "app_id": "A12345678",
  "team": null,
  "enterprise": {
    "id": "E12345678",
    "name": "Example Enterprise"
  },
  "is_enterprise_install": true,
  "access_token": "xoxb-...",
  "scope": "chat:write,commands"
}
```

For workspace installations, `team.id` identifies the workspace. For org-level installations, `team` is null and you must use `enterprise.id` and `is_enterprise_install`. Never infer workspaces from domain, company name, installer email, or the initial `team` parameter.

When you need to verify org membership, call `auth.test` after obtaining the token to fetch the current context; Slack recommends periodic checks because workspaces can migrate into an Enterprise organization after an app is installed. Store `enterprise_id` alongside workspace records rather than storing `team_id` alone. <https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/>

## 9. Token rotation and credential lifecycle

If token rotation is enabled, Slack access tokens expire after 12 hours. On refresh, the application receives a new access token and a new refresh token; the old refresh token is revoked after use. Each refresh token is single-use, so the new refresh token must be saved before another process can refresh again.

Implementation requirements:

- Store `expires_in` and compute `bot_expires_at` from response receipt time.
- Schedule refreshes ahead of expiration.
- Use distributed locks or compare-and-swap so two instances never refresh the same refresh token concurrently.
- After a successful refresh, replace both access token and refresh token in the same transaction.
- If refresh fails because the token was already used or revoked, mark the installation as needing reauthorization; do not infinitely retry with the old token.
- Protect refresh tokens like access tokens because they can mint new credentials.

Bolt for Java supports token rotation in compatible versions; if managing OAuth yourself, you must implement the refresh loop. Slack warns that token rotation cannot be disabled once turned on, so test before enabling in production. <https://docs.slack.dev/authentication/using-token-rotation/>

## 10. What is Slack Connect and what gets shared?

Slack Connect lets multiple organizations collaborate in the same channel or DM. Workspaces participating in a shared channel can read and post messages, share files, and access shared channel history. A single channel can connect up to 250 organizations.

However, Slack Connect does not merge organizations into a single tenant:

- Each organization still keeps its own workspace, retention policies, channel settings, and governance.
- Channel names can differ across workspaces; always use channel IDs.
- One side may treat the channel as public in their workspace while another side treats it as private.
- Data retention policies can differ across organizations.
- An app installed in one workspace is not automatically installed in a partner's workspace.
- External users can see bot messages in a shared channel even without access to every app feature.

Slack requires using the Conversations API (`conversations.*`) to handle shared channels; never rely on legacy APIs like `channels.*`, `groups.*`, or `ims.*`. <https://docs.slack.dev/apis/slack-connect/>

## 11. Detecting shared channels and sharing state changes

Applications can subscribe to `channel_shared` and `channel_unshared` to learn when a channel is shared with another workspace/org or disconnected. Events carry a `channel` ID and `connected_team_id` identifying the connected workspace.

Example `channel_shared`:

```json
{
  "type": "event_callback",
  "team_id": "T_INSTALLING_TEAM",
  "event": {
    "type": "channel_shared",
    "connected_team_id": "T_EXTERNAL_TEAM",
    "channel": "C_SHARED_CHANNEL",
    "event_ts": "1565722340.000000"
  }
}
```

To receive shared events for all channels in a workspace, apps need `channels:read` or `groups:read` depending on channel type. If only shared events for channels the bot has joined are needed, bot subscriptions may suffice per Slack guidance. Request broader scopes only when business requirements genuinely demand them.

When a private channel begins sharing, its ID may change from `G...` to `C...` immediately upon initiating the share, even if the invite is later declined. Subscribe to `channel_id_changed` to update channel ID mappings. Never infer channel privacy solely from the ID prefix.

## 12. Determining exact channel types with the Conversations API

Workspaces in Slack Connect can set the same channel to public or private independently. Call `conversations.info` or `conversations.list` and inspect the flags:

| Attribute | Meaning |
|---|---|
| `is_ext_shared` | Channel is shared with an external organization |
| `is_org_shared` | Channel is shared across workspaces within the same Enterprise organization |
| `is_private` | Channel is private within the inspected workspace's context |
| `is_mpim` | Group direct message |
| `is_shared` | Shared with one or more workspaces, either internally or externally |

Never use `is_shared` alone to conclude Slack Connect external sharing, because channels shared across workspaces inside the same Enterprise org also have `is_shared=true`. Use `is_ext_shared` to identify external sharing. Nor should you rely on `C` or `G` prefixes to determine privacy; Slack Connect channels can keep the `C` prefix even after unsharing a private channel.

If a channel is unshared, the invited workspace may receive a new channel ID while the host workspace retains the old ID. Some channels may be frozen/archived after disconnection. Update route mappings from events and Conversations API responses; stop sending to an old ID if Slack returns `channel_not_found`. <https://docs.slack.dev/apis/slack-connect/>

## 13. Selecting tokens from `authorized_users`

A shared channel does not belong to a single workspace. When Slack sends events from a shared channel, payloads can include `authorizations` or `authorized_users` depending on payload format. This list indicates which users/bots hold installations with valid tokens, matching scopes, and membership in the channel where the event occurred.

When choosing a token to read data or respond to an event, use `authorized_users` instead of assuming `team_id` is always the channel's origin workspace. The outer event payload's `team_id` reflects only the first entry in the authorization list. If the full list is needed, call `apps.event.authorizations.list` per Slack guidance.

Example installation resolution logic:

```java
public SlackInstallation resolveAuthorizedInstallation(
        SlackEventContext event,
        InstallationRepository installations) {

    for (AuthorizedInstallationCandidate authorization
            : event.authorizationCandidates()) {
        if (authorization.isBot()) {
            return installations.findForAuthorization(
                    event.appId(),
                    authorization.teamId(),
                    event.enterpriseId(),
                    authorization.userId())
                    .filter(SlackInstallation::isActive)
                    .orElse(null);
        }
    }

    return null;
}
```

This is illustrative pseudo-code; payload structures and models must match the specific event type. `findForAuthorization` should prefer workspace installations when `team_id` is populated; for org-level authorizations, resolve by `enterprise_id` and the matching installation flag. In practice, `authorized_users` may contain a bot user or an installing user. Choose only installations with active tokens and scopes covering the target API call. If no valid authorization exists, never borrow another workspace's token to probe the channel.

## 14. Handling external members and global user IDs

In shared channels, an app can receive messages and events from users in other workspaces. Their profile data may omit fields compared to local members. `users.list` does not necessarily return users from external workspaces; Slack directs apps to call `users.info` with the foreign user ID when extra details are needed.

Principles:

- Use Slack user IDs rather than usernames or display names.
- Store `workspace_id` or `enterprise_id` alongside user references to avoid conflating users across workspaces.
- Accept global user IDs in Enterprise Grid.
- Do not assume email, locale, or profile fields are always present for external members.
- When mentioning users from another workspace, enable appropriate entity resolution if using slash commands.
- Verify a user has a valid shared-channel relationship before performing operations tied to local permissions.

Slack Connect also defines **strangers**: people in external workspaces with whom the app shares no common shared channel. User objects can include `is_stranger=true`. Never grant permissions to strangers merely because they were mentioned in a message or file share.

## 15. Limits of slash commands, shortcuts, and interactive messages

Some features are not automatically shared across Slack Connect:

| Feature | Behavior in Slack Connect |
|---|---|
| Slash command | Only users in workspaces where the app is installed can invoke commands |
| Message action | Only users in workspaces where the app is installed can trigger actions |
| App shortcut | Available to external members if the app is installed in their workspace; actions apply only to accounts connected to that app |
| Interactive button/menu | External users can interact with messages, but the app must check whether they appear in installation authorizations and hold business permissions |
| Incoming Webhook | Messages posted to a shared channel are visible to all members; webhooks can DM only users in the installing workspace |
| Bot DM | Bots can DM local members and external members who share a channel with the bot |
| Link unfurl | `link_shared` from external members is not sent to the app unless installed in their workspace |

If an internal employee invokes a slash command and the app posts the output to a shared channel, external members will still see that output. Therefore, restricting who can invoke a command does not automatically protect message contents from outsiders. Explicitly evaluate whether content is permitted in a partner channel.

For interactive messages, check the user in `authorized_users` from the interaction payload before using tokens or performing actions. Even then, still run your application's business authorization checks; Slack Connect membership does not authorize external users to approve tickets or mutate internal data.

## 16. Designing data protection when bots operate in shared channels

Slack recommends disclosing less information by default in shared channels. Any message posted by a bot can be viewed by every organization in the channel. Therefore, before placing data into a message or Block Kit payload, determine the audience scope.

For example, when an internal employee asks the bot for ticket status in a customer-shared channel:

- If the ticket contains internal notes, billing details, or personal data, never automatically post them into the shared channel.
- Reply that sensitive details must be viewed via DM or the internal system.
- When sending DMs to external users, the bot must have an appropriate shared-channel relationship; otherwise, never route around it using an unrelated token.
- Treat `response_url` or interactive responses as visibility-scoped capabilities that still need protection.
- For **Approve** or **Resolve** buttons, verify both installation authorization and internal actor permissions before mutating records.

Implement an `ExternalSharingPolicy` or policy resolver deciding which events/messages may be shared:

```java
public enum SharingDecision {
    ALLOW_PUBLIC_SUMMARY,
    REQUIRE_PRIVATE_REPLY,
    BLOCK_EXTERNAL_DISCLOSURE
}

public SharingDecision evaluate(
        NotificationPayload payload,
        ConversationContext conversation,
        RecipientContext recipient) {
    if (!conversation.isExternallyShared()) {
        return SharingDecision.ALLOW_PUBLIC_SUMMARY;
    }
    if (payload.containsInternalNotes() || payload.containsSensitiveData()) {
        return SharingDecision.REQUIRE_PRIVATE_REPLY;
    }
    if (!recipient.isAuthorizedForResource()) {
        return SharingDecision.BLOCK_EXTERNAL_DISCLOSURE;
    }
    return SharingDecision.ALLOW_PUBLIC_SUMMARY;
}
```

This is an illustrative policy; sensitive flags and view permissions must originate from an authoritative domain model. Never rely solely on channel names or event senders to decide whether data can be shared.

## 17. Slack Connect API scopes and managing invitations

If an app only needs to post messages into already-shared channels, do not request Slack Connect management scopes. Request them only when the app genuinely manages invitations or sharing permissions:

| Scope | Capability |
|---|---|
| `conversations.connect:read` | Receive Slack Connect invitation events sent to channels the app participates in |
| `conversations.connect:write` | Create Slack Connect invites for channels the app belongs to and accept invites sent to the app |
| `conversations.connect:manage` | Manage channels, approve/decline, and list invitations; requires app installation by a workspace owner/admin |

Common methods:

- `conversations.inviteShared`: send an invitation to share a channel.
- `conversations.acceptSharedInvite`: accept an invitation.
- `conversations.approveSharedInvite` and `conversations.declineSharedInvite`: approve or decline invitations.
- `conversations.listConnectInvites`: list invitations awaiting full party approval.
- `team.externalTeams.list`: view connected external organizations.
- `team.externalTeams.disconnect`: disconnect from an external organization.

`conversations.connect:manage` carries higher administrative privilege than `write`; Slack permits apps requesting this scope to be installed only by workspace owners or admins. Never request `manage` just to post notifications into a shared channel. <https://docs.slack.dev/reference/slack-connect-api-reference/>

## 18. Limits when distributing unlisted and Marketplace apps

Unlisted distribution lets you install an app in other workspaces via OAuth, but it does not replace Marketplace review. Slack recommends that apps meant for commercial distribution at scale be submitted to and approved on the Slack Marketplace. Developer policy also prohibits running parallel unlisted/custom apps to circumvent Marketplace limits or requirements.

Key distribution requirements:

- OAuth redirect URLs must use HTTPS.
- Request URLs for interaction payloads, slash commands, Block Kit options, and the Events API must use SSL once the app is open for installation in other workspaces.
- Provide clear onboarding because developers cannot manually guide every workspace as customer counts grow.
- Request only minimal scopes required for features.
- Provide clear privacy details, data usage disclosures, and Slack user experience documentation.
- Test the app across multiple workspaces and Enterprise organizations before distributing.
- If using custom steps or specialized features, verify OAuth/distribution compatibility before designing flows.

Disabling public distribution causes Slack to uninstall the app from external workspaces, leaving only the origin workspace intact. Apps already published on the Marketplace must follow Marketplace delisting workflows instead of merely turning off public distribution. <https://docs.slack.dev/app-management/distribution/>

Marketplace review evaluates quality, security, privacy, scopes, real value inside Slack, and compliance with Developer Policy. Disqualifying patterns include requesting overly broad scopes without justification, collecting data without proper consent, bypassing admin controls, or using Slack data to train LLMs. Requirements can evolve under current review guidelines. <https://docs.slack.dev/slack-marketplace/slack-marketplace-app-guidelines-and-requirements/>

## 19. Implementation workflow for Java/Spring applications

A multi-workspace notification system should separate the following components:

| Component | Responsibility |
|---|---|
| OAuth controller | Build authorize URLs, verify state, receive callbacks, and exchange codes |
| Installation service | Determine workspace/org installation from Slack responses |
| Installation repository | Store tokens, scopes, app ID, workspace ID, enterprise ID, and statuses |
| Token manager | Encrypt tokens, refresh tokens, and handle token rotation |
| Workspace context resolver | Select the right installation for events or notification deliveries |
| Slack Connect resolver | Read channel flags, authorized users, and external user context |
| Sharing policy | Decide what content can be posted into shared channels |
| Notification sender | Send via Web API or Incoming Webhook per installation/route |

Illustrative Java models:

```java
public record SlackInstallation(
        String appId,
        String workspaceId,
        String enterpriseId,
        boolean enterpriseInstall,
        String botUserId,
        String encryptedBotToken,
        String encryptedRefreshToken,
        java.time.Instant expiresAt,
        java.util.Set<String> grantedScopes) {
}

public record SlackConversationContext(
        String channelId,
        String hostWorkspaceId,
        boolean externallyShared,
        boolean organizationShared,
        boolean privateChannel,
        boolean botIsMember) {
}
```

When receiving an event from Slack Connect, process in order:

1. Identify the app ID and event type.
2. Read `authorized_users` or `authorizations` from the payload.
3. Select an installation with a valid token and matching scopes.
4. Use the Conversations API to fetch channel context if needed.
5. Identify external members or strangers from user objects and team context.
6. Evaluate the data-sharing policy.
7. Execute business logic and send messages only to validated destinations.

When proactively sending notifications, routes must bind to a workspace/enterprise installation and conversation ID. Never select tokens using a user-supplied workspace ID from a request without cross-checking against verified installations.

## 20. Example: one app installed in two workspaces sharing a channel

Suppose Acme installs the bot in workspace `T_ACME`; partner Beta installs their own app in workspace `T_BETA`. Both share channel `C_PROJECT` via Slack Connect. Acme's bot is added to the channel.

A Beta member sends a message in the shared channel. Acme's app receives an event with the external user and corresponding authorization context. The bot cannot use a token for Beta because Acme has no installation there. It uses Acme's installation token valid for the shared channel. When replying, the bot includes only information approved for sharing with partners.

If the Beta user clicks a button on a message posted by Acme's bot, the handler checks whether that user is in the authorization context and holds business permissions. If the action is restricted to Acme employees, the app replies that the feature is available only to the installing workspace. If Beta users are allowed to participate in a collaborative action, the backend still verifies resource permissions rather than assuming rights solely from shared-channel membership.

If Beta wants to use Acme app's own slash commands, commands are not automatically shared. Beta must install the app in their workspace via OAuth under Beta's governance policies. After installation, the app receives a dedicated token for Beta and processes commands under that installation.

## 21. Testing governance policies and Slack Connect

Do not test solely in the origin workspace. Prepare at least two test workspaces; for Enterprise and Slack Connect features, use an Enterprise sandbox or workspaces authorized to create shared channels.

| Scenario | Expected result |
|---|---|
| Undistributed app installed in origin workspace | Works with that installation; cannot be installed in other workspaces |
| Unlisted app installed via OAuth in a second workspace | Saves separate tokens and scopes for the second workspace |
| Workspace enables app approval | Users submit requests; unapproved apps cannot self-install |
| Workspace allows only Marketplace apps | Unlisted apps are blocked; internal apps may still be permitted per policy |
| Org Admin installs org-level app | `team` may be null; saves `enterprise_id` and `is_enterprise_install` |
| App installed at org level but not added to workspaces | Never assumes the bot is present in every workspace |
| Org Admin restricts app | Blocks new installs; handles existing installation removal per workflow |
| Slack Connect emits `channel_shared` | Updates connected teams and shared-channel mappings |
| Slack Connect emits `channel_unshared` | Updates connection status and routes |
| Private channel starts sharing | Handles `channel_id_changed` and updates the ID |
| Channel has `is_shared=true`, `is_ext_shared=false` | Identifies internal Enterprise sharing; does not classify as Slack Connect |
| Event has multiple `authorized_users` | Picks token from a valid authorization; does not assume a single team |
| External user missing from `users.list` | Calls `users.info` if needed and tolerates missing profile fields |
| External user invokes slash command | Does not assume commands are shared; displays appropriate guidance |
| External user clicks interactive button | Verifies authorization and business permissions before mutation |
| Bot posts sensitive data to a shared channel | Sharing policy blocks or diverts to an appropriate private channel |
| Token rotation refresh succeeds | Saves new access and refresh tokens; old token is not reused |
| App uninstalled | Marks installation inactive and stops deliveries |
| App changes scopes | Prompts review/reauthorization when needed; does not assume old tokens gain new scopes |

Slack Connect introduces differences in channel IDs, user profiles, event authorizations, and file metadata. When file events carry `file_access: check_file_info`, apps must call `files.info` if complete metadata is genuinely needed. Test these cases in a sandbox rather than relying solely on mock objects. <https://docs.slack.dev/apis/slack-connect/>

## 22. Mistakes to avoid

**Using a single bot token for all workspaces.** Each installation has its own tokens and scopes. Resolve by workspace/org context.

**Assuming `team.id` always has a value.** Org-level installations can return `team: null`; use `enterprise.id` and `is_enterprise_install`.

**Assuming org-level install puts the app in every workspace.** Administrators must still add the app to workspaces per policy.

**Confusing Integrations Admin with Org Admin.** Integrations Admins can view/manage certain apps, but lack permission to install, approve, or restrict org-level apps per the Slack Help Center.

**Assuming Slack Connect shares installations.** Shared channels share channel content; app authorizations and tokens remain bound to installations.

**Routing by channel name.** Names can differ across workspaces; use conversation IDs and the Conversations API.

**Using `is_shared` to detect external sharing.** That flag covers internal Enterprise sharing too; check `is_ext_shared` and `is_org_shared`.

**Using channel ID prefixes to determine private/public status.** IDs can change on share/unshare; read channel flags from the Conversations API.

**Assuming external members have complete profiles.** `users.list` may omit foreign users; profiles may lack email or locale.

**Assuming slash commands work for everyone in a shared channel.** Commands and message actions can only be invoked by workspaces that installed the app.

**Posting internal content into shared channels.** External members in the channel can read bot messages; enforce sharing policies before sending.

**Requesting `conversations.connect:manage` just to post messages.** That is an invitation-management scope; request it only when the app genuinely manages Slack Connect.

**Using unlisted apps to bypass Marketplace review.** Commercial apps distributed at scale should go through the Slack Marketplace and comply with Developer Policy.

## References

- [Slack: App lifecycle & distribution](https://docs.slack.dev/app-management/distribution/)
- [Slack: Installing via OAuth authorization code flow](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Slack: Using token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: Developing apps for Enterprise orgs](https://docs.slack.dev/enterprise/developing-for-enterprise-orgs/)
- [Slack: Understanding Slack Connect](https://docs.slack.dev/apis/slack-connect/)
- [Slack: Slack Connect API reference](https://docs.slack.dev/reference/slack-connect-api-reference/)
- [Slack Help Center: Manage app approval for your workspace](https://slack.com/help/articles/222386767-Manage-app-approval-for-your-workspace)
- [Slack Help Center: Manage apps in an Enterprise organization](https://slack.com/help/articles/360000281563-Manage-apps-in-an-Enterprise-organization)
- [Slack Help Center: Manage app settings and permissions](https://slack.com/help/articles/1500009181142-Manage-app-settings-and-permissions)
- [Slack Marketplace: Submission guidelines and requirements](https://docs.slack.dev/slack-marketplace/slack-marketplace-app-guidelines-and-requirements/)
- [Slack App Developer Policy updates](https://docs.slack.dev/changelog/2024/12/10/dev-policy-update/)

## Conclusion

Governance policies determine who may install and use an app; OAuth determines which installation issued tokens and scopes; Slack Connect determines what content is shared across organizations in channels. Multi-workspace apps must store installations by workspace or enterprise, handle org-level installations with `team: null`, manage token rotation, and account for app approval before instructing users to install. With Slack Connect, use the Conversations API, read `authorized_users`, detect external members, and minimize sensitive data sent into shared channels. Unlisted distribution fits pilots; commercial apps at scale should undergo Marketplace review and comply with Slack's distribution policies.
