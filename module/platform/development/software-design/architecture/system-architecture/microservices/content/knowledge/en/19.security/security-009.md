# Encryption in Transit, Encryption at Rest, and Key Management in Microservices

In a microservices architecture, sensitive data may travel across browsers, an API Gateway, multiple services, message brokers, databases, caches, object storage, logging pipelines, and backups. An internal connection or a disk inside a private network **is not secure by default**. A security design must protect data while moving, while stored, and especially protect the keys capable of decrypting that data.

Three pillars must work together:

1. **Encryption in transit** — encrypting data on the wire, primarily via TLS; using mTLS when bilateral component authentication is required.
2. **Encryption at rest** — encrypting data on disk, in databases, in backups, or in sensitive fields depending on the threat model.
3. **Key management** — generating, authorizing access to, storing, rotating, revoking, monitoring, and destroying keys at the right time. If an attacker obtains both encrypted data and decryption keys, most encryption protection is lost.

This lesson focuses on combining all three layers in distributed systems, particularly across service boundaries, operational components, and key lifecycles.

## 1. Starting from the Threat Model and Protection Goals

Suppose an e-commerce system includes Order Service, Customer Service, Payment Service, Inventory Service, and Notification Service. Data crosses many boundaries:

~~~text
Browser / Mobile App
        |
      HTTPS
        v
   API Gateway
        |
   TLS / mTLS
        v
   Order Service ---------TLS/mTLS--------> Payment Service
        |                                      |
      TLS                                      TLS
        v                                      v
   Order Database                         Payment Database
        |
    Encrypted backup
        |
   Backup Storage

Order Service -----TLS-----> Message Broker ----TLS-----> Notification Service
        |
  KMS / Key Service
  (issues or unwraps DEK per access policy)
~~~

Scenarios to examine:

- An attacker eavesdrops on or alters traffic between client and gateway, between services, or between service and database.
- Backup files, snapshots, volumes, or data exports fall into unauthorized hands.
- A compromised service tries to request decryption of another service's data.
- Keys leak through source code, environment variables, logs, container images, CI/CD, or operator workstations.
- Certificates expire, KMS becomes unavailable, keys are disabled, or data is encrypted under older key versions.

**Encryption protects confidentiality**; mechanisms like TLS and AEAD also verify message integrity within their scope. However, encryption does not replace user authentication, authorization, input validation, SQL injection defenses, or hardening hosts against compromise. A compromised service holding legitimate decryption permissions can still expose plaintext.

| Asset or Flow | Common Protective Mechanism | Limitations to Remember |
| --- | --- | --- |
| Browser → API Gateway | HTTPS/TLS, valid certificates | HTTPS does not prove the user is authorized for the API |
| Service → Service | TLS, often paired with mTLS and identity policies | With mTLS, each action still requires authorization |
| Service → DB/Redis/Broker | TLS with certificate verification | Private networks do not substitute for TLS |
| DB volumes, block storage | Disk- or storage-layer encryption | Does not block unauthorized queries via an already-permitted app |
| Sensitive data fields | Application-level AEAD and isolated keys | Affects querying, searching, and indexing |
| Snapshots/backups/exports | Separate encryption and access control | Backups may have different key policies and lifecycles than primary data |
| Keys and private keys | Appropriate KMS/HSM/secret manager; IAM, audits | Lost or prematurely destroyed keys can render data unrecoverable |

## 2. Encryption in Transit: TLS Protects a Connection

**TLS (Transport Layer Security)** establishes an encrypted channel between two configured, authenticated endpoints. It prevents eavesdropping and detects tampering in transit.

A proper TLS connection requires:

- **Modern versions and cipher suites:** prefer TLS 1.3; retain strongly configured TLS 1.2 where compatibility demands; disable deprecated protocols and weak ciphers.
- **Certificate chain verification:** endpoints must verify trusted CAs, validity windows, and applicable certificate constraints.
- **Server identity verification:** target DNS name/IP must match the certificate's SAN under the identity verification policy.
- **Never disable certificate checks:** never use trust-all or skip hostname verification to "fix" connection failures in production.
- **Certificate management:** issuance, distribution, expiry monitoring, proactive renewal before expiry, and revocation handling.
- **End-to-end hop coverage:** if TLS terminates at a load balancer, evaluate the hop from load balancer to service separately; never infer end-to-end encryption solely from the browser's HTTPS lock icon.

