# Service-to-Service Authentication Using Workload Identity or mTLS

In microservices, one API often calls several internal APIs before returning a response. If a system relies solely on IP addresses, DNS names, an internal network, or a shared API key, the receiving service struggles to answer: **"Is the authorized workload actually calling me?"**. A compromised container can impersonate another service, steal shared secrets, and move laterally across systems.

**Workload identity** provides a verifiable identity for a running process, container, pod, or service. **Mutual TLS (mTLS)** is a TLS mechanism providing bilateral certificate authentication while encrypting traffic. These two concepts are closely related yet distinct: workload identity answers **who is calling**, while mTLS provides a way to **prove that identity over the transport channel**. After authentication, the system must still decide **what that identity is permitted to do**.

This lesson sits in the context of inter-microservice security: from threat modeling, identity selection, credential issuance/rotation flows, verification at the receiver, and authorization policies, to operations and failure handling.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Distinguish authentication, authorization, encryption, workload identity, service account, mTLS, and token.
- Explain how mutual authentication works in a TLS handshake and the limits of "mTLS is enabled".
- Describe how workload identities are provisioned, proved, rotated, and revoked.
- Compare X.509 certificates, SPIFFE X.509-SVID, JWT-SVID, and OAuth/OIDC workload tokens by scenario.
- Design service-to-service authentication and authorization following **zero trust** and **least privilege** principles.
- Apply the model to Kubernetes, service meshes, Java/Spring applications, and systems calling external services.
- Verify the system via logs, traces, security tests, and certificate/token incidents.

## 2. Problem Statement and Threat Model

Suppose an ordering system consists of:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |         \
  |          \----> Inventory Service
  v
Payment Service ----> Payment Provider
  |
  v
Order Database
~~~

Suppose the internal API `POST /internal/payments/charge` is reserved exclusively for Order Service. If Payment Service accepts any request coming from a private IP range or merely checks a header `X-Service-Name: order`, an actor controlling another container in the cluster can send requests impersonating Order.

Risks to consider:

1. **Service spoofing:** a process claims to be Order Service without cryptographic proof.
2. **Lateral movement:** a compromised workload calls internal APIs not intended for it.
3. **Credential leakage:** a shared API key is written into logs, images, environment variables, tickets, or config copies.
4. **Eavesdropping or traffic tampering:** traffic across nodes/clusters/VPCs traverses infrastructure that is not unconditionally trusted.
5. **Conflating user and service privileges:** a service holds valid credentials yet uses them to perform actions on behalf of a user beyond permitted scope.
6. **Compromise at the identity issuer:** an attacker can request credentials for another workload if workload attestation is weak.
7. **Over-broad trust:** a trusted CA issues certificates to many services, and the receiving system blindly accepts every certificate signed by that CA.

A sound design addresses **transport protection**, **identity proof**, and **action control at the receiving service**. Firewalls, network policies, and network segmentation remain useful for reducing attack surface, yet do not replace workload identity authentication.

## 3. Distinguishing Core Concepts

| Concept | Question Solved | Example |
|---|---|---|
| **Workload** | What is the running entity? | Pod `orders-api`, Java process `payment-service`. |
| **Workload identity** | Under what verified name is the running entity recognized? | `spiffe://prod.example/ns/orders/sa/orders-api`. |
| **Authentication (AuthN)** | Can the caller prove that identity? | Verifying a client certificate or JWT signature. |
| **Authorization (AuthZ)** | What actions may the authenticated identity perform on which resources? | Only `orders-api` may call `POST /internal/charge`. |
| **TLS** | Is the channel protected and the server authenticated? | Client verifies the server's certificate. |
| **mTLS** | Are both client and server authenticated in the TLS handshake? | Payment checks Order's cert; Order checks Payment's cert. |
| **Service account** | What is the platform-managed operational identity? | Kubernetes `ServiceAccount` bound to a Deployment. |
| **Credential** | What proof lets a workload demonstrate its identity? | Private key + X.509 cert, signed JWT. |
| **Trust anchor** | What root of trust verifies the proof? | Accepted CA, trusted issuer/JWKS. |
| **Principal** | What verified identity does the system use to evaluate policy? | URI SAN in a certificate or verified `sub` in a token. |

**Do not use DNS names as proof of client identity.** DNS assists routing; identity must be anchored to cryptographic proof and a trustworthy issuance process. Likewise, "request came over a private network" is merely path information, not authentication.

One party may carry two distinct identities: the **workload identity** of Order Service and the **end-user identity** of the ordering customer. Never conflate them. When Order Service calls Payment on behalf of a user, check both the service's right to call Payment and the user's right to perform the corresponding business action, per contract.

## 4. How Does mTLS Work?

In standard TLS, the client verifies the server certificate to reduce the risk of connecting to an impostor server. In **mTLS**, the server also requests a client certificate and verifies it. In TLS 1.3, handshake message details differ from TLS 1.2, yet the bilateral verification responsibilities remain the same.

