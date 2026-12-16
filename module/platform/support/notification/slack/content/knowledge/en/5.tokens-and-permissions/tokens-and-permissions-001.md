# Bot tokens, user tokens, and app-level tokens have different roles

Slack has multiple token types because an app can perform actions under different identities. A **bot token** represents the Slack app's bot user; a **user token** represents a user who granted permissions to the app; an **app-level token** represents the Slack app itself. These three token types are not interchangeable.

For a background Java/Spring notification system, a bot token is usually the right choice for sending messages to configured channels. A user token should only be used when a feature genuinely needs to act within a specific user's context. An app-level token is meant for app-level APIs or authentication features, such as opening a Socket Mode connection; it is not a credential for calling **chat.postMessage**.

## 1. Quick overview of the three token types

| Token type | Represented identity | Common prefix | Use cases |
|---|---|---|---|
| Bot token | Bot user belonging to the Slack app | **xoxb-** | Sending notifications, performing authorized actions in a workspace |
| User token | Slack user who authorized the app | **xoxp-** | Actions requiring that user's context and permissions |
| App-level token | The Slack app itself | **xapp-** | App-level APIs, such as authenticating a Socket Mode connection |

Prefixes help with preliminary identification of the token type, but they do not reveal full scopes, workspace, expiration, or revocation status. Inspect the token issued by the installation flow and store the required metadata in your credential management system. Never put real tokens into documentation, logs, or source code.

~~~mermaid
flowchart TB
    A["Slack app"] --> B["Bot token"]
    A --> C["User token"]
    A --> D["App-level token"]
    B --> E["Bot user in workspace"]
    C --> F["Authorized user"]
    D --> G["App identity"]
    E --> H["chat.postMessage and scoped bot APIs"]
    F --> I["APIs requiring user permissions/context"]
    G --> J["App-level APIs, e.g., Socket Mode"]
~~~

The key point to remember is that the token determines **who is calling the API**, while OAuth scopes determine **what that actor is allowed to do**. Having a valid token does not guarantee that a method call will succeed: the token must also have the required scope, belong to the right workspace, and satisfy resource access requirements.

## 2. Bot token: the bot user's identity

A bot token is issued when a Slack app is installed into a workspace with a bot user and declared bot token scopes. When the application uses this token to call the Web API, Slack executes the action under the bot's identity. Recipients see messages coming from the installed bot/app rather than from a developer's personal account.

This is usually the right choice for a backend service sending automated alerts:

- Send messages to channels using **chat.postMessage**.
- Post messages into a thread when **thread_ts** is known.
- Perform other operations for which the bot has the corresponding scopes and access rights.
- Operate independently of whether a specific employee is currently signed in to Slack.

### Common scopes

| Bot scope | Purpose |
|---|---|
| **chat:write** | Send messages as the bot |
| **chat:write.public** | Allow the bot to post into public channels it has not joined; grant only when truly needed |
| **channels:read** | Read public channel information within the scope's boundaries |
| **groups:read** | Read private channel information that the bot has access to |
| **users:read** | Read user information when a feature requires it |

Not every notification app needs channel-reading or user-reading scopes. If channel IDs are preconfigured and the bot has already been invited to the channels, a simple sending flow may only need **chat:write**. Read permissions should only be added when the application actually needs to look up resources.

### The bot must have channel access

A scope that permits calling an API method does not automatically add the bot to every channel. For private channels, the bot must be invited to the channel. For public channels, the clearest and easiest-to-control approach is still adding the bot to the target channel. If the bot lacks access, Slack may return errors such as **not_in_channel** or **channel_not_found** depending on the situation.

Do not resolve permission errors by granting every possible scope. Verify that the bot is installed in the right workspace, invited to the right channel, and that the token has the right scope before changing permissions.

## 3. User token: the authorized user's identity

A user token is issued during an OAuth flow when a user authorizes the Slack app. When this token is used, API actions execute in that user's context and are constrained by their permissions and channel memberships.

A user token can fit features that need to act on behalf of a user, such as a personal management workflow or accessing data that only that user is allowed to view. However, it introduces a dependency on an individual identity:

- The user may leave the workspace or lose access to a channel.
- The user may revoke the permissions granted to the app.
- Actions are recorded under the user's context, not the bot user.
- Changing the integration owner may require a new OAuth flow or token management process.

For automated system alerts, using an employee's user token creates an unnecessary dependency on a personal account. Choose a user token only when product requirements genuinely demand acting under a user's identity and the team has a lifecycle management process for those permissions.

### User scopes and bot scopes are two separate groups

In a Slack app's OAuth & Permissions settings, bot token scopes and user token scopes are declared separately. Adding a scope to the bot group does not automatically grant the same permission to a user token, and vice versa. When designing OAuth, determine which identity type each feature needs first, and then select the corresponding scopes.

Do not request a user token just because a bot token is encountering an error. First diagnose whether the error stems from scopes, channel membership, workspace, app installation, or token type. Switching to a user token can alter the identity and access boundaries of the feature while adding responsibility for protecting personal credentials.