In microservices, inventory both **north–south traffic** (users/partners entering the system) and **east–west traffic** (service-to-service). Beyond HTTP, connections to gRPC, JDBC, Redis, Kafka, message brokers, object storage, and management services all need appropriate encryption policies.

### TLS Is Not Authorization

TLS confirms the client connected to the right endpoint; mTLS also verifies the calling workload's identity. Yet after authentication, the service must still ask: "Is this identity allowed to view customer X's profile or invoke payment command Y?".

For instance, Order Service holding a valid certificate to call Customer Service does not entitle it to read every profile or export all personal data. Permissions must be bounded by API, data, business scope, and **least privilege**.

## 3. mTLS Between Microservices

**Mutual TLS (mTLS)** requires both sides to present and verify valid certificates. It is a common mechanism for service/workload identity authentication, especially in dynamic environments where service addresses change over time.

~~~text
Order Service                         Payment Service
    |                                       |
    |----- ClientHello / TLS handshake ---->|
    |<---- Server certificate --------------|
    |----- Client certificate ------------->|
    |<---- Mutual identity verification --->|
    |======= Protected TLS channel ========>|
    |      Send authorized requests         |
~~~

Exact handshake sequences depend on TLS version and library; this diagram illustrates core responsibilities.

Two deployment models are common:

**Inside the application:** each service configures its own TLS trust store, key store, peer checks, and certificates. Gives applications direct control, yet requires keeping configs consistent across languages and libraries.

**Via a service mesh or proxy:** sidecars/proxies handle mTLS and rotate workload certificates. Applications still need sound authentication/authorization policies and explicit awareness of where TLS terminates. Never treat mesh settings as proof that every port or off-mesh connection is covered.

Operational mTLS design must answer:

1. Who issues certificates and which CAs are trusted?
2. How does workload identity bind to service accounts, namespaces, or service identities?
3. Who may call whom, on which endpoints? Are matching authorization policies enforced?
4. How are certificates renewed automatically, and how are compromises or expirations handled?
5. During gradual rollout to mandatory mTLS, how are lingering plaintext links detected without causing broad outages?

Never bake private keys into Docker images, repositories, or log pipelines. Private keys and certificates must be provisioned per workload, tightly scoped, and rotatable.

## 4. Encryption at Rest: Picking the Right Protection Layer

**Encryption at rest** applies to persisted data. Multiple layers address distinct risks.

### 4.1. Disk, Volume, and Managed Storage Encryption

Block/object storage and managed databases commonly support storage-level encryption. This provides an essential baseline reducing damage when physical disks, snapshots, or physical replicas are lost. Confirm actual defaults, coverage scope, and who manages the keys.

Limitations: while the database is running and an application holds read rights, the engine decrypts transparently for valid queries. Attackers using DB credentials or exploiting the app can still read plaintext. Disk encryption also does not automatically protect **database dumps, exports, logs, temp files, backups, and replicas**.

### 4.2. Database-Layer Encryption

Transparent Data Encryption (TDE) encrypts on-disk database files transparently to applications. TDE helps protect data files and certain logs/backups per DBMS capabilities.

TDE carries similar query-layer limits: users or apps with `SELECT` rights still receive plaintext. When infrastructure admins or raw DB readers must be prevented from reading a sensitive field, evaluate application-layer encryption.

### 4.3. Application-Layer or Field-Level Encryption

The application encrypts sensitive identifiers, contact info, or secret fields **before writing to the database**, decrypting only when an authorized use case requires it.

Advantages:

- Data is encrypted before entering the database; DB replicas, dumps, and many backups contain only ciphertext for those fields.
- Key usage permissions can be separated between the service and database administrators.
- Keys can be isolated by tenant, data classification, or business domain.

Trade-offs:

- Cannot arbitrarily search, sort, or index random ciphertext like plaintext.
- Requires managing metadata, keys, format versions, decryption permissions, and data migrations.
- If the service holding decryption access is compromised, data accessible to that service remains exposed.
- Plaintext can still appear in memory, logs, traces, responses, or downstream systems if left uncontrolled.

**Never invent deterministic encryption schemes just "to make search easy"**. They leak equality patterns, frequencies, and correlations across values. If lookups are needed, design tokenization, separate indexes, blind indexes, or searchable encryption under dedicated security review. Never treat plain hashes of guessable fields like emails or national IDs as anonymization.

### 4.4. Inventory Overlooked Data Copies

Encrypting the main table is not enough. Account for:

- Backups/snapshots, replicas, temp files, CSV/Excel/PDF exports, attachments, and object storage.
- Queues, dead-letter queues (DLQs), event payloads, outboxes, caches, and search indexes.
- Application logs, audit logs, distributed traces, APM, crash dumps, and debug endpoints.
- Data pipelines, staging/test environments, and copies replicated for analytics.
- Employee laptop disks, downloaded files, and cross-region or cross-account transfers.

For every copy, define owner, retention period, access controls, recovery needs, encryption, and deletion plan.

## 5. Choosing Appropriate Cryptographic Primitives

Do not invent algorithms. Use actively maintained libraries, standard APIs, vetted configurations, and supported key management mechanisms.

### Encrypting Data: Prefer AEAD

**Authenticated Encryption with Associated Data (AEAD)** provides both confidentiality and integrity verification for ciphertext. Common choices include **AES-GCM** or **ChaCha20-Poly1305** where supported by systems/libraries and permitted by policy.

With AES-GCM:

- AES keys must be generated via cryptographically secure randomness with valid lengths (typically 128 or 256 bits).
- **The nonce/IV must be unique per encryption under the same key.** A common approach uses 96-bit CSPRNG nonces, evaluating collision risk against real traffic volume and key lifetimes.
- GCM uses an authentication tag, commonly 128 bits. When tag verification fails, treat it as a **decryption failure**; never return "partial" plaintext.
- **AAD** binds unencrypted yet authenticated context—such as tenant ID, record type, record ID, or schema version. AAD must be reconstructed deterministically from trusted context.
- Never reuse a **(key, nonce)** pair; nonce reuse is catastrophic for GCM.
- Store nonce, tag/ciphertext, algorithm version, key ID, and required decryption metadata. Nonces are not secret, yet must not be altered arbitrarily.

For ultra-high-volume systems or environments where nonce uniqueness is hard to guarantee, have a cryptography specialist review the scheme; never "patch" GCM by using timestamps or predictable IDs as nonces.

### Hashing, Signatures, and Encryption Are Three Different Things

| Need | Mechanism |
| --- | --- |
| Keep data confidential and decrypt when authorized | Encryption such as AEAD |
| Store user passwords | Salted **password hashing** with appropriate work factor (e.g., Argon2id; alternatives per system) |
| Verify a message signed by an authorized party | Digital signature / MAC per trust model |
| Check integrity of public files | Cryptographic hash, paired with signatures when origin proof is needed |

Passwords must never be "encrypted and decrypted" for authentication. Use proper password hashing with unique per-password random salts and upgradable work factors.

A **signed JWT (JWS)** does not mean its payload is encrypted. Never place secrets inside JWT payloads merely because the token is signed or travels inside a private network; transport still requires TLS.

## 6. Why Key Management Determines Encryption Effectiveness

Encryption keys are high-sensitivity assets. Common mistakes that nullify encryption include:

- Storing keys in the same table as ciphertext or inside source repositories.
- Sharing a single key across all services, tenants, environments, and data classes.
- Granting decryption permissions broader than business need.
- Omitting key versions, leaving no record of which key encrypted which row.
- Lacking rotation procedures, compromise playbooks, or backup key recovery.
- Logging keys, tokens, plaintext, or sensitive payloads on error.