~~~text
Order Service (client)                        Payment Service (server)
        |                                                |
        | -- ClientHello -------------------------------> |
        | <--------------- TLS handshake / server cert -- |
        | -- Verify server chain, SAN, validity --------> |
        | <--- Request client certificate (mTLS) -------- |
        | -- Client cert + proof of private key --------> |
        |                                                |
        |     Both sides verify trust chain, identity,    |
        |     algorithms, and acceptance conditions       |
        | <======== Encrypted channel established ======> |
        | -- POST /internal/charge ---------------------> |
        | <---- Policy checks principal + action -------- |
        | <---------------- HTTP response --------------- |
~~~

In practice, the handshake can be handled completely by the TLS library; the application receives the connection only after success. Having a TLS session **does not mean** the application has authorized every API.

Three distinct checks are commonly conflated:

1. **Valid certificate:** the chain is signed by an allowed trust anchor, is not expired, and satisfies applicable technical constraints.
2. **Expected identity:** the certificate belongs to the specific intended service—for example, a URI SAN with the matching SPIFFE ID—rather than merely "any cert signed by this CA".
3. **Right permission:** that service is authorized to invoke the specific route and operation in the current context.

A trust store accepting a cluster-wide CA without caller-source policies turns every workload holding a valid cert into a "trusted user" of the API.

## 5. Designing Service Identities

Identities that remain stable by **role/workload** are generally far more useful than identities tied to IP addresses or random Pod names. For example:

~~~text
spiffe://prod.example/ns/orders/sa/orders-api
spiffe://prod.example/ns/payment/sa/payment-api
spiffe://prod.example/ns/inventory/sa/inventory-api
~~~

With SPIFFE, the general structure is `spiffe://<trust-domain>/<workload-path>`; the path portion is governed by the organization and identity issuer under consistent rules. The example URIs above illustrate mapping namespaces and service accounts; Kubernetes does not issue them automatically simply by naming a service account that way.

Identity design must answer:

- **What constitutes a workload?** Each deployment, each service account, each environment, or each release?
- **Which trust domain issues identities?** Separate production from development so test-environment credentials cannot be accepted in production.
- **Who receives which identity?** Require workload attestation based on trusted platform metadata rather than letting applications self-declare arbitrary names.
- **When does an identity change?** Renaming a workload, moving namespaces, changing service accounts, splitting teams, or migrating clusters.
- **Which specific identity do policies reference?** Use verifiable principals; avoid overly broad wildcards.
- **Is federation across trust domains needed?** Cross-cluster, multi-cloud, and external partners require explicit cross-domain trust establishment.

Avoid giving every service the same identity simply to ship faster. If Order, Payment, and Reporting all share the `default` ServiceAccount with a single common role, auditing and containing lateral movement become difficult.

## 6. Forms of Workload Identity Provisioning

### 6.1. X.509 Certificate Bound to a Workload

A workload holds a private key and a certificate containing its identity, signed by a trusted CA. During an mTLS connection, the private key proves possession of the credential; the receiver validates the chain, SAN, and policy.

**Advantages:** mutual channel authentication, usable across HTTP/gRPC and TLS-based protocols; the private key does not need to leave the runtime environment. **Limitations:** requires managing certificate issuance, expiration, trust bundle distribution, TLS configuration, and rotation.

A certificate is only useful when the SAN identity and chain map accurately to a principal. Common Name (CN) must not be treated as a substitute for SAN in modern designs.

### 6.2. SPIFFE X.509-SVID

SPIFFE defines a workload identity format. An X.509-SVID is a certificate carrying a SPIFFE ID in a URI SAN, paired with a private key and trust bundle. A system like SPIRE can issue short-lived SVIDs after attesting nodes and workloads.

~~~text
Node / Agent attestation
         |
         v
Workload identity issuer (e.g., SPIRE Server)
         |
         v
Workload Agent or local Workload API
         |
         v
Workload receives X.509-SVID + private key + trust bundle
         |
         v
mTLS connection and SPIFFE ID verification
~~~

Key point to remember: **SPIFFE is the identity specification; SPIRE is a popular implementation**. You do not have to run SPIRE to adopt workload-identity design. Many service meshes integrate certificate issuance using their own or compatible standards.

A certificate with a valid SPIFFE ID still requires the peer to verify the **specific permitted identity**, not merely the trust domain.

### 6.3. JWT-SVID or Service-to-Service JWT

A workload may present a signed JWT expressing its identity to call an API. The recipient verifies the signature and claims, then maps them to a principal.

Key fields usually include:

- `iss`: issuer actively trusted by the receiving system.
- `sub`: workload identity, a stable identifier per contract.
- `aud`: token target, which must match the called API.
- `exp` and `nbf`: expiration and not-before timestamps.
- `iat`: issuance time, useful for token age checks.
- `kid` in header: helps select the verification key from a trusted issuer; never turn a client-supplied URL into a trusted key source.

