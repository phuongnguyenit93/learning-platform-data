# Subscribing, Muting Notifications, Quiet Hours, and Per-Event-Type Preferences

A useful Slack notification system lets recipients decide what kinds of information they want, where to receive it, and when. If every event goes to everyone, channels quickly become noisy; if users only have an all-or-nothing toggle, they risk missing critical alerts. A preference center should support per-event-type subscriptions, granular muting, timezone-aware quiet hours, and delivery modes such as immediate or digest.

This lesson belongs to the **Content Design** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module covers building a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit—including routing to channels or threads, token protection, rate limiting, retries, delivery failures, and testing. The focus here is designing subscription and notification preference management so users control what they receive while the system still guarantees mandatory alerts required by operational policy.

After this lesson, you will be able to:

- Design subscribe, unsubscribe, and global mute flows from the application.
- Organize preferences by event type, priority, and destination.
- Design quiet hours supporting time zones, days of week, and overnight spans.
- Distinguish application-managed quiet hours from Slack Do Not Disturb.
- Evaluate recipient policy at both creation and dispatch time.
- Persist preferences durably, handle concurrent updates, and avoid unintended sends.
- Integrate Slack slash commands, Block Kit, and modals into Spring Boot.
- Test unsubscribes, DST, digests, urgent overrides, and privacy.

## 1. What Problems Does a Preference Center Solve?

A support system emits many event types: new tickets, assigned tickets, status updates, security alerts, production incidents, completed deployments, and daily summaries. These events do not carry equal urgency and do not belong to the same audience.

If everyone receives everything, a support agent could receive hundreds of unrelated messages. If users mute the entire bot due to noise, truly actionable alerts get missed too.

A preference center helps users answer concrete questions:

- Which event types do I want to receive?
- Do I want them immediately or in a digest?
- Do I want them via DM or in a subscribed channel?
- During which hours should the app hold non-urgent notifications?
- Can I mute one notification type while still receiving security alerts or severe incidents?
- How can I review and restore settings I changed?

Options must have unambiguous meanings. A **Mute notifications** button could mean muting one event type, muting one destination, or pausing all notifications from the app. Never reuse the same label for different scopes.

## 2. Distinguishing Event Subscriptions from Slack Notification Settings

The application should manage its own event subscriptions in its database. Slack does not inherently know that a member wants `ticket_assigned` but not `deployment_completed`; that is application policy.

Distinguish three layers:

| Layer | Scope | Who manages it |
|---|---|---|
| Application subscriptions | Event types and delivery routes from the app's bot | Users or admins per application policy |
| Application quiet hours | Windows when the app holds non-urgent notifications | Users, within policy-defined constraints |
| Slack Do Not Disturb (DND) | DND state of the Slack account | Users inside Slack; app integrates only with explicit permission and user action |

For instance, a user can mute `deployment_completed` in the bot's preference center while still receiving other Slack notifications. Conversely, a user might enable Slack DND while still subscribed to `security_incident`; whether Slack pops up a notification depends on their account's DND settings, whereas the app still decides whether to post the message to the conversation.

Never label a “Bot quiet hours” toggle as if it modifies Slack DND. If the app stores only its own quiet schedule, it controls only when the bot sends messages. Changing native DND requires integrating the Slack DND API with appropriate permissions.

## 3. Defining an Event Catalog

Do not ask users to subscribe by internal class names or raw event names. Build a catalog with clear names, short descriptions, and importance levels. Sample catalog:

| Event type | User-facing description | Default importance | Mutable? |
|---|---|---|---|
| `ticket_assigned` | Ticket assigned to you | Normal | Yes |
| `ticket_status_changed` | Ticket you follow changed status | Normal | Yes |
| `ticket_created_in_queue` | New ticket arrived in your team's queue | Normal | Yes |
| `deployment_completed` | Deployment finished | Informational | Yes |
| `service_degraded` | Service began degrading | High | Per policy |
| `security_incident` | Security incident requires handling | Critical | May be mandatory by policy |
| `daily_digest` | Daily activity summary | Digest | Yes |

Each event type needs:

- A stable code that does not change when display copy is edited.
- Name and short description for the preference center.
- Category group such as `tickets`, `operations`, or `security`.
- Default importance and override policy.
- Supported delivery channels, e.g., DM or team channel.
- Digest aggregation rules and maximum hold age if deferred.

