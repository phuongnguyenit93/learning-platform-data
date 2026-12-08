# Securing Brokers, Queues, and Publish/Consume Permissions

**Scope:** Security in system architecture and microservices; applicable to messaging systems such as Kafka, RabbitMQ, and managed queue services. This lesson focuses on trust boundaries, service authentication, publish/subscribe authorization, data protection, and safe operations.

A messaging-based system involves multiple services communicating indirectly. Order Service publishes order-creation events, while Payment Service and Inventory Service consume them to execute their respective tasks. A broker decouples send and receive times, yet also concentrates **access permissions, sensitive data, and blast radius across many services at once**.

If a compromised service can publish messages to every topic, an attacker can forge payment events. If one account can read every queue, customer data across multiple domains can leak. If a client is permitted to delete topics, alter permissions, or open thousands of connections, entire processing pipelines can halt. Therefore, broker security must be designed as an **explicit trust boundary**, even when all services run inside an internal network.

Lesson objective: determine who may connect, who may do what on which resources, which messages are trusted, and how to contain damage when an identity or service fails.

## 1. Mental Model: The Broker Is a Control Point, Not a Place Where All Services Share Equal Trust

~~~mermaid
flowchart LR
    O[Order Service] -->|publish| B[(Message Broker)]
    B -->|consume| P[Payment Service]
    B -->|consume| I[Inventory Service]
    B -->|consume| A[Analytics Service]
    M[Platform Admin] -->|controlled admin| B
    X[Unknown app / leaked account] -.->|must be denied| B
~~~

Even though every arrow passes through the broker, each must carry **distinct identities and permissions**. A TCP connection to a broker does not entitle a client to view every topic, create queues, change configurations, or read another service's data.

Four distinct questions must be answered separately:

1. **Is the connection allowed?** Network policies, firewalls, private endpoints, TLS, and source restrictions.
2. **Who is the client?** Authentication via service identity, certificates, SASL mechanisms, IAM, or tokens supported by the broker.
3. **What may the client do?** Authorization by resource and operation: publish, consume, subscribe, create/delete/modify topology, manage consumer groups, administer the cluster.
4. **Is the message valid and safe?** Schema, origin, version, content, sensitivity, integrity, deduplication, and processing rules.

These four questions complement one another. Private networks reduce attack surface but do not replace authentication. Authenticating identity does not automatically grant publish rights. Proper ACLs still do not guarantee that payloads sent by an authorized producer are business-valid.

## 2. Distinguishing Brokers, Topics, Exchanges, Queues, and Consumer Groups

Different brokers use different resource models, so security policies must follow actual mechanics.

| Concept | Role | What Needs Protection |
|---|---|---|
| **Broker/cluster** | Infrastructure receiving, storing, routing, or delivering messages | Connection ports, admin accounts, TLS config, management APIs |
| **Topic (Kafka)** | Partitioned, retained record stream; multiple consumer groups can read independently | Write/Read/Describe/Alter/Create permissions per policy |
| **Consumer group (Kafka)** | Coordinated reading group partitioning shards and tracking offsets | Group join/read permissions to prevent rogue groups interfering with progress |
| **Exchange (RabbitMQ)** | Target where producers publish; routes via bindings/routing keys | Publish rights, binding and route modification |
| **Queue (RabbitMQ)** | Store where consumers pull messages; multiple consumers may compete | Consume rights, queue management, and backlog impact |
| **Virtual host (RabbitMQ)** | Namespace and permission boundary inside a shared broker | Per-vhost authorization, avoiding shared accounts |
| **DLQ/DLT** | Queue/topic holding failed messages | View, write, replay rights, retention, and sensitive payloads |

**Kafka:** producers write to topics; consumers read topics and join a consumer group. Read permission on a topic is not necessarily enough if the broker also enforces permissions on the group. Topics do not behave like RabbitMQ queues that delete a message immediately upon one consumer's ACK.

**RabbitMQ:** producers typically publish to exchanges; exchanges route to queues via bindings; consumers read from queues. Configure/write/read permissions apply by resource name inside a vhost, and certain exchange types enforce extra topic permissions by routing key. Permission to publish to an exchange does not automatically grant permission to read the destination queue.

**Managed services like SQS, SNS, or Pub/Sub:** identities and permissions are typically expressed via IAM, resource policies, or service accounts. Study each provider's action matrix: operation names and permission scopes do not map one-to-one with Kafka or RabbitMQ.

Never copy one broker's ACL setup verbatim onto another broker merely because both share "producer" and "consumer" terminology.

## 3. Threat Model: What Happens When a Boundary Is Crossed?

### 3.1. Producer Spoofing