**JWT-SVID** is a token profile adhering to SPIFFE, not synonymous with arbitrary platform-issued JWTs. A validly signed token with the wrong issuer or wrong audience must be rejected. JWTs are typically **bearer credentials**: whoever possesses the token within its lifetime can use it unless additional proof-of-possession or binding controls are applied. Therefore, protect tokens from logging and unintended reuse.

### 6.4. Kubernetes ServiceAccount Tokens

Kubernetes can supply tokens bound to a ServiceAccount via TokenRequest / projected volumes. Modern tokens carry bounded lifetimes, audiences, and binding metadata unlike legacy long-lived secret tokens. An API outside Kubernetes should accept such tokens only after establishing trust with the issuer, validating claims, and understanding token lifecycles.

Example Pod bound to a dedicated service account using a narrow-audience projected token:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-example
  namespace: orders
spec:
  serviceAccountName: orders-api
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/orders:1.0
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/workload
          readOnly: true
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: payments.internal
              expirationSeconds: 3600
~~~

This is an illustrative projected-volume token configuration. `audience: payments.internal` is **valid only** if Payment's verifier is configured to accept that exact audience. When the runtime rotates the token, the application must reload the new token via appropriate file-reading mechanisms rather than caching the startup value forever. Production deployments require their own namespaces, images, and security policies.

**A ServiceAccount token does not automatically establish mTLS.** It can be used as an assertion to exchange for other short-lived credentials via token exchange/workload identity federation, or to call APIs enforcing matching JWT authentication policies.

### 6.5. Workload Identity Federation with Cloud IAM

A workload running on Kubernetes or another platform can exchange platform-issued credentials for short-lived cloud provider access tokens, avoiding static long-lived cloud access keys. General pattern:

~~~text
Pod/VM workload
  -> token or assertion from trusted issuer
  -> Security Token Service / IAM federation
  -> short-lived token with appropriate scope, audience, and role
  -> Cloud API
~~~

The critical rule is tightly binding **issuer + subject + audience + role conditions**. Never treat all tokens from the same issuer as having identical rights. Cloud accounts/roles can be assigned per workload; the Pod identity is not necessarily identical to the cloud principal, because an exchange and mapping step sits between them.

## 7. How Do Workload Identity and mTLS Complement Each Other?

| Approach | Caller Verification | Channel Security | Key Points to Watch |
|---|---|---|---|
| IP allowlist only | Depends on network address | None unless TLS is enabled | IPs do not prove workload identity and break easily in dynamic clusters. |
| One-way TLS + shared API key | Server via TLS; client via shared key | Yes | A leaked key lets an attacker impersonate many callers; hard to scope and rotate. |
| One-way TLS + workload JWT | Client via token, server via cert | Yes | Must verify issuer, signature, audience, expiry, policy; bearer tokens can be stolen. |
| mTLS with identity in client cert | Both via TLS certificates | Yes | Requires SAN/principal validation, authorization, rotation, and trust bundles. |
| mTLS + JWT/user token | Both channel and token identity per contract | Yes | Two proofs serve different layers; avoid assuming they always share one principal. |
| Service mesh-managed mTLS | Bilateral proxies authenticate workloads | Yes between proxies | Apps must trust only the right proxy and identity context; protect the proxy-to-app hop. |

There is no mutually exclusive choice between "mTLS or workload identity". mTLS commonly **uses a workload identity expressed in a certificate**. Conversely, workload identity can also be proved via tokens over one-way TLS.

Choose the implementation based on system requirements: protocols, client/server control, data sensitivity, service count, credential issuance infrastructure, and operational capacity.

## 8. Credential Lifecycle: From Provisioning to Revocation

An authentication system must operate reliably through workload creation, Pod restarts, node changes, network faults, and compromises.

### 8.1. Bootstrap: How Does a Workload Initially Prove Who It Is?

This is the root of the trust chain. A workload lacking a certificate cannot simply declare "I am Payment Service" and ask a CA to mint a cert for that name.

Issuance typically relies on **workload attestation**:

1. The platform launches the workload with managed metadata, such as cluster, namespace, service account, and node.
2. An agent/issuer verifies platform-generated evidence rather than a plain text string sent by the app.
3. Policy maps valid evidence to a specific workload identity.
4. The issuer mints a short-lived certificate/token and delivers it to the workload over a controlled channel.
5. The workload uses the credential to authenticate to peers; peers verify the trust bundle and identity.

The risk lies in **issuing the wrong identity at the start**. If any Pod can attach a privileged service account or spoof node attestation evidence, a textbook TLS handshake still fails to guarantee the caller is the expected workload.

### 8.2. Protecting Private Keys and Tokens

- Keep secrets out of images, Git, CI logs, crash dumps, and world-readable paths.
- Issue separate credentials per workload; never share one private key cluster-wide.
- Use volumes/secret managers/agents with least-privilege access, favoring automatically rotated credentials.
- For private keys, restrict file permissions and readable processes; with HSM/KMS/TPM, consider signing without exporting the key where supported.
- Never log tokens, `Authorization` headers, private keys, or sensitive certificate material in application logs.
- Restrict `exec`/debug access to Pods and read access to mounted credentials; a compromised container can generally use whatever credentials are mounted into it.