## 4. App-level token: the Slack app's identity

An app-level token authenticates the Slack app itself, rather than representing a bot user or a specific member. This token is generated in the app-level token settings of the Slack app and is granted application-level scopes.

A common use case is **Socket Mode**. When Socket Mode is enabled, a backend application can use an app-level token with the **connections:write** scope to open a WebSocket connection to Slack and receive events over that connection. The app-level token authenticates opening the connection; when calling the Web API to send a message, the application still uses a bot token with the appropriate scope.

| Task | Commonly used token |
|---|---|
| Send a message with **chat.postMessage** | Bot token |
| Send a message on a user's behalf per authorized feature | User token |
| Open a Socket Mode connection | App-level token with **connections:write** |
| Call an API requiring an app-level identity | App-level token per the method documentation |

Do not place an app-level token in the **bot-token** configuration, and do not use it in place of a bot token in the Authorization header when calling **chat.postMessage**. The term "app-level" does not mean this token has full permissions across all app APIs; each method still specifies the accepted token types and scopes.

## 5. Choosing tokens for a Java/Spring notification system

For a backend sending automated alerts, a common architecture is:

1. The Slack app is installed into the target workspace.
2. The bot user is added to the routed channels.
3. A bot token with minimal scopes is stored in a secret manager.
4. The Spring service loads the token at startup and creates a Slack API client.
5. The service sends messages using the bot token; if Socket Mode is used to receive events, an app-level token is configured separately for that connection.

A user token is unnecessary if the application only sends alerts as a bot. Likewise, an app-level token is unnecessary if the application only calls standard Web APIs and does not use features requiring an app-level token.

Example Spring configuration for a bot sending flow:

~~~yaml
notifications:
  slack:
    enabled: ${SLACK_NOTIFICATIONS_ENABLED:false}
    bot-token: ${SLACK_BOT_TOKEN:}
    channel-id: ${SLACK_CHANNEL_ID:}
~~~

If the application enables Socket Mode, declare the app-level token under a separate property:

~~~yaml
slack:
  socket-mode:
    enabled: ${SLACK_SOCKET_MODE_ENABLED:false}
    app-token: ${SLACK_APP_TOKEN:}
~~~

These examples only illustrate property names. Never put real token values into committed YAML files. Local/dev profiles should disable sending by default if test credentials and channels are not configured. Production must retrieve secrets from the deployment environment's secret management system.

In Java, you can create a Slack `MethodsClient` from the bot token injected via configuration:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
~~~

This example assumes **SlackProperties** is bound with **@ConfigurationProperties** and the application only creates the client when Slack is enabled and a valid token is present. With multiple workspaces, do not use a single bean holding a fixed token for all tenants; look up credentials by the verified installation/workspace instead.

## 6. OAuth scopes determine permissions, not the token name

An OAuth scope is a specific permission requested by the Slack app and approved by the installer. When the app is installed, Slack issues a token bound to that permission set. A token can be of the right type and still be rejected if it lacks the required scope.

Examples:

- A bot token with **chat:write** can send messages under the bot's permissions.
- A bot token without a channel-reading scope cannot use an API to list channels simply by changing the endpoint.
- An app-level token with **connections:write** can open a Socket Mode connection; this scope does not grant permission to send messages via **chat.postMessage**.
- A user token with a set of user scopes operates in the authorizing user's context; bot scopes do not automatically apply to it.

A scope selection workflow should start from the API method to be called. Read the Slack method documentation to determine the accepted token type and required scopes, then grant the exact permissions needed. Do not infer scopes solely from a feature name or token prefix.

### When changing scopes

If you add or remove OAuth scopes, you must re-run the installation/authorization flow as required by Slack so the workspace approves the new permissions and the issued token carries them. Simply editing the scope list in the app configuration does not automatically update the permissions of previously issued tokens.

After changing permissions:

1. Verify that the Slack app has saved the new scope configuration.
2. Reinstall or re-run the OAuth flow according to the workspace's process.
3. Update the new token in the secret manager if Slack issues a new token.
4. Re-verify bot membership and channel access rights.
5. Send a test message in a development channel.

Do not log old tokens for comparison. Track credential versions using non-sensitive metadata such as workspace ID, app ID, issuance timestamp, and installation status.

## 7. Per-workspace tokens and the installation flow

A Slack app can be installed into multiple workspaces. Each installation may have its own token and permission set. Therefore, multi-workspace systems must store credentials tied to the exact installation rather than assuming a single bot token is shared across all workspaces.

Metadata to manage alongside the token includes:

- App ID to identify the Slack app.
- Workspace/team ID to identify the installation.
- Token type: bot, user, or app-level.
- User identity if it is a user token and the business logic needs to know the authorizing user.
- Granted scopes.
- Issuance timestamp, expiration if applicable, and revocation status.

Do not store sensitive metadata beyond what is needed. Tokens must be encrypted at rest and only the services that need them should have read access. When receiving Slack events, verify the workspace/installation before selecting the credential to send a reply; do not select a token based solely on a channel name supplied in a request.