Do not create a separate event type for every ticket or service. `ticket_assigned` is the event type; `SUP-2041` and `payment-api` are payload attributes of an instance. A stable catalog keeps options understandable and preserves subscriptions across releases.

## 4. Scoping Each Preference Control

Each control should affect only the scope the user expects. Levels can include:

1. **By event type:** enable or mute `ticket_status_changed`.
2. **By category:** mute all ticket notifications while keeping security alerts.
3. **By destination:** stop DM sends while continuing subscribed team channel posts.
4. **By schedule:** hold non-urgent notifications during quiet hours.
5. **By delivery mode:** immediate, digest, or muted.

When multiple levels coexist, define explicit precedence. Example:

| Order | Rule | Example |
|---:|---|---|
| 1 | Mandatory organizational policy | Security incidents must reach on-call |
| 2 | User's global pause if policy allows | User pauses all personal optional notifications |
| 3 | Per-event-type override | Mute `deployment_completed` |
| 4 | Per-category override | Mute `tickets` when no event-level override exists |
| 5 | Default value | New event types default to digest or muted |

This order is illustrative; organizations must define actual policy and explain it in the UI. If a mandatory event type cannot be muted, display that clearly next to the option. Never render a toggle as interactive if the backend will silently ignore it.

A “Mute all” option must not disable mandatory alerts the user is obligated to receive. Better phrasing is **Pause personal non-urgent notifications**, while showing active exceptions. If policy permits full muting, confirm scope clearly and provide an easy way to re-enable.

## 5. Choosing Sensible Defaults

Defaults shape experience before users ever open the preference center. Turning everything on causes immediate overload; turning everything off leaves users wondering if the bot works.

Reference default configuration:

| Group | Default | Rationale |
|---|---|---|
| Directly assigned ticket | Enabled, immediate | Recipient needs to act |
| Ticket status changed | Digest, or only when watching | Avoids repetitive messages |
| New ticket in queue | Role-based or digest | Not everyone triages every queue |
| Deployment completed | Muted or digest | Usually needs no immediate response |
| Service degraded | Enabled for on-call | Requires assigned response |
| Security incident | Per mandatory policy | Should not depend on opt-in if role requires receipt |

Never auto-subscribe someone to every channel or DM simply because they installed the app. Base subscriptions on role, owning team, or explicit opt-in. When role-based auto-subscriptions exist, explain the source and how users can review them.

When introducing a new event type, avoid enabling it by default for everyone without assessing noise impact. Use role-scoped defaults, or default to `INHERIT` and surface the option in the preference center. Use modes `INHERIT`, `IMMEDIATE`, `DIGEST`, and `MUTED` instead of a single boolean when supporting inheritance and multiple delivery styles.

## 6. Subscription Data Model

Subscriptions should be keyed by workspace and Slack user ID. Display names, emails, or usernames can change; Slack user IDs are stable for routing. If someone belongs to multiple workspaces, each installation may have separate policies and tokens.

Sample preference table:

```sql
CREATE TABLE notification_preference (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    delivery_mode       VARCHAR(16) NOT NULL DEFAULT 'INHERIT',
    destination_mode    VARCHAR(16) NOT NULL DEFAULT 'DEFAULT',
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by          VARCHAR(32),
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_notification_preference
        UNIQUE (workspace_id, slack_user_id, event_type),
    CONSTRAINT ck_delivery_mode
        CHECK (delivery_mode IN ('INHERIT', 'IMMEDIATE', 'DIGEST', 'MUTED')),
    CONSTRAINT ck_destination_mode
        CHECK (destination_mode IN ('DEFAULT', 'DM', 'CHANNEL'))
);
```

`delivery_mode` captures all states, avoiding a redundant `enabled` boolean column. Use `MUTED` when explicitly muted, `INHERIT` when reset to defaults, `IMMEDIATE` for real-time delivery, and `DIGEST` for batched delivery. This distinguishes an explicit mute from never having customized the setting.

Java model example:

```java
public enum DeliveryMode {
    INHERIT,
    IMMEDIATE,
    DIGEST,
    MUTED
}

public enum DestinationMode {
    DEFAULT,
    DM,
    CHANNEL
}

public record NotificationPreference(
        String workspaceId,
        String slackUserId,
        String eventType,
        DeliveryMode deliveryMode,
        DestinationMode destinationMode,
        long version) {
}
```