### 8.3. Rotation and Expiration

Short-lived credentials reduce exposure duration upon compromise, but raise reliability requirements on the issuer and rotation pipeline. Ensure:

- New certificates/tokens appear **before** old versions expire.
- TLS clients/servers and connection pools reload new credentials as supported by their libraries. Never assume updating a file on disk automatically updates existing connections.
- Trust bundles maintain an overlap window during CA rotation before controlled removal of the old root.
- Monitoring tracks metrics/alerts for `certificate_expiry_seconds`, token refresh errors, issuer availability, and handshake failures.
- Temporary issuer outage behavior has an explicit policy: keep using still-valid credentials within bounds, **never skip verification**.

### 8.4. Revocation

With short-lived certificates, short lifetimes limit exposure but **do not constitute immediate revocation**. You may need to revoke trust, adjust authorization policies, isolate compromised workloads, or stop the issuer from minting new credentials. CRL/OCSP mechanisms can help in some PKIs, though you must know whether clients/proxies actually check them. For JWTs, issued tokens generally remain valid until expiry if verifiers only check signatures; immediate invalidation requires dedicated strategies such as revocation, denylists, short TTLs, or extra state checks.

## 9. Authentication Flow for an Order → Payment Call

Example design:

~~~text
[1] Order Pod/sidecar holds identity:
    spiffe://prod.example/ns/orders/sa/orders-api

[2] Payment Pod/sidecar holds identity:
    spiffe://prod.example/ns/payment/sa/payment-api

[3] Order calls payments.internal over TLS/mTLS.

[4] Order verifies server certificate:
    chain + validity + expected Payment name/identity.

[5] Payment verifies client certificate:
    chain + validity + Order identity.

[6] Payment maps the verified identity to a principal.

[7] Policy:
    principal = orders-api
    method    = POST
    path      = /internal/charge
    action    = allow

[8] Service enforces business checks: valid order,
    user/tenant permissions, idempotency, limits...
~~~

**Authentication does not automatically grant business-level authorization.** Permitting Order Service to initiate a charge request does not entitle it to read financial reports, retrieve full card details, or issue refunds.

At step [4], depending on the protocol, server verification may rely on the service's DNS SAN or SPIFFE ID with an appropriate trust bundle. Define expected identities precisely; accepting any cert from a CA is rarely sufficient.

At step [7], policies must evaluate the principal produced by the mTLS/JWT verifier, **never reading caller-supplied names from arbitrary headers**.

## 10. Enforcing Authorization Policies After Authentication

A policy can be written on a "permit only declared communication relationships" model:

| Caller Identity | Resource / Operation | Decision |
|---|---|---|
| `spiffe://prod.example/ns/orders/sa/orders-api` | `POST /internal/charge` | Allow when business checks pass |
| `spiffe://prod.example/ns/orders/sa/orders-api` | `GET /internal/payments/export` | Deny |
| `spiffe://prod.example/ns/reporting/sa/reporting-api` | `GET /internal/payments/summary` | Allow if within reporting role |
| `spiffe://prod.example/ns/inventory/sa/inventory-api` | `POST /internal/charge` | Deny |
| Unauthenticated | Any protected internal API | Deny |

Separate three policy layers:

1. **Transport authentication:** connections are accepted only when proving valid identity.
2. **Service-to-service authorization:** which caller identity may invoke which API/method.
3. **Business authorization:** whether the user, tenant, order, account, amount, and business state permit the action.

For instance, Order Service may be allowed to call Payment Service, yet a user only has rights on orders within their own tenant. Relying solely on workload permissions lets an attacker abuse an Order endpoint to turn Order into a "privileged proxy", creating a **confused deputy** vulnerability.

Good policies default to deny, are version-controlled, and are tested like business logic. Avoid broad regex service-name allowlists or inferring permissions just because services share a namespace.

## 11. Implementing mTLS via a Service Mesh

A service mesh can handle certificates, TLS handshakes, identity propagation, policies, and telemetry at the data plane. Applications focus on business logic while proxies manage transport security mechanics.

~~~text
Order App
    |
    v
Order Proxy -- mTLS [X.509 workload cert] --> Payment Proxy
                                                   |
                                                   v
                                             Payment App
~~~

Illustrative example with Istio: enforce STRICT mTLS on traffic entering the Payment namespace and permit only the right workload to call the charge API. Verify API/resource versions against the running mesh before applying.

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: payment-strict-mtls
  namespace: payment
spec:
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payment-allow-orders-charge
  namespace: payment
spec:
  selector:
    matchLabels:
      app: payment-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            methods: ["POST"]
            paths: ["/internal/charge"]
~~~

**Understand the limits of this example:**