An attacker or compromised service emits forged `OrderPaid`, `RefundApproved`, or `UserRoleChanged` events. Consumers may trust the payload and issue payments, transition states, or grant unintended privileges. Risk is especially severe when events act like business commands without checking provenance and state.

### 3.2. Unauthorized Reading

A consumer with broad read access can extract PII, addresses, tokens, or transaction records from topics and DLQs. Long retention widens the window during which data can be harvested. Data in headers, keys, partition keys, and error logs can also be sensitive.

### 3.3. Admin Privilege Escalation

Application accounts granted overly broad create/alter/delete rights can change retention, drop queues/topics, bind queues to unintended destinations, alter ACLs, or spawn resources exhausting storage. Sharing a credential with operator accounts makes it impossible to identify which service made a change.

### 3.4. Denial of Service

A producer sends oversized messages, message floods, decompression bombs, or thousands of connections. A consumer may withhold ACKs, process slowly, or trigger endless retries swelling backlogs. Abuse can occur even when an account holds valid publish permissions.

### 3.5. Replay and Duplicate Processing

A message replayed from a DLQ or reprocessed after a network error can trigger duplicate side effects: double-charging, sending duplicate emails, or creating duplicate orders. At-least-once delivery demands idempotency; broker access controls alone do not prevent this business bug.

### 3.6. Connection Secret Exposure

SASL passwords, TLS private keys, tokens, or connection strings leaked in logs, images, repositories, CI/CD configs, or dashboards let attackers act as legitimate services. Treat broker credentials as secrets with governed lifecycles.

**Protected boundaries** include client → broker, broker → broker/replica, client → schema registry, admin tools → broker, and key management → broker. Each boundary needs explicit decisions on identity, permissions, TLS, logging, and revocation.

## 4. Permission Design Principles: Least Privilege, Separation of Roles, Default Deny

Security policies should follow these rules:

1. **Distinct identity per workload:** Order Service, Payment Service, and operational tools use separate principals/service accounts. Avoid sharing one account across apps.
2. **Grant only needed operations:** producers needing publish do not automatically get consume; consumers do not automatically get configure or delete.
3. **Grant only needed resources:** prefer exact topic/queue/exchange names or narrow namespaces; avoid cluster-wide wildcards.
4. **Separate operators from applications:** provisioning topology, modifying ACLs, deleting data, and changing retention are admin tasks assigned to separate tools/roles.
5. **Deny by default:** without an explicit grant, the broker must reject. "Allow all" settings used during prototyping must never exist in multi-service environments.
6. **Scope by environment:** development accounts must never hold credentials or permissions against production.
7. **Time-bounded and revocable access:** support key rotation, credential disabling, token/cert revocation, and impact scoping.
8. **Audit policy changes:** record who changed ACLs, modified principals, or altered broker configs, and when.

An application granted **Write** on Topic A can technically send many payload types; designers must still enforce business rules so topic write access never becomes arbitrary command execution—especially for events driving high-impact side effects.

## 5. Permission Matrix for an Ordering System

Suppose the system includes Order Service, Payment Service, Inventory Service, Analytics Service, and a platform engineering team. We define:

- Event stream **orders.created** emitted by Order Service.
- Stream **payments.completed** emitted by Payment Service after confirming payment.
- Consumer groups **payment-workers** and **inventory-workers** processing orders independently.
- Analytics Service receiving a reduced-sensitivity copy or permitted fields only.
- Platform Admin managing topology/ACLs via controlled change workflows.

| Identity | Permitted | Not Granted by Default |
|---|---|---|
| **order-service** | Publish `orders.created`; read required response streams if designed | Read all payment events, delete topics, modify ACLs |
| **payment-service** | Consume `orders.created` using group `payment-workers`; publish `payments.completed` | Publish `orders.created`, read Inventory's private queues, administer broker |
| **inventory-service** | Consume `orders.created` using group `inventory-workers`; publish its own inventory events | Consume sensitive payment data, alter topics |
| **analytics-service** | Consume selected/sanitized topics under Analytics' group | Read raw PII topics, publish business events |
| **platform-provisioner** | Create resources and apply ACLs per approved templates | Routine business producer/consumer usage |
| **platform-observer** | View metrics and required operational health | Read sensitive payloads or purge messages just for dashboards |

This table is a **business permission matrix**, not broker-specific syntax. During implementation, map it onto every required resource, operation, and scope demanded by the broker.

Least privilege must also cover auxiliary dependencies: consumer groups, transaction IDs, schema registry subjects, retry topics, DLQs, reply queues, routing keys, namespaces, and initialization tasks. Never grant broad permissions just to "get the app connected".