Do not use `channel_name` as a preference primary key. If a user selects a specific channel, store the conversation ID and re-verify membership/permissions before sending. If destinations inherit from groups or org defaults, store route keys and resolve real IDs at dispatch time.

If the product includes a pause-all-optional-notifications toggle, store it separately instead of writing rows for every event type:

```sql
CREATE TABLE notification_user_settings (
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    paused_until        TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by          VARCHAR(32),
    version             BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id, slack_user_id)
);
```

`paused_until` holds the UTC expiration timestamp; `NULL` means not paused. When evaluating an event, check mandatory org policies first. If non-mandatory and `paused_until` is still in the future, return `SUPPRESSED`. Do not overload this column for recurring weekly quiet schedules.

## 7. Quiet Hours Model

Quiet hours define windows during which the app holds non-urgent notifications for a user. Users need to configure:

- Enabling or disabling quiet hours.
- Start and end times.
- Applicable days of week.
- IANA time zone, e.g., `Asia/Ho_Chi_Minh` or `Europe/London`.
- Behavior during quiet windows: batch into digest, defer until quiet ends, or drop per event type.

For example, a user sets quiet hours from 22:00 to 07:00 `Asia/Ho_Chi_Minh`, Monday through Friday. A routine ticket alert arriving at 23:15 goes into next morning's digest; a critical production outage follows published on-call policy.

Suggested schema:

```sql
CREATE TABLE notification_quiet_hours (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    enabled             BOOLEAN NOT NULL DEFAULT false,
    start_local_time    TIME NOT NULL,
    end_local_time      TIME NOT NULL,
    timezone_id         VARCHAR(64) NOT NULL,
    days_of_week        SMALLINT[] NOT NULL,
    quiet_action        VARCHAR(16) NOT NULL DEFAULT 'DIGEST',
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_notification_quiet_hours
        UNIQUE (workspace_id, slack_user_id),
    CONSTRAINT ck_quiet_action
        CHECK (quiet_action IN ('DIGEST', 'DEFER', 'DROP'))
);
```

`days_of_week` needs a clear convention such as ISO-8601: Monday = 1 through Sunday = 7. If multiple quiet windows per day are needed, replace the unique constraint with a child schedule table enforcing non-overlapping intervals.

Store the IANA timezone ID rather than only a UTC offset like `+07:00`. Offsets cannot model seasonal daylight saving transitions. While `Asia/Ho_Chi_Minh` does not observe DST today, users can change locations or schedules, so IANA zone IDs remain the right choice.

## 8. Computing Overnight Quiet Hours and DST

A quiet window can start on one day and end the next day. For instance, 22:00–07:00 must be interpreted as:

- From 22:00 to 23:59:59 on the start day.
- From 00:00 until before 07:00 on the following day.

Do not simply test whether `now.toLocalTime()` lies between start and end, because that fails across midnight. You must check the interval's start day. If current local time is before the morning end time, the quiet window may have started the previous day.

Java `ZoneId` and `ZonedDateTime` handle time zones and DST. Never add a fixed 24 hours to find “tomorrow” in DST-observing zones; local days can last 23 or 25 hours.

Example function checking an overnight span:

```java
import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.ZonedDateTime;
import java.util.Set;

public record QuietSchedule(
        LocalTime start,
        LocalTime end,
        Set<DayOfWeek> startDays) {
}

public final class QuietHoursEvaluator {
    private QuietHoursEvaluator() {}

    public static boolean isQuietNow(
            ZonedDateTime now,
            QuietSchedule schedule) {

        LocalTime time = now.toLocalTime();
        DayOfWeek today = now.getDayOfWeek();

        if (schedule.start().equals(schedule.end())) {
            // Convention: start == end means no quiet hours interval.
            return false;
        }

        if (schedule.start().isBefore(schedule.end())) {
            return schedule.startDays().contains(today)
                    && !time.isBefore(schedule.start())
                    && time.isBefore(schedule.end());
        }

        // Overnight interval: e.g., 22:00 -> 07:00.
        if (!time.isBefore(schedule.start())) {
            return schedule.startDays().contains(today);
        }

        if (time.isBefore(schedule.end())) {
            DayOfWeek previousDay = today.minus(1);
            return schedule.startDays().contains(previousDay);
        }

        return false;
    }
}
```