- `STRICT` requires mesh traffic within policy scope to use mTLS. Flipping from plaintext to STRICT before migrating all callers can disrupt services.
- Example principals use Istio's SPIFFE-like identity format; trust domain and service account values must match the real cluster.
- An `ALLOW` policy restricts by declared selector, principal, and route; other workloads/routes matching the selector receive no access unless matched. Concurrent policies also affect outcomes and must be evaluated together.
- Method/path policies require the proxy to inspect L7 HTTP; for raw TCP or unparsed traffic, choose compatible capabilities and policies.
- Proxies may terminate TLS before speaking over loopback to the app; protect the app ↔ proxy boundary rather than assuming every byte from network to app logic stays inside one TLS session.
- Ingress, egress, jobs, health probes, and third-party clients may follow different paths and must be accounted for in the migration plan.

When a mesh exposes `source.principal`, the application should trust that value only if it originates from a protected proxy and cannot be forged by clients—e.g., over secure local channels with headers stripped/overwritten under proxy control. If the application has traffic paths bypassing the proxy, header-based identity trust can be defeated.

## 12. Applications Handling mTLS Without a Mesh

Without a service mesh, the HTTP/gRPC server and client themselves manage TLS.

Illustrative Spring Boot Servlet server enabling client-certificate authentication (demonstrates mechanism only; certificates and truststores must be provisioned externally):

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/payment-server.p12"
    key-store-type: "PKCS12"
    key-store-password: "change-by-secret-management"
    trust-store: "file:/run/secrets/payment-trust.p12"
    trust-store-type: "PKCS12"
    trust-store-password: "change-by-secret-management"
    client-auth: need
~~~

**Never place real passwords in configuration files or repositories.** Values shown here are illustrative placeholders; real deployments require secret injection/secret managers and rotation. `client-auth: need` enforces a client certificate at the TLS layer, yet does not replace policy checks on **SAN identity** and **API permissions**.

In a Servlet application where the TLS connector has already verified the client certificate, the certificate chain is available in request attribute `jakarta.servlet.request.X509Certificate`. Never write a custom "certificate verifier" from HTTP headers carrying cert names sent by clients; rely on the platform's trust manager and certificate path validation. Once TLS succeeds, extract the verified SAN to map to a principal and apply authorization policies.

Illustrative sketch separating component responsibilities:

~~~java
// Logic sketch, not a hand-rolled X.509 verifier.
void authorizeCharge(VerifiedPeer peer, HttpRequestView request) {
    // VerifiedPeer is created only by TLS/identity middleware that
    // verified chain, validity window, and URI SAN against trust policy.
    if (!peer.spiffeId().equals(
            "spiffe://prod.example/ns/orders/sa/orders-api")) {
        throw new AccessDeniedException("caller is not orders-api");
    }

    if (!request.method().equals("POST")
            || !request.path().equals("/internal/charge")) {
        throw new AccessDeniedException("operation not allowed");
    }

    // After service AuthZ, still verify user/tenant/order.
}
~~~

On the client side, **both key material and trust material** are needed:

- `KeyManager` proves client identity using private key + client certificate.
- `TrustManager` verifies the server chain.
- Verify the expected server name/identity per contract and never disable hostname verification.
- Configure connection pools and TLS session resumption so rotation does not keep stale credentials alive beyond policy.
- Avoid custom TLS code; never install "trust all certificates" to work around handshake errors.

If mTLS terminates at an API gateway, clarify whether the backend trusts the gateway's verified identity or also requires mTLS on the hop behind the gateway. **TLS terminating at a gateway does not by itself prove caller identity on connections behind the gateway**.

## 13. Authenticating with Workload JWTs Over One-Way TLS

Sometimes service-to-service APIs support only OAuth/JWT and one-way TLS. This pattern can still enforce workload identity if tokens are properly issued and verified.

~~~text
Order workload
  -> acquire/exchange token with aud=payment-api
  -> HTTPS Authorization: Bearer <token>
  -> Payment:
       client checks TLS server identity
       verify issuer + token signature + timestamps + audience
       map subject to service principal
       verify endpoint call permissions
~~~

The receiver must verify at least:

1. Valid signature from keys configured for a trusted issuer.
2. Exact `iss`; reject issuers outside the allowlist.
3. `aud` matching the receiving resource, preventing tokens meant for Inventory from being replayed at Payment.
4. `exp`, `nbf`, reasonable clock skew, and allowed signing algorithms.
5. Trusted `sub`/identity claim per issuer and contract, never inferred from an unverified token.
6. Scope/role/permission matching the method and resource after authentication.

Illustrative claims example:

~~~json
{
  "iss": "https://identity.prod.example",
  "sub": "spiffe://prod.example/ns/orders/sa/orders-api",
  "aud": "payment-api",
  "iat": 1794441600,
  "nbf": 1794441600,
  "exp": 1794441900
}
~~~

Epoch timestamps in the example are illustrative only; clients must use real issuer-minted tokens. Avoid "decoding a JWT and trusting claims" without verifying its signature; merely parsing payload JSON is not authentication.

