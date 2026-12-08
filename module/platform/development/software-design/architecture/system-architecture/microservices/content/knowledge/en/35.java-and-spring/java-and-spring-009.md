# Running a Multi-Service Learning Environment with Docker Compose

## 1. Objectives

When learning Java, Spring Boot, and Microservices architecture, a service rarely runs in isolation. An API may need a database, a cache, a message broker, another service, and observability tooling. If learners have to install PostgreSQL, Redis, and RabbitMQ manually, configure ports, create users, build schemas, and launch every application by hand each time they study, they spend more time fighting environment setup than understanding business flows.

**Docker Compose** lets you declare a group of related containers in a configuration file, connect them via networks, attach volumes, and describe dependencies. With a few commands, learners can spin up, observe, stop, and recreate a multi-service environment on their local machine.

This lesson builds a reproducible, debuggable environment close enough to how components communicate in a distributed system. The example features two Spring Boot applications—Catalog Service and Order Service—along with two separate databases, Redis, and RabbitMQ.

After this lesson, readers can:

- Explain the roles of Docker Engine, images, containers, networks, volumes, and Compose projects.
- Design a local multi-service topology with clear data boundaries.
- Declare services, builds, images, ports, environments, networks, volumes, and healthchecks.
- Understand service discovery via Compose internal DNS.
- Distinguish host ports from container ports, and why localhost inside a container is not the host machine.
- Use depends_on and healthchecks properly without confusing startup order with stable readiness.
- Configure Spring Boot to connect to databases, Redis, and message brokers via environment variables.
- Manage local configurations, secrets, persistent data, and profiles.
- Start services, follow logs, run commands inside containers, and troubleshoot common errors.
- Write smoke tests and integration tests for a multi-service environment.
- Clean up environments deliberately without accidentally wiping data meant to be kept.
- Distinguish a Compose learning environment from a production deployment platform.

YAML examples and commands target Docker Compose V2 and modern Docker Engine. Image, JDK, Spring Boot, and tool versions should be pinned per actual project environment; values in this lesson are educational examples, not default production configs.

## 2. Why Do We Need a Reproducible Multi-Service Environment?

An illustrative system might include:

~~~text
                  Browser / API Client
                          |
              +-----------+-----------+
              |                       |
              v                       v
       Catalog Service          Order Service
              |                       |
       +------+-----+            +----+------+
       |            |            |           |
       v            v            v           v
   Catalog DB     Redis       Order DB    RabbitMQ
                                           |
                                           v
                                  Event Consumers
~~~

Catalog Service manages product information. Order Service creates orders and emits events. Each service has its own database; Redis caches catalog reads; RabbitMQ carries events between services.

A useful local environment should:

- Stand up cleanly from a freshly cloned repository.
- Not depend on learners remembering which terminal to open first.
- Use consistent port and hostname conventions.
- Persist data across container restarts.
- Expose health statuses showing when dependencies are ready.
- Make logs accessible per service.
- Allow running a single service separately when debugging.
- Provide a clear way to reset data.
- Never require production credentials.
- Avoid exposing databases or management UIs publicly when unnecessary.

Compose provides a centralized declarative way to manage these components while keeping each container's lifecycle and logs separate.

## 3. What Are Docker and Docker Compose?

### 3.1. Docker Engine

Docker Engine provides the runtime to build and run containers. A container is an isolated OS process built using operating system isolation primitives, backed by an image as its filesystem and runtime base.

Key concepts:

- **Image:** immutable bundle containing the filesystem, runtime, and metadata needed to instantiate containers.
- **Container:** a running or stopped instance of an image.
- **Volume:** storage managed by Docker that can outlive container lifecycles.
- **Bind mount:** maps a host path directly into a container.
- **Network:** communication channel connecting containers and the host per configuration.
- **Registry:** service storing and distributing images.
- **Dockerfile:** instructions to build an image.

Containers are not full virtual machines. They share the host kernel, so security and isolation must be understood in light of the underlying platform.

### 3.2. Docker Compose

Docker Compose declares and manages multi-container applications. A Compose file describes:

- Which services to run.
- Which images to pull or build from source.
- Which ports to publish.
- Which environment variables to inject.
- Which networks containers join.
- Which volumes persist data.
- Healthchecks and startup dependencies.
- Which services start only under specific profiles.

Common command:

~~~bash
docker compose up -d
~~~

Compose reads the default configuration file (typically compose.yaml or docker-compose.yml), creates required networks/volumes, and starts services.

### 3.3. Compose Projects

A Compose project groups resources under a project name. If two different directories run Compose with different project names, their networks/volumes/resources remain scoped separately per project.

Project names can be set via `-p`, `COMPOSE_PROJECT_NAME`, top-level `name` in the file, or the directory name per Compose rules. Use a stable name to avoid accidentally spawning multiple local databases and losing track of which one is active.

## 4. Preparing Tools

On a development machine, you need:

1. Docker Desktop on Windows/macOS, or Docker Engine + Compose plugin on Linux.
2. Docker Compose V2, invoked via `docker compose`.
3. Git to clone repositories.
4. JDK/Maven or Gradle if running applications directly from an IDE.
5. An IDE such as IntelliJ IDEA or VS Code.
6. An API client such as curl, an IDE HTTP client, or Postman.
7. Sufficient disk space for images, volumes, and logs.

Verify installation:

~~~bash
docker --version
docker compose version
docker info
~~~

If `docker info` cannot reach the daemon, verify Docker Desktop/Engine is running and the user has permission to access the Docker socket/daemon.

### 4.1. Windows and WSL2

On Windows, Docker Desktop normally runs Linux containers via the WSL2 backend. Standardize where repositories live and how filesystems are accessed; building inside the WSL2 filesystem generally offers better performance for Linux containers.

Notes:

- Use `/` slashes in Compose paths to avoid cross-platform differences.
- Avoid mounting directories with vast numbers of small files from slower filesystems if hot reload lags.
- Check line endings of shell scripts; LF works cleanly inside Linux containers.
- Never assume `C:\...` paths work verbatim inside containers.
- Avoid running multiple Docker daemons simultaneously without tracking which context is active.

Inspect Docker context:

~~~bash
docker context ls
docker context show
~~~

### 4.2. Pinning Versions

A learning environment should specify tested versions of Docker Compose, JDK, Spring Boot, PostgreSQL, Redis, and RabbitMQ. Avoid using the `latest` tag for every image if reproducibility matters.

Version tags can still be updated in registries in some cases; for stricter immutability, pin image digests. Balance reproducibility with keeping up with security patches.

## 5. Repository Structure for a Learning Environment

An intuitive layout:

~~~text
java-microservices-lab/
├── compose.yaml
├── .env.example
├── .gitignore
├── README.md
├── catalog-service/
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/
├── order-service/
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/
├── infra/
│   ├── postgres/
│   └── rabbitmq/
├── scripts/
│   ├── wait-for-lab.sh
│   └── smoke-test.sh
└── docs/
    ├── architecture.md
    └── troubleshooting.md