Core responsibilities of a **KMS** (Key Management Service) and **HSM** (Hardware Security Module) include protecting key material, access control, performing cryptographic operations or key wrapping/unwrapping, auditing, and lifecycle policies. HSMs provide hardware-enforced key boundaries whose exact properties vary by device/service. Not every KMS shares identical APIs, quotas, SLAs, or key-export rules.

A **Secret Manager** suits storing/distributing operational secrets like DB credentials, API keys, and private keys under access control. Do not confuse it with data-encryption key management: encryption keys also require versioning, cryptographic usage policies, rotation, recovery, and ciphertext formatting.

### Separating Key Permissions by Responsibility

Example:

- Order Service has **encrypt and decrypt** permissions only on order fields it owns.
- Notification Service receives only the data required to dispatch alerts, holding no permission to decrypt full payment records.
- Operators can monitor KMS health without holding permission to export keys or read plaintext.
- Rights to edit key policies, use keys, and schedule key deletion are separated; sensitive actions are audited.

KMS permissions are only one layer. The application must still authenticate users and authorize record/use-case access **before requesting decryption**.

## 7. Envelope Encryption: Separating Data Keys from Key-Protecting Keys

**Envelope encryption** is a highly effective pattern in microservices.

- **DEK (Data Encryption Key):** key encrypting the actual data, e.g., AES-256-GCM.
- **KEK (Key Encryption Key):** key wrapping/protecting DEKs, typically retained and governed inside the KMS.
- **Wrapped DEK:** the DEK encrypted under the KEK, which may be stored alongside ciphertext if allowed by policy.

~~~text
                  KMS / KEK
                     |
               Generate data key
                     |
       +-------------+-------------+
       |                           |
   Plaintext DEK                Wrapped DEK
       |                           |
  AES-GCM encrypt                  |
       |                           |
   Ciphertext + Nonce + Tag + Wrapped DEK + Key ID
                     |
                   Storage

Decrypt:
Read envelope -> KMS unwraps DEK per policy -> AES-GCM decrypt
              -> Verify authentication tag/AAD -> Plaintext
~~~

Typical write flow:

1. Service authenticates and authorizes the write operation.
2. Service requests a DEK or obtains one via KMS-supported APIs.
3. Service encrypts plaintext with AEAD, a unique nonce, and stable AAD.
4. Service persists ciphertext, nonce, key ID, wrapped DEK, format version, and required metadata.
5. Service minimizes plaintext/DEK lifetime in memory and keeps both out of logs.

Typical read flow:

1. Verify caller is authorized to read the record and decryption is needed.
2. Read envelope; validate version/algorithm/metadata per policy.
3. Call KMS to unwrap the DEK under authorized workload identity.
4. Decrypt with AEAD and context-matched AAD; invalid tags must fail.
5. Use plaintext strictly within needed scope, never forwarding to logs/traces or unauthorized services.

Envelope encryption avoids exporting the KEK outside key management boundaries and permits rotating the KEK and **rewrapping DEKs** under suitable conditions without immediately re-encrypting all underlying data. However, **rotating a KEK does not rotate a DEK**. If a DEK itself leaked, rewrapping alone does not mitigate exposure: mint a new DEK and re-encrypt affected data.

Illustrative storage layout:

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyId": "orders-prod-key-v3",
  "wrappedDek": "<base64-wrapped-key>",
  "nonce": "<base64-random-nonce>",
  "ciphertext": "<base64-ciphertext-with-tag>",
  "aadSchema": "orders-field-v1"
}
~~~

Bracketed strings are placeholders, not real keys. Real systems may use shared single-tier keys, per-record DEKs, or per-group DEKs; the choice depends on sensitivity, KMS call limits, scale, tenant isolation, cost, and rotation policy.

## 8. Java Example: Field-Level Encryption with AES-GCM

The example below illustrates encryption/decryption primitives. **The `SecretKey` must come from a KMS or trusted DEK provider**; production code must never hardcode keys, embed keys in source, or roll its own KMS.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

record EncryptedField(
    String algorithm,
    String keyVersion,
    String nonceB64,
    String ciphertextB64
) {}

public final class FieldEncryption {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";

    private FieldEncryption() {}