The code uses `startDays` to denote the day an interval begins. For a Monday–Friday 22:00–07:00 schedule, the window starting at 22:00 Friday continues until 07:00 Saturday, even though Saturday is not in `startDays`.

When DST starts, some local times do not exist (spring-forward gap); when DST ends, some local times occur twice (fall-back overlap). Let `ZoneRules`/`ZonedDateTime` resolve local-to-instant mapping and define explicit rules for nonexistent or ambiguous times. Practically, compute the next allowed window in the user's time zone, convert to a UTC instant for `next_allowed_at`, and recompute whenever schedules or zones change.

Never precompute a single fixed UTC offset for the entire year. When users change time zones, recompute digest schedules and `next_allowed_at` from the updated local schedule.

## 9. Handling Events During Quiet Hours

Quiet hours do not necessarily mean dropping events. Support at least three actions:

| Action | Meaning | Suitable for |
|---|---|---|
| `DIGEST` | Hold event and include in next digest summary | Ticket updates, deployment completions, non-urgent info |
| `DEFER` | Hold event and send individually after quiet hours end | Work items recipients must see individually, just not overnight |
| `DROP` | Do not send to this user | Optional events the user muted or opted out of during quiet time |

Never use `DROP` merely because an event happened during quiet hours if the user expects a digest. `DROP` discards delivery for that user entirely; if auditing is needed, log the suppression decision without retaining unnecessary sensitive payloads.

Critical events require dedicated policy. For instance, `security_incident` may bypass quiet hours for active on-call responders while non-on-call watchers get a digest. Exceptions must rely on verified roles or active on-call schedules, not a generic “allow urgent” user checkbox.

If an event is deferred, enforce a maximum age. A `service_degraded` alert that already recovered before morning may no longer be helpful as a standalone alert. Instead, the digest should record start time, end time, and final state rather than sending a stale alert as if an outage were still active.

## 10. Distinguishing App Quiet Hours from the Slack DND API

Slack provides APIs for account-level Do Not Disturb, which serve a separate purpose from application subscriptions:

| API | Scope | Purpose |
|---|---|---|
| `dnd.info` | `dnd:read` on bot or user token | Read a user's DND status; specifies user and team as required |
| `dnd.setSnooze` | `dnd:write` on user token | Enable or adjust DND snooze duration for the authenticated user |

`dnd.setSnooze` takes `num_minutes` from the current time. It manages Slack account snooze, not recurring weekly schedules or per-event-type preferences. It requires a user token with `dnd:write`; bots must not arbitrarily alter a member's Slack DND.

`dnd.info` uses `dnd:read`; snooze fields appear only when the queried user matches the token's user. Do not assume a bot can read every member's snooze status as a substitute for an application preference center.

If integrating native DND, expose an explicit user-initiated action such as **Snooze Slack DND for 60 minutes**, clarifying that it alters their Slack settings and requires appropriate OAuth user scopes. Never toggle native DND automatically when users configure bot quiet hours. If users simply want to stop one event type, save `MUTED` for that event type in the application database.

## 11. Preference UI Inside Slack

Users can manage preferences via slash commands, shortcuts, the App Home tab, or interactive message buttons. A straightforward flow:

```text
/notifications
  -> open preference center
  -> browse categories
  -> toggle event types
  -> choose immediate or digest
  -> configure quiet hours and time zone
  -> Save
```

A Block Kit modal can display categories and current states. Content sketch:

```text
Your Notifications

Tickets
  [x] Tickets assigned to me
  [ ] All ticket status changes
  [x] New tickets in my queue

Operations
  [x] Service degraded
  [ ] Deployment completed

Quiet Hours
  [x] Enabled
  From 22:00 to 07:00
  Time zone: Asia/Ho_Chi_Minh
  During quiet hours: Batch into digest

                 [Save Preferences]
```

This is a layout sketch; in real Block Kit, use input elements such as checkbox groups, radio buttons, time pickers, or select menus. Modals should reflect current persisted state so users see what they are changing. Enable saving only when inputs are valid or modified.

When users submit preferences from buttons or modals, Slack sends an interaction payload to your Request URL. The backend must verify Slack's request signature, validate `team_id` and `user.id`, and acknowledge with HTTP 200 within 3 seconds. Database writes should be fast; offload longer work to a queue after acknowledging. Never trust interaction payloads prior to signature verification.

