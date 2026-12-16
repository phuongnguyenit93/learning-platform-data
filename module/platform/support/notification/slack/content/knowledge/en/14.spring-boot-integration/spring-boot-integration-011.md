# Bolt Adapters and Servlet Compatibility When Adding Interactivity

When a Java/Spring application only sends Slack notifications, the Slack API Client with `MethodsClient` or an Incoming Webhook is usually sufficient. When it needs to receive slash commands, Events API events, Block Kit buttons, select menus, shortcuts, or modals, the application must accept incoming requests from Slack and dispatch them to handlers. **Bolt for Java** provides the interactivity handling layer; the **Servlet adapter** bridges Bolt with the HTTP Servlet container that Spring Boot MVC runs on.

A common integration pitfall is the difference between two Servlet ecosystems: Spring Boot 2 uses `javax.servlet`, whereas Spring Boot 3 uses `jakarta.servlet`. The Slack Java SDK provides separate artifacts for each namespace. Choosing the wrong adapter or mixing namespaces typically leads to compilation errors, `ClassNotFoundException`, `NoClassDefFoundError`, or servlet initialization failures at runtime.

## 1. When Do You Need Bolt vs. Only the Slack API Client?

Two parts of the Slack Java SDK address two different needs:

| Component | Role | Use when |
|---|---|---|
| Slack API Client (`slack-api-client`) | Calls the Slack Web API from the application, e.g., `chat.postMessage`, `files.completeUploadExternal` | The application proactively sends notifications or performs operations against Slack |
| Bolt for Java (`bolt`) | Defines listeners and middleware to process incoming requests/events from Slack | The application receives slash commands, events, actions, shortcuts, option requests, or modal submissions |
| Bolt Servlet adapter (`bolt-servlet` or `bolt-jakarta-servlet`) | Receives HTTP requests in a Servlet container and passes them to a Bolt `App` | The application runs on Spring Boot MVC/Tomcat or a compatible Servlet container |

You do not need Bolt just to send Incoming Webhooks or call `chat.postMessage`. Add Bolt when you need to handle interactivity or incoming events. An application can use both Bolt and the Slack API Client: Bolt receives commands, while `ctx.client()` or `MethodsClient` performs follow-up Slack operations.

## 2. How Bolt `App` and the Servlet Adapter Work Together

`App` is where business listeners are registered. The Servlet adapter exposes an HTTP endpoint for Slack to post payloads to the application. `SlackAppServlet` receives requests, passes them through Bolt middleware, matches the right handler, and returns the response.

```mermaid
flowchart LR
    S[Slack Platform] -->|HTTPS POST| P[Spring Boot Servlet container]
    P --> R[SlackAppServlet]
    R --> M[Bolt middleware]
    M --> A[Bolt App listeners]
    A --> B[Spring service / business logic]
    A --> C[Slack Web API via Bolt Context]
    C --> S
```

For example, a user runs the `/support-status` slash command. Slack sends a request to the application's endpoint. The Servlet adapter forwards the payload to Bolt; Bolt verifies the request, finds the `app.command(...)` listener, and the listener replies with `ctx.ack(...)`. If the listener needs data from internal systems, it can invoke a Spring service injected into the bean that creates the Bolt `App`.

`SlackAppServlet` does not replace Spring MVC controllers across the whole application. It only handles the mapped Slack route. Other REST APIs can continue running via `@RestController`.

## 3. Choosing the Right Adapter for Your Servlet Namespace

This is the most important requirement when integrating with Spring Boot.

| Platform | Servlet namespace | Slack artifact | Servlet imports |
|---|---|---|---|
| Spring Boot 2.x with Servlet stack | `javax.servlet.*` | `com.slack.api:bolt-servlet` | `com.slack.api.bolt.servlet.SlackAppServlet` and `javax.servlet.annotation.WebServlet` |
| Spring Boot 3.x with Servlet stack | `jakarta.servlet.*` | `com.slack.api:bolt-jakarta-servlet` | `com.slack.api.bolt.jakarta_servlet.SlackAppServlet` and `jakarta.servlet.annotation.WebServlet` |