## 6. Service Authentication: Proving Who the Client Really Is

### 6.1. TLS and mTLS

**TLS** protects data in transit between client and broker against eavesdropping and tampering. Clients must verify server certificates, hostnames, and trust chains; disabling certificate/hostname verification severely weakens protection.

**mTLS** adds client certificates so the broker authenticates the caller's identity. Identities extracted from certificates must map stably to appropriate principals/roles. Certificates must never be copied across multiple services.

Certificate management must include:
- Issuing from trusted environment CAs, protecting private keys, and restricting file/secret read rights.
- Monitoring certificate expiration, renewing, and rotating before expiry.
- Defining behavior when certificates or CAs are revoked.
- Correct hostname/SAN settings and synchronized truststores across clients.
- Auditing connections between broker nodes, controllers, proxies, replication, and admin tools separately.

Private networks or service meshes protect transport yet **do not automatically grant right read/write permissions per topic/queue**. When terminating TLS at a proxy, verify whether the remaining hop stays encrypted and authenticated.

### 6.2. SASL, Tokens, and IAM

Kafka supports SASL mechanisms such as SCRAM or OAuth combined with TLS per configuration. Some environments also authenticate via mTLS or provider IAM. RabbitMQ typically uses user/vhost credentials, TLS, or authentication plugins. Managed brokers often accept service accounts and IAM.

Do not pick a mechanism merely for "least setup". Evaluate **automated provisioning, rotation, revocation, permission scoping, auditing, and client compatibility**.

Load connection secrets from a secret manager or controlled store; keep passwords out of source code, docs, Docker images, and debug logs. Avoid printing authorization headers, connection strings, or payloads on failure.

### 6.3. Authentication Is Not Authorization

A client may authenticate successfully and still receive **authorization denied** when attempting to publish to the wrong topic or join an unauthorized group. That is expected behavior. Never "fix" errors with wildcard grants before identifying the exact denied resource.

Note: authentication mechanisms, principals, and ACL operations vary across products, versions, and providers. Consult documentation for the exact running cluster to confirm capabilities.

## 7. Kafka: ACLs by Principal, Topic, Consumer Group, and Admin Operations

In Kafka's model, a policy is typically expressed as **principal – operation – resource – pattern**. Example:

| Principal | Resource | Operation | Purpose |
|---|---|---|---|
| `User:order-service` | Topic `orders.created` | Write | Emit order events |
| `User:payment-service` | Topic `orders.created` | Read | Read order events |
| `User:payment-service` | Group `payment-workers` | Read | Join payment processing group |
| `User:payment-service` | Topic `payments.completed` | Write | Emit payment results |
| `User:inventory-service` | Topic `orders.created` | Read | Read events to reserve stock |
| `User:inventory-service` | Group `inventory-workers` | Read | Join inventory processing group |

Illustrative ACL creation via Kafka CLI; actual commands require secured connection configs and separate admin rights:

~~~bash
# Operator using admin principal, never run under an app account.
kafka-acls.sh \
  --bootstrap-server kafka.internal.example:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:order-service \
  --operation Write \
  --topic orders.created

kafka-acls.sh \
  --bootstrap-server kafka.internal.example:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:payment-service \
  --operation Read \
  --topic orders.created

kafka-acls.sh \
  --bootstrap-server kafka.internal.example:9093 \
  --command-config admin-client.properties \
  --add \
  --allow-principal User:payment-service \
  --operation Read \
  --group payment-workers
~~~

This illustrates the **granting mechanism**, not a complete production ACL set. Clients may also need `Describe` or other permissions depending on version, config, transactional producers, and ACL enforcement mode. Document exact real needs before adding grants.

Commonly overlooked points:

- **Group permissions:** consumers need matching permissions on their consumer group. If group permissions are too broad, rogue clients can join groups outside their responsibility, disrupting partition assignment and progress.
- **Prefix or wildcard patterns:** use only when namespaces are narrow and naming is strictly governed. A single ACL over all topics erases service boundaries.
- **Auto-create topics:** letting producers auto-create topics unchecked allows typos or leaked credentials to spawn unwanted resources. Prefer centralized provisioning.
- **Transactional producers:** transaction IDs and transactional rights must be scoped explicitly rather than granted to every producer by default.
- **Schema Registry:** Kafka topic ACLs do not necessarily protect the schema registry. Subject/schema APIs need their own authentication and authorization.
- **Allow/Deny rules and superusers:** understand evaluation order and exceptions. Never test policies using a superuser account, as that masks permission errors.
- **ACLs and metadata logs:** protect cluster topology inspection, topic listing, and sensitive metadata operations where supported by the broker.