After saving, return confirmation directly to the user. Response URLs or ephemeral messages work where interaction context supports them, though ephemeral messages are not guaranteed to persist across sessions and are not the preference record. Canonical state must live in the database so reopening the modal displays saved choices.

## 12. Handling Unsubscribes and Preference Updates

Unsubscribing must be as easy as subscribing. Users should be able to:

- Mute an event type directly from a message via a **Mute this notification type** button.
- Open the preference center to inspect enabled types.
- Run a slash command such as `/notifications mute ticket_status_changed`.
- Pause non-urgent notifications temporarily.
- Reset to defaults rather than re-enabling items manually.

When a user clicks mute on a message, the payload needs enough event type and context to identify the subscription. The backend still verifies user and workspace from the interaction payload; never trust button `value` as authorization. After updating, confirm the exact scope: “Muted Ticket status changed notifications for you in this workspace”.

Do not post a public channel message announcing that a user unsubscribed if doing so exposes personal preferences. Use private confirmation, such as an ephemeral interaction response or an App Home view. If a user mutes from inside a DM, confirmation can go to that same DM per app policy.

When preferences change, increment `version` or emit an audit event so active workers observe the latest choice. Queued deliveries should be re-evaluated at dispatch time. If a user unsubscribes after an event was queued but before a worker sends it, the worker checks current preferences and transitions the delivery to `SUPPRESSED` or `MUTED` per policy—preventing late messages after opting out.

For messages already sent before unsubscribing, muting does not delete past messages or revoke already-displayed Slack notifications. The UI should clarify that changes apply to events sent after the update.

## 13. Handling Subscriptions in the Java/Spring Layer

Decouple preference storage from message rendering. A service can return policy-evaluated delivery decisions:

```java
public enum NotificationDecision {
    SEND_NOW,
    ADD_TO_DIGEST,
    DEFER,
    SUPPRESSED
}

public record RecipientContext(
        String workspaceId,
        String slackUserId,
        String eventType,
        String destinationKey,
        String timezoneId) {
}

public record PreferenceDecision(
        NotificationDecision decision,
        String reason,
        long preferenceVersion) {
}
```

Policy evaluation service:

```java
import java.time.Clock;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import org.springframework.stereotype.Service;

@Service
public class NotificationPreferenceService {
    private final PreferenceRepository preferences;
    private final QuietHoursRepository quietHours;
    private final UserNotificationSettingsRepository userSettings;
    private final EventPolicyRegistry policies;
    private final Clock clock;

    public NotificationPreferenceService(
            PreferenceRepository preferences,
            QuietHoursRepository quietHours,
            UserNotificationSettingsRepository userSettings,
            EventPolicyRegistry policies,
            Clock clock) {
        this.preferences = preferences;
        this.quietHours = quietHours;
        this.userSettings = userSettings;
        this.policies = policies;
        this.clock = clock;
    }

    public PreferenceDecision evaluate(RecipientContext recipient) {
        EventPolicy policy = policies.require(recipient.eventType());

        if (!policy.isRecipientEligible(recipient)) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "recipient_not_eligible", 0);
        }

        boolean requiredDelivery = policy.requiresDelivery();
        if (!requiredDelivery && userSettings.find(
                recipient.workspaceId(), recipient.slackUserId())
                .map(settings -> settings.pausedUntil() != null
                        && settings.pausedUntil().isAfter(clock.instant()))
                .orElse(false)) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "user_paused_optional_notifications", 0);
        }

        NotificationPreference preference = preferences.find(
                recipient.workspaceId(),
                recipient.slackUserId(),
                recipient.eventType()).orElse(null);

        long version = preference == null ? 0 : preference.version();
        DeliveryMode selectedMode = preference == null
                ? DeliveryMode.INHERIT : preference.deliveryMode();
        DeliveryMode mode = requiredDelivery
                ? DeliveryMode.IMMEDIATE
                : (selectedMode == DeliveryMode.INHERIT
                        ? policy.defaultMode() : selectedMode);

        if (mode == DeliveryMode.MUTED) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "user_muted_event_type", version);
        }

        if (mode == DeliveryMode.DIGEST) {
            return new PreferenceDecision(
                    NotificationDecision.ADD_TO_DIGEST,
                    "user_selected_digest", version);
        }

        QuietHoursSchedule schedule = quietHours.find(
                recipient.workspaceId(), recipient.slackUserId()).orElse(null);

        if (schedule != null && schedule.enabled()
                && !policy.bypassQuietHours()) {
            ZoneId zone = ZoneId.of(schedule.timezoneId());
            ZonedDateTime now = clock.instant().atZone(zone);
            if (QuietHoursEvaluator.isQuietNow(now, schedule.toEvaluatorSchedule())) {
                return switch (schedule.quietAction()) {
                    case DIGEST -> new PreferenceDecision(
                            NotificationDecision.ADD_TO_DIGEST,
                            "quiet_hours_digest", version);
                    case DEFER -> new PreferenceDecision(
                            NotificationDecision.DEFER,
                            "quiet_hours_defer", version);
                    case DROP -> requiredDelivery
                            ? new PreferenceDecision(
                                    NotificationDecision.DEFER,
                                    "required_delivery_deferred", version)
                            : new PreferenceDecision(
                                    NotificationDecision.SUPPRESSED,
                                    "quiet_hours_drop", version);
                };
            }
        }

        return new PreferenceDecision(
                NotificationDecision.SEND_NOW,
                "preference_allows_delivery", version);
    }
}
```