Spring Boot 3 migrated to Jakarta EE APIs. This is a package-level namespace change; the two sets of classes are binary-incompatible even though class names and functionality are similar. Do not import `javax.servlet.*` into a Boot 3 app, and do not add the Jakarta adapter to a Boot 2 app running the legacy Servlet API.

`SlackAppServlet` requires a Servlet runtime. If a project uses only `spring-boot-starter-webflux` with Reactor Netty, there is no Servlet container to register this adapter. In that case, choose a Bolt adapter suited to your framework, build an HTTP-to-Bolt translation layer conforming to the SDK contract, or host Bolt in a separate Servlet service. Do not add `bolt-jakarta-servlet` to WebFlux expecting Spring to spin up a Servlet container automatically.

### Dependency Example for Spring Boot 3

With Spring Boot 3, use `spring-boot-starter-web` and the Jakarta artifact:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-jakarta-servlet</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
```

### Dependency Example for Spring Boot 2

With Spring Boot 2, use the legacy Servlet adapter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-servlet</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
```

`slack-java-sdk.version` is a centrally managed Maven property. Choose a Slack Java SDK version compatible with your JDK, Spring Boot, and Servlet API versions, and align all declared `com.slack.api` artifacts to that exact version. Do not mix some dependencies from an old example with others from a newer release in the same build.

### Inspecting the Dependency Tree

When encountering namespace errors, inspect the dependency tree to find accidentally pulled-in adapters or Servlet APIs:

```bash
mvn dependency:tree -Dincludes=com.slack.api,javax.servlet,jakarta.servlet
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check whether the application pulls in both `bolt-servlet` and `bolt-jakarta-servlet`, or has a Servlet API dependency mismatched with the container. Keep a single compatible branch for one runtime.

## 4. Creating Bolt `App` as a Spring Bean

Spring Boot manages dependency injection and bean lifecycles. Create `App` in a `@Configuration` class and register the required listeners. Business services can be injected directly into the bean factory method.

Example:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackBoltConfiguration {

    @Bean
    public App slackBoltApp(
            SupportStatusService supportStatusService,
            SlackProperties properties) {

        AppConfig config = new AppConfig();
        config.setSingleTeamBotToken(properties.botToken());
        config.setSigningSecret(properties.signingSecret());

        App app = new App(config);

        app.command("/support-status", (req, ctx) -> {
            String status = supportStatusService.currentSummary();
            return ctx.ack(status);
        });

        return app;
    }
}
```

`SlackProperties` and `SupportStatusService` are application-defined classes. `botToken` and `signingSecret` must be loaded from secret configuration. The example uses `setSingleTeamBotToken` for an app installed in a fixed single workspace. If the app serves multiple workspaces, do not attach a single global bot token; configure an OAuth installation store and appropriate authorization mechanism.

Bolt `App` enables critical middleware by default, including `RequestVerification` to verify HTTP request signatures, authorization middleware, and ignoring events generated by the bot itself. Never disable request verification just to make test requests pass.

## 5. Registering `SlackAppServlet` for Spring Boot 3

With Spring Boot 3, import the Slack SDK Jakarta class and the Jakarta Servlet annotation:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.jakarta_servlet.SlackAppServlet;
import jakarta.servlet.annotation.WebServlet;

@WebServlet("/slack/events")
public class SlackEventsServlet extends SlackAppServlet {

    public SlackEventsServlet(App app) {
        super(app);
    }
}
```

For Spring Boot to scan servlets annotated with `@WebServlet`, enable `@ServletComponentScan`:

```java
package com.example.notification;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan
public class NotificationApplication {