    public static EncryptedField encrypt(
        String plaintext,
        SecretKey dek,
        String keyVersion,
        byte[] aad
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(
            plaintext.getBytes(StandardCharsets.UTF_8)
        );

        return new EncryptedField(
            "AES-256-GCM",
            keyVersion,
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(ciphertextAndTag)
        );
    }

    public static String decrypt(
        EncryptedField value,
        SecretKey dek,
        byte[] aad
    ) throws GeneralSecurityException {
        if (!"AES-256-GCM".equals(value.algorithm())) {
            throw new GeneralSecurityException("Unsupported algorithm");
        }

        byte[] nonce = Base64.getDecoder().decode(
            value.nonceB64()
        );
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce");
        }

        byte[] ciphertextAndTag = Base64.getDecoder().decode(
            value.ciphertextB64()
        );

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.DECRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);

        byte[] plaintext = cipher.doFinal(ciphertextAndTag);
        return new String(plaintext, StandardCharsets.UTF_8);
    }
}
~~~

This example assumes the DEK is a **256-bit AES key** provisioned by KMS and accurately mapped to `keyVersion`. Java appends the GCM authentication tag at the end of the byte array returned by `doFinal`.

In real integrations:

- **Never accept a client-chosen `keyVersion`** that could force weak keys or cross-domain keys. The service selects keys by policy and records which version was used.
- `EncryptedField` here is illustrative; a full envelope also stores a wrapped DEK or secure key lookup, format version, and metadata fields.
- AAD should bind verified record context, e.g., tenant ID + field type + record ID, using an unambiguous byte encoding.
- Moving a record across tenants or record IDs invalidates the old AAD—this is intentional protection. Data migration requires decrypting and re-encrypting under policy.
- Tampered ciphertext, wrong AAD, or wrong DEK fails GCM verification. **Never attempt decryption ignoring authentication tags or return default plaintext.**
- Validate Base64, payload sizes, metadata, and format versions at API boundaries; catch and map exceptions without exposing plaintext or key internals.
- In larger systems, adopt envelope-encryption SDKs/libraries supporting KMS, versioning, rotation, and memory handling; this snippet illustrates AEAD API usage rather than a full production cryptography service.

### Binding AAD to the Right Tenant and Record

For example, Order Service builds AAD from **backend-verified values**:

~~~java
byte[] aad = (
    "tenant=" + authenticatedTenantId + "\n" +
    "type=order.privateNote\n" +
    "order=" + persistedOrderId
).getBytes(StandardCharsets.UTF_8);
~~~

Never construct AAD from an unverified client-sent tenant ID; otherwise attackers could swap ciphertexts across access scopes. AAD is not encrypted, so include only appropriate metadata and never place secrets inside AAD.

## 9. Key Lifecycle: Creation, Usage, Rotation, Revocation, Destruction

A key is more than "present or absent". Manage its full lifecycle explicitly:

| Phase | Decisions Required |
| --- | --- |
| Creation | Who may create? Which algorithm, key length, and randomness source? For which tenant/data domain? |
| Activation | Which workloads may encrypt/decrypt? Are production and test separated? |
| Usage | Are audits, quotas, access controls, and ciphertext versioning enforced? |
| Rotation | When to stop encrypting new data with old keys? Will old data be rewrapped or re-encrypted? |
| Retire from write | May old keys still decrypt during transition or backup restores? |
| Incident revocation | Blast radius, access-cutoff rules, key replacement, auditing, and notifications? |
| Final destruction | Have retention windows expired with no backups/data still needing the key? Who approves? |

### Rotation vs. Re-Encryption

**Rotate KEK:** switch to a new key version for wrapping DEKs; existing wrapped DEKs may require rewrapping per KMS capabilities, key model, and policy. Automatic provider rotation does not automatically update application metadata or stored ciphertexts.

**Rotate DEK:** generate a fresh data key and re-encrypt records or record batches within scope. This can be I/O-heavy, requiring batched migrations, safe retries, throttling, resumability, and progress telemetry.

**Rotate TLS certificates/private keys:** issue a new keypair/certificate, distribute valid trust chains, maintain an overlap period, and retire old certs once clients update. Never let certificate expiration cause a fleet-wide outage.