Interfaces like `PreferenceRepository`, `QuietHoursRepository`, `UserNotificationSettingsRepository`, `EventPolicyRegistry`, and `EventPolicy` belong to this illustrative application. `EventPolicy.defaultMode()` must return a resolved mode such as `IMMEDIATE`, `DIGEST`, or `MUTED`, never `INHERIT`. Production implementations must define full precedence among org policy, role, event type, user preference, and quiet hours. The snippet highlights returning an explicit decision without calling Slack directly or holding database transactions open during network I/O.

When mode is `INHERIT`, the service uses `EventPolicy` defaults. When `IMMEDIATE`, it proceeds to quiet hours evaluation. When `DIGEST`, it queues for digest delivery. When `MUTED`, it suppresses optional events. `requiresDelivery()` flags events the recipient must receive, overriding mute/digest selections; during quiet hours, policy may defer them until quiet hours end rather than dropping them. `bypassQuietHours()` is for alerts that must send even during quiet hours. Both policies must be configured consistently and displayed clearly in the preference center.

## 14. Handling Queued Events and Digests

Subscriptions can change between event emission and worker dispatch. Store `event_id`, event type, recipient ID, and creation time on delivery jobs; before dispatching, workers re-read current preferences or verify `preferenceVersion` has not changed.

A digest job can group events by:

- Workspace and Slack user ID.
- Category or event type.
- Digest schedule window, e.g., every morning at 08:00.
- Recipient time zone.
- Maximum item count and maximum hold age.

Do not batch sensitive or urgent-action events into digests merely to lower message count. Digests should summarize current status, drop closed or superseded items, and cap item counts for quick scanning.

Example digest content:

```text
Support Summary — 08:00, Asia/Ho_Chi_Minh

• 3 new tickets in your queue
• 2 tickets assigned directly to you
• 1 ticket moved to Waiting for customer

Open dashboard for details.
```

If a user mutes an event type while items wait in a digest, exclude that type from the next digest. If a ticket has already been closed, the digest should not send a stale “ticket pending action” warning. Keep snapshots for historical records, yet check current state when digest copy depends on live status.

## 15. Preventing Spam and Ensuring User Control

A preference center alone does not solve all noise issues. Combine it with content and delivery policies:

- Coalesce consecutive updates on the same ticket within a short window.
- Send only on meaningful state transitions, not on minor field edits.
- Use threads for follow-up updates once a root incident message exists.
- Use digests for summary data and non-urgent events.
- Enforce cooldowns per event key to avoid alert loops.
- Allow muting an event type directly from messages while confirming exact scope.
- Include a preference center link in bot footers or context blocks so users can always find it.
- Do not repeatedly prompt users to re-subscribe after they opt out.

A “Mute this notification” button should clarify whether it mutes the event type, a single source object, or a delivery route. For example, muting `INC-2026-0042` mutes only that incident; muting `service_degraded` affects all incidents of that type. Give those two actions distinct labels.

## 16. Privacy and Preference Auditing

Preferences belong to an individual user and can reveal roles, working hours, or reading habits. Store only necessary data:

- Workspace ID and Slack user ID.
- Event type and delivery mode.
- Quiet hours time zone, time span, and days.
- Destination mode or conversation ID when user-selected.
- Update timestamp, version, and change source.