In Spring Security Resource Server, configuring an issuer handles JWT verification against trusted keys; however, **audience and service-specific authorization** typically must be configured/checked explicitly per API policy. Never treat a validly signed JWT as sufficient permission to call every endpoint.

For high-risk APIs, consider short-lived tokens, narrow-audience token exchange, and appropriate replay protections. mTLS and JWT can be combined: mTLS proves the channel peer identity while the JWT conveys delegated identity or scoped claims per contract. When combined, specify the permitted relationship between the peer identity and token subject.

## 14. Service Identity Differs from User Identity

A single request can involve two layers:

~~~text
User A
  -- User A's access token --> API Gateway
  -- request context --> Order Service (Order identity)
  -- mTLS/workload JWT --> Payment Service
~~~

Four independent questions must be answered:

1. How did the Gateway authenticate user A?
2. Is Order permitted to call Payment?
3. Does Payment receive valid, trustworthy user context or a delegated token?
4. Is user A authorized to pay for this order, tenant, and payment method?

Do not blindly forward raw user access tokens to every service; a token may have the wrong audience and excessive scope. Use token exchange or a delegated token minted specifically for Payment, with matching scope, audience, and lifetime. If passing user claims in internal headers, trust headers only when set by a trusted gateway/proxy that strips client-sent values and protects subsequent hops.

A common mistake is thinking: "Payment authenticated Order via mTLS, so every payment sent by Order is valid". Workload authentication identifies the caller; it does not replace user authorization or business invariants.

## 15. Designing Trust Domains and Multi-Cluster Communication

Within a single cluster, many systems choose one trust domain for workloads. Across multiple clusters, regions, or clouds, distinguish:

- **Same trust domain:** may share governed trust anchors/issuers; still verify specific principals.
- **Separate trust domains:** require explicit federation or cross-domain trust mechanisms with identity-mapping allowlists.
- **Production vs. staging:** minimize any chance staging credentials could be trusted in production.
- **Partner/external services:** typically require separate boundaries, gateways, mutual auth, or scoped token federation; never import a partner's trust root across the entire mesh.

Example:

~~~text
prod.example               partner.example
Order Service ------------> Partner Gateway
     |                            |
  prod CA                  partner trust root
     +---- federation / gateway trust policy ----+
~~~

Federation does not mean every principal from the peer domain holds permissions. Enforce rules such as "only identity X from trust domain Y may call operation Z". Trusting an overly broad bundle turns a compromise in one domain into unauthorized access across the other.

## 16. Relationship Between mTLS, NetworkPolicy, RBAC, and Zero Trust

**mTLS does not replace other defensive layers:**

- **NetworkPolicy/firewalls:** restrict reachable paths; a workload that never needs a database should be blocked at the network layer too.
- **Workload identity + AuthN:** cryptographically verify the peer's real identity.
- **Service authorization:** allow only valid service/route/method pairs, default deny.
- **Business authorization:** verify specific user/tenant/object/action rules.
- **Secrets/IAM:** restrict access to tokens, certs, data, and cloud resources.
- **Audit/telemetry:** detect spoofing, policy denials, certificate anomalies, and suspicious behavior.

"Zero trust" does not mean every request is always denied; it means **never granting trust merely for residing inside an "internal" network**. Identity, trust posture, and permissions must be proved at the right boundaries.

For example, Kubernetes RBAC governs which Pods/ServiceAccounts may interact with the Kubernetes API. It is **not by default** the policy for Payment Service's `POST /internal/charge` endpoint. Enforcing that requires a mesh `AuthorizationPolicy`, gateway policy, or application-level authorization.

## 17. Mechanisms for Extracting and Verifying Actual Identity

Do not stop at checking "a certificate file exists" or "the mesh dashboard says mTLS enabled". Verify the **authenticated peer identity** at the decision point.

Logical sequence for mTLS:

~~~text
TLS library / proxy:
  1. Verify certificate chain + validity + acceptable CA
  2. Verify key usage / certificate purpose as appropriate
  3. Verify expected server identity / peer identity
  4. Extract verified principal

Policy engine:
  5. Match principal against caller allowlist
  6. Match route, method, scope, and resource context
  7. Allow or reject

Application:
  8. Check user, tenant, and business invariants
  9. Process request or return safe error
~~~

TLS-layer checks are typically handled by standard libraries or meshes; applications should not reimplement chain validation. If a proxy verifies the client certificate and forwards identity via headers, the receiver must guarantee external clients cannot reach it directly to forge headers. A safer pattern reads the principal from an authentication context/API managed by trusted middleware with a clear trust boundary.

With HTTP/2 and gRPC, connections can be reused across many requests. The mTLS channel principal must still be bound accurately to each request; application tokens may vary per request, so user identity cannot be inferred from connection state alone.

## 18. Observability: Tracking Identities and Authentication Failures

Measure both security and operational health:

| Signal | Questions Answered |
|---|---|
| TLS handshake failures | Expired certs, wrong CA, SAN mismatch, or protocol incompatibility? |
| Peer identity / principal | Which services are actually calling which services? |
| Authorization denied | Which policy denied which API on which operation? |
| Token validation errors | Wrong issuer, audience, signature, `exp`/`nbf`, or JWKS refresh issues? |
| Cert rotation / issuance | Are credentials rotating on schedule? |
| Certificate expiry margin | How soon do critical certs or trust bundles expire? |
| mTLS coverage | What share of inter-workload traffic is mTLS-protected? |
| Sidecar/issuer availability | Is identity issuance or validation becoming a single point of failure? |

In distributed tracing, record the **verified service principal** at auditable boundaries while bounding data size and cardinality. Never include access tokens, private keys, session tickets, sensitive certificate payloads, or `Authorization` headers in logs or traces. Reference service, namespace, policy ID, route, and allow/deny outcome instead.

An mTLS handshake failure can terminate **before any HTTP request reaches the application**, so collect logs and metrics from proxies, ingress, and TLS libraries; looking solely at app logs misses handshake failures.

Distinguish failure categories:

- **Authentication failure:** inability to prove identity (invalid cert/token), typically blocked at TLS/proxy or returned as 401 in HTTP auth layers.
- **Authorization failure:** valid identity lacking permission, typically 403 at HTTP layers.
- **Business failure:** valid identity and API permission, yet order/business state disallows the action; map errors per contract.
- **Infrastructure failure:** issuer/JWKS/agent unavailable, rotation errors, or handshake faults; track separately rather than lumping everything into "403".

## 19. Incremental Rollout Strategy on a Running System

Flipping all traffic to STRICT mTLS in one step can break health probes, legacy services, batch jobs, or external clients. A practical roadmap:

**Step 1 — Inventory calls:** tabulate caller → callee, protocol, environment, route, method, credential source, and TLS termination points.

**Step 2 — Select identity model:** decide how identities map to service accounts/workloads, trust domains, CAs/issuers, lifecycles, and boundaries.

**Step 3 — Set up credential issuance:** implement workload attestation, cert/token issuance, refresh, rotation, and expiry monitoring.

**Step 4 — Enable authentication in staging/canary:** verify client/server identity, handshakes, chains, SANs, and latency/CPU overhead; never disable verification to work around errors.

**Step 5 — Record real call relationships:** measure which principals call which APIs; turn findings into explicit allowlists reviewed with each service owner.

**Step 6 — Apply authorization incrementally:** prioritize sensitive endpoints, enforce intentional default deny, test rollouts, and keep controlled policy rollback paths.

**Step 7 — Disable plaintext/legacy credentials:** once all valid callers have migrated and been observed, close bypass routes and retire obsolete shared keys.

**Step 8 — Ongoing operations:** rehearse rotation, trust-root changes, issuer outages, compromised workloads, cert expiration, and failovers.

During transition, permissive mode can measure coverage before enforcing STRICT, yet must have a clear end date. Never treat a mode allowing plaintext as the final security posture.

## 20. Common Mistakes

1. **Believing a private network is enough:** internal hosts can still contain compromised workloads. Verifiable identity is needed.
2. **Giving every service the same credential:** leaking one key opens access across many services. Use separate credentials and principals.
3. **Checking only for a valid CA:** every service signed by that CA can call every other service. Enforce identity matching and authorization.
4. **Trusting `X-Service-Name` headers from clients:** headers are easily spoofed. Trust only principals asserted by verified verifiers/proxies.
5. **Disabling hostname/SAN validation because setup is hard:** opens MITM paths despite TLS encryption. Fix identity and trust configuration instead.
6. **Using tokens with the wrong audience:** a token issued for one API is accepted by another. Verifiers must enforce `aud`.
7. **Using long-lived unrotated tokens/certs:** widens leak damage. Use short-lived credentials with active rotation.
8. **Assuming Kubernetes RBAC protects service APIs:** Kubernetes RBAC does not replace application/mesh AuthZ.
9. **Enabling mesh mTLS while leaving bypass paths open:** apps can still be reached on raw ports or accept spoofed headers. Lock down bypasses.
10. **Passing user tokens down to every service:** wrong audience and excessive exposure. Use targeted delegated tokens.
11. **Treating handshake timeouts as business errors:** monitor TLS, certificate, and issuer failures separately for accurate remediation.
12. **Failing open when the issuer fails:** drops authentication right when trust signals vanish. Design fallbacks using only currently valid credentials and explicit policies.
13. **Believing mTLS solves all permissions:** a valid mTLS connection can still hit the wrong endpoint if AuthZ is overly broad.
14. **Never testing rotation:** systems run fine until certs expire, then suffer simultaneous outages. Test rotation and set early expiry alerts.

## 21. Authentication and Authorization Testing

Test scenarios must cover both valid paths and rejection cases.