~~~

You do not need to create every directory upfront. Add components as lessons introduce them.

Roles:

- compose.yaml: defines local topology.
- .env.example: sample environment variable template with no real secrets.
- .gitignore: excludes .env, local data, logs, and IDE files from Git.
- catalog-service/: Catalog source and Dockerfile.
- order-service/: Order source and Dockerfile.
- infra/: dependency initialization configs if needed.
- scripts/: repeatable tasks such as smoke tests.
- docs/: diagrams and operational guides.

Keeping the Compose file at the root gives newcomers a clear entry point. As environments grow, split by profiles or use multiple documented Compose override files.

## 6. Defining Topology and Data Boundaries

Before writing YAML, list components and responsibilities:

| Component | Responsibility | Storage |
|---|---|---|
| catalog-service | Product and category APIs | catalog-db |
| order-service | Order creation and order status | order-db |
| catalog-db | Data owned by Catalog | Dedicated named volume |
| order-db | Data owned by Order | Dedicated named volume |
| redis | Catalog read-model cache | Named volume as needed |
| rabbitmq | Event broker across services | Dedicated named volume |
| API client | Calls APIs from host | No volume needed |

Two services must never write directly to one shared database schema merely because they share a PostgreSQL server. Two databases with separate privileged users work nicely in a lab to demonstrate data ownership; moving toward production, separating instances, clusters, or schemas depends on isolation and operational requirements.

### 6.1. Not Every Dependency Needs a Container

Some components can run on the host or use mocks:

- Run Spring Boot in the IDE on the host while DB and broker run in Compose.
- Use Testcontainers for automated integration tests rather than keeping the whole stack running constantly.
- Use WireMock/mock servers for external providers.
- Start observability profiles only when needed.

Choose setups that highlight the boundaries being taught without unnecessary complexity.

## 7. Sample Compose File for Two Spring Boot Services

A relatively complete example:

~~~yaml
name: java-microservices-lab

services:
  catalog-db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD: ${CATALOG_DB_PASSWORD:?Set CATALOG_DB_PASSWORD in .env}
    volumes:
      - catalog-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    networks:
      - lab-network

  order-db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: ${ORDER_DB_PASSWORD:?Set ORDER_DB_PASSWORD in .env}
    volumes:
      - order-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    networks:
      - lab-network

  redis:
    image: redis:7.4
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - lab-network

  rabbitmq:
    image: rabbitmq:3.13-management
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq
    ports:
      - "127.0.0.1:15672:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 20s
    networks:
      - lab-network

  catalog-service:
    build:
      context: ./catalog-service
      dockerfile: Dockerfile
    environment:
      SERVER_PORT: 8080
      SPRING_DATASOURCE_URL: jdbc:postgresql://catalog-db:5432/catalog
      SPRING_DATASOURCE_USERNAME: catalog
      SPRING_DATASOURCE_PASSWORD: ${CATALOG_DB_PASSWORD:?Set CATALOG_DB_PASSWORD in .env}
      SPRING_DATA_REDIS_HOST: redis
      SPRING_DATA_REDIS_PORT: 6379
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: 5672
      SPRING_RABBITMQ_USERNAME: labuser
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}
    ports:
      - "127.0.0.1:8081:8080"
    depends_on:
      catalog-db:
        condition: service_healthy
      redis:
        condition: service_healthy
      rabbitmq:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q --spider http://127.0.0.1:8080/actuator/health/readiness || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10
      start_period: 30s
    networks:
      - lab-network

  order-service:
    build:
      context: ./order-service
      dockerfile: Dockerfile
    environment:
      SERVER_PORT: 8080
      SPRING_DATASOURCE_URL: jdbc:postgresql://order-db:5432/orders
      SPRING_DATASOURCE_USERNAME: orders
      SPRING_DATASOURCE_PASSWORD: ${ORDER_DB_PASSWORD:?Set ORDER_DB_PASSWORD in .env}
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: 5672
      SPRING_RABBITMQ_USERNAME: labuser
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_PASSWORD:?Set RABBITMQ_PASSWORD in .env}
    ports:
      - "127.0.0.1:8082:8080"
    depends_on:
      order-db:
        condition: service_healthy
      rabbitmq:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q --spider http://127.0.0.1:8080/actuator/health/readiness || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10
      start_period: 30s
    networks:
      - lab-network

volumes:
  catalog-db-data:
  order-db-data:
  redis-data:
  rabbitmq-data:

networks:
  lab-network:
    driver: bridge
~~~

This is an educational example; verify image tags are available in your registry and compatible with your CPU architecture. `wget` must exist inside the application image for the healthcheck to succeed; if the runtime image omits it, use an available check or move readiness checks out of the container layer. The Spring Boot Actuator readiness endpoint must also be enabled and exposed on the checked port.

Compose does not create application business schemas automatically. Configure Flyway/Liquibase or an initialization step per service. RabbitMQ credentials here are strictly for the local lab.

### 7.1. Why Does Each Service Have Its Own Database?

Order Service must not directly query Catalog's products table simply because both run on the same machine. When Order needs product names/prices, it calls the Catalog API or saves an order-time snapshot per business contract.

Separating databases demonstrates:

- Data ownership.
- Independent migrations.
- Scoped access privileges.
- Per-service schema evolution.
- Bounded blast radius.
- The difference between transactional data and read models.

In a lightweight lab, two logical databases could sit inside one PostgreSQL container to save RAM, provided learners recognize that as a lab optimization rather than true isolation of two database clusters.

## 8. Creating Local Environment Files

Compose interpolates variables from the shell environment and a default `.env` file. Create `.env.example`:

~~~dotenv
CATALOG_DB_PASSWORD=local-catalog-password
ORDER_DB_PASSWORD=local-order-password
RABBITMQ_PASSWORD=local-rabbit-password
~~~

Copy to `.env` on the development machine and adjust local values:

~~~bash
cp .env.example .env
~~~

In PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Add `.env` to `.gitignore`:

~~~gitignore
.env
.env.*
!.env.example
target/
.idea/
.vscode/
*.log
~~~

Run `docker compose config` to inspect the resolved YAML after interpolation. This command prints substituted variable values—never share outputs containing secrets.

### 8.1. Do Not Confuse .env with Container Environment Variables

`.env` is primarily used by Compose to interpolate the Compose file itself. Variables present in `.env` are not automatically injected into containers. To pass values into a container, declare `environment` or `env_file` on the service.

Example:

~~~yaml
services:
  catalog-service:
    env_file:
      - .env
~~~

This passes every variable into the container, potentially exposing unrelated secrets. For labs, explicitly listing each variable under `environment` makes clear which service requires which setting.

### 8.2. Compose Secrets in Local Environments