**Revocation upon compromise:** assess whether plaintext could have been read; an exposed key can still decrypt historical data wherever old ciphertexts survive. Changing only a key ID or swapping KEKs while an exposed DEK persists is insufficient.

**Key destruction / crypto-shredding:** renders data undecryptable, yet is virtually irreversible. Account for backups, retention rules, legal holds, and recovery requirements. Never destroy keys before confirming retained data has been migrated and verified.

### Zero-Downtime Key Rollout Strategy

A common rollout pattern:

1. Create and approve the new key version.
2. Start **writing new records with the new key**, keeping read rights for the old key.
3. Migrate/rewrap/re-encrypt historical records in checkpointed batches.
4. Measure remaining records referencing the old key and test backup restoration.
5. Transition the old key to read-only / disallow new encryptions.
6. Destroy only after all dependencies expire and retention policies are satisfied.

Store key ID/version and envelope format on every record or in a trusted catalog. Never assume "all records use the latest key".

## 10. Key Isolation and Trust Boundaries in Microservices

If every service receives the same key, compromising one service exposes all data across the system. Partition keys by **data domain, environment, sensitivity, and administrative boundary**.

Illustrative layout:

| Component | Data to Keep Confidential | Appropriate Key Access |
| --- | --- | --- |
| Customer Service | Customer profiles and contact details | Keys/data in the Customer domain only |
| Payment Service | Permitted payment tokens/components | Keys/data in the Payment domain only; adhere to payment standards |
| Order Service | Sensitive order notes or contents | Keys/data in the Order domain only |
| Notification Service | Minimal details needed to dispatch alerts | No permission to unlock payment records |
| Analytics Service | Minimized/aggregated datasets | Scoped to approved datasets; avoid blanket decryption rights |

When one service needs another service's data, prefer authorized APIs, tokenization, or minimized events. Avoid sharing DEKs across multiple services merely to save API calls.

Surrounding controls alongside KMS policies:

- Workload identity and short-lived credential issuance.
- IAM/roles on services, KMS, databases, object storage, and backups.
- Network policies restricting reachable endpoints.
- No shared admin accounts across environments.
- Audits on all sensitive operations: policy edits, key disabling, anomalous decrypts.
- Break-glass procedures with approval, time bounds, documented reason, and post-review.

## 11. Spring Boot Integration and Service Operations

In Java/Spring Boot services, separate responsibilities clearly:

~~~text
Controller / API Handler
          |
   Application Service
          |
     Data Protection
     (encrypt/decrypt)
          |
     Key Provider -----> KMS / HSM
          |
     Repository --------> Encrypted DB field

HTTP/gRPC client ------> TLS/mTLS config and peer validation
Secrets/certificates --> Runtime secret delivery / rotation
Logs/Metrics/Tracing --> Sanitized telemetry
~~~

The **Data Protection component** handles encrypt/decrypt at business boundaries, owning schemas and AAD; the **Key Provider** handles fetching/unwrapping DEKs by key ID and environment; the **Repository** persists ciphertexts/envelopes. This separation prevents individual controllers from calling `Cipher` directly or reading secrets off disk.

Applications should configure and test:

- Inbound HTTPS/TLS and outbound TLS to every dependency; trust stores free of unnecessary CAs.
- Hostname verification always enabled; certificate validation must fail on invalid peers.
- Client certs/private keys delivered securely at runtime; key store passwords never checked into source.
- Automated certificate renewal and handshake verification after key/cert updates.
- Timeouts, connection pools, bounded retries, and fail-safe behavior when KMS is unavailable.
- Clear error reporting when core functions cannot run; never write stack traces exposing secrets.

Secrets in environment variables may serve as temporary injection, yet still risk leaking in process dumps, ops tools, or logs. For production, prefer runtime secret delivery with access control and rotation; never place secrets in committed `application.yml`.

## 12. When TLS, KMS, or Decryption Fails

Security mechanisms need explicit failure behavior. "Falling back to plaintext so the system keeps running" is usually a severe design flaw.