| Scenario | Expected Outcome |
|---|---|
| Order holds valid cert and is permitted to call Payment | Connection succeeds; allowed route succeeds. |
| Missing client certificate when mTLS is required | TLS handshake/connection rejected. |
| Self-signed client cert from CA outside trust bundle | Connection rejected. |
| Cert signed by trusted CA, but principal is Inventory | AuthN may pass; Payment charge AuthZ must deny. |
| Expired or not-yet-valid cert | TLS validation fails. |
| Server cert identity does not match expected Payment identity | Client rejects server without bypassing validation. |
| Validly signed JWT with wrong `aud` | Token rejected. |
| Expired JWT or untrusted issuer | Token rejected. |
| Caller sends `X-Verified-Service` without proof | No permissions granted. |
| User holds valid token but does not own the order | Denied at business authorization. |
| Cert rotation during live traffic | New connections authenticate with new credential with minimal disruption per design. |
| CA/issuer temporarily unavailable | Unverified credentials are not minted; incident is observed and handled per policy. |
| Client outside mesh attempts direct call to app port | Blocked by topology/network enforcement or app-level auth. |
| Cross-cluster principal outside allowlist | Even with cross-domain trust, operation is denied. |

End-to-end tests must run workloads in production-like environments because most issues arise in sidecars, certificate lifecycles, routing, and network boundaries. Policy unit tests help, yet do not prove traffic is actually mTLS-protected.

## 22. Case Study: A New Service Wants to Call Payment

The Reporting team needs to query transaction statuses from Payment to build reports. Payment currently lets Order call `POST /internal/charge` over mTLS. Reporting asks: "Let us reuse Order's certificate so we can ship faster."

**How to handle it:**

1. Do not share Order's credentials with Reporting. Establish a distinct identity, e.g., `spiffe://prod.example/ns/reporting/sa/reporting-api`.
2. Clarify required APIs: `GET /internal/payments/summary` or `GET /internal/payments/{id}`, tenant filters, and sensitive-data read rights.
3. Provision Reporting with its own cert from the issuer bound to its own service account; enable rotation.
4. Add a policy allowing only Reporting's identity to call approved read endpoints. Do not grant charge/refund rights.
5. If requests carry user or tenant context, enforce corresponding business authorization; never treat workload identity as blanket data access.
6. Write tests: Reporting reads valid summaries; Reporting calling charge is denied; an impostor lacking Reporting's valid cert is blocked.

**Desired architectural outcome:** a credential leak in Reporting does not open payment-charging privileges like Order's; Payment retains per-principal, per-operation audit trails.

## 23. Applied Exercise

A cluster hosts four workloads:

~~~text
orders/orders-api
payment/payment-api
inventory/inventory-api
analytics/reporting-api
~~~

Payment requires these rules:

- Only `orders/orders-api` may call `POST /internal/charge`.
- Only `analytics/reporting-api` may call `GET /internal/summary`.
- `inventory/inventory-api` may not call any Payment endpoint.
- All internal service-to-service connections must use mTLS.
- Never accept requests merely because they arrive from private addresses.

**Questions:**

1. Assign explicit workload identities to all four services within a production trust domain.
2. If all four hold valid certs from the same CA, can Payment check only the CA and allow all requests through?
3. If a request from Reporting has valid mTLS yet calls `POST /internal/charge`, at which step must it be handled?
4. Is a JWT with `sub=orders-api` and `aud=inventory-api` valid to call Payment?
5. When Payment rotates its CA or a certificate expires, what operational checks prevent downtime?

**Reference Hints:**

- Each service requires its own principal bound by the issuer via workload attestation, e.g., `spiffe://prod.example/ns/orders/sa/orders-api` and `spiffe://prod.example/ns/analytics/sa/reporting-api`.
- Validating a certificate merely proves the peer holds a trusted identity; it grants no operation permissions.
- Reporting calling charge must be denied at service authorization even if the mTLS handshake succeeds.
- The token audience does not match Payment, so the verifier must reject it.
- Verify trust bundle overlap, client/server rotation, certificate expiry alerts, and fresh connection validation during rollout.

## 24. Principles to Carry into Real Designs

When discussing security architecture, require diagrams to answer five items:

~~~text
Caller identity  -> How are credentials issued?
Trust anchor     -> Who is trusted to issue and verify identities?
Transport        -> On which hops are connections authenticated/encrypted?
Authorization    -> Which principal may call which APIs/actions?
Lifecycle        -> How are credentials rotated, revoked, and observed?
~~~

Missing any one item quickly reduces a design to "we turned on TLS" or "every service in the cluster is trusted". With all five in place, engineering teams can govern service-to-service access verifiably, narrow privileges during incidents, and protect both data in transit and business actions.

**Key message:** Authentication between microservices must rest on cryptographically proved workload identities, never mere presence on an internal network. mTLS is a strong mechanism for mutual authentication and channel protection; workload tokens suit many API and identity federation scenarios. Whichever mechanism you pick, always **verify the exact principal, enforce least-privilege authorization, protect credentials, and operate controlled rotation and trust revocation**.