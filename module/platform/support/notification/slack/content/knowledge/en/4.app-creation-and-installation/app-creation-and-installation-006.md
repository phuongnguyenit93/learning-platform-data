# Installing an App into a Workspace and Determining Granted Permissions

A Slack app can only perform authorized operations in a workspace after it is installed and approved by someone with authority. For a Java/Spring application sending notifications, this process typically issues a bot token or configures an Incoming Webhook for the backend to post messages. If the application needs to read events, look up users, or handle interactive buttons, it must also declare the right OAuth scopes and enable the corresponding features.

In the `SUPPORT_NOTIFICATION_SLACK` module, installation should be treated as part of security design. `SERVICE_NAME` defines the scope as a Slack notification system for Java/Spring; the module description covers Incoming Webhooks, Web API, Slack SDK, Block Kit, channel/thread routing, token protection, rate limits, retries, and testing. Therefore, this article focuses on how to install the app into a workspace, understand the approved permissions, and store installation details so the backend uses only the permissions it actually needs.

## 1. Distinguishing Slack App, Workspace, and Token

A Slack app is an integration configuration created in the Slack API. The app defines features such as the bot user, Incoming Webhooks, Event Subscriptions, Interactivity, and OAuth scopes. A workspace is the Slack environment where the app is installed. Creating an app on the app management page does not automatically grant the app permission to access a workspace.

When an app is installed, Slack runs an OAuth authorization flow. The installer reviews the permissions requested by the app and approves them according to workspace policy. Once complete, Slack returns the corresponding token and installation information. The backend uses the appropriate token type to call the Web API.

Concepts to distinguish:

- **App configuration:** the application settings, including features, OAuth scopes, callback URLs, and related settings.
- **Workspace installation:** a single installation of the app into a specific workspace. The same app can be installed in multiple workspaces, each with its own permission grants.
- **Bot token:** a token representing the app's bot user, typically used to send messages with `chat.postMessage` or call APIs scoped for the bot.
- **User token:** a token representing an authorizing user. Use it only when business logic genuinely needs to act under a user's permissions and the user has granted the corresponding scopes.
- **Incoming Webhook URL:** a secret URL issued for a webhook configuration authorized for a channel. The backend sends an HTTP POST to this URL instead of calling the Web API with a bot token for simple message posting.
- **OAuth scope:** the name of a permission the app requests for a token type. A scope describes the category of operations or data that can be accessed; it does not guarantee the bot is a member of every channel or bypass workspace governance policies.

Do not conflate an app being created, an app being installed, and an app having permission to perform a given operation. These are three distinct states that must be verified separately.

## 2. Preparing the App Before Installation

Before installing the app, clearly identify the business flow and which features genuinely need to be enabled. For a service that only sends alerts to a fixed channel, Incoming Webhooks can be used. If dynamic channel selection, posting to threads, or managing messages is required, configure a bot user and bot token with the Web API. If receiving events or handling user actions is needed, add Event Subscriptions or Interactivity and the corresponding endpoints.

Preparation steps typically include:

1. Create the Slack app in the Slack API app management page, selecting an appropriate development workspace.
2. Name the app and verify the target workspace.
3. Open **OAuth & Permissions** and declare bot token scopes or user token scopes as needed.
4. Enable **Bot Users**, **Incoming Webhooks**, **Event Subscriptions**, or **Interactivity & Shortcuts** if the architecture uses those features.
5. If using OAuth redirects, register the backend's exact Redirect URL. The URL in the authorization request must match a configured URL.
6. Implement or prepare an HTTPS callback endpoint that verifies `state` and handles the OAuth code on the server side.
7. Check the workspace's app installation permissions. A workspace admin or app manager may need to approve the installation.

Do not enable all features just because they are available. For instance, an Incoming Webhook sender does not need to read message history, receive all channel events, or open modals. Every added feature expands the permission surface and the number of endpoints to secure.

## 3. Installing the App into a Workspace

In the Slack app configuration, after declaring the needed scopes, select **Install to Workspace** or the corresponding installation button. Slack directs the installer to an authorization screen. This screen shows the app and the requested permissions. The installer reviews the details and chooses to allow.

```mermaid
sequenceDiagram
    actor Admin as Installer
    participant Slack
    participant App as Spring Boot
    Admin->>Slack: Select Install to Workspace
    Slack->>Admin: Display app and requested permissions
    Admin->>Slack: Approve
    Slack-->>App: Redirect to callback with code and state
    App->>App: Verify state and exchange code for token
    App->>Slack: oauth.v2.access
    Slack-->>App: Installation info and token
    App->>App: Store token securely per workspace
```

