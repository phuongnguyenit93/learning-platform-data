# Scopes for direct messages, user lookup, and file uploads

When building a Slack notification system for a Java/Spring application, a bot often needs to do more than post messages to channels: open a direct conversation with a member, look up recipient details, and attach reports or log files. Each operation uses its own set of OAuth scopes.

A **scope** is a permission Slack grants to an app's token after a user or administrator installs and approves the app. Slack does not automatically grant data access simply because an app was created. A token can only call APIs covered by its granted scopes, while still remaining subject to workspace memberships and policies.

This lesson focuses on three functional areas:

- Direct messages (DMs) and group conversations.
- Looking up user IDs, member profiles, and email addresses.
- Uploading files to Slack, sharing files to channels or DMs, and reading files.

The goal is to choose the right scopes for each feature, avoid over-privileging beyond actual needs, and recognize errors caused by missing token scopes or lack of access to the target conversation.

## 1. Understanding scopes and token types

Slack has two common scope groups:

| Scope group | Principal performing the action | How it is used |
|---|---|---|
| Bot scopes | The Slack app's bot user | Used when the system sends automated notifications or acts under the bot identity |
| User scopes | A user who granted permissions to the app | Used when a feature genuinely needs to act on that user's behalf |

For a Java/Spring alerting system, prefer bot scopes. Bot tokens typically carry the **xoxb-** prefix; user tokens typically carry the **xoxp-** prefix. Prefixes are only identification hints—verify the actual token and principal against real configuration.

Scopes are declared in OAuth & Permissions or the App Manifest, then granted during the OAuth installation flow. Adding a scope to configuration does not mean existing tokens already hold that permission. Whenever scopes change, re-run the installation or reinstall the app and approve the new permissions.

An important rule: **request a scope only when a concrete feature requires it**. For instance, a bot that only sends alerts to a channel does not need permission to read the entire user directory, DM history, or workspace files.

## 2. Sending messages in DMs

### 2.1. Distinguishing opening a DM from sending a message

Sending a message to a DM usually involves two operations:

1. Open or retrieve the direct conversation between the bot and the recipient using **conversations.open**.
2. Send the content to the returned conversation ID using **chat.postMessage**.

These two operations require different scopes:

| Operation | API | Required scope |
|---|---|---|
| Open or resume a 1:1 DM with a member | conversations.open | im:write |
| Post a message into an opened DM | chat.postMessage | chat:write |
| View basic DM metadata | Conversations API, e.g. conversations.info or conversations.list | im:read |
| Read DM message history | conversations.history | im:history |

If the application only needs to send private notifications to a member, it typically needs **im:write** and **chat:write**. Add **im:read** or **im:history** only if the application must inspect conversation metadata or read exchanged messages.

**im:write** allows the app to initiate a DM with a user. It does not automatically grant permission to read message history. Similarly, **im:history** is for reading DM contents and does not replace message-sending permissions.

### 2.2. Opening a DM with a user ID

Use the Slack-provided user ID to open a DM. Never use a display name or email address as a substitute for a user ID in the `users` field.

Example with the Slack Java SDK:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackDirectMessageService {
    private final MethodsClient methods;

    public SlackDirectMessageService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public void sendDirectMessage(String targetUserId, String message)
            throws Exception {

        ConversationsOpenResponse opened = methods.conversationsOpen(request ->
            request.users(targetUserId)
        );

        if (!opened.isOk() || opened.getChannel() == null) {
            throw new IllegalStateException(
                "Cannot open Slack DM: " + opened.getError()
            );
        }

        String dmChannelId = opened.getChannel().getId();

        ChatPostMessageResponse sent = methods.chatPostMessage(request ->
            request.channel(dmChannelId)
                .text(message)
        );

        if (!sent.isOk()) {
            throw new IllegalStateException(
                "Cannot send Slack DM: " + sent.getError()
            );
        }
    }
}
~~~

In this example:

- **targetUserId** is the recipient's user ID.
- **conversations.open** opens or resumes the DM and returns a conversation ID, typically prefixed with **D**.
- **chat.postMessage** posts the message into that conversation ID.
- The bot token must have **im:write** to open the DM and **chat:write** to send the message.

Slack may return an existing DM rather than creating a new one. Therefore, call **conversations.open** to retrieve the right conversation ID instead of constructing or deriving an ID from the user ID.