When an app hits authorization errors, verify actual principal, resource, operation, cluster, and client before editing rules. Adding Create/Alter/Delete to fix a Read error signals broken permission modeling.

## 8. RabbitMQ: Virtual Hosts, Configure/Write/Read, and Routing Permissions

RabbitMQ uses a different model than Kafka. Under standard AMQP 0-9-1, permissions within a vhost split into resource-name regexes:

- **configure:** create, delete, or alter exchange/queue definitions per RabbitMQ operations.
- **write:** publish messages to exchanges or operations writing to resources.
- **read:** consume messages from queues or operations reading from resources.
- **topic permissions:** for topic exchanges, additional routing-key permissions may be enforced where supported.

Example securing ordering in vhost `/commerce`:

~~~text
/commerce
  exchange: orders.events
  queues:
    payments.orders
    inventory.orders

order-service:
  publish -> exchange orders.events
  consume -> none

payment-service:
  consume -> queue payments.orders
  publish -> only dedicated business exchanges if genuinely needed

inventory-service:
  consume -> queue inventory.orders
  publish -> only dedicated business exchanges if genuinely needed

platform-provisioner:
  create exchanges, queues, and bindings per approved change requests
~~~

Policies can use regexes over exchange/queue names. The commands below illustrate splitting permissions only; users, vhosts, bindings, and routing keys must match actual topology:

~~~bash
# Sample permissions in order: configure-regex, write-regex, read-regex.
# Grant neither configure nor read to producer.
rabbitmqctl set_permissions -p /commerce \
  order-service "^$" "^orders[.]events$" "^$"

# Grant neither configure nor write to read-only consumer.
rabbitmqctl set_permissions -p /commerce \
  payment-service "^$" "^$" "^payments[.]orders$"
~~~

**Topology warning:** connecting, declaring exchanges/queues, binding queues, publishing, and consuming trigger distinct permission checks. Code that auto-declares topology at startup can fail under least privilege; one clean design **pre-provisions via an ops identity**, granting apps only required publish/consume rights. For topic exchanges, verify routing-key permissions if required. These two sample commands do not substitute for inventorying all client operations.

Vhost separation isolates namespaces well, yet does not provide physical CPU, memory, disk, or network isolation. One tenant flooding traffic can still impact a shared cluster without quotas and connection limits.

Never use the default `guest` account or admin accounts for application runtime credentials. Management UIs/APIs require separate identities and permissions, restricted network access, TLS, and audit logging where supported.

## 9. Layered Access: Network, Application, and Operations

A secure setup requires multiple defenses targeting distinct threats:

| Layer | Example Controls | Cannot Replace |
|---|---|---|
| **Network** | Private endpoints, firewalls, security groups, NetworkPolicies, minimal open ports | Producer/consumer ACLs |
| **Transport** | TLS, mTLS, server verification, encrypted replication/management | Payload validation rules |
| **Identity** | Service accounts, SASL, IAM, workload certificates | Fine-grained operation rights |
| **Authorization** | Topic/group ACLs, vhosts, IAM resource policies | Schema and business checks |
| **Resources** | Quotas, connection caps, message size caps, retention, disk protection | Data confidentiality and privacy |
| **Operations** | Audit logs, admin MFA, break-glass, change monitoring | Narrow app privileges |

Example architecture:

~~~mermaid
flowchart TB
    subgraph Apps["Service runtime zone"]
        O[Order Service / producer]
        P[Payment Service / consumer]
    end
    subgraph Private["Private network zone"]
        F[Firewall / Network Policy]
        B[(Broker)]
        S[(Secret Manager / CA)]
    end
    subgraph Ops["Operations plane"]
        A[Admin over protected connection]
        L[Audit + Metrics]
    end
    O -->|TLS, identity, ACL write| F
    P -->|TLS, identity, ACL read| F
    F --> B
    S -.->|issue/rotate credentials| O
    S -.->|issue/rotate credentials| P
    A -->|restricted admin rights| B
    B --> L
~~~

Never expose broker ports, JMX, management APIs, or dashboards to the public Internet without demonstrated need and matching protections. Access paths from CI/CD, staging, developer workstations, and analytics tools must also sit inside the threat model.

On Kubernetes, `NetworkPolicy` enforcement depends on the CNI plugin; declaring a policy alone does not prove traffic is blocked. When using secret volumes or environment variables, restrict permissions to inspect pods, logs, dumps, and cluster configurations.

## 10. Protecting Data Inside Messages

### 10.1. Data Classification and Minimization

Brokers can retain payloads far longer than an HTTP request's lifetime. Classify content before publishing:

- **Public/internal:** shareable among permitted services.
- **Confidential:** customer, financial, or operational data requiring scoped recipients and retention.
- **Restricted/secret:** passwords, private keys, access tokens, or specially protected data; normally should not travel in routine business events.

If an event only needs `orderId`, `status`, and `occurredAt`, do not publish the entire Order object containing phone numbers, addresses, internal costs, and payment details. Likewise, avoid putting PII into topic names, routing keys, message keys, or headers unnecessarily, as those fields frequently leak into metrics and logs.

### 10.2. Encryption at Rest and Payload-Level Encryption

- **Encryption in transit:** TLS protects client ↔ broker and inter-component links per design.
- **Encryption at rest:** disk/storage and snapshot/backup encryption where supported by broker or platform; govern key access and backup permissions.
- **Application-level encryption:** encrypt individual payloads or sensitive fields before publishing when broker operators or intermediate infrastructure must not read content.

Payload-level encryption carries costs: key distribution to consumers, key rotation, replaying historical data, searching, and schema inspection. Envelope encryption using data keys and a KMS—storing key ID/version in non-sensitive metadata—helps manage this. Never put decryption keys inside the message itself.

TLS and storage encryption **are insufficient** if a consumer credential leaks with overly broad read permissions. Conversely, payload encryption does not prevent deleting topics or exhausting broker storage.

### 10.3. Retention, Backups, and Data Deletion

Define retention periods, compaction rules, per-topic retention, DLQ retention, backup retention, snapshot access controls, and deletion procedures. With Kafka compacted topics, understand tombstone retention and copies lingering on replicas/backups over time. Never promise instant global deletion merely from deleting one logical message.

DLQs often hold raw payloads and stack traces, making them **even more sensitive than main streams**. Restrict DLQ read rights, redact logs, and bound DLQ retention.

## 11. Message Trust: Schema, Provenance, and Integrity

The broker authenticates the producer at connection time, yet consumers must still treat payloads as **not unconditionally trustworthy input**. An authorized producer can still be buggy or compromised.

Consumers should verify:

1. **Schema and version:** does the message match expected types, required fields, size limits, and compatible versions?
2. **Valid origin:** which producer owns this event? Does topic/identity policy bind the emitter?
3. **Business state:** does a `PaymentCompleted` event match the order, payment attempt, and current persisted state?
4. **Processing cost bounds:** are size, nesting depth, decompression ratio, downstream calls, and deadlines within safe limits?
5. **Idempotency:** do `eventId`, idempotency keys, and processing state prevent duplicate execution?
6. **Freshness / lifecycle:** handle delayed events, replays, and out-of-order events per business rules.

Example event envelope:

~~~json
{
  "eventId": "evt-ord-2001-v1",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "ord-2001",
  "occurredAt": "2026-11-12T02:00:00Z",
  "producer": "order-service",
  "data": {
    "orderId": "ord-2001",
    "customerRef": "cust-opaque-51",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

A sender-declared `producer` field is correlation metadata only; by itself it **does not prove identity**. Trusted origin must come from connection credentials, publish-route policies, or cryptographic payload signatures with properly managed keys.

If messages traverse multiple brokers, bridges, or third-party systems, the destination broker may see only the bridge's identity. When end-to-end provenance across hops is required, consider digital signatures or origin verification mechanisms—never trusting signed messages without key management and replay protection.

## 12. Processing Safety: ACK, Retries, DLQ, and Replay

Security does not end at who may consume. Faulty processing behavior enables fraud or data loss.

- **ACK/commit after the right milestone:** never acknowledge processing before business conditions complete safely; follow framework/broker guarantees.
- **Bounded retries:** cap retry counts with delays/backoff to avoid immediate loops causing amplification attacks or queue stalls.
- **Poison messages:** malformed payloads must be isolated or sent to a controlled DLQ; never let one bad record block a partition/queue indefinitely.
- **DLQ ACLs:** restrict read/write to designated consumers/workers and authorized replay tools; record reason, operator, and scope on every replay.
- **Idempotency:** record `eventId` or business keys and make handlers safely repeatable—critical for payments, stock, and notifications.
- **Ordering and versioning:** consumers must define how stale events arriving after newer ones are handled; verify sequence/version against current state.
- **Transactional outbox/inbox:** when DB and broker do not share transactions, use an outbox to avoid committing DB changes while failing to publish; consumer inbox/idempotency prevents duplicate side effects.
- **Do not mistake broker "exactly-once" for end-to-end business exactly-once:** Kafka transactions or specific tools cover defined boundaries only, never guaranteeing side effects across external DBs and APIs.

Run DLQ replays through dedicated tools with narrow permissions and observability. Replaying millions of messages can overload systems or re-trigger sensitive transactions.

## 13. Quotas and Resource Abuse Prevention

Even a fully legitimate producer can overwhelm a broker with excessive traffic or huge messages. Set budgets by principal/tenant, broker capacity, and business contracts.

| Resource | Example Limits | Risk if Ignored |
|---|---|---|
| Connections and channels | Connection/session/channel caps per workload | Exhausting file descriptors, threads, or memory |
| Publish rate / byte rate | Messages/sec, bytes/sec, producer quotas | Disk/network saturation |
| Message size | Max message and batch sizes | OOM, network congestion, downstream failures |
| Queue depth / backlog | Max queue length, message age, TTL | Backlog accumulation, disk exhaustion |
| Consumer concurrency | Worker count and prefetch limits | Overloading downstream DBs/APIs |
| Topic/partition/queue count | Restrict self-service resource creation | Metadata bloat and management overhead |
| Retention | By data type and SLA | Storage cost, wider leak exposure |
| Retry/DLQ flow | Max retry attempts and replay rates | Retry storms, dead-letter loops |

Controls can sit at clients, gateways, services, brokers, proxies, or cloud services. Never assume a client-side limit protects against a compromised client: brokers or trusted infrastructure must also enforce resource bounds.

Design **backpressure** so upstream throttles when downstream slows; monitor lag and queue age; prefer controlled rejection or delay over letting broker disks fill up. With durable queues, dropping or purging messages must follow business contracts and recovery plans.

## 14. Multi-Tenant, Environment, and System Isolation

When tenants share a broker, pick isolation levels matching blast radius:

- **Dedicated clusters:** stronger resource isolation, higher ops cost; suits strict isolation needs.
- **Separate namespaces/vhosts/topic prefixes and ACLs:** lower cost while sharing physical hardware; requires quotas and naming enforcement.
- **Separate principals per tenant/workload:** simplifies revocation and breach scoping.
- **Environment isolation:** never allow prod credentials on dev/staging or uncontrolled dev broker links back to prod.
- **Separate encryption/keys:** per-tenant or per-sensitivity keys limit damage if one key leaks.

Valid namespace example: `tenant-a.orders.created` and `tenant-b.orders.created` with ACLs matching exact tenant prefixes. However, if clients can auto-create topics under arbitrary prefixes or tools use overly broad wildcards, naming conventions provide false comfort. Test actual ACL and deny behavior.

When an intermediary service aggregates events across tenants, it takes explicit responsibility for data filtering, logging, quotas, privacy, and replay principals. Never grant an "analytics consumer" blanket access to all raw data purely for convenience.

## 15. Observing and Auditing Access

Security demands operational evidence answering "who did what, when, and from where?". Monitor:

- Counts of **authentication failed** and **authorization denied**, grouped by principal, source, operation, resource, and time.
- Principals suddenly publishing/reading previously unused topics; anomalous traffic shifts or consumer groups.
- Connections from unexpected IPs/namespaces/workloads; TLS handshake failures; expiring certificates.
- Connection/channel counts, publish byte rates, message sizes, backlogs, consumer lag, disk usage, and broker throttling.
- Changes to ACLs, roles, vhosts, topics, queues, bindings, retention, DLQs, and admin privileges.
- Replay, delete, purge, offset-change, or group-reset actions along with approver and scope.
- Schema errors, poison messages, retry rates, rejection rates, and quarantined message counts.
- Consumer success rates, processing latency, and unusual business events tied to emitters.

Never write raw payloads, access tokens, keys, or personal data into audit logs just to "have complete evidence". Record event IDs, request/correlation IDs, principal IDs, resource names, and outcomes under strict log-access policies.

**Distinguish three log types:**
- **Broker audit:** who connected, what permission was requested, granted or denied.
- **Application log:** which events were sent/received/processed, business outcomes, and rejection reasons.
- **Change log:** who altered ACLs/configs, and under which deployment or change request.

Seeing `consumer lag = 0` on a dashboard does not prove security: an unauthorized consumer can still read payloads without slowing down the main consumer group.

## 16. Step-by-Step Authorization Rollout Process

### Step 1: Map Data Flows and Permissions

For each flow, document **producer, destination, consumer, consumer group, data sensitivity, retention, owner, required permissions, and failure behavior**. Never substitute a generic `service A → broker → service B` diagram for resource-level analysis.

### Step 2: Select Identities and Provisioning

Assign each workload a distinct principal; use TLS/mTLS/SASL/IAM fitting the broker and environment. Store credentials in a secret manager; design rotation and revocation before entering production.

### Step 3: Provision Topology via Separate Privileges

Create topics/queues/exchanges/bindings through ops pipelines with explicit permissions, disabling auto-create where appropriate. Business producers/consumers must not hold admin rights merely to self-create resources.

### Step 4: Apply Default-Deny ACLs

Build a **resource × operation × principal** matrix; deploy narrow ACLs avoiding wildcards and covering groups, DLQs, retry topics, schema registries, and transaction IDs where applicable.

### Step 5: Test Both Allowed and Denied Paths

For example, `order-service` may publish `orders.created` yet cannot consume `payments.completed`; `payment-service` may consume `orders.created` under its own group yet cannot delete topics or join `inventory-workers`. Test with each workload's real credentials—never use admin credentials to prove an application permission works.

### Step 6: Add Resource Limits and Payload Controls

Configure message size caps, quotas, queue depth/TTL, consumer concurrency, and retry budgets; add schema validation, idempotency, and DLQ/replay policies. Encode accept and reject criteria into automated application tests.

### Step 7: Enable Monitoring and Rehearse Revocation

Track authn/authz failures, per-principal traffic, ACL changes, lag, and saturation. Rehearse revoking one service's credentials while confirming others keep running; verify key rotation, policy rollback, and stream recovery.

## 17. End-to-End Scenario: Protecting the `OrderCreated` Flow

**Context:** Order Service writes orders to its DB and emits `OrderCreated`. Payment Service, Inventory Service, and Analytics Service react independently.

**Proposed design:**

~~~text
Order Service (principal: order-service)
  -> transactional outbox
  -> publisher: WRITE orders.created only
  -> Kafka topic: orders.created
       -> payment-service: READ topic + group payment-workers
       -> inventory-service: READ topic + group inventory-workers
       -> analytics-service: READ filtered-data topic, if permitted by policy

Platform Provisioner
  -> CREATE/ALTER resources via pipeline
  -> update ACLs via change request

Audit & Monitoring
  -> principal, resource, operation, outcome
  -> no PII payloads logged

DLT / Replay
  -> dedicated principal, least privilege, replay audit trail
~~~

Valid flow sequence:

1. Order Service commits the order and outbox record in the same DB transaction.
2. Publisher reads the outbox and emits the event over an authenticated, TLS-protected connection.
3. Broker authenticates principal `order-service`, verifies Write on `orders.created`, and accepts the valid message within configured bounds.
4. Payment Service connects with its own principal, reading only its permitted topic and group; validates schema and checks business state.
5. Payment processes idempotently, persists results, and emits `payments.completed` under its own publish grant.
6. Inventory and Analytics process under their own contracts without relying on Payment's permissions.
7. On failures, consumers run budgeted retries and isolate to a DLT when needed; replay tools operate under separate credentials.

Rejected scenarios:

- **analytics-service** tries to publish `payments.completed` → broker denies for missing Write permission.
- **payment-service** tries to join group `inventory-workers` → broker denies when group ACLs are sufficiently narrow.
- **order-service** tries to delete topic `orders.created` → denied for lacking Delete/Alter rights.
- Client with valid credentials targets another environment's endpoint/topic → cannot connect or lacks matching ACLs.
- Message with invalid schema or business state → consumer quarantines/rejects per contract even though the broker accepted it.

**Solution limits:** topic ACLs alone cannot distinguish two events sharing Write access yet differing in business validity. Events such as `PaymentCompleted` must still be verified against authoritative sources, current state, idempotency, and separation of duties. Where strong end-to-end provenance guarantees are needed, add appropriate verification layers.

## 18. Hypothetical Incident: Leaked Producer Credential

Suppose the Notification Service producer credential leaks. That account can only write to `notifications.requested` and is throughput-limited.

**Contained impact:** the attacker can emit forged notification events up to quota, yet cannot read order topics, purge payment queues, or modify ACLs if policies are enforced properly. Even so, forged notifications remain serious; consumers must validate business rules and origin rather than dispatching arbitrary content solely because an event came from an allowed topic.

Practical response procedure:

1. Alerts catch anomalous changes in publish rate or connection source.
2. Disable the compromised principal/credential and block connection sources if needed.
3. Determine exact topics, timeframes, event counts, and potentially impacted consumers from audits/metrics.
4. Rotate credentials and inspect secret distribution; hunt down the leak across CI/CD, logs, images, and configs.
5. Quarantine suspicious events; prevent consumers from executing dangerous actions, applying compensating or recovery tooling where needed.
6. Restore legitimate traffic with new credentials; watch authz failures and traffic.
7. Remediate root causes: overly broad grants, missing quotas, missing schema validation, unchecked publish sources, or weak secret rotation.

A system cannot prove itself secure merely by changing a password. You must identify what the old credential could do and what effects occurred.

## 19. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Sharing one user across microservices | No accountability; one leaked secret compromises many services | Dedicated principal per workload |
| Using admin credentials in apps | Clients can alter/delete resources and ACLs | Separate ops rights from publish/consume |
| Trusting every client in the VPC | Compromised services access peer streams | Enforce authn/authz at the broker; private network still needed |
| Granting topic/group wildcards | Over-broad reads/writes, interfering with peer groups | Exact or narrow prefix ACLs |
| Granting Kafka topic ACLs while forgetting groups | Consumer auth fails or gets fixed with unnecessary wildcards | Model both Topic and Group ACLs |
| Auto-declaring topology in every service | Forces granting configure/create unnecessarily | Provision topology centrally |
| Securing queues without securing exchanges/bindings | Publish or routing paths get abused | Enforce permissions across all RabbitMQ resources |
| TLS without hostname/cert verification | Vulnerable to server impersonation in transit | Verify server, CA, and cert lifecycles |
| Logging full messages by default | Leaks PII, tokens, and business data | Log minimal metadata, mask sensitive fields |
| Granting broad read access to DLQs | Exposes raw data and failed events | Separate ACLs, retention, and replay roles |
| No size or throughput limits | Broker fills disk/RAM, impacting peer tenants | Quotas, size caps, backpressure |
| Treating JSON `producer` field as authentication | Business origin can be spoofed | Bind origin to identity/policy or signatures where needed |
| Assuming broker "exactly-once" covers all side effects | Payments or inventory can execute twice | Enforce idempotency and transactions at business boundaries |
| Never rehearsing credential revocation | Slow containment during leaks | Rotation, revocation, and runbooks |
| Watching only lag/throughput | Misses unauthorized consumers or ACL edits | Audit authn/authz and config changes |

## 20. Hands-On Exercises

**Exercise 1 — Permission matrix:** A system contains Catalog Service, Price Service, Cart Service, and Recommendation Service. Build a table of principals, topics/exchanges/queues, publish/consume operations, groups, data sensitivity, and denied operations. Identify which service needs admin rights and explain why regular business apps do not.

**Exercise 2 — Kafka:** Producer A writes to `orders.created`; Consumer B belongs to group `fraud-detection`. List required resources and operations for A and B. Then define policies denying B from joining another group or A from reading `payments.completed`. Explain how to verify using application principals instead of admin accounts.

**Exercise 3 — RabbitMQ:** One publisher sends to exchange `billing.events`; two queues receive messages under different routing keys. Design vhost, configure/write/read grants, topic routing-key grants if needed, binding rights, and the topology admin identity. What happens if the publisher holds configure permission on everything?

**Exercise 4 — Sensitive data:** `OrderCreated` currently carries email, phone number, full address, and payment token; Analytics needs only `orderId` and status. Design the slimmed payload, filtered stream, retention, read permissions, encryption, and DLQ policy.

**Exercise 5 — Credential leak drill:** Assume a consumer account leaks. Outline revocation steps, permissions to audit, metrics/audits to query, how peer consumers stay online, and safe recovery criteria.

**Exercise 6 — Overload attack:** A valid producer suddenly increases publish rate 100x with huge messages. Define per-principal quotas, max message sizes, connection caps, queue limits, consumer concurrency, DLQ/retry policies, and observability separating broker congestion from business errors.

## 21. Key Takeaways

- **Authentication identifies who the client is; authorization restricts what it may do and on which resources.**
- **Kafka requires modeling topics and consumer groups; RabbitMQ requires modeling vhosts, exchanges, queues, configure/write/read, and routing keys where applicable.** Managed services use their own IAM/resource policies.
- **Producers/consumers use distinct principals with least privilege.** Creating/deleting topology, modifying ACLs, and bulk replays belong to governed roles.
- **TLS, private networks, and storage encryption protect only part of the path.** You still need schema checks, payload validation, verified origin, business authorization, and idempotency.
- **DLQs, backups, headers, schema registries, and logs are all inside the security perimeter.** Protect more than just primary topics.
- **Quotas, size limits, backpressure, retry budgets, and security monitoring** bound damage when clients malfunction or get compromised.
- **Always test both allowed operations and denied operations**, and rehearse credential revocation and stream recovery.

Brokers are central message-transport hubs; security boundaries must hold consistently from connection identity, resource permissions, and message validity through operations and incident response. When each microservice holds only necessary privileges and every processing path enforces explicit limits, the blast radius of a faulty or compromised service shrinks dramatically.