If the app is already installed, the configuration page may show a **Reinstall to Workspace** button when scopes or certain permission settings change. Changing configuration on the Slack API page does not mean existing tokens automatically gain the new permissions. You must complete the reinstallation or re-authorization flow as required by Slack so the workspace approves the new permissions.

### Who Can Install?

App installation permissions depend on workspace or Enterprise Grid policy. Some workspaces allow members to install apps themselves; others allow only admins to install or require every request to go through an approval workflow. If you do not see the install button, cannot complete OAuth, or see a screen requiring approval, check the workspace's app policy and work with an admin following internal procedures.

For internal apps, install into a test workspace before deploying to an operational workspace. For apps distributed to multiple workspaces, manage each installation independently, binding tokens to the right `team_id` or appropriate enterprise metadata. Do not use a test workspace token to send notifications into a production workspace.

## 4. OAuth Scopes: Bot Permissions and User Permissions

Slack categorizes OAuth scopes by token context. **Bot Token Scopes** grant permissions to the app's bot user. **User Token Scopes** grant permissions to a token representing the authorizing user. These two groups cannot be substituted for one another arbitrarily.

For example, if the backend needs to post messages as the bot user, request `chat:write` under Bot Token Scopes. Adding `chat:write` to User Token Scopes does not grant permission to post using a bot token. Conversely, a user token scope does not give the bot permission to read a user's data.

Some common scopes in notification systems:

| Requirement | Related scope or configuration | Meaning and notes |
|---|---|---|
| Post messages as a bot | `chat:write` in Bot Token Scopes | Allows the bot to post messages via chat methods supported by this scope |
| Post to public channels the bot has not joined | `chat:write.public` if truly needed | May allow posting to public channels where the bot is not a member; consider inviting the bot instead of broadening permissions |
| View basic public channel info | `channels:read` | Used to look up channel metadata; does not grant permission to read full message content |
| Read public channel history | `channels:history` | Permission to read public channel history; add only if the bot truly needs it |
| Read private channel history | `groups:history` | Requires appropriate permissions and the bot must be added to the private channel per Slack rules |
| Read direct messages | `im:history` or `mpim:history` | Request only if the product needs to process DM or group DM content |
| Look up user information | `users:read` | Used when retrieving user details is needed; consider the scope of accessible data |
| Send via Incoming Webhook | Enable Incoming Webhooks and authorize channel | Slack issues a webhook URL bound to the channel; manage the URL as a secret |

The table above provides directional examples, not a default permission list for every app. Scope names, API method capabilities, and permission requirements may vary by API or token type. During implementation, cross-check Slack's documentation for each specific method and request only the scopes actually needed.

### Scopes Do Not Equal Access to Every Channel

A bot with `chat:write` still cannot post to a private channel it has not been invited to. Nor can a bot with history-reading scopes automatically read every private channel in the workspace. A scope is an API-level permission condition; membership, the installer's permissions, and workspace policies can still restrict the outcome.

For operational alerts, the easiest approach to control is usually inviting the bot to approved channels and keeping channel IDs in configuration. Consider `chat:write.public` only if there is a clear reason to post to public channels the bot has not joined.

## 5. Understanding the OAuth Result After Installation

With OAuth v2, Slack redirects the user back to the registered Redirect URL with an authorization `code` and `state`. The backend verifies `state`, then exchanges `code` for installation details via `oauth.v2.access`. The code exchange must occur on the server; do not send the client secret or access token down to the browser.

The OAuth v2 response may contain information such as:

- `ok`: OAuth processing result.
- `access_token` and `token_type`: the installation-level token and token type.
- `scope`: the scopes granted to the corresponding token.
- `team`: workspace information, typically including ID and name.
- `enterprise`: organization information if applicable.
- `is_enterprise_install`: indicates whether this is an enterprise-level installation.
- `bot_user_id`: the bot user ID if the app has a bot.
- `authed_user`: user token information if the installation flow returned a user token.
- `incoming_webhook`: webhook information if the feature and authorization flow issued a webhook, potentially including URL, channel, and channel ID.

Not every response contains all of the fields above. Installation type, scopes, app features, and token rotation configuration determine which fields appear. Inspect the actual fields and do not assume `incoming_webhook`, `authed_user`, or `bot_user_id` always exist.

In particular, the `scope` field in the OAuth response is crucial evidence for recording granted permissions. Store the actual scopes alongside the token and workspace so the backend can check them before calling APIs. Do not rely solely on the list of scopes displayed on the app configuration page, because the requested scopes and the scopes approved by the workspace can differ until installation or reinstallation finishes.