Compose supports mounting secrets into containers per config, yet secret storage and protection depend on the host environment. With file-backed local secrets, the source file still sits on the host filesystem; Compose does not turn it into a production secret manager.

Never commit secret files. In real deployments, use a secret manager or platform credential store supporting rotation, auditing, and least privilege.

### 8.3. Never Use Production Credentials in a Lab

Local data gets wiped, dumped, shared, or pasted into issue trackers. Use mock accounts with minimal privileges. Never point local containers at a production database by pasting real passwords into `.env`.

## 9. Service Discovery and Internal DNS

Compose creates a network for services. Containers sharing a network reach one another by service name.

In the example:

- Catalog Service connects to catalog-db:5432.
- Order Service connects to order-db:5432.
- Both services connect to RabbitMQ via rabbitmq:5672.
- Catalog connects to Redis via redis:6379.

Names like catalog-db, rabbitmq, and redis are internal DNS names inside the Compose network.

**Never use localhost to call another container.** Inside catalog-service, localhost refers to the Catalog container itself. Thus:

~~~text
jdbc:postgresql://localhost:5432/catalog
~~~

is normally wrong inside a container unless the database runs inside that same container—an anti-pattern for this topology.

Correct configuration:

~~~text
jdbc:postgresql://catalog-db:5432/catalog
~~~

### 9.1. From Host to Container

If Compose publishes:

~~~yaml
ports:
  - "127.0.0.1:8081:8080"
~~~

then:

- Host calls http://localhost:8081.
- Containers on the network call http://catalog-service:8080.
- Host port is 8081.
- Container port is 8080.

These two ports can differ. Do not configure Spring Boot to listen on 8081 just because the host mapping is 8081; the containerized app still listens on 8080 here.

### 9.2. Do Not Publish Database Ports Unless Needed

Omitting `ports` on catalog-db blocks direct host access via localhost:5432, while containers on the same network still connect via catalog-db:5432.

When connecting an IDE/database tool from the host, temporarily publish:

~~~yaml
ports:
  - "127.0.0.1:15432:5432"
~~~

Then the host connects to localhost:15432. Bind to `127.0.0.1` to restrict listening off external interfaces. Avoid binding DB ports to `0.0.0.0` by default.

## 10. Networks and Traffic Segmentation

One default bridge network suffices for many labs. To demonstrate isolation, define separate networks:

~~~yaml
networks:
  catalog-net:
  order-net:
  messaging-net:
~~~

Attach services only to required networks:

~~~yaml
services:
  catalog-service:
    networks:
      - catalog-net
      - messaging-net

  catalog-db:
    networks:
      - catalog-net

  order-service:
    networks:
      - order-net
      - messaging-net

  order-db:
    networks:
      - order-net

  rabbitmq:
    networks:
      - messaging-net
~~~

With this layout, Order Service cannot directly reach Catalog DB over the network. It communicates with Catalog only through permitted API/event paths and contracts.

### 10.1. Network Segmentation Does Not Replace Authorization

Separating containers onto distinct networks shrinks the connectivity surface, yet does not replace application or database authentication/authorization. Anyone with Docker daemon access holds broad host privileges; never treat Compose networks as absolute security boundaries.

### 10.2. Internal Networks

Compose supports `internal: true` on networks to block outbound connectivity per Docker network semantics. Avoid enabling it blindly if services must fetch dependencies, call external APIs, or export telemetry; verify egress and DNS paths first.

## 11. Volumes and Persistent Data

Containers are disposable and recreated frequently. Data written into a container's writable layer must not be treated as persistent storage.

Named volume:

~~~yaml
volumes:
  catalog-db-data:
~~~

Mount into PostgreSQL:

~~~yaml
services:
  catalog-db:
    volumes:
      - catalog-db-data:/var/lib/postgresql/data
~~~

Running `docker compose down` normally preserves named volumes. When containers are recreated, databases reuse their saved data.

### 11.1. Named Volumes vs. Bind Mounts

| Type | Example | Best Suited For |
|---|---|---|
| Named volume | catalog-db-data:/var/lib/postgresql/data | Databases and container data to retain |
| Bind mount | ./catalog-service:/workspace | Source code, dev configs |
| Anonymous volume | Auto-created unnamed Docker volume | Special cases, harder to manage |

Never bind-mount full source trees into production containers. Dev bind mounts allow live code updates without rebuilding images, reserved for dedicated dev profiles.

### 11.2. File Ownership

PostgreSQL/Redis may require specific UIDs/GIDs to write to volumes. If a volume originated from a different image or a host bind mount lacks matching permissions, containers can fail with permission denied.

Never "fix" this by running `chmod 777` recursively. Check the container user, ownership, mount paths, and how Docker Desktop maps host filesystems.

### 11.3. Backups and Restores

Local volumes can still corrupt or get deleted. If lab data matters, export using database tools like `pg_dump`/`pg_restore`, document versions, and test restores. Never treat named volumes as backups.

## 12. depends_on: Startup Order vs. Readiness

`depends_on` declares service dependencies in the Compose lifecycle.

Example:

~~~yaml
services:
  catalog-service:
    depends_on:
      catalog-db:
        condition: service_healthy
~~~

With the long-form `service_healthy` condition, Compose waits until the dependency's healthcheck passes before starting the dependent service.

Distinguish clearly:

- Container created.
- Process started.
- Port open.
- Database accepting connections.
- Schemas migrated.
- Application ready to serve business requests.

Short-form `depends_on` governs only startup order; it never guarantees a dependency stays healthy afterward. Healthchecks also verify only whatever command they run.

### 12.1. Dependency Healthchecks

PostgreSQL:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s
~~~

`pg_isready` verifies PostgreSQL accepts connections; it does not verify schemas, app permissions, or completed migrations.

Redis:

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 5s
  timeout: 3s
  retries: 10
~~~

RabbitMQ:

~~~yaml
healthcheck:
  test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
  interval: 10s
  timeout: 5s
  retries: 10
  start_period: 20s
~~~

### 12.2. Application Healthchecks

Spring Boot can expose:

- /actuator/health/liveness
- /actuator/health/readiness

The application needs Actuator and probe configuration enabled. The container image must also include whatever binary the healthcheck invokes, such as `wget` or `curl`—missing binaries fail the check even when the app runs fine.

Readiness should not blindly depend on every external system. If a RabbitMQ outage fails readiness for the whole service, load balancers might pull all instances out of rotation even while read-only endpoints still work. Match probe semantics to actual serving capability.

### 12.3. Applications Still Need Reconnect Retries

Compose may start dependencies first, yet databases and brokers can restart later. Spring Boot services need pools/clients with reconnects, timeouts, and error handling. Never rely on `depends_on` as runtime resilience.

## 13. Configuring Spring Boot Inside Containers

Spring Boot supports externalized configuration, binding environment variables to properties.

Example `application.yaml`:

~~~yaml
spring:
  application:
    name: catalog-service
  datasource:
    url: ${SPRING_DATASOURCE_URL}
    username: ${SPRING_DATASOURCE_USERNAME}
    password: ${SPRING_DATASOURCE_PASSWORD}
  data:
    redis:
      host: ${SPRING_DATA_REDIS_HOST:localhost}
      port: ${SPRING_DATA_REDIS_PORT:6379}
  rabbitmq:
    host: ${SPRING_RABBITMQ_HOST:localhost}
    port: ${SPRING_RABBITMQ_PORT:5672}
    username: ${SPRING_RABBITMQ_USERNAME:guest}
    password: ${SPRING_RABBITMQ_PASSWORD:guest}

server:
  port: ${SERVER_PORT:8080}
~~~

This illustrates Spring Boot property binding. In production, avoid localhost fallbacks, `guest` users, and weak credentials; require mandatory variables and fail fast. Defaults here explain binding mechanics, not recommended security settings.

### 13.1. Environment Variable Names and Property Binding

| Spring Property | Environment Variable |
|---|---|
| server.port | SERVER_PORT |
| spring.datasource.url | SPRING_DATASOURCE_URL |
| spring.datasource.username | SPRING_DATASOURCE_USERNAME |
| spring.data.redis.host | SPRING_DATA_REDIS_HOST |
| spring.rabbitmq.host | SPRING_RABBITMQ_HOST |
| management.endpoints.web.exposure.include | MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE |

Check documentation for your exact Spring Boot version if property paths differ. Avoid typos that prevent binding and leave the app silently running on defaults.

### 13.2. Local IDE vs. Container Hostnames

Running Spring Boot from an IDE on the host:

~~~text
SPRING_DATASOURCE_URL=jdbc:postgresql://localhost:15432/catalog
SPRING_DATA_REDIS_HOST=localhost
SPRING_RABBITMQ_HOST=localhost
~~~

Running Spring Boot inside Compose:

~~~text
SPRING_DATASOURCE_URL=jdbc:postgresql://catalog-db:5432/catalog
SPRING_DATA_REDIS_HOST=redis
SPRING_RABBITMQ_HOST=rabbitmq
~~~

Two different configs are required because the network namespaces differ. Use Spring profiles or environment overrides rather than hardcoding one hostname for both modes.

## 14. Dockerfile for a Spring Boot Service

A sample multi-stage Dockerfile:

~~~dockerfile
FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
COPY .mvn .mvn
COPY mvnw .
RUN ./mvnw -B -q dependency:go-offline

COPY src src
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app