Do not pass a user ID directly into the `channel` parameter of **chat.postMessage** when the intent is to post into the app's DM. Slack distinguishes the app's DM channel from App Home/Slackbot conversations. Always use the DM channel ID returned by **conversations.open** to target the right destination.

A bot user also cannot arbitrarily post into a private conversation between two other users. Notification flows must send into DMs that the bot belongs to.

### 2.3. Reading DMs and receiving messages from members

If the bot needs to read DM history, add **im:history**. This scope is used by **conversations.history** and flows receiving DM message events such as **message.im**.

If you only need to inspect DM metadata or list DMs accessible to the app, use **im:read**. This scope does not grant permission to read message contents.

| Need | Scope |
|---|---|
| Initiate a 1:1 DM | im:write |
| View DM metadata or list | im:read |
| Read DM history | im:history |
| Receive DM message events | im:history along with subscribing to the message.im event |
| Send content into a DM | chat:write |

When subscribing to the **message.im** event, configure Event Subscriptions and an event-receiving endpoint per Slack's requirements. The scope permits receiving the corresponding data type; it does not create endpoints or subscribe to events on the application's behalf.

Do not request **im:history** just because the bot has a feature to send DMs. If the product only delivers one-way alerts, permission to read members' private conversations is unnecessary.

### 2.4. Group conversations differ from 1:1 DMs

Slack distinguishes 1:1 DMs (**im**) from multi-person direct messages (**mpim**). If business requirements involve opening or reading group DMs, you must evaluate separate scopes such as **mpim:write**, **mpim:read**, and **mpim:history**.

Do not assume **im:write** automatically permits all operations on group conversations. Scope usability also depends on token type and permissions Slack allows for the app. For notification systems, dedicated channels are usually easier to manage for recipients and permissions than group DMs.

## 3. Looking up member information

### 3.1. Looking up by user ID

The **users:read** scope lets the app view workspace member details via APIs such as:

- **users.info**: retrieve a user's profile by user ID.
- **users.list**: retrieve the workspace member list.
- **users.getPresence**: retrieve presence status subject to API permissions and capabilities.

If the system already stores recipients' user IDs, use **users.info** to fetch profiles when needed. If you need to pick recipients from a directory, use **users.list** and handle cursor-based pagination.

Example with the Slack Java SDK:

~~~java
import com.slack.api.methods.response.users.UsersInfoResponse;

public String getSlackDisplayName(
        MethodsClient methods,
        String userId
) throws Exception {

    UsersInfoResponse response = methods.usersInfo(request ->
        request.user(userId)
    );

    if (!response.isOk() || response.getUser() == null) {
        throw new IllegalStateException(
            "Cannot look up Slack user: " + response.getError()
        );
    }

    return response.getUser().getRealName();
}
~~~

Profile fields may be missing or blank depending on how each member configured their profile. Do not assume every user has **real_name**, **display_name**, a phone number, or custom fields populated.

With **users.list**, handle pagination properly. Slack returns **response_metadata.next_cursor**; while the cursor is non-empty, send subsequent requests with that cursor to fetch the next page. Never assume a single response returns all members in a large workspace.

### 3.2. When is users:read.email needed?

**users:read** allows viewing member information, but it is not sufficient to read email addresses in user profiles for modern apps/tokens. If a feature genuinely requires email addresses, also request **users:read.email**.

| Need | Scope |
|---|---|
| Look up name, user ID, and permitted profile fields | users:read |
| Read the email field in users.info or users.list results | users:read and users:read.email |
| Look up a member by email | users:read.email per the users.lookupByEmail API; for OAuth apps, declare users:read as well if reading profiles is needed |

Email addresses are personal data. Collect them only with a clear business purpose, such as mapping internal accounts to Slack members. Do not request email permissions merely to send alerts if the application already has user IDs.

The **users.lookupByEmail** API may be restricted for certain custom bot user types. If the API does not support your active token or principal, handle the error gracefully and rely on a pre-governed user ID mapping workflow rather than assuming every token can look up users by email.

Do not use email addresses as long-term stored identifiers if the system can store user IDs. Email addresses can change; user IDs are better suited for routing notifications within a workspace.

## 4. Uploading files to Slack

### 4.1. Choosing scopes for files