| Incident | Safe Behavior to Choose |
| --- | --- |
| Expired or hostname-mismatched TLS cert | Refuse connection; alert and restore certificate |
| Peer cert outside trust domain | Never skip verification; investigate config or identity |
| KMS temporarily unavailable for encrypt/decrypt | Halt sensitive operation, return controlled error, or park reliably persisted async work |
| KMS denies due to missing permission | Never use a broader fallback key; audit and fix policy via normal change flow |
| Modified ciphertext, bad GCM tag, or AAD mismatch | Treat as unauthenticated data; fail decryption and investigate source |
| Old key missing during backup restore | Run key/backup recovery workflow per policy; never guess keys |
| Confirmed key compromise | Contain, revoke permissions, rotate affected keys, assess historical data |
| Rolled out new key while old services remain | Maintain bounded backward-read compatibility; roll out and migrate by version |

Short-lived in-memory DEK caching can reduce latency and KMS call volume in some designs, provided you evaluate **access control, cache scope, lifetime, eviction/revocation, and compromise impact**. Never cache plaintext keys to disk or share one cluster-wide key cache indiscriminately.

For payments or critical data mutations, if required encryption/decryption cannot execute, choose **fail closed** or a durably persisted pending state. Never silently write plaintext, fall back to hardcoded keys, or auto-switch to `"insecure"` mode.

## 13. Observability, Alerting, and Auditability

Algorithmically sound encryption still fails under poor operations. Signals to track include:

- **TLS:** handshake failures, certificate validation errors, expiring certificates, connections using non-compliant protocols/ciphers.
- **mTLS:** share of inter-service traffic protected, connections lacking valid workload identity, cert issuance/rotation events.
- **KMS:** encrypt/decrypt/unwrap latency, permission denials, throttling, unavailability, anomalous call spikes per service or operation type.
- **Encryption at rest:** coverage percentage across data/backups, records still on old key versions, migration/rewrap errors.
- **Data protection:** AEAD tag verification failures, AAD/schema mismatches, unauthorized accesses to sensitive fields, secret exposure incidents.

Telemetry must suffice for operations **without logging plaintext, passwords, tokens, DEKs, private keys, or sensitive payloads**. Key IDs may appear in audits per policy; avoid high-cardinality values or unnecessary identifiers in metric labels.

Alerts should distinguish operational outages blocking legitimate traffic/decryption from potential security breaches. Maintain runbooks for expired certs, KMS outages, misconfigured key policies, anomalous decryption spikes, accidental key deletion, and restoring encrypted backups.

## 14. Security and Resilience Testing

Testing goes beyond encrypting and decrypting back to the original string. Critical test scenarios:

1. **TLS server wrong SAN or untrusted CA:** client refuses connection.
2. **mTLS missing client cert or wrong identity:** only policy-permitted endpoints allow access.
3. **TLS terminated at gateway:** verify downstream hops remain protected per design.
4. **Modify nonce, ciphertext, tag, or AAD:** decryption fails; never returns partial plaintext.
5. **Copy ciphertext to another tenant:** application denies via authorization and AAD checks.
6. **KMS denies decrypt permission:** service cannot escalate using higher-privilege credentials.
7. **KMS timeout/quota:** never falls back to plaintext; deadlines and retries do not exhaust resources.
8. **Rotation:** new data uses new key version while historical data remains readable during transition.
9. **Restore from old backup:** matching key versions remain available per retention and access rules.
10. **Log leaks:** traces, exceptions, debug output, and audits expose no sensitive data.
11. **Copies in caches/queues/exports:** copies adhere to encryption and lifecycle rules.
12. **High load:** KMS call budgets, connection pools, and caches avoid bottlenecks.

For cryptographic primitives, rely on trusted test vectors and vetted libraries; for systems, run integration tests and controlled fault injection to verify permissions, failure modes, and recovery.

## 15. Common Misconceptions

**"HTTPS at the Gateway means the whole system is encrypted."** TLS protects one hop at a time. If the gateway sends plain HTTP to backend services, that hop lacks the initial HTTPS protection.