RUN addgroup -S app && adduser -S app -G app
COPY --from=build /workspace/target/*.jar /app/app.jar

USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This is a learning example. Verify image tags exist and match your architecture; pin digests for reproducible builds. Adapt user creation commands to your chosen base image. Skipping tests with `-DskipTests` in the build stage merely illustrates packaging; real tests must run in CI prior to building/releasing.

### 14.1. Build Context and .dockerignore

Example `.dockerignore`:

~~~text
.git
.idea
.vscode
.env
.env.*
target
build
*.log
.DS_Store
~~~

Avoid sending `.env`, Git history, or build outputs into the Docker build context. Smaller contexts speed up builds and reduce the risk of baking secrets into image layers.

### 14.2. Images for Development vs. Production

Development may use source bind mounts, debug ports, or hot reload. Production must run built immutable artifacts without host bind mounts. Separate Compose overrides/profiles rather than building a single image that mixes debug tools and production runtime.

## 15. Profiles: Enabling Components on Demand

Compose profiles define optional services. For instance, run Jaeger only when studying distributed tracing:

~~~yaml
services:
  jaeger:
    image: jaegertracing/all-in-one:1.62
    profiles:
      - observability
    ports:
      - "127.0.0.1:16686:16686"
~~~

Start the base stack:

~~~bash
docker compose up -d
~~~

Include observability:

~~~bash
docker compose --profile observability up -d
~~~

Profiles fit:

- Local admin UIs.
- Tracing backends.
- Mock providers.
- Load generators.
- Migration utilities.
- Debug tools.

Do not place mandatory application databases behind profiles that learners frequently forget to enable. Profiles toggle optional services, not startup dependency order.

## 16. Starting the Environment

After creating `.env` and Dockerfiles, validate the configuration:

~~~bash
docker compose config
~~~

This renders the final merged and interpolated configuration. Exercise caution before sharing output if secrets are present.

Build and start:

~~~bash
docker compose up -d --build
~~~

Check statuses:

~~~bash
docker compose ps
~~~

Follow logs:

~~~bash
docker compose logs -f
~~~

Follow only Catalog logs:

~~~bash
docker compose logs -f catalog-service
~~~

Show the last 100 lines:

~~~bash
docker compose logs --tail=100 order-service
~~~

Once services are ready, test from the host:

~~~bash
curl http://localhost:8081/actuator/health/readiness
curl http://localhost:8082/actuator/health/readiness
~~~

These endpoints exist only if Actuator is enabled and exposed on the expected paths/ports. Substitute your application's health route if different.

### 16.1. Up, Start, and Restart

- `up` creates/updates resources and starts services.
- `start` starts existing stopped containers.
- `restart` restarts existing containers; does not rebuild images.
- `build` builds images from Dockerfiles.
- `pull` fetches referenced images from registries.
- `stop` halts services while keeping containers.
- `down` stops and removes project containers/networks by default; named volumes remain unless explicitly removed.

Knowing these differences prevents assuming `restart` picks up edited source code or thinking `down` wipes all data.

## 17. Common Operational Commands

| Need | Command |
|---|---|
| Inspect services | docker compose ps |
| Follow all logs | docker compose logs -f |
| Follow one service's logs | docker compose logs -f catalog-service |
| Start one service and dependencies | docker compose up -d catalog-service |
| Rebuild an image | docker compose build catalog-service |
| Recreate a single service | docker compose up -d --no-deps --force-recreate catalog-service |
| Run a command inside a container | docker compose exec catalog-service sh |
| Run a one-off command | docker compose run --rm catalog-service ... |
| Inspect resource usage | docker stats |
| List networks | docker network ls |
| List volumes | docker volume ls |
| Validate configuration | docker compose config |
| Tear down project | docker compose down |

Use `up -d --no-deps --force-recreate` only when dependencies are already healthy and the recreated service does not require restarting other components. Do not reach for it as a cure-all.

### 17.1. Exec and Run

`exec` runs a command inside an already running container:

~~~bash
docker compose exec catalog-db psql -U catalog -d catalog
~~~

`run` spins up a one-off container for a service, useful for migrations or tasks:

~~~bash
docker compose run --rm catalog-service java -version
~~~

Actual commands depend on the image and entrypoint. If the entrypoint is `java -jar`, override the entrypoint/command properly when launching a shell or another binary.

### 17.2. Avoid Detached Mode Initially When Debugging Startup

When standing up a new environment, foreground `docker compose up` displays logs immediately in the terminal. Once stable, switch to `-d` and follow individual services. Pressing Ctrl+C in foreground mode stops the project per Compose semantics; check output and status before continuing.

## 18. Observing Logs and Multi-Service Request Flows

An order creation request might flow through:

~~~text
Client
  |
  v
Order Service
  |
  +----> Order DB
  |
  +----> RabbitMQ: OrderCreated
                 |
                 v
          Catalog/Notification consumer
~~~

When a request fails, do not check only Order Service logs. Trace:

- Did the request reach the container?
- Could the service connect to its database?
- Did the transaction commit or roll back?
- Was the message published to the broker?
- Did the consumer receive the message?
- Did the consumer succeed or route to retry/DLQ?
- Did the response return before or after async work finished?

Propagate correlation IDs/trace context across HTTP and messaging. In a lab, start with request IDs in logs and then layer in OpenTelemetry for distributed traces.

### 18.1. Structured Logging

Structured logs let you filter by service, level, operation, and correlation ID. Example:

~~~json
{
  "timestamp": "2026-11-12T07:30:00Z",
  "level": "INFO",
  "service": "order-service",
  "operation": "order.create",
  "traceId": "example-trace",
  "orderId": "local-order-1001",
  "message": "Order persisted"
}
~~~

This is a mock log entry. Never log access tokens, passwords, cookies, or sensitive personal data. Business IDs in logs must follow environmental data policies.

## 19. Checking Networking from Inside Containers

When an app cannot connect to a database, test DNS and TCP from inside the container:

~~~bash
docker compose exec catalog-service sh
~~~

Then use tools available in the image (e.g., `getent`, `nslookup`, `nc`, `wget`) to check:

~~~text
catalog-db resolves to an address?
Can TCP connect to catalog-db:5432?
Does Redis resolve as redis?
Can the application reach rabbitmq:5672?
~~~

Minimal runtime images often omit shells and network tools. Launch a temporary debug container on the same network instead:

~~~bash
docker run --rm -it --network java-microservices-lab_lab-network busybox:1.36 sh
~~~

Exact network names depend on Compose project name and network key. Check with:

~~~bash
docker network ls
docker network inspect <network-name>
~~~

Never bake debug utilities into production images just for one-off troubleshooting. Use ephemeral debug containers deliberately and remove them afterward.

## 20. Healthchecks Do Not Replace Business Verification

A healthy database only proves its healthcheck command succeeded. It does not prove:

- The application user can log in.
- Schemas/migrations exist.
- Indexes are created.
- Seed data is loaded.
- Business queries succeed.
- The service serves accurate data.

A realistic readiness chain:

~~~text
Container running
    |
    v
Database accepts connections
    |
    v
Migration completed
    |
    v
Spring application ready
    |
    v
Smoke test business API passes
~~~

Startup migrations can run as a separate job/container or via Flyway inside app startup with proper locking/concurrency rules. Avoid having multiple replicas run uncoordinated concurrent migrations.

## 21. Database Initialization and Migrations

The official PostgreSQL image runs initialization scripts in `/docker-entrypoint-initdb.d` when the data directory is first created. Example:

~~~yaml
services:
  catalog-db:
    image: postgres:16.4
    volumes:
      - catalog-db-data:/var/lib/postgresql/data
      - ./infra/postgres/catalog-init:/docker-entrypoint-initdb.d:ro
~~~

These scripts do not re-run on subsequent restarts once the volume is initialized. Editing init SQL files after a volume exists has no automatic effect.

For schemas evolving over time, use a migration tool:

- Flyway: versioned SQL migrations.
- Liquibase: multi-format changelogs.
- Dedicated migration jobs or app startup per strategy.
- CI tests migrating from old schemas to new schemas.

Never manually alter schemas inside a local container without committing migrations to Git; others cloning the repository will not be able to reproduce that state.

### 21.1. Expand-and-Contract Across Versions

Even in a local lab, practice compatible migrations:

1. Add a new nullable column.
2. Deploy code able to read old and new schemas.
3. Backfill data.
4. Switch write/read logic.
5. Once no old code runs, drop the old column in a separate migration.

This mirrors production rolling updates where two application versions coexist.

## 22. RabbitMQ in a Learning Environment

RabbitMQ illustrates asynchronous messaging:

~~~text
Order Service
   |
   | publish OrderCreated
   v
Exchange
   |
   v
Queue
   |
   v
Consumer (Notification / Analytics)
~~~

In Compose, the `rabbitmq` container can expose:

- 5672: internal AMQP port for applications.
- 15672: management UI, when using the management image.

When mapping the management UI to the host, bind to `127.0.0.1` in labs and use separate credentials. Never expose management UIs on untrusted networks.

### 22.1. Queues, Exchanges, and Bindings

- **Exchange:** receives messages and routes by exchange type and routing key.
- **Queue:** holds messages awaiting consumers.
- **Binding:** links a queue to an exchange with routing rules.
- **Consumer:** receives and processes messages.
- **Ack/Nack:** confirms processing or requests redelivery/rejection per semantics.
- **DLQ:** destination for unprocessable messages after policy retries.

Compose only boots the broker. Applications must declare exchanges/queues/bindings via configuration or reproducible provisioning scripts.

### 22.2. Idempotency and Redelivery

Consumers can receive the same message multiple times if they finish processing yet crash before ACKing, or when brokers redeliver. Side effects must be idempotent or deduplicated. Never assume every message is delivered strictly once.

### 22.3. Queues Are Not Databases

Never use queues to query long-term business state. If users need order status, store state in Order Service's database; messages only carry events/commands per contracts.

## 23. Redis in a Learning Environment

Redis can serve as:

- Catalog data cache.
- Session store when properly designed.
- Rate limiter.
- Distributed coordination, understanding its semantics carefully.
- Short-lived temporary state.

Example cache keys:

~~~text
catalog:item:sku-123
catalog:category:books:page:1
~~~

Keys should include namespaces/versions and tenant scopes when multi-tenant. Define explicit TTLs and invalidation rules.

Local Redis instances can restart or lose data depending on persistence settings. Never use Redis as the sole source of truth for critical business state without designing durability, backups, failovers, and consistency.

### 23.1. Cache Invalidation

When Catalog updates a product, invalidate or refresh the cache per event/transaction contract. A worthwhile lab exercise demonstrates:

1. GET item first time -> cache miss.
2. GET second time -> cache hit.
3. PATCH item.
4. Cache invalidated/updated.
5. Next GET returns fresh data per freshness contract.

Do not let stale local Redis volumes mask invalidation bugs across restarts.

## 24. Service-to-Service HTTP

Order Service may call the Catalog API to fetch verified product snapshots per contract. Within Compose, the internal URL is:

~~~text
http://catalog-service:8080
~~~

Never use `http://localhost:8081` from inside Order Service; `localhost` points to Order's own container.

Spring configuration:

~~~yaml
app:
  clients:
    catalog:
      base-url: ${CATALOG_SERVICE_URL:http://catalog-service:8080}
      connect-timeout: 500ms
      response-timeout: 2s
~~~

Timeout values are examples. Applications must actually configure HTTP clients with timeouts; declaring YAML properties does nothing if code never binds or applies them.

Verify:

- Connect/read/overall deadline timeouts.
- Error mapping.
- Retries only for safe operations.
- Circuit breakers/bulkheads when appropriate.
- Trace context propagation.
- Service-to-service authorization.
- API contract compatibility.

## 25. Splitting Configurations by Environment

A project can organize:

- compose.yaml: shared baseline config.
- compose.dev.yaml: bind mounts, debug ports, hot reload.
- compose.observability.yaml: collectors, trace backends, metrics.
- .env: uncommitted local overrides.

Run multiple files:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
~~~

Files merge in order; later files extend or override earlier ones. Verify the final merged config using `docker compose config` rather than guessing override behavior.

Avoid spawning dozens of override files without a README explaining order and purpose.

### 25.1. Profiles vs. Multiple Compose Files?

- Use profiles to toggle optional service groups on/off.
- Use override files when the same service needs distinct dev workflow settings.
- Use separate files for fundamentally different topologies where merging becomes confusing.

A small project usually needs just one main file and one dev override.

## 26. Hot Reload and Developing from an IDE

Two common workflows:

### Approach A — Run Apps Inside Containers

Compose builds images and runs services. Ideal for learning container networking and service discovery.

Pros: close to container runtime. Cons: rebuilds slow down tight edit loops, and debugging requires remote attachment.

### Approach B — Run Apps on the Host, Dependencies in Compose

Start dependencies:

~~~bash
docker compose up -d catalog-db order-db redis rabbitmq
~~~

Then launch Spring Boot from the IDE using host-mapped hostnames/ports, such as `localhost:15432` for databases if published.

Pros: instant breakpoints, hot reload, and fast test cycles. Cons: apps sit outside the Compose network namespace, requiring host ports and separate endpoint configs.

### 26.1. Bind-Mounting Source

A dev override can mount source/build artifacts, though hot reload behavior depends on frameworks/build tools. Never bind-mount full repositories into production containers.

### 26.2. Remote Debugging

If opening debug ports, bind strictly to `127.0.0.1` and only locally. Never expose JDWP ports publicly or leave unauthenticated debugging enabled on production networks.

## 27. Verifying the Environment with Smoke Tests

Once the stack boots, run a short verification sequence:

1. Catalog readiness succeeds.
2. Order readiness succeeds.
3. Catalog can create or read a sample product.
4. Order API can create a valid order.
5. The order record persists in Order DB.
6. The event publishes to RabbitMQ.
7. The consumer receives the message and completes a sample side effect.
8. Cache hits/misses behave as designed.
9. Logs include correlation IDs.
10. When a dependency stops, errors return in a controlled manner.

Sample shell smoke test:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

curl --fail --silent http://localhost:8081/actuator/health/readiness
curl --fail --silent http://localhost:8082/actuator/health/readiness

echo "Local services are responding"
~~~

This checks only readiness, not business workflows. Add real API calls and verify outcomes via owning services, databases, or consumers.

### 27.1. Running Checks Inside Containers

~~~bash
docker compose exec catalog-service java -version
docker compose exec catalog-db pg_isready -U catalog -d catalog
~~~

Commands work only if images contain the required executables. For automated test suites, running Maven/Gradle tests in CI or ephemeral containers is better than stuffing full test tooling into runtime images.

## 28. Integration Tests with Testcontainers

Docker Compose excels at standing up an interactive stack for learners. In automated tests, Testcontainers spins up temporary PostgreSQL, Redis, or broker instances and tears them down after tests finish.

Benefits:

- Every test suite pins its dependency versions explicitly.
- Tests never assume a developer has a DB running on a fixed port.
- Tests exercise real database engines instead of H2/in-memory substitutes with differing semantics.
- CI runs environments matching local setups.
- Container lifecycles stay bound to test runs.

Compose and Testcontainers are complementary rather than mutually exclusive. Compose runs long-lived interactive stacks; Testcontainers powers isolated automated test suites. Projects can use both with synchronized image versions.

### 28.1. Testing Schemas/Migrations

Integration tests should start an empty DB, run migrations, and verify queries/repositories. Running solely against weeks-old local volumes can hide broken migrations or rely on manual test data.

## 29. Debugging Common Issues

### 29.1. Port Already in Use

Symptom: Compose reports bind port failed.

Resolution:

- Find which process holds the host port.
- Change the host port mapping while keeping the container port intact.
- Stop conflicting local applications.
- Check whether another Compose project binds the same port.

For instance, change `8081:8080` to `18081:8080`; the host calls `localhost:18081` while the container still listens on `8080`.

### 29.2. Service Cannot Connect to Database

Check:

- Does the app use `catalog-db` instead of `localhost`?
- Do both containers share a network?
- Is the internal port `5432`?
- Has the DB healthcheck turned healthy?
- Do username/password/database name match?
- Are Spring properties binding properly?
- Is a firewall or wrong Docker context interfering?

### 29.3. Database Restarts Yet App Keeps Failing

`depends_on` governs only startup ordering. Applications need pool reconnects, bounded retries, and timeouts. Inspect DB logs, app logs, health statuses, and connection pools.

### 29.4. Container Is Healthy Yet Endpoints Fail

Healthchecks often verify only the process or a basic technical endpoint. Check migrations, authorization, data, downstream dependencies, and business endpoints. Never equate healthy status with full workflow correctness.

### 29.5. Edited Source Code Yet Container Runs Old Code

`docker compose restart` does not rebuild images. Run `docker compose up -d --build service` or rebuild and recreate the container properly. Verify image IDs and version endpoints to confirm the new artifact is active.

### 29.6. Database Still Holds Old Data After Rebuild

Named volumes survive container rebuilds. When clean state is required, identify which volume belongs to which service and remove only the targeted local volume once sure data is expendable.

### 29.7. Migrations Run Twice or App Starts Too Soon

Use migration tools with versioning/locking and coordinate startup order or dedicated migration jobs. A healthy DB does not mean migrations have completed.

### 29.8. RabbitMQ Consumer Receives No Messages

Check:

- Exchanges, queues, bindings, and routing keys.
- Consumer groups/channels/connections.
- Ack/Nack and prefetch settings.
- Whether messages actually entered the queue.
- Deserialization or authorization errors in the consumer.
- Whether messages routed to the DLQ.
- Whether the app connects to hostname `rabbitmq` on port `5672`.

### 29.9. Redis Returns Stale Data

Check TTLs, invalidation, key namespaces, volume persistence, and event propagation. Clear specific keys manually only when debugging with known side effects; avoid `FLUSHALL` if Redis is shared across lessons or projects.

### 29.10. Host Running Out of Resources

Inspect `docker stats`, running container counts, memory usage, disk space, build caches, and unused images/volumes. Trim simultaneously enabled services or adjust memory limits carefully—never starve PostgreSQL/RabbitMQ of memory and trigger restart loops.

## 30. Monitoring Resources and Logs

Useful commands:

~~~bash
docker stats
docker compose top
docker compose events
docker system df
~~~

- `docker stats`: CPU, memory, network, and block I/O per container.
- `docker compose top`: running processes inside service containers.
- `docker compose events`: project lifecycle events.
- `docker system df`: disk usage across images/containers/volumes/build caches.

`docker system prune` deletes unused resources; verify its scope carefully before running. `docker system prune --volumes` deletes unreferenced volumes and can wipe local data. Never run broad cleanup commands reflexively when only one service misbehaves.

## 31. Resource Limits and Reproducibility

A learning environment should consider resource limits so it does not overwhelm a laptop. However, resource limit syntax and enforcement vary across Compose versions and runtimes. Verify with `docker compose config` and measure via `docker stats`; never assume `deploy.resources` fields behave identically across every Compose environment.

Document in the project README:

- JDK/Java version.
- Docker Engine/Desktop and Compose versions.
- Image tags/digests.
- Port mappings.
- Estimated minimum RAM/CPU.
- Which volumes persist data.
- Which profiles toggle optional services.
- How to seed/reset data.
- Smoke test commands.
- How to clean up.
- External/mock dependencies.

Even a flawless Compose file is hard to reuse across machines without clear prerequisites.

## 32. Security in Local Environments

Even when learning, cultivate solid habits:

- Bind host ports strictly to `127.0.0.1` for local-only access.
- Never commit `.env` or secret files.
- Never use production credentials.
- Run app containers as non-root users where suitable.
- Pin image versions and apply security updates.
- Never mount the Docker socket into app containers.
- Do not expose management UIs needlessly.
- Never store real PII in sample datasets.
- Restrict database user privileges per service.
- Never expose debug ports to external networks.
- Do not disable TLS validation in shared code merely for local convenience.
- Never run privileged containers without clear justification.

The Docker daemon holds root-equivalent host control. Granting a container `/var/run/docker.sock` access is essentially granting control over the Docker host; keep that mount out of standard service templates.

### 32.1. Local Secrets vs. Production Secrets

A local `.env` helps learners start quickly, yet is not a complete secret management system. Production requires workload identities, secret managers, rotation, auditing, encryption, and least privilege per platform.

### 32.2. Sample Data

Use synthetic datasets—never clone production databases onto laptops for demos. If production-like datasets are required, apply policy-compliant masking/anonymization and verify re-identification risks.

## 33. Compose Does Not Replace Kubernetes or Production Platforms

Docker Compose excels at local development, demos, and compact integration environments. It does not natively deliver full production capabilities such as:

- Multi-node workload scheduling.
- High availability and automated failover.
- Metric-driven autoscaling.
- Cluster-scale service discovery and load balancing.
- Organization-wide network policies and identity controls.
- Progressive delivery/canary orchestration.
- Centralized secret lifecycles.
- Resource quotas and multi-tenant isolation.
- Targeted backup/disaster recovery.
- Multi-zone topologies and disruption budgets.

Compose can run on single hosts in narrow scenarios, yet a healthy local stack never proves production readiness. When systems demand multiple nodes, multiple teams, HA, and governance, use an appropriate container orchestration platform.

### 33.1. What Should Match Production vs. What Need Not

Keep contracts, database engines, event semantics, auth behaviors, and observability metrics aligned where feasible. Local setups do not need to replicate production node counts, replicas, TLS topologies, or HA, yet document all significant differences.

## 34. Cleaning Up the Environment Safely

Stop and remove project containers and networks:

~~~bash
docker compose down
~~~

Named volumes remain intact by default.

To also wipe project volumes and reset local databases:

~~~bash
docker compose down -v
~~~

**Running `down -v` deletes project named volumes and can wipe all local data inside them.** Run it only when certain the data is no longer needed. External volumes follow different semantics; never assume Compose will delete them.

### 34.1. Deleting a Specific Service or Volume

Before deleting, inspect volume and project names:

~~~bash
docker volume ls
docker compose config
~~~

Never delete volumes by guessing names. To keep Catalog while resetting Order, confirm exact volume mappings and run scoped Docker commands.

### 34.2. Preserving Data vs. Resetting

Document two distinct workflows in project docs:

- Stop/start: halts and restarts containers while preserving data.
- Reset lab: deletes targeted local data and re-seeds cleanly.

Never merge both into one ambiguous cleanup script.

## 35. Example Workflow for Studying a Business Flow

A hands-on exercise creating an Order and emitting an event:

1. Start catalog-db, order-db, redis, and rabbitmq.
2. Start Catalog Service and create sample products.
3. Start Order Service.
4. Call the create-order API with a valid SKU.
5. Order Service retrieves product details from Catalog API or snapshots per contract.
6. Order Service persists the order into order-db.
7. Order Service emits the OrderCreated event.
8. Consumers receive the event and apply sample side effects.
9. Inspect messages/queues in the RabbitMQ Management UI.
10. Follow logs by correlation ID.
11. Stop RabbitMQ while placing a new order to observe error handling.
12. Restart RabbitMQ and watch retries/recovery per design.
13. Verify no duplicate orders were created.
14. Stop and restart Compose, confirming database volumes kept data.
15. Intentionally reset the lab and confirm seed data reloads.

This single flow teaches service discovery, data ownership, synchronous calls, asynchronous events, persistence, retries, idempotency, and observability in one environment.

## 36. Sample README Template for a Compose Repository Environment

~~~markdown
# Java Microservices Lab

## Prerequisites
- Docker Engine/Desktop:
- Docker Compose:
- Available ports:
- Required RAM/disk:

## Services
| Service | Host URL/Port | Internal address | Data |
|---|---|---|---|
| Catalog API | localhost:8081 | catalog-service:8080 | catalog-db |
| Order API | localhost:8082 | order-service:8080 | order-db |
| RabbitMQ UI | localhost:15672 | rabbitmq:15672 | rabbitmq-data |

## Setup
1. Copy .env.example to .env.
2. Set local-only passwords.
3. Run docker compose config.
4. Run docker compose up -d --build.
5. Wait for required services to become healthy.

## Useful commands
- docker compose ps
- docker compose logs -f SERVICE
- docker compose exec SERVICE sh
- docker compose down

## Data lifecycle
- Named volumes:
- Seed data:
- Backup/reset instructions:

## Smoke tests
- Catalog readiness:
- Order readiness:
- Create order:
- Verify event:

## Troubleshooting
- Port conflict:
- Database connection:
- Broker connection:
- Migration:
- Stale volume:

## Security
- .env is not committed.
- No production credentials or production data.
- Local management ports bind to loopback.
~~~

A clear lab README helps newcomers troubleshoot common issues independently without bothering the environment author.

## 37. Practical Exercises

### Exercise 1 — Hostnames

Catalog Service runs in a container yet its JDBC URL is `jdbc:postgresql://localhost:5432/catalog`. PostgreSQL also runs in a separate container.

**Question:** Why does the connection fail?

**Answer:** `localhost` inside Catalog Service points to the Catalog container itself. Use `catalog-db:5432` when both share the Compose network.

### Exercise 2 — Port Mapping

Compose maps `127.0.0.1:18081:8080`. Spring Boot listens on `8080` inside the container.

**Question:** Which ports do the host and other containers call?

**Answer:** Host calls `localhost:18081`; other containers call the service DNS name on port `8080`.

### Exercise 3 — depends_on

Order Service has `depends_on: rabbitmq`, yet startup occasionally fails with connection refused.

**Question:** Why?

**Answer:** Short-form `depends_on` orders startup only without waiting for the broker to become truly ready. Add a healthcheck + `condition: service_healthy`, while still handling reconnects in the app when dependencies restart.

### Exercise 4 — Persistence

Run `docker compose down`, then `up` again; PostgreSQL data is still there.

**Question:** Where does the data live?

**Answer:** Inside the named volume mounted at PostgreSQL's data directory. Containers were recreated while the volume persisted.

### Exercise 5 — Rebuilding

You edit Java code and run `docker compose restart catalog-service`; the endpoint still returns old behavior.

**Question:** Why?

**Answer:** Restarting does not rebuild the image. Rebuild the image and recreate the container via `docker compose up -d --build catalog-service` or equivalent.

### Exercise 6 — Healthchecks

PostgreSQL reports healthy, yet app startup fails complaining relation `products` does not exist.

**Question:** What did the healthcheck actually prove?

**Answer:** It proved only that `pg_isready` succeeded—not that schemas or migrations ran.

### Exercise 7 — Secrets

A developer commits `.env` containing a shared team password.

**Question:** What is the risk and how should it be handled?

**Answer:** Credentials can leak via Git history and build artifacts. Revoke/rotate credentials, purge secrets from the repository per procedure, use individual local values, and adopt an appropriate secret manager.

### Exercise 8 — RabbitMQ Redelivery

A consumer processes a message, writes to the DB, and crashes before ACKing. On restart, the message is redelivered.

**Question:** What design is needed?

**Answer:** The consumer must be idempotent/deduplicate using event IDs or business keys and matching transaction semantics to prevent duplicate side effects.

### Exercise 9 — Compose vs. Testcontainers?

An integration test in CI needs a fresh PostgreSQL instance for each test suite.

**Suggested Answer:** Testcontainers fits better because it ties dependency lifecycles directly to tests; Compose stays valuable for running the whole stack interactively and debugging manually.

### Exercise 10 — Production Readiness

A lab runs smoothly on a laptop with 2 services, one database, and RabbitMQ. Can that exact Compose file be used directly in production?

**Answer:** Not automatically. Production requires evaluating HA, secrets, identity, networking, backups, scaling, monitoring, rollouts, disaster recovery, and multi-tenant governance on a production-grade platform.

## 38. Checklist Before Sharing the Environment with a Team

- [ ] Docker/Compose versions and prerequisites are documented.
- [ ] A single startup command brings up all required services.
- [ ] Image versions are appropriately pinned.
- [ ] Service names and network topologies are consistent.
- [ ] Host ports bind to loopback when local-only access suffices.
- [ ] Database ports stay unpublished unless needed.
- [ ] Each service has appropriate data ownership and volumes.
- [ ] `.env` is ignored; `.env.example` holds no real secrets.
- [ ] Required variables are verified via `docker compose config`.
- [ ] Healthchecks verify meaningful conditions using binaries present in images.
- [ ] `depends_on` is used properly, and apps still handle dependency restarts.
- [ ] Migrations/seed data are reproducible.
- [ ] Logs and statuses for each service are easily observable.
- [ ] Smoke tests verify business workflows.
- [ ] Instructions cover debugging DNS, ports, volumes, and dependencies.
- [ ] Stop/start instructions are clearly separated from reset/delete data.
- [ ] Neither Docker socket mounts nor privileged mode are used unnecessarily.
- [ ] No production credentials or production data are used.
- [ ] Profiles and override files are documented.
- [ ] Safe cleanup and backup instructions exist for data worth preserving.

## 39. Common Mistakes

1. Using `localhost` inside one container to call another container.
2. Confusing host ports with container ports.
3. Publishing all database ports across every network interface.
4. Assuming simple `depends_on` guarantees dependency readiness.
5. Lacking healthchecks, or checking only whether a process exists.
6. Assuming restarting a container compiles new code.
7. Forgetting named volumes and losing data on container removal, or forgetting stale volumes causing tests to read old data.
8. Running `down -v` out of habit and wiping data meant to be kept.
9. Committing `.env`, secrets, or production dumps to repositories.
10. Sharing one overly broad database credential/role across all services.
11. Putting source bind mounts into production images.
12. Using `latest` tags that hinder reproducibility.
13. Enabling too many default services and exhausting laptop RAM.
14. Not checking Compose configs after merging overrides.
15. Running manual migrations inside containers without saving migration scripts.
16. Treating Redis as a source of truth while configuring it only as a cache.
17. Failing to handle duplicate messages/redeliveries.
18. Confusing technical readiness with business correctness.
19. Treating local Compose as equivalent to production Kubernetes.
20. Running broad cleanup commands without checking affected volumes/images.

## 40. Key Takeaways

Docker Compose enables learners to spin up a multi-service group with explicit configuration, networking, volumes, and lifecycles on a personal machine. Its greatest value is a **reproducible and observable environment** where each service runs in its own container, communicates via internal DNS, and interacts with dependencies along proper boundaries.

When authoring Compose files, master host/container ports, service discovery, healthchecks, `depends_on`, environment variables, volumes, and profiles. Spring Boot uses internal service hostnames inside containers, whereas host-side IDE runs require different endpoint configs. Database volumes persist across container recreation, so data resets must be deliberate.

A solid learning environment also includes a README, smoke tests, migrations, logs, debugging guides, and safe cleanup steps. It teaches service-to-service communication, persistence, caching, messaging, failure handling, and observability. Still, Compose does not natively supply full HA, autoscaling, security governance, or disaster recovery of a production platform.

**Core Principle: describe multi-service topologies in version-controlled config, manage data and secrets deliberately, use service DNS along proper network boundaries, verify real readiness, and always separate local learning setups from production systems requiring controlled operations.**