Slack separates file-reading and file-writing permissions:

| Need | Scope |
|---|---|
| Upload files to Slack, update, or delete files | files:write |
| Read file metadata, list files, or download file contents | files:read |

If the application only attaches reports to alerts, it usually needs only **files:write**. Do not add **files:read** unless the application needs to read or download shared files.

**files:write** is the current scope replacing the legacy **files:write:user** and **files:write:bot** scopes in Slack apps.

### 4.2. Using the new upload flow

The **files.upload** API has been deprecated/retired. Do not build new integrations on this endpoint. Slack requires using the asynchronous upload flow consisting of **files.getUploadURLExternal** and **files.completeUploadExternal**.

The flow has three steps:

1. **Request an upload URL**: call **files.getUploadURLExternal** with the filename and byte length. Slack returns **upload_url** and **file_id**.
2. **Upload file contents**: POST binary or multipart data to the provided **upload_url**. This is a file upload endpoint, not a standard Web API call.
3. **Complete and share**: call **files.completeUploadExternal** with **file_id**, file title, and sharing targets if you want the file posted into a channel or DM.

Example upload URL request:

~~~http
POST https://slack.com/api/files.getUploadURLExternal
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/x-www-form-urlencoded

filename=incident-report.csv&length=2048
~~~

A successful response looks like:

~~~json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/...",
  "file_id": "F0123456789"
}
~~~

Next, send the file bytes to the received URL:

~~~http
POST <upload_url>
Content-Type: application/octet-stream

<raw file bytes>
~~~

Slack also accepts multipart form data per the upload format described in the API documentation. Check the HTTP status of the data upload; a successful response at this step does not yet mean the file has been shared in a conversation.

Finally, call the completion API:

~~~http
POST https://slack.com/api/files.completeUploadExternal
Authorization: Bearer <SLACK_BOT_TOKEN>
Content-Type: application/json