## 8. Token rotation, expiration, and revocation

Not all Slack tokens have the same lifecycle. Depending on app configuration and token rotation policy, tokens may be long-lived or short-lived and require refreshing. When token rotation is enabled, Slack provides an access token and a refresh token via the OAuth flow; the access token expires, while the refresh token must be protected and used according to the token exchange flow. A refresh token may be rotated after use, so the new token must be stored safely before discarding the old one as part of the proper workflow.

Token lifecycle design should account for:

- Access token lifetime if rotation is enabled.
- Refreshing the token before expiration and handling refresh failures.
- Safely updating credentials when the refresh token changes.
- Revoking tokens when the app is uninstalled, a user revokes permissions, or credentials are at risk of exposure.
- Operational alerting when a token becomes invalid or is nearing expiration.

Do not treat authentication errors as transient failures to retry continuously. When receiving errors such as **invalid_auth** or **token_revoked**, stop the corresponding delivery route, record the failing installation, and trigger the appropriate re-issuance or re-authorization process. Retrying a revoked token will not restore permissions.

## 9. Protecting tokens in the application

Bot tokens, user tokens, app-level tokens, and refresh tokens must all be treated as secrets. Anyone who obtains a token can attempt to perform actions within that token's scope.

Protection principles:

- Store tokens in a secret manager or a secrets vault supported by the deployment platform.
- Grant secret read access only to the services or workloads that require it.
- Never commit tokens to Git, Docker images, sample files, notebooks, or documentation.
- Never write tokens into logs, exceptions, traces, metric labels, or Slack notifications.
- Never pass tokens via query strings or URL parameters.
- Isolate credentials by environment and by workspace installation.
- Rotate or revoke tokens immediately if compromised or no longer needed.

In Spring, configuration should only reference environment variables or injected secrets:

~~~yaml
notifications:
  slack:
    bot-token: ${SLACK_BOT_TOKEN:}
~~~

Do not print the entire **SlackProperties** object when debugging, as it may contain secrets. If configuration inspection is needed, log only token presence/absence status, a sanitized workspace ID, and credential type; never log the token value itself.

## 10. Common errors when choosing tokens or scopes

| Symptom | Possible cause | How to check |
|---|---|---|
| **invalid_auth** | Wrong, expired, or revoked token | Verify loaded secret, installation, and token status |
| **missing_scope** | Token lacks the scope required by the method | Cross-check the API method against bot/user/app scopes and reinstall the app |
| **not_in_channel** | Bot has not joined the target channel | Invite the bot to the channel and verify the channel ID |
| **channel_not_found** | Wrong workspace/channel ID or bot cannot see the channel | Check installation, channel ID, and membership |
| Calling **chat.postMessage** with an app-level token fails | Wrong token type used for the Web API method | Use a bot token or user token supported by the method |
| Token works in dev but fails in staging | Credential or installation does not belong to the staging workspace | Verify workspace/team ID and per-environment secrets |

Slack may return different HTTP statuses and API error codes depending on the endpoint. For the Web API, inspect the response body as well—especially the **ok** and **error** fields—rather than relying solely on HTTP 200. Do not log raw responses that may contain sensitive data without sanitization.

## 11. Testing and operating access permissions

Token testing should focus on behavior and permissions without printing secret values:

1. A bot token with **chat:write** successfully sends a test message to a channel the bot has joined.
2. A bot token missing the required scope receives the appropriate permission error and does not retry infinitely.
3. A bot not invited to a private channel cannot post to it; once invited, the delivery flow succeeds.
4. A user token performs only the feature requiring user context and is not accidentally used in an alert-sending worker.
5. An app-level token opens Socket Mode when the app has enabled the feature and the token has **connections:write**.
6. An app-level token is never used as a bot token for **chat.postMessage**.
7. Dev credentials cannot be loaded in staging or production profiles.
8. Revoked or expired tokens are flagged as errors and trigger a re-issuance workflow instead of continuous retries.
9. Logs, traces, and exceptions contain no access tokens, refresh tokens, or webhook URLs.

In development environments, use a test workspace and test channels. Do not test scopes by granting broad permissions in a production workspace. Once testing is complete, revoke temporary credentials and remove them from local configuration according to team policy.

## 12. Token selection and management checklist

- [ ] Identified whether the action needs to run under a bot, user, or app identity.
- [ ] Using a bot token for standard backend notification delivery flows.
- [ ] Using a user token only when the feature requires user context.
- [ ] Using an app-level token only for app-level APIs such as Socket Mode.
- [ ] Verified the token type and OAuth scopes accepted by each API method.
- [ ] Granted minimal scopes and reinstalled the app when permissions changed.
- [ ] Invited the bot to the appropriate target channels.
- [ ] Stored credentials separately per environment and workspace installation.
- [ ] Defined token rotation, refresh, and revocation workflows.
- [ ] Ensured no tokens exist in source code, logs, traces, or documentation.

Choosing the right token type ensures Slack records actions under the right identity, while granting minimal scopes and managing credential lifecycles keeps the notification system stable without over-privileging it.