    public static void main(String[] args) {
        SpringApplication.run(NotificationApplication.class, args);
    }
}
```

Following Slack's guidance, `@ServletComponentScan` allows Spring Boot to discover the servlet class. If a project has many servlets or `ServletContextListener` components, restrict package scanning to the Slack integration package to avoid scanning beyond the intended scope.

## 6. Registering the Servlet for Spring Boot 2

With Spring Boot 2, handler logic and the `App` class remain the same, but Servlet imports must use `javax`:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.servlet.SlackAppServlet;
import javax.servlet.annotation.WebServlet;

@WebServlet("/slack/events")
public class SlackEventsServlet extends SlackAppServlet {

    public SlackEventsServlet(App app) {
        super(app);
    }
}
```

The application class still enables `@ServletComponentScan`, importing the annotation from Spring Boot 2:

```java
import org.springframework.boot.web.servlet.ServletComponentScan;
```

The Spring Boot annotation shares the same name across both generations; what changes is the Servlet API and Slack adapter package. Never switch `jakarta` imports to `javax` alone while forgetting to update the corresponding Maven artifact.

## 7. Configuring the Request URL in the Slack App

Once the application runs, expose an HTTPS endpoint reachable by Slack. If the servlet is mapped via `@WebServlet("/slack/events")`, the Request URL usually looks like:

```text
https://notify.example.com/slack/events
```

If the application sets a context path, such as `/notification`, the actual URL must include the context path:

```text
https://notify.example.com/notification/slack/events
```

The path must match the Slack app configuration:

- For slash commands, point the command's Request URL to the Bolt endpoint.
- For Events API, enable Event Subscriptions and set the matching Request URL.
- For Interactivity & Shortcuts, enable Interactivity and set the appropriate Request URL.

Slack may send URL verification or validation requests when configuring endpoints. Bolt and the Servlet adapter handle requests by payload type; the endpoint must be publicly reachable over HTTPS in HTTP mode. In local development, an HTTPS tunnel such as ngrok can let Slack reach your development machine.

Do not use an Incoming Webhook URL as the Request URL for receiving events. A webhook URL is a destination the application calls to post notifications; `/slack/events` is the endpoint Slack calls into the application.

## 8. Request Signature Verification and Spring Security

Requests from Slack are internet-facing. Bolt enables the `RequestVerification` middleware to verify `X-Slack-Signature` using the Signing Secret and request timestamp. Only valid requests are forwarded to listeners.

Never disable this middleware to bypass configuration errors. If there is a reverse proxy, gateway, or WAF in front, ensure the body and required headers reach the servlet intact. Never parse and re-serialize the raw body prior to signature verification.

### With Spring Security

Spring Security may require a login session or CSRF token for POST requests. Slack does not send an application CSRF token, so configure the Slack route explicitly. Allow that route through the authorization filter and ignore CSRF for that exact endpoint, since Bolt verifies the Slack signature at the application layer.