Do not store email or display name when Slack user ID and workspace ID suffice for routing. In audit logs, record who changed what and when; avoid logging entire interaction payloads or response URLs. `response_url` grants message-reply capability, is not preference data, and should not be persisted long term.

When admins enforce mandatory policies, record the policy source and display it clearly in the preference center. Never silently override user choices without explanation. If data deletion rules apply, support deleting or anonymizing preferences per retention and audit policies.

## 17. Testing Subscriptions, Quiet Hours, and Schedule Changes

Testing must cover user flows and tricky time edge cases.

| Case | Expected outcome |
|---|---|
| User subscribes to `ticket_assigned` | Persist `IMMEDIATE` or chosen mode for workspace/user/event type |
| User mutes `deployment_completed` | Only that event type becomes `MUTED` |
| User resets to defaults | Delete override or set `INHERIT` |
| User pauses all optional notifications | Non-mandatory event types suppressed per policy |
| Mandatory event occurs | Handled per published policy, not lost to optional mute |
| Quiet hours 22:00–07:00 | 23:00 and 06:00 are quiet; 07:00 is not quiet |
| Schedule Monday–Friday | Quiet window starting Friday evening continues into Saturday morning |
| User changes time zone | Recompute `next_allowed_at` under new time zone |
| DST creates nonexistent local hour | Apply defined `ZoneRules` policy without crashing |
| DST creates repeated local hour | Emit only one digest per instant/idempotency key |
| Unsubscribe while event is queued | Worker checks latest preference and suppresses before dispatch |
| Concurrent double-click on Save | Optimistic locking/version prevents silent overwrites |
| Interaction payload invalid signature | Rejected without modifying preferences |
| Handler exceeds 3 seconds | ACK immediately and offload heavy work to queue |
| Digest contains superseded event | Drop or update according to current state |

Inject an abstract `Clock` in unit tests to verify quiet hours without depending on system time. Test against real DST time zone databases, not only `Asia/Ho_Chi_Minh`. Slack integration tests should use a sandbox workspace to verify modals, buttons, and slash commands; unit tests must still cover policy logic and persistence.

## 18. Complete End-to-End Flow Example

A support engineer runs `/notifications`. The app opens a modal showing the current catalog. The user enables `ticket_assigned`, chooses digest for `ticket_status_changed`, mutes `deployment_completed`, and sets quiet hours 22:00–07:00 `Asia/Ho_Chi_Minh`.

The backend receives `view_submission`, verifies the Slack signature, validates workspace and user IDs, validates time range and time zone, and saves preferences in a short transaction. The app acknowledges the interaction within Slack's timeout and sends a private confirmation. The database saves the subscriptions; `dnd.setSnooze` is not called because the user changed only the bot's schedule.

When a ticket is assigned directly, notification policy returns `SEND_NOW` and the worker sends to the DM or selected route. When a ticket changes status at 23:30, policy returns `ADD_TO_DIGEST`; the event is queued for next morning's summary. When a deployment finishes, the event is suppressed because the user muted that type. If a critical security incident occurs, org policy mandates delivery to on-call; the preference center visibly displays this exception.

If the user mutes `ticket_assigned` after a delivery entered the queue but before the worker dispatched it, the worker reads the updated preference and suppresses the delivery. Messages sent prior to the change stay in Slack; unsubscribing governs only subsequent deliveries. Users can reopen the preference center anytime to inspect saved states and reset defaults.

## References

- [Slack: Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack: `dnd.info`](https://docs.slack.dev/reference/methods/dnd.info/)
- [Slack: `dnd.setSnooze`](https://docs.slack.dev/reference/methods/dnd.setSnooze/)
- [Slack: `chat.postEphemeral`](https://docs.slack.dev/reference/methods/chat.postEphemeral/)
- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Java: `ZoneId`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html)
- [Java: `ZonedDateTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZonedDateTime.html)

## Conclusion

A preference center should allow users to subscribe to or mute individual event types, choose immediate delivery or digests, and configure quiet hours with time zones and days of the week. Application subscriptions and quiet hours must live in the database and be evaluated at dispatch time; they do not automatically alter Slack DND. If integrating native DND, invoke it only on explicit user action with proper user scopes. Handling precedence, time zones, DST, unsubscribes, and queued events properly enables the bot to deliver the right information at the right time while respecting recipient choices.