**"Inside Kubernetes/VPC means no TLS is needed."** Private networks reduce risk yet do not guarantee absence of compromised workloads, misconfigurations, or traffic sniffing.

**"Having mTLS means a service can call any API."** mTLS authenticates the workload; it does not replace action- or data-level authorization.

**"Enabling TDE means DBAs or apps with query rights cannot read the data."** TDE primarily protects storage files; authorized readers still receive plaintext.

**"Encrypting passwords and storing the private key securely is enough."** Password verification needs salted password hashing with proper cost parameters, never reversible decryption.

**"Changing the key ID rotates the key."** Rotation must change underlying key material or wrapping properly, manage historical data, and govern retention.

**"Ciphertext can always be decrypted with the latest key."** Historical data is normally bound to specific key versions; retain metadata and access to matching versions.

**"If KMS goes down, temporarily disable encryption."** Failing open violates security guarantees; when data cannot be protected, never store or transmit plaintext as a default fallback.

**"AES-GCM just needs random nonces; occasional collisions don't matter."** Reusing a nonce under the same key can break GCM security; manage nonces, scope, and key lifecycles strictly.

## 16. Rollout Workflow for a New Microservice

A practical sequence:

1. **Classify data.** Identify secrets, personal data, tokens, metadata, retention periods, and applicable regulations.
2. **Draw data flows.** List every transmission hop, storage point, copy, backup, and data consumer.
3. **Define the threat model.** Who could capture traffic, storage, or credentials, or compromise a service? What assurance level is expected?
4. **Enable TLS everywhere required.** Verify peer identity, CA, SAN, and cipher policy; apply mTLS for workloads when designed.
5. **Choose at-rest layers.** Storage/DB encryption as baseline; application-level encryption where deeper boundaries are needed.
6. **Pick AEAD and envelope schema.** Define algorithm, version, nonce, tag, AAD, key version, and storage format.
7. **Design key policies.** KMS/HSM, DEK/KEK, tenant/service/environment isolation, permissions, audits, backups, and break-glass procedures.
8. **Design rotation and recovery.** Set lifetimes, rewrap/re-encrypt paths, historical data handling, and destruction criteria.
9. **Design fail-safe behavior.** KMS failures, invalid certs, tampered ciphertext, or missing keys must yield clear handling without exposing data.
10. **Test and observe.** Test connection rejections, permission denials, key rotation, backup restores, and certificate alerts.
11. **Pre-launch review.** Inspect logs, queues, exports, caches, and test fixtures; update runbooks and team ownership.

## 17. Applied Scenario

A system has three services: Customer, Order, and Notification. Customer stores phone numbers; Order needs to display masked phone numbers to authorized staff; Notification sends SMS via an external provider. All run inside one Kubernetes cluster, share a database server, and take daily backups.

Propose:

- Which connections need TLS/mTLS? If the API Gateway terminates TLS, what must be checked on the hop behind it?
- Should phone numbers be encrypted at storage, application layer, or both? Which components can still see plaintext?
- Which service should hold KMS decrypt permissions? Should one DEK be shared across all three services?
- How do you minimize data sent to Notification and the SMS provider?
- When Customer rotates keys, how does Order keep reading older data during transition?
- If KMS goes down, what is the safe behavior for viewing and sending notifications?

**Illustrative solution:** TLS protects all external hops and inter-service hops per policy; mTLS authenticates workloads where applied. Storage encryption protects volumes/backups, while application-level AEAD restricts reading phone numbers from raw database tables. Customer owns decryption rights and can expose an API returning masked numbers to Order; Notification receives only minimal permitted details to dispatch SMS over protected channels under an explicit data contract. Rotation stores key ID/version, writing under the new key while temporarily reading under the old key; when KMS is unavailable, never drop encryption or return unauthenticated data—fail safely or hold work in a pre-designed durable queue.

---

**Key takeaway:** Data security in microservices is a system of trust boundaries. **TLS protects transit; encryption at rest protects stored copies; key management governs who can turn ciphertext back into plaintext.** Only when all three layers are designed alongside identity, authorization, operability, and data lifecycles does encryption deliver real-world protection.