Conceptual example with modern Spring Security:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/slack/events").permitAll()
            .anyRequest().authenticated())
        .csrf(csrf -> csrf
            .ignoringRequestMatchers("/slack/events"))
        .build();
}
```

This is a conceptual configuration; if using a context path or different servlet mapping, match the application's actual request matcher. On older Spring Security versions, the configuration API differs. Never disable CSRF globally or open every endpoint publicly just to make Slack work. Keep Bolt request verification enabled.

If the application defines multiple `SecurityFilterChain` beans, ensure the chain covering the Slack route actually applies and is not blocked earlier by another chain. Test with both valid-signature and invalid-signature requests to verify both Spring Security and Bolt work as intended.

## 9. Acknowledging Requests Within the Deadline

Slack requires interactive operations—such as slash commands, button actions, and option requests—to be acknowledged quickly; Bolt advises returning `ctx.ack()` within 3 seconds. If a listener runs slow queries or calls external systems for too long, Slack can time out and retry the request or show an error to the user.

Handling pattern:

1. Authenticate the request and validate inputs.
2. Perform the lightweight work needed to produce an initial reply.
3. Return `ctx.ack(...)` within the deadline.
4. Dispatch long-running work to a separate executor, queue, or worker.
5. Once finished, use the Slack Web API to update the message or send an appropriate follow-up response.

Example illustrating early ack and async processing:

```java
app.command("/create-report", (req, ctx) -> {
    String userId = req.getPayload().getUserId();
    String requestText = req.getText();

    app.executorService().submit(() -> {
        reportService.createAndNotify(userId, requestText);
    });

    return ctx.ack("Request received. The report will be sent once complete.");
});
```

This snippet illustrates structure; `reportService` must be provided appropriately for the application lifecycle. In production, use a durable queue for important work, catch exceptions inside the worker, and record correlation IDs for reconciliation. Never let background task failures turn into silent post-ack errors without logging/monitoring.

## 10. Bolt Middleware and Request Authentication

Bolt ships default middleware to protect and route requests:

| Middleware | Role |
|---|---|
| `RequestVerification` | Verifies request signatures in HTTP mode using the Signing Secret |
| `SingleTeamAuthorization` or `MultiTeamsAuthorization` | Resolves a valid installation/token for the request |
| `IgnoringSelfEvents` | Ignores events triggered by the app's own bot to prevent loops |
| `SSLCheck` | Handles `ssl_check=1` requests in compatible flows |

Do not reimplement these steps manually without a compelling reason. If customizing middleware, understand execution order and how middleware short-circuits the pipeline. Never turn off `RequestVerification` just because a reverse proxy or local test is misconfigured; only consider skipping duplicate verification if an upstream layer genuinely performs standard signature verification under a controlled security design.

## 11. When to Use the Servlet Adapter vs. Socket Mode

The Servlet adapter fits Spring Boot MVC with a Servlet container and a public HTTPS endpoint. If an environment cannot accept inbound HTTP, Slack Socket Mode can be an alternative. With Socket Mode, the app opens an outbound WebSocket to Slack and receives events over that connection; no Request URL needs to be exposed for event transport.

| Criterion | Bolt Servlet adapter | Bolt Socket Mode |
|---|---|---|
| Connection | Slack sends HTTP requests to an app endpoint | Application opens a WebSocket to Slack |
| Infrastructure | Requires Servlet container and HTTPS ingress | No public inbound endpoint needed for event transport |
| Adapter | `bolt-servlet` or `bolt-jakarta-servlet` | `bolt-socket-mode` or corresponding Jakarta module if using Jakarta WebSocket |
| Primary credentials | Signing Secret and Bot Token per app config | App-level Token with `connections:write`, plus Bot Token to call the Web API |
| Handlers | Same Bolt `App` and listener model | Same Bolt `App` and listener model |
| Best suited for | Apps already exposing Spring MVC/Servlet ingress | Internal networks or where inbound HTTP endpoints cannot be opened |

You do not need to rewrite all listeners when switching between HTTP mode and Socket Mode; the transport/adapter changes while `App` and handlers can be reused. However, check dependencies, tokens, and the Socket Mode client lifecycle for your runtime.

## 12. Common Compatibility Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `package jakarta.servlet does not exist` | Boot 2 project or missing matching Jakarta Servlet API | Use the `javax` adapter and imports for Boot 2; or upgrade the stack to Boot 3 consistently |
| `package javax.servlet does not exist` | Boot 3 project with code/adapter using legacy Servlet namespace | Switch to `bolt-jakarta-servlet` and import `jakarta.servlet` |
| `NoClassDefFoundError` for `javax.servlet` or `jakarta.servlet` | Bolt artifact mismatches container/runtime | Inspect dependency tree and swap to the matching namespace adapter |
| Servlet not registered | Missing `@ServletComponentScan` or package scan excludes class | Enable scanning or register the servlet via Spring Boot Servlet mechanisms |
| Slack receives 404 at Request URL | Wrong URL path, context path, or servlet mapping | Compare Slack's configured URL with the actual route |
| Slack receives 401/403 or Bolt rejects request | Wrong Signing Secret, mutated body/headers, or invalid request | Verify Signing Secret, proxy, and raw body; keep `RequestVerification` enabled |
| Request gets 403 before reaching Bolt | Spring Security blocks POST or CSRF filter rejects it | Add matcher for the Slack route and ignore CSRF on that route only; let Bolt verify signatures |
| Slack reports timeout on command/action | Listener runs too long before `ctx.ack()` | Ack within the deadline and offload heavy work to a worker |
| `App` bean fails to initialize | Missing Bot Token/Signing Secret or invalid App config | Check secrets per mode; do not log values |

## 13. Implementation Checklist

- [ ] Determined whether the application needs Bolt listeners or only the Slack API Client.
- [ ] Project uses Spring Boot Servlet stack (`spring-boot-starter-web`) if using `SlackAppServlet`.
- [ ] Boot 2 uses `bolt-servlet` and `javax.servlet`; Boot 3 uses `bolt-jakarta-servlet` and `jakarta.servlet`.
- [ ] All `com.slack.api` artifacts share an aligned version.
- [ ] `App` is registered as a Spring bean and receives business services via dependency injection.
- [ ] `SlackAppServlet` is mapped to a dedicated route such as `/slack/events`.
- [ ] `@ServletComponentScan` detects the servlet class, or the servlet is registered via an appropriate mechanism.
- [ ] Request URL in the Slack app matches HTTPS URL, context path, and servlet mapping.
- [ ] Signing Secret is configured; Bolt `RequestVerification` remains enabled.
- [ ] Spring Security permits only the required Slack route and does not disable CSRF globally.
- [ ] Listeners ack commands/actions within the deadline and execute long tasks asynchronously.
- [ ] Integration tests cover valid/invalid signatures, URL verification, commands, events, and actions.
- [ ] Logs contain no Bot Tokens, Signing Secrets, or sensitive payloads.

## 14. Testing the Adapter and Listeners

Test across multiple layers:

**Unit tests for listeners:** invoke handlers with mock requests and assert ack content, expected service calls, and proper handling of missing permissions. Starting a Servlet container is unnecessary for every unit test.

**Spring context tests:** verify the `App` bean is created, `SlackEventsServlet` is registered, and routes do not conflict with other controllers. Verify the classpath contains only the adapter matching the active Servlet namespace.

**HTTP integration tests:** send a validly signed request to the Slack route and verify Bolt dispatches it to the listener. Send a request with an invalid signature and verify it is rejected before the listener runs. When testing URL verification, send the corresponding payload and assert the response matches Slack's protocol.

**Security tests:** confirm requests to the Slack endpoint do not require a browser session yet must pass Bolt signature verification, while other business API endpoints still require authentication per policy. Verify reverse proxies do not alter the raw request body.

**Performance tests:** simulate a slow listener and confirm ack is still returned within the deadline. Workers must have bounded concurrency, timeouts, and error observability to avoid work pileups during Slack retries.

## 15. Rules to Remember

Bolt `App` holds listeners and middleware; `SlackAppServlet` is the adapter receiving HTTP requests inside a Servlet container. When integrating with Spring Boot, select the adapter matching your Servlet namespace: Boot 2 uses `bolt-servlet`/`javax.servlet`, Boot 3 uses `bolt-jakarta-servlet`/`jakarta.servlet`. Never mix both ecosystems in the same runtime.

Register `App` as a Spring bean, map `SlackAppServlet` to a dedicated route, and enable `@ServletComponentScan` when using `@WebServlet`. Keep Bolt request verification enabled, configure Spring Security specifically for the Slack endpoint, and acknowledge interactions promptly before running long background work. If only sending notifications, the API Client is usually enough; add Bolt when the application must receive and process interactions from Slack users.

## References

- [Slack: Supported Web Frameworks](https://docs.slack.dev/tools/java-slack-sdk/guides/supported-web-frameworks/)
- [Slack: Getting Started with Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/getting-started-with-bolt/)
- [Slack: Bolt Basics](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/)
- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: App Distribution (OAuth)](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