## 6. Example OAuth Callback Flow in Spring Boot

The example below illustrates building an authorization URL with `state` and receiving the callback. Storing `state` must use a session or server-side store that is time-limited, single-use, and tied to the person initiating the installation. Do not accept a `state` sent by the browser without comparing it against the stored value.

```java
@Controller
public class SlackInstallController {
    private final SlackOAuthService oauthService;
    private final InstallStateStore stateStore;

    public SlackInstallController(
            SlackOAuthService oauthService,
            InstallStateStore stateStore) {
        this.oauthService = oauthService;
        this.stateStore = stateStore;
    }

    @GetMapping("/integrations/slack/install")
    public void install(HttpServletResponse response, HttpSession session)
            throws IOException {
        String state = stateStore.createAndStore(session.getId());
        URI authorizeUri = oauthService.buildAuthorizeUri(state);
        response.sendRedirect(authorizeUri.toString());
    }

    @GetMapping("/integrations/slack/oauth/callback")
    public ResponseEntity<String> callback(
            @RequestParam String code,
            @RequestParam String state,
            HttpSession session) {
        if (!stateStore.consumeIfValid(session.getId(), state)) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                    .body("Invalid OAuth state");
        }

        oauthService.exchangeCodeAndStoreInstallation(code);
        return ResponseEntity.ok("Slack workspace installation completed");
    }
}
```

In this example, `SlackOAuthService` is responsible for constructing the authorization URL, exchanging the code via `oauth.v2.access`, validating the response, and saving the installation. `InstallStateStore` represents a time-bound state store; it is an illustrative interface, not a built-in Spring class. In a real application, also handle callbacks with `error`, validate the session or appropriate correlation, enforce a state TTL, and prevent replaying the same code.

The authorization URL typically includes `client_id`, `scope` for the bot token, `user_scope` if a user token is needed, `redirect_uri`, and `state`. URL-encode the parameters. The Redirect URI must match a URL registered in the Slack app configuration. Add `user_scope` only when business logic requires a token representing a user.

When exchanging the code, send `client_id`, `client_secret`, `code`, and the matching `redirect_uri` to Slack's OAuth v2 endpoint over HTTPS. Keep the client secret on the backend. Verify `ok` and required fields before recording the installation. If Slack returns an error, do not store a bogus installation or an empty token.

## 7. Storing Installations and Tokens Securely

An application can be installed in multiple workspaces. Therefore, do not store a single `SLACK_BOT_TOKEN` variable if the backend serves multiple workspaces. Store installation details keyed by the appropriate workspace or enterprise identifier.

An installation record can include the following fields:

| Field | Purpose |
|---|---|
| `team_id` | Identifies the workspace where the app is installed |
| `enterprise_id` | Identifies the enterprise if provided in the response |
| `is_enterprise_install` | Distinguishes enterprise-level installations |
| `bot_user_id` | Identifies the installation's bot user |
| `bot_access_token` | Encrypted bot token or reference to a secret store |
| `bot_scopes` | List of bot scopes actually granted |
| `user_access_token` | Store only if the flow needs a user token and Slack returned one |
| `user_scopes` | Actual scopes of the user token |
| `incoming_webhook_url` | Webhook URL if issued; always treat as a secret |
| `webhook_channel_id` | Channel bound to the webhook |
| `installed_at` / `updated_at` | Time of installation or permission update |
| `token_expires_at` / refresh token | Used when token rotation is enabled |

Not all fields need to be stored. Store only the data needed for the product flow. Tokens and webhook URLs must be encrypted at rest or kept in a secret manager; restrict which people and services can read them; never return them in admin APIs or write them to logs.

With Slack token rotation, access tokens have an expiration time and must be refreshed using a refresh token following Slack's process. When rotation is enabled, securely store the new refresh token after each successful refresh, update the expiration time, and synchronize refreshes so two workers do not concurrently refresh the same old token. Do not assume all tokens share the same lifetime or that a refresh token is always present; rely on the actual fields returned by Slack and the app configuration.

When a workspace uninstalls the app or revokes permissions, the token may no longer be usable. There must be a mechanism to mark the installation inactive upon receiving an appropriate uninstall signal or when the API confirms the token is revoked. Do not keep retrying notification deliveries indefinitely with an invalidated token.

## 8. Checking Effective Permissions Before Calling an API

Before calling a Slack API, the backend needs to know:

1. Which workspace installation is this request using?
2. Is the token a bot token or a user token?
3. What actual scopes were granted to that exact token?
4. Has the bot joined the destination channel or does it have permission to access the resource?
5. Are there workspace policies or restrictions affecting the operation?

For example, an alerting service needs `chat:write` on the bot token. If the scope is absent, handle it as a permission configuration error and instruct an admin to reinstall the app after adding the scope. If the scope is present but Slack reports the bot is not in the channel, check membership and invite the bot to an allowed channel. These two situations have different root causes and should not be handled the same way.

You can build a pre-send check:

```java
public void requireScope(Installation installation, String requiredScope) {
    if (!installation.botScopes().contains(requiredScope)) {
        throw new MissingSlackScopeException(
                "Installation is missing required bot scope: " + requiredScope);
    }
}
```

This is an application-side check example and does not replace Slack validating the token and permissions on the API side. `Installation` and `MissingSlackScopeException` are internal project-defined types. Even after checking scopes, you must still handle API errors because tokens can be revoked, channels can be deleted, or workspace policies can change.

Store scope lists separately for each token type. If you only store a single shared `scope` string for both bot and user tokens, the system might mistakenly assume the bot was granted a permission that only exists on the user token.

## 9. Changing Scopes and Reinstalling the App

When developing new features, you may need to add scopes. For example, the first release may only send alerts with `chat:write`; a later version that wants to look up channel names may need an appropriate metadata-reading scope. A safe change workflow includes:

1. Identify the new API and the minimal scope the API requires.
2. Update Bot Token Scopes or User Token Scopes for the right token type.
3. Review existing permissions and assess the impact of the additional permission.
4. Reinstall the app into the workspace so an authorized person reviews and approves the new permissions.
5. Receive the new OAuth result, update the token and the granted scope list.
6. Test the new operation using the updated installation.

Do not remove an old scope from configuration and assume the existing token loses that permission immediately. Check the installation status and follow the appropriate reinstallation or revocation process. In multi-workspace environments, some workspaces may have approved the new scope while others have not; track status per installation and clearly notify which workspaces need updating.

If a new scope increases data access capabilities, re-evaluate logging, storage, and operator access permissions. A permission change is a security change, not merely a configuration step to silence an API error.

## 10. Testing Installation and Permissions

Testing should cover both successful installations and insufficient permission scenarios:

- The installer approves OAuth and the callback receives the expected installation.
- A valid `state` is accepted; an invalid, expired, or already-used `state` is rejected.
- Callbacks canceled by the user or returning an OAuth error from Slack are handled cleanly.
- The backend exchanges the code on the server and does not expose the client secret or tokens to the browser.
- The installation stores the right `team_id`, enterprise metadata, bot user ID, and actual scopes.
- Bot tokens and user tokens are stored, retrieved, and checked separately.
- A bot with `chat:write` can send to a test channel it has access to.
- Missing scopes are identified as configuration errors; missing bot membership is identified separately.
- When adding scopes, the reinstallation flow updates the installation and token per Slack's response.
- When a token is revoked or the app is uninstalled, the installation transitions to an inactive state and stops automatic sending.
- When token rotation is enabled, refresh tokens are updated and not written to logs.

Use a test workspace and dedicated channels for testing. Do not consider installation successful solely because the browser returned to the callback; check the OAuth response, installation persistence, and execute an appropriate API call to confirm the required permissions.

## 11. Checklist Before Deploying an App to an Operational Workspace

- [ ] Determined whether the app needs Incoming Webhooks, Web API, Events API, or Interactivity.
- [ ] Bot Token Scopes and User Token Scopes are declared separately and kept minimal.
- [ ] The installer has authority under workspace policy and has reviewed the authorization screen.
- [ ] Redirect URL is registered accurately; OAuth `state` is generated, verified, and single-use.
- [ ] OAuth code is exchanged on the backend; client secret never appears in the browser.
- [ ] Workspace/enterprise, token type, and actual scopes are stored accurately.
- [ ] Bot token, user token, refresh token, and Incoming Webhook URL are protected as secrets.
- [ ] The bot has been invited to target channels if operations require membership.
- [ ] A reinstallation process is defined for when scopes are added or changed.
- [ ] Token revocation, app uninstallation, and inactive installation states are handled.
- [ ] Tested callbacks, missing scopes, channel permissions, and sending messages in a test workspace.

An app should only be deployed to an operational workspace after requested permissions, effective granted permissions, and token storage have been verified. For a Java/Spring Slack notification system, start with minimal sending permissions, install the app into a test workspace, confirm the bot or webhook posts to the right channel, and only expand to reading events or interactivity when the product genuinely needs them.