{
  "files": [
    {
      "id": "F0123456789",
      "title": "Incident report"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Incident report attached."
}
~~~

**files.completeUploadExternal** finalizes processing and shares the file. If this step is omitted, the file and its metadata will be discarded. The API may be called only once per upload ticket.

### 4.3. Sharing files into a channel, DM, or thread

When finalizing the upload, the application can choose sharing targets:

- **channel_id**: ID of the receiving channel or conversation.
- **channels**: list of destination IDs in the format supported by the API.
- **initial_comment**: message introducing the file.
- **thread_ts**: parent message timestamp if sharing the file as a thread reply.

If you omit **channel_id** and specify no sharing target, the file remains private rather than appearing in a conversation. When sharing into a DM, obtain the DM channel ID from **conversations.open** and use that ID as the target.

When using **thread_ts**, pass the parent message's timestamp, not a reply's timestamp. Also share to only a single channel in requests specifying **thread_ts**.

The bot must have access to the destination conversation. The **files:write** scope allows file operations but does not automatically add the bot to private channels or override workspace sharing policies.

## 5. Combining scopes by real features

Do not add every scope to the app upfront. List the exact actions your service performs and pick the minimal scopes for each action.

| Feature | Scopes to consider | Notes |
|---|---|---|
| Send notifications to channels | chat:write | No need for channel history read permissions if only sending |
| Open 1:1 DM and send message | im:write, chat:write | Use conversations.open, then chat.postMessage |
| View DM metadata or list | im:read | Does not grant message content read access |
| Read DM history or receive DM message events | im:history | Add only when business logic needs to read |
| Open group DM | mpim:write | Verify support per token type |
| View group DM metadata | mpim:read | Needed only if looking up group conversations |
| Read group DM history | mpim:history | Permission to read group conversation content |
| Look up member profile | users:read | Use users.info or users.list |
| Look up member email | users:read, users:read.email | Request only if business logic needs email |
| Upload or manage files | files:write | Use external upload flow |
| Read metadata or download files | files:read | Unnecessary if only uploading |

Example manifest for a bot that sends channel notifications, opens 1:1 DMs, looks up profiles, and uploads files:

~~~yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - im:write
      - users:read
      - files:write
~~~

If the application also needs emails, declare **users:read.email**. If it needs to read DM history, declare **im:history**. If it needs to list or read DM metadata, declare **im:read**.

The manifest only describes requested scopes. After editing it, reinstall the app and verify the installer approved the permissions. Never put real tokens or webhook URLs into the manifest.

## 6. Handling scope- and permission-related errors

The Slack API typically returns an **ok** field and an **error** code. The application must inspect each request's result instead of relying solely on HTTP status codes.

| Error or symptom | Possible cause | How to handle |
|---|---|---|
| missing_scope | Token has not been granted the scope required by the API | Check corresponding scopes, reinstall the app, and update the token |
| not_in_channel | Bot has not joined the target channel | Invite the bot to the channel or verify the target ID |
| channel_not_found when opening DM | Invalid user ID, wrong workspace, or app cannot open a DM with that person | Verify user ID, workspace, and access rights |
| users_not_found or user_not_found | User ID/email does not exist or member is deactivated | Re-check the user directory and handle inactive members |
| No email field in profile | Missing users:read.email or workspace policy hides the field | Check scopes and data policies |
| file_uploads_disabled | Workspace disabled file uploads | Verify workspace policy with administrators |
| file_type_not_allowed | File type blocked by workspace policy | Use an allowed file type or adjust policy |
| file_upload_size_restricted | File exceeds allowed size limit | Reduce size or split content |
| not_in_channel when sharing file | Bot lacks access to the conversation | Invite the bot to the channel or select the right DM/channel |
| ratelimited | API is rate-limited | Read the Retry-After header and schedule an appropriate retry |

A **missing_scope** error typically means the active token has not been granted the required scope. Editing the manifest or adding the scope in the Dashboard alone is insufficient if the app has not been reinstalled to pick up the permissions. After reinstalling, update the secret token in your Java/Spring environment if a new token was issued.

Access errors are not always scope errors. A bot may hold **chat:write** or **files:write** and still fail to operate in a private channel if it has not been added to it. Distinguish OAuth permissions from membership permissions and workspace policies.

## 7. Data governance and security

The scopes covered in this lesson can grant the app access to private data such as DM contents, member emails, and files. Therefore, beyond minimal scopes, constrain how the application handles data:

- Never write bot tokens, user tokens, or upload URLs into logs.
- Never persist full DM history if the business requirement is only sending a notification.
- Store only the user IDs and profile fields genuinely required for routing.
- Never store emails unless there is an explicit business requirement.
- Never automatically download or share files outside explicitly defined conversations.
- Restrict secret read access strictly to services that call Slack.
- Isolate bot tokens and channel configuration per workspace/environment.
- When an app is revoked or credentials are rotated, update secrets and re-verify delivery jobs.

For report files, share them only to explicitly selected channels or DMs. Avoid uncontrolled dynamic channel lists because files may contain logs, customer information, or sensitive operational data.

## 8. Pre-deployment testing checklist

Before releasing the integration to production, test each scope group using a test workspace and test channels:

1. Call **conversations.open** with a bot token to open a DM with a valid user ID.
2. Use the returned DM channel ID to send a message via **chat.postMessage**.
3. Verify the bot posts into the app's DM rather than a private conversation between two users.
4. Call **users.info** with a valid user ID and verify only required fields are read.
5. If emails are required, verify the app was granted both **users:read** and **users:read.email**.
6. Upload a file via **files.getUploadURLExternal**, POST bytes to the upload URL, and call **files.completeUploadExternal**.
7. Confirm the file appears in the intended channel, DM, or thread.
8. Test a request missing a scope to confirm logs record **missing_scope** without exposing the token.
9. Verify the app does not request **im:history**, **files:read**, or email permissions when features do not use them.
10. Verify the app works properly after reinstallation with the final scope set.

Once these checks pass, the Java/Spring service can open DMs, route private notifications, look up recipients, and attach reports strictly within granted permissions. Separating send permissions, conversation read permissions, profile lookup permissions, and file management permissions keeps the bot's workspace access tightly controlled.

## 9. Official references

- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [conversations.open](https://docs.slack.dev/reference/methods/conversations.open/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [users.info](https://docs.slack.dev/reference/methods/users.info/)
- [users.list](https://docs.slack.dev/reference/methods/users.list/)
- [users.lookupByEmail](https://docs.slack.dev/reference/methods/users.lookupByEmail/)
- [files.getUploadURLExternal](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [files.completeUploadExternal](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Working with files](https://docs.slack.dev/messaging/working-with-files/)
