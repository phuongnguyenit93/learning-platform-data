# Bảo vệ thông tin đăng nhập và tham số kết nối từng môi trường

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt thông tin đăng nhập/secret với tham số cấu hình kết nối và xác định dữ liệu nào cần được bảo vệ ở mức cao.
2. Thiết kế ma trận kết nối riêng cho DEV, SIT, UAT, PRE-PROD và PROD trong chương trình triển khai ERP.
3. Tổ chức lưu trữ, cấp phát, sử dụng, luân chuyển và thu hồi mật khẩu, token, khóa API, chứng thư và khóa ký qua cơ chế quản lý bí mật phù hợp.
4. Áp dụng danh tính dịch vụ, quyền tối thiểu, phân tách nhiệm vụ và cô lập môi trường cho ERP, cơ sở dữ liệu, middleware, WMS/MES, ngân hàng và các hệ thống liên quan.
5. Đưa cấu hình và secret vào quy trình phát hành mà không ghi lộ giá trị bí mật trong mã nguồn, file cấu hình, log, ticket hoặc lịch sử lệnh.
6. Kiểm tra kết nối an toàn, xử lý hết hạn/luân chuyển thông tin xác thực, khôi phục khi lỗi và ứng phó khi nghi ngờ secret bị lộ.
7. Xây dựng bộ bằng chứng SIT/UAT, checklist release và tiêu chí nghiệm thu bảo vệ kết nối trong triển khai ERP.

## 1. Vì sao thông tin đăng nhập và tham số kết nối phải được quản lý theo môi trường?

Một chương trình ERP_IMPLEMENTATION thường có nhiều hệ thống và nhiều môi trường: ứng dụng ERP, cơ sở dữ liệu, middleware, dịch vụ định danh, kho tài liệu, WMS, MES, CRM, ngân hàng giả lập, cổng hóa đơn điện tử, báo cáo và các nền tảng vận hành. Mỗi môi trường có endpoint, tài khoản, quyền, chứng thư và dữ liệu riêng.

Nếu nhóm dự án dùng chung một tài khoản hoặc sao chép nguyên cấu hình từ môi trường này sang môi trường khác, có thể phát sinh các tình huống:

- Một kiểm thử viên ở SIT vô tình gọi endpoint PROD và tạo giao dịch thật.
- Một tài khoản tích hợp của WMS có quyền đọc/ghi quá rộng trên mọi pháp nhân.
- Mật khẩu cơ sở dữ liệu bị commit vào repository hoặc nằm trong file backup.
- Token của tài khoản dịch vụ hết hạn giữa đợt cutover, làm hàng đợi tích hợp bị ùn tắc.
- Log lỗi in toàn bộ connection string, bao gồm mật khẩu hoặc token.
- Chứng thư dùng để ký hoặc xác thực hết hạn nhưng không có người theo dõi.
- Tài khoản dùng chung khiến không thể xác định ai đã thực hiện thay đổi.
- Một secret của DEV bị tái sử dụng ở PROD, khiến môi trường thử trở thành đường truy cập vào hệ thống thật.

**Bảo vệ kết nối theo môi trường** nghĩa là đảm bảo đúng ứng dụng, đúng danh tính, đúng quyền, đúng endpoint và đúng secret được dùng trong đúng môi trường, theo quy trình cấp phát và thu hồi có kiểm soát.

Đây không chỉ là công việc của quản trị hệ thống. Chủ nghiệp vụ, chủ dữ liệu, kiến trúc, an toàn thông tin, đội tích hợp, nhà cung cấp và vận hành đều có trách nhiệm ở các điểm khác nhau.

## 2. Phân biệt secret với tham số cấu hình kết nối

Hai nhóm này liên quan nhưng cần cách quản lý khác nhau.

### Secret / thông tin xác thực

Secret là dữ liệu có thể cho phép một người hoặc thành phần hệ thống chứng minh danh tính, truy cập tài nguyên hoặc giải mã/ký dữ liệu. Ví dụ:

- Mật khẩu người dùng hoặc tài khoản dịch vụ.
- API key, access token, refresh token, client secret.
- Private key của chứng thư, khóa SSH, khóa ký.
- Khóa mã hóa dữ liệu hoặc khóa giải mã backup.
- Thông tin xác thực của tài khoản kết nối cơ sở dữ liệu.
- Mã khôi phục hoặc thông tin dùng để nâng quyền khẩn cấp.

Secret cần được lưu trong cơ chế quản lý bí mật được phê duyệt, có phân quyền, audit, mã hóa, luân chuyển và thu hồi.

### Tham số cấu hình kết nối

Tham số cấu hình mô tả **kết nối đi đâu và dùng giao thức/chính sách nào**. Ví dụ:

- Hostname, URL, port, tên database/schema.
- Tenant ID, company code, environment ID.
- Tên queue/topic, tên bucket hoặc đường dẫn dịch vụ.
- OAuth authority/issuer, audience, scope.
- Timeout, retry policy, batch size, connection pool.
- Chế độ TLS, tên chứng thư tham chiếu, yêu cầu xác minh hostname.
- Mã pháp nhân, tổ chức mua hàng, kho hoặc đơn vị nghiệp vụ.

Một số tham số không phải secret nhưng vẫn nhạy cảm vì có thể tiết lộ cấu trúc nội bộ, tên dịch vụ hoặc phạm vi hệ thống. Không nên công khai toàn bộ sơ đồ mạng và endpoint quản trị chỉ vì chúng không phải mật khẩu.

### Ma trận phân loại

| Dữ liệu | Nhóm | Cách quản lý gợi ý |
|---|---|---|
| URL API SIT | Tham số kết nối | Cấu hình theo môi trường, hạn chế công khai nếu là endpoint nội bộ |
| Hostname DB PROD | Tham số nhạy cảm | Cấu hình được kiểm soát, chỉ người có nhu cầu truy cập |
| Tên database và schema | Tham số kết nối | Version control nếu chính sách cho phép, không kèm secret |
| Mật khẩu DB | Secret | Secret manager, cấp phát runtime, rotation |
| Client ID OAuth | Định danh ứng dụng | Cấu hình có kiểm soát; không phải lúc nào cũng là secret |
| Client secret OAuth | Secret | Secret manager, scope và rotation |
| Access token | Secret ngắn hạn | Cấp phát động, không lưu log hoặc file lâu dài |
| Private key chứng thư | Secret trọng yếu | HSM/KMS hoặc kho khóa được duyệt, kiểm soát truy cập chặt |
| Public certificate | Dữ liệu công khai/nhạy cảm theo chính sách | Quản lý version, ngày hết hạn và chuỗi tin cậy |
| TLS mode/timeout | Tham số cấu hình | Version control và review thay đổi |
| API scope | Cấu hình bảo mật | Review với owner, kiểm tra quyền tối thiểu |

**Quy tắc:** Không đưa secret vào file cấu hình chỉ vì file đó được đặt tên là secrets.yml, appsettings.Production.json hoặc connection.properties. Tên file không tạo ra bảo vệ. Cần biết nơi lưu, ai đọc được, cách mã hóa, cách cấp phát và cách thu hồi.

## 3. Ma trận môi trường và nguyên tắc cô lập

Tên môi trường có thể khác giữa các tổ chức. Một mô hình thường gặp:

| Môi trường | Mục đích | Dữ liệu | Kết nối và quyền |
|---|---|---|---|
| **DEV** | Phát triển và thử cấu hình ban đầu | Dữ liệu tổng hợp/synthetic hoặc đã làm sạch | Dịch vụ riêng, quyền giới hạn, không gọi PROD |
| **SIT** | Kiểm thử tích hợp hệ thống | Bộ dữ liệu kiểm thử được duyệt | Endpoint và tài khoản tích hợp SIT riêng |
| **UAT** | Người dùng nghiệp vụ nghiệm thu | Dữ liệu đại diện, được bảo vệ/masking khi cần | Quyền gần vai trò thực nhưng chỉ trong UAT |
| **PRE-PROD** | Diễn tập release/cutover và xác minh cuối | Snapshot được phê duyệt, đã xử lý bảo mật | Cấu hình tương đồng PROD nhưng secret và endpoint tách biệt |
| **PROD** | Vận hành thật | Dữ liệu sản xuất | Danh tính, quyền, secret, network và giám sát chặt nhất |

Không phải mọi dự án cần đủ năm môi trường. Nhưng nếu dùng ít môi trường hơn, phải giải thích cách tách quyền, dữ liệu và kết nối giữa các mục đích.

### Các quy tắc cô lập cốt lõi

1. Mỗi môi trường có endpoint và secret riêng; không dùng mật khẩu DEV ở SIT hoặc PROD.
2. Tài khoản thử nghiệm không có quyền trên hệ thống thật.
3. Endpoint PROD không được đưa vào biến môi trường hoặc cấu hình có thể được nạp nhầm ở DEV/SIT.
4. Dữ liệu PROD khi sao chép sang non-PROD phải tuân theo chính sách masking, tokenization hoặc dữ liệu tổng hợp.
5. Không dùng chung service account giữa các môi trường.
6. Chứng thư, khóa ký và API client phải có phạm vi và vòng đời rõ.
7. Pipeline phải biết target environment và kiểm tra chéo trước khi cấp secret.
8. Mọi kết nối tới dịch vụ ngoài phải có allowlist/network rule và owner được phê duyệt.

### Không nhầm môi trường với pháp nhân

Trong ERP nhiều pháp nhân, **môi trường** và **pháp nhân** là hai chiều khác nhau:

- DEV/SIT/UAT/PROD mô tả vòng đời kỹ thuật và mức độ tin cậy của môi trường.
- TM01/TM02 hoặc Alpha/Beta mô tả đơn vị pháp lý/nghiệp vụ trong ERP.

Một hệ thống PROD có thể chứa nhiều pháp nhân, nhưng không vì vậy mà mọi tài khoản tích hợp được quyền truy cập mọi pháp nhân. Cần tách quyền theo cả môi trường lẫn phạm vi tổ chức.

## 4. Xây dựng ma trận kết nối cho ERP

Mỗi kết nối nên được quản lý như một đối tượng có owner, nguồn, đích, môi trường, giao thức, danh tính, quyền và phương án xử lý lỗi.

| Trường | Nội dung cần ghi |
|---|---|
| Connection ID | Mã duy nhất, ví dụ CON-ERP-WMS-SIT |
| Source / target | ERP → WMS, ERP → DB, ERP → bank simulator |
| Environment | DEV/SIT/UAT/PRE-PROD/PROD |
| Business scope | Pháp nhân, nhà máy, kho, quy trình hoặc loại giao dịch |
| Endpoint reference | URL/hostname/port/database hoặc tham chiếu cấu hình |
| Protocol | HTTPS, JDBC, SFTP, message broker hoặc giao thức được duyệt |
| Authentication | Workload identity, OAuth, certificate, service account hoặc cơ chế khác |
| Secret reference | Tên tham chiếu trong secret manager, không ghi giá trị secret |
| Permission scope | API scope, DB role, queue ACL, bucket policy |
| Data classification | Dữ liệu truyền, phân loại và yêu cầu mã hóa |
| Owner | Chủ nghiệp vụ, chủ hệ thống, integration owner |
| Rotation/expiry | Chu kỳ luân chuyển, ngày hết hạn và người chịu trách nhiệm |
| Monitoring | Log, alert, health check, retry và reconciliation |
| Change reference | CR/release/config version liên quan |

### Ví dụ các kết nối thường gặp

| Connection ID | Luồng | Thông tin cần tách |
|---|---|---|
| CON-ERP-DB-SIT | ERP SIT → DB SIT | DB endpoint, database/schema, service identity, DB role |
| CON-ERP-WMS-SIT | ERP SIT ↔ WMS SIT | API base URL, OAuth audience/scope, client credential reference |
| CON-ERP-MES-UAT | ERP UAT ↔ MES UAT | Endpoint UAT, chứng thư client, quyền theo nhà máy |
| CON-ERP-BANK-SIM | ERP SIT → ngân hàng giả lập | Sandbox URL, test certificate, tài khoản test, giới hạn số tiền |
| CON-ERP-DMS-PROD | ERP PROD ↔ kho tài liệu | Endpoint PROD, workload identity, quyền thư mục theo pháp nhân |

Các mã chỉ là ví dụ. Không ghi mật khẩu hoặc token trong ma trận kết nối; ma trận chỉ giữ tham chiếu secret và nơi quản lý.

## 5. Quản lý secret tập trung

Secret nên được lưu trong một **secret manager/vault** hoặc dịch vụ quản lý khóa được tổ chức phê duyệt. Cơ chế cụ thể có thể là dịch vụ cloud, vault nội bộ, HSM/KMS hoặc nền tảng quản lý chứng thư. Điều quan trọng là có kiểm soát vòng đời, quyền truy cập và audit.

### Năng lực tối thiểu

- Mã hóa khi lưu và khi truyền.
- Xác thực mạnh đối với người và workload truy cập.
- Phân quyền theo môi trường, ứng dụng, secret và hành động.
- Ghi audit ai đọc, tạo, thay đổi, luân chuyển hoặc thu hồi secret.
- Hỗ trợ versioning và rotation.
- Có cơ chế thu hồi, disable hoặc revoke nhanh.
- Cảnh báo truy cập bất thường và secret sắp hết hạn.
- Có backup/khôi phục theo chính sách và kiểm tra quyền truy cập backup.
- Có thể cấp secret runtime mà không cần ghi vào repository hoặc file build.
- Có phân tách quyền quản trị vault, quyền duyệt và quyền sử dụng.

### Secret reference thay vì secret value

Cấu hình ứng dụng chỉ nên chứa một tham chiếu tới secret, ví dụ:

~~~yaml
environment: SIT
connections:
  erpDatabase:
    hostRef: "config://sit/erp-db/host"
    database: "ERP_SIT"
    usernameRef: "secret://sit/erp-db/username"
    passwordRef: "secret://sit/erp-db/password"
  wmsApi:
    baseUrlRef: "config://sit/wms/base-url"
    clientIdRef: "config://sit/wms/client-id"
    clientSecretRef: "secret://sit/wms/client-secret"
    scope: "inventory.read inventory.write"
~~~

Các chuỗi config:// và secret:// chỉ minh họa quy ước tham chiếu, không phải cú pháp bắt buộc của một vault cụ thể. Tên database và scope trong ví dụ là dữ liệu giả lập. **Không ghi giá trị mật khẩu, token hoặc private key vào YAML.**

### Khi ứng dụng cần secret

- Dùng workload identity hoặc danh tính dịch vụ được cấp cho workload.
- Xác thực với secret manager qua kênh tin cậy.
- Chỉ lấy secret cần thiết cho kết nối đang chạy.
- Giữ secret trong bộ nhớ trong thời gian cần thiết, hạn chế bản sao.
- Không in secret vào log, trace, exception, metric label hoặc crash report.
- Khi secret thay đổi, có cơ chế refresh/reconnect có kiểm soát.

Không nên cấp một tài khoản quản trị vault có quyền đọc mọi secret cho toàn bộ ứng dụng chỉ để tiện cấu hình.

## 6. Ưu tiên danh tính workload và xác thực ngắn hạn

Tài khoản dịch vụ với mật khẩu tĩnh có thể cần thiết trong một số hệ thống cũ, nhưng nên ưu tiên phương thức giảm bí mật dài hạn khi nền tảng hỗ trợ.

Các lựa chọn:

- **Workload identity / managed identity:** ứng dụng chứng minh danh tính qua nền tảng chạy, không phải lưu mật khẩu dài hạn.
- **OAuth client credentials:** ứng dụng lấy access token ngắn hạn với audience và scope giới hạn; client secret hoặc chứng thư phải được quản lý.
- **Mutual TLS (mTLS):** hai đầu xác thực bằng chứng thư; private key cần được bảo vệ.
- **Short-lived credentials:** thông tin xác thực có thời hạn ngắn, tự cấp phát và thu hồi.
- **Service account:** dùng khi cần tương thích hệ thống cũ; phải tách theo môi trường và chức năng.

### Quy tắc quyền tối thiểu

Một tài khoản tích hợp ERP–WMS chỉ nên có quyền thực hiện các thao tác đã được phê duyệt, chẳng hạn đọc trạng thái nhận hàng và gửi xác nhận xuất kho trong phạm vi nhà máy liên quan. Không cấp quyền quản trị toàn bộ WMS nếu ứng dụng chỉ cần một nhóm API.

Tương tự:

- Tài khoản báo cáo nên đọc dữ liệu được phép, không có quyền ghi giao dịch.
- Tài khoản batch thanh toán chỉ được tạo/gửi lệnh theo quy trình đã duyệt, không tự duyệt thanh toán nếu SoD yêu cầu tách biệt.
- Tài khoản migration có quyền theo cửa sổ chuyển đổi, sau đó thu hồi hoặc giảm quyền.
- Tài khoản support không được dùng chung danh tính của người dùng nghiệp vụ.
- Tài khoản tích hợp theo pháp nhân phải được giới hạn đúng tenant/company scope nếu kiến trúc hỗ trợ.

### Ma trận quyền mẫu

| Danh tính | Môi trường | Quyền cần thiết | Quyền không nên có |
|---|---|---|---|
| app-erp-sit | SIT | Đọc/ghi API test và DB schema SIT theo chức năng | Truy cập DB PROD |
| svc-wms-sit | SIT | Gửi/nhận giao dịch kho SIT | Quyền quản trị ERP |
| svc-report-prod | PROD | Đọc view/bảng được duyệt | Ghi/sửa giao dịch |
| svc-payment-prod | PROD | Tạo tệp/lệnh theo quy trình đã duyệt | Tự phê duyệt nếu phải tách SoD |
| migration-operator | Theo cửa sổ migration | Quyền nạp dữ liệu đã phê duyệt | Quyền thường trực sau cutover |

Tên tài khoản là ví dụ. Quyền thực tế cần được kiểm tra theo ma trận vai trò, SoD, chính sách bảo mật và thiết kế tích hợp.

## 7. Tách cấu hình không bí mật khỏi secret

Một thiết kế dễ quản lý thường chia thành ba lớp:

1. **Cấu hình chung:** timeout mặc định, cách đặt tên log, feature flags không nhạy cảm.
2. **Cấu hình theo môi trường:** endpoint, database/schema, queue, tenant, TLS mode, retry và giới hạn.
3. **Secret theo môi trường:** mật khẩu, token, private key, credential và thông tin khôi phục.

Cấu hình theo môi trường cần được quản lý version, review và phát hành cùng release. Secret được cấp từ vault/secret manager tại runtime hoặc qua cơ chế triển khai được duyệt.

### Ví dụ cấu trúc cấu hình an toàn

~~~yaml
app:
  environment: UAT
  logLevel: INFO
  connectionTimeoutSeconds: 15
  retry:
    maxAttempts: 3
    backoffSeconds: 5

erp:
  api:
    baseUrl: "https://erp-uat.example.invalid/api"
    audience: "erp-uat"
    scope: "invoice.read payment.test"

database:
  host: "db-uat.example.invalid"
  port: 5432
  database: "ERP_UAT"
  usernameSecretRef: "vault://uat/erp-db-user"
  passwordSecretRef: "vault://uat/erp-db-password"
~~~

Miền .invalid được dùng để minh họa, không phải endpoint thật. Tham chiếu vault cũng là giá trị mẫu. Trong hệ thống thực, cấu hình phải dùng endpoint được cấp và secret reference đúng theo môi trường.

### Không ghép cấu hình từ nhiều môi trường

Một lỗi nguy hiểm là ứng dụng chạy ở UAT nhưng nhận database host PROD do biến môi trường bị đặt sai. Nên kiểm tra cặp cấu hình:

- environment = UAT
- endpoint thuộc allowlist UAT
- secret reference thuộc namespace UAT
- tenant/company scope đúng UAT
- certificate/trust bundle đúng môi trường
- outbound network chỉ tới dịch vụ được phê duyệt cho UAT

Nếu một thuộc tính không khớp, pipeline hoặc ứng dụng cần **fail closed**: dừng khởi động hoặc chặn release và báo lỗi rõ, thay vì tự chọn endpoint dự phòng không xác định.

## 8. Bảo vệ file cấu hình, repository và pipeline

### Repository

Có thể lưu cấu hình không bí mật cùng mã nguồn nếu chính sách cho phép. Không commit:

- Mật khẩu, API key, token, private key.
- File export secret manager chứa giá trị bí mật.
- Connection string đầy đủ có credential.
- Backup, dump hoặc log chứa dữ liệu nhạy cảm.
- File .env thực của nhà phát triển nếu có secret.

Sử dụng mẫu như .env.example chỉ có tên biến và placeholder; file chứa giá trị thật phải nằm ngoài repository và được bảo vệ theo chính sách. Nếu secret đã bị commit, xóa khỏi commit mới **không đủ**: phải coi là đã lộ, thu hồi/luân chuyển và rà soát lịch sử repository cùng các bản sao.

### Pipeline CI/CD

Pipeline cần:

1. Xác định rõ target environment từ tham số release đã được duyệt.
2. Xác thực danh tính pipeline bằng workload identity hoặc credential được quản lý.
3. Chỉ đọc secret namespace của môi trường đích.
4. Kiểm tra endpoint/tenant/certificate thuộc môi trường đó.
5. Không in giá trị secret khi chạy task hoặc khi lỗi.
6. Tách người duyệt release khỏi người có quyền sửa pipeline/secret ở mức cần thiết.
7. Lưu release ID, config version, secret version reference và audit, không lưu secret value.
8. Có kiểm tra ngăn artifact non-PROD được cấu hình để gọi PROD ngoài quy trình phát hành hợp lệ.

### Artifact bất biến và cấu hình theo đích

Có thể xây dựng một artifact ứng dụng đã kiểm thử và triển khai cùng artifact đó qua các môi trường. Các tham số endpoint và secret được bind tại thời điểm triển khai/runtime theo môi trường đích.

Cách này giúp tránh tạo nhiều bản build khác nhau chỉ vì endpoint hoặc mật khẩu. Tuy nhiên, phải lưu rõ **artifact version + config version + secret version/reference + environment** để tái hiện release.

## 9. Quản lý connection string và file cấu hình

Connection string thường kết hợp host, database, username, password, encryption mode và các tùy chọn. Vì vậy, chỉ cần in connection string ra log đã có thể làm lộ credential.

### Quy tắc

- Tách host/database/timeout khỏi secret khi có thể.
- Lấy username/password hoặc token từ secret manager.
- Không ghi connection string đầy đủ vào exception hoặc telemetry.
- Bật mã hóa đường truyền và xác minh chứng thư/hostname.
- Không tắt TLS verification để “cho kết nối chạy”.
- Hạn chế quyền đọc file cấu hình runtime và backup.
- Không đưa cấu hình PROD vào tài liệu hướng dẫn công khai hoặc ticket không kiểm soát.
- Định kỳ rà soát connection không còn sử dụng và thu hồi credential.

### Log an toàn

Thay vì log:

~~~text
Connection failed: Server=...;Database=...;User=...;Password=...
~~~

Nên log thông tin đủ để điều tra nhưng không lộ bí mật:

~~~text
Connection failed.
Environment=UAT
ConnectionId=CON-ERP-WMS-UAT
TargetService=wms-uat
CredentialReference=secret://uat/wms/client
ErrorCode=AUTHENTICATION_FAILED
CorrelationId=...
~~~

Không log access token, authorization header, cookie, private key, connection string đầy đủ hoặc dữ liệu nhạy cảm. Ngay cả secret reference cũng có thể cần che bớt tùy chính sách, vì nó tiết lộ tên hệ thống và cấu trúc vault.

## 10. Mã hóa đường truyền và xác minh đầu cuối

Mã hóa không chỉ là bật TLS. Ứng dụng cần xác minh đúng đối tác kết nối.

### Các điều kiện cần xác nhận

- Giao thức an toàn và phiên bản được tổ chức cho phép.
- Certificate chain hợp lệ, còn hạn và đúng hostname.
- Không bỏ qua kiểm tra chứng thư khi có lỗi.
- Nếu dùng mTLS, private key được lưu trong kho khóa an toàn và không xuất ra nơi không được phép.
- Thuật toán và cipher suite theo baseline an toàn của tổ chức.
- Kênh quản trị database, middleware và file transfer cũng được bảo vệ.
- Endpoint sandbox và production có chứng thư/authority riêng nếu cần.

### Kết nối tệp và SFTP

Với luồng batch ERP–ngân hàng hoặc ERP–nhà cung cấp:

- Dùng SFTP hoặc cơ chế truyền file an toàn đã phê duyệt.
- Xác minh host key theo kênh tin cậy; không chấp nhận host key mới chỉ vì lần đầu kết nối.
- Khóa SSH riêng theo môi trường và mục đích; giới hạn quyền thư mục.
- Tệp thanh toán/đối soát có kiểm soát quyền đọc, ghi, lưu trữ và xóa.
- Kiểm tra tên file, checksum, chữ ký và mã batch theo đặc tả.
- Không gửi lại tệp chỉ vì timeout mà chưa tra cứu trạng thái giao dịch.

### Chứng thư số và khóa ký

Phải có danh mục chứng thư gồm:

| Trường | Ý nghĩa |
|---|---|
| Certificate ID | Mã định danh |
| Purpose | TLS client/server, ký tệp, xác thực API |
| Environment | DEV/SIT/UAT/PRE-PROD/PROD |
| Owner | Người/nhóm chịu trách nhiệm |
| Key location | HSM/KMS/vault hoặc vị trí được duyệt |
| Valid from/to | Thời gian hiệu lực |
| Renewal lead time | Khoảng thời gian cần chuẩn bị gia hạn |
| Rotation procedure | Các bước đổi, kiểm tra và rollback |
| Dependent services | Ứng dụng, đối tác và giao diện bị ảnh hưởng |

Private key không được đưa vào source control, ticket hoặc chia sẻ qua chat. Với khóa ký có giá trị pháp lý hoặc tài chính, cần áp dụng kiểm soát mạnh hơn theo chính sách chữ ký số và quy định liên quan.

## 11. Quy trình cấp phát, sử dụng và thu hồi secret

Một secret có vòng đời đầy đủ:

~~~mermaid
flowchart TD
    A["Yêu cầu kết nối và xác định owner"] --> B["Phê duyệt phạm vi, danh tính và quyền"]
    B --> C["Tạo secret/identity theo môi trường"]
    C --> D["Lưu trong vault hoặc hệ thống khóa"]
    D --> E["Cấp phát runtime cho workload"]
    E --> F["Theo dõi truy cập, hạn và bất thường"]
    F --> G{"Đổi, hết hạn hoặc có sự cố?"}
    G -- "Đổi định kỳ/đến hạn" --> H["Rotation và kiểm tra kết nối"]
    H --> E
    G -- "Không" --> F
    G -- "Thu hồi" --> I["Revoke, disable và xác minh không còn sử dụng"]
    G -- "Nghi lộ secret" --> J["Incident response và rotation khẩn cấp"]
    J --> I
~~~

### Khi tạo secret

- Có ticket/yêu cầu được phê duyệt và Connection ID.
- Chọn đúng môi trường, ứng dụng và quyền tối thiểu.
- Đặt owner chính và owner dự phòng.
- Chọn thời hạn/rotation policy.
- Lưu vào kho được phê duyệt.
- Kiểm tra audit và khả năng thu hồi.

### Khi sử dụng

- Ứng dụng chỉ đọc secret cần thiết.
- Người vận hành truy cập qua quy trình có audit, không gửi giá trị qua chat/email.
- Không copy secret sang file tạm, clipboard hoặc máy cá nhân nếu không có cơ chế được duyệt.
- Không dùng secret của người dùng cá nhân cho kết nối hệ thống.
- Rà soát quyền truy cập định kỳ và khi đổi vai trò.

### Khi thu hồi

- Xác định ứng dụng và kết nối còn phụ thuộc.
- Cập nhật sang credential/identity mới nếu cần.
- Thu hồi credential cũ.
- Kiểm tra log để xác nhận credential cũ không còn hoạt động.
- Xóa/disable tham chiếu cũ theo chính sách lưu vết.
- Cập nhật ma trận kết nối và tài liệu vận hành.

Không xóa secret cũ trước khi hoàn tất trình tự chuyển đổi nếu hệ thống cần giai đoạn overlap. Nhưng overlap phải có thời hạn và người chịu trách nhiệm, không được để hai credential hoạt động vô hạn.

## 12. Rotation và gia hạn không làm gián đoạn tích hợp

Rotation là thay đổi secret/credential theo chính sách hoặc khi có rủi ro. Gia hạn chứng thư là một trường hợp riêng, thường cần phối hợp nhiều hệ thống.

### Mô hình rotation có overlap

1. Tạo credential mới với quyền và thời hạn đúng.
2. Cập nhật secret manager, tạo version mới.
3. Cấu hình ứng dụng nhận version mới.
4. Kiểm tra xác thực và một giao dịch thử an toàn.
5. Theo dõi kết nối, lỗi xác thực và hàng đợi trong khoảng chuyển tiếp.
6. Thu hồi credential cũ.
7. Kiểm tra credential cũ bị từ chối và cập nhật inventory.

Không phải hệ thống nào cũng hỗ trợ hai credential đồng thời. Nếu không có overlap, phải lên kế hoạch cửa sổ bảo trì và thứ tự đổi ở cả hai đầu.

### Lịch rotation

Không nên đặt một chu kỳ duy nhất cho mọi secret. Tần suất phụ thuộc loại credential, mức rủi ro, khả năng kỹ thuật, yêu cầu nhà cung cấp và chính sách tổ chức. Ví dụ:

- Token ngắn hạn: tự cấp mới theo luồng xác thực.
- Client secret: theo chính sách và hạn của nhà cung cấp, có thể hỗ trợ overlap.
- Password tài khoản cũ: theo chính sách bảo mật và khả năng tự động hóa.
- Certificate: gia hạn trước ngày hết hạn đủ lâu để thử trên môi trường thấp hơn.
- Khóa ký: theo chính sách quản lý khóa, quy định và kế hoạch chuyển khóa.

### Theo dõi hạn

Danh mục secret/certificate nên có:

- Owner và người dự phòng.
- Ngày tạo, ngày hết hạn, ngày rotation tiếp theo.
- Ứng dụng và kết nối phụ thuộc.
- Môi trường, version và trạng thái.
- Cảnh báo theo các mốc phù hợp, ví dụ 60/30/14 ngày trước hạn nếu chính sách cho phép.
- Kế hoạch gia hạn, test và rollback.

Các mốc cảnh báo là ví dụ, không phải lịch bắt buộc. Đối với chứng thư của ngân hàng hoặc dịch vụ bên ngoài, cần tính thời gian phê duyệt và lịch phối hợp của đối tác.

## 13. Xử lý khi secret bị lộ hoặc kết nối bị sử dụng trái phép

Nếu phát hiện secret trong Git, log, ticket, email, ảnh chụp, máy trạm hoặc bản backup, cần coi secret đó **có khả năng đã bị lộ**. Xóa khỏi nơi nhìn thấy không làm credential cũ mất hiệu lực.

### Trình tự phản ứng

1. **Báo incident:** ghi loại secret, môi trường, Connection ID, nơi phát hiện và thời điểm; không dán lại giá trị secret vào ticket.
2. **Đánh giá phạm vi:** secret nào, ứng dụng nào, pháp nhân nào, dữ liệu nào có thể bị truy cập.
3. **Containment:** disable/revoke hoặc hạn chế quyền theo phương án được người có thẩm quyền duyệt.
4. **Rotation:** tạo credential mới và cập nhật workload qua kênh an toàn.
5. **Kiểm tra truy cập:** xem audit vault, API, database, network, ERP và các hệ thống đích.
6. **Đối soát nghiệp vụ:** tìm giao dịch bất thường, sửa dữ liệu trái phép, bản tin bị gửi lặp hoặc quyền bị nâng.
7. **Khôi phục:** xác nhận kết nối hợp lệ trở lại, xử lý hàng đợi và giao dịch tồn đọng.
8. **Hậu kiểm:** xác định nguyên nhân, cập nhật quy trình, rà soát các secret tương tự và lưu bằng chứng.

Nếu credential có quyền ghi giao dịch tài chính hoặc dữ liệu cá nhân, phải phối hợp chủ nghiệp vụ, an toàn thông tin, pháp chế/tuân thủ và đơn vị vận hành theo quy trình incident của tổ chức.

### Không làm trong khi ứng phó

- Không gửi secret nguyên văn qua chat để hỏi đồng nghiệp.
- Không chỉ xóa file rồi coi sự cố đã xử lý.
- Không đổi secret mà quên cập nhật các workload phụ thuộc.
- Không tắt TLS hoặc giảm quyền kiểm soát để “khôi phục nhanh”.
- Không xóa log/audit đang cần điều tra.
- Không tiếp tục dùng tài khoản nghi bị lộ chỉ vì chưa thấy giao dịch bất thường.

## 14. Kiểm soát truy cập vào vault và cấu hình

Quản lý secret tập trung nhưng cấp quyền vault quá rộng vẫn là rủi ro. Cần tách vai trò:

| Vai trò | Quyền phù hợp |
|---|---|
| Secret owner | Đề nghị tạo, xác định mục đích và phê duyệt vòng đời trong phạm vi |
| Vault administrator | Quản trị nền tảng, chính sách và khả năng sẵn sàng; không mặc nhiên đọc mọi giá trị |
| Workload identity | Đọc secret được chỉ định trong runtime |
| Security/audit | Xem log và metadata cần thiết theo quyền |
| Release operator | Kích hoạt release; không nhất thiết được xem giá trị secret |
| Emergency responder | Quyền khẩn cấp có thời hạn, được ghi nhận và hậu kiểm |

### Các kiểm soát quan trọng

- Quyền đọc secret giới hạn theo path/namespace, môi trường và ứng dụng.
- Quyền tạo/rotate/revoke tách khỏi quyền sử dụng nếu phù hợp.
- Truy cập đặc quyền cần MFA và audit.
- Quyền break-glass có thời hạn, cảnh báo và hậu kiểm.
- Tài khoản cá nhân không thay thế danh tính dịch vụ.
- Rà soát người dùng rời dự án, đổi vai trò hoặc hết hợp đồng.
- Secret không được chia sẻ qua tài khoản nhóm không có audit.
- Backup của vault được bảo vệ tương đương hoặc cao hơn dữ liệu gốc.

### Phân quyền theo pháp nhân

Nếu một ứng dụng tích hợp hỗ trợ nhiều pháp nhân, kiểm tra:

- Có thể giới hạn quyền theo company/tenant không?
- Có tách secret theo pháp nhân khi dùng tài khoản ngân hàng hoặc API riêng không?
- Log có ghi pháp nhân và Connection ID để truy vết không?
- Một lỗi cấu hình có thể khiến dữ liệu TM01 bị gửi sang TM02 không?
- Ai phê duyệt mở rộng quyền từ một pháp nhân sang nhiều pháp nhân?

Không dựa vào một biến companyCode do người gọi tự gửi nếu server không kiểm tra quyền của danh tính đó.

## 15. Quản lý cấu hình và secret trong quá trình release

Mỗi release cần ghi nhận **bản ứng dụng, cấu hình và secret version/reference** tương ứng. Không cần lưu secret value trong biên bản release.

### Checklist release

1. Chọn đúng môi trường và release ID.
2. Xác nhận endpoint thuộc môi trường đích.
3. Kiểm tra secret reference tồn tại và workload được quyền đọc.
4. Xác nhận certificate/trust bundle còn hạn và đúng mục đích.
5. Kiểm tra scope/role và tài khoản tích hợp.
6. Xác nhận kết nối qua TLS/mTLS theo baseline.
7. Chạy health check không tạo giao dịch thật ngoài dự kiến.
8. Chạy test giao dịch an toàn, có mã tham chiếu.
9. Xác nhận log không lộ secret.
10. Lưu artifact version, config version, secret reference/version, người duyệt và kết quả.

### Release rollback

Khi rollback ứng dụng, secret/config cũng cần tương thích. Một phiên bản cũ có thể không hiểu cấu trúc token hoặc certificate mới. Vì vậy:

- Ghi tương thích ngược giữa application version và config schema.
- Không mặc định khôi phục secret cũ nếu đã thu hồi vì lý do bảo mật.
- Nếu secret mới lỗi, dùng credential dự phòng chỉ khi đã được phê duyệt và vẫn an toàn.
- Đánh giá các giao dịch đã gửi trước khi rollback.
- Xác nhận endpoint và quyền vẫn đúng môi trường sau khi quay lại phiên bản trước.

**Rollback phần mềm không đồng nghĩa rollback an toàn credential.** Credential đã lộ hoặc bị thu hồi không nên được khôi phục chỉ để làm bản cũ chạy.

## 16. Kiểm thử kết nối trong SIT/UAT và trước PROD

Một kết nối chỉ “ping được” chưa đủ chứng minh tích hợp ERP hoạt động đúng và an toàn.

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ENV-01 | ERP SIT đọc secret namespace SIT | Thành công đúng workload; không đọc được namespace PROD |
| ENV-02 | Ứng dụng UAT được cấu hình endpoint PROD | Pipeline/app chặn do environment/endpoint mismatch |
| ENV-03 | Secret hết hạn hoặc bị revoke | Kết nối thất bại có kiểm soát, alert và không lộ giá trị |
| ENV-04 | Rotation credential có overlap | Ứng dụng chuyển sang version mới, giao dịch thử thành công |
| ENV-05 | Credential cũ sau rotation bị revoke | Xác thực bằng credential cũ bị từ chối |
| ENV-06 | Tài khoản báo cáo thử ghi dữ liệu | Bị từ chối theo quyền chỉ đọc |
| ENV-07 | Tài khoản WMS thử truy cập pháp nhân ngoài phạm vi | Bị từ chối, có audit |
| ENV-08 | Chứng thư hết hạn/sai hostname | TLS handshake bị từ chối; không bỏ qua xác minh |
| ENV-09 | Lỗi xác thực được ghi log | Log không có password/token/private key/connection string |
| ENV-10 | Pipeline triển khai nhầm secret namespace | Release fail closed, không tiếp tục với credential sai |
| ENV-11 | Secret bị thu hồi trong khi workload chạy | Có cơ chế refresh/reconnect và cảnh báo theo thiết kế |
| ENV-12 | Tài khoản break-glass được dùng | Có approval, thời hạn, audit và hậu kiểm |

### SIT khác UAT ở điểm nào?

- **SIT:** kiểm tra kỹ thuật, kết nối, quyền, retry, rotation, lỗi, log và sự nhất quán giữa các hệ thống.
- **UAT:** chủ nghiệp vụ xác nhận giao dịch thực hiện được trong đúng phạm vi pháp nhân/role và không tạo kết quả sai.
- **Security test:** xác nhận quyền tối thiểu, secret exposure, TLS, audit và các tình huống truy cập trái phép.
- **Release rehearsal:** kiểm tra pipeline, bind config, lấy secret, smoke test và rollback trong môi trường tương đồng.

Kết quả PASS phải có môi trường, phiên bản, test data, identity, expected/actual, log đã che thông tin nhạy cảm và người xác nhận. Không đưa giá trị secret vào bằng chứng.

## 17. Ví dụ xuyên suốt: kết nối ERP SIT với WMS SIT

*Tình huống, tên hệ thống và mã kết nối trong mục này là giả định học tập.*

Một ERP triển khai cho công ty Alpha cần gửi yêu cầu xuất kho và nhận xác nhận xuất/nhập từ WMS. Trong SIT:

- ERP SIT chạy bằng workload identity app-erp-sit.
- WMS SIT cung cấp API test riêng.
- Middleware chuyển tiếp thông điệp.
- ERP và WMS cần dùng mã giao dịch tham chiếu chung để chống xử lý trùng.
- Tài khoản tích hợp chỉ được thao tác với kho Alpha trong phạm vi kiểm thử.

### Thiết kế cấu hình

| Thuộc tính | Giá trị logic trong thiết kế |
|---|---|
| Connection ID | CON-ERP-WMS-SIT |
| Environment | SIT |
| Source | ERP SIT |
| Target | WMS SIT |
| Protocol | HTTPS/TLS |
| Endpoint | URL sandbox được cấp cho SIT |
| Identity | app-erp-sit |
| Credential | Secret reference thuộc namespace SIT |
| Scope | inventory.issue, inventory.status.read |
| Company scope | Alpha test |
| Timeout | Theo baseline tích hợp đã duyệt |
| Retry | Theo quy tắc idempotency và trạng thái giao dịch |
| Owner | Integration owner và warehouse process owner |

### Cấu hình tham chiếu

~~~yaml
connectionId: "CON-ERP-WMS-SIT"
environment: "SIT"
target:
  baseUrl: "https://wms-sit.example.invalid/api"
  protocol: "HTTPS"
identity:
  type: "workload"
  name: "app-erp-sit"
auth:
  secretRef: "vault://sit/erp-wms/client-credential"
  audience: "wms-sit"
  scopes:
    - "inventory.issue"
    - "inventory.status.read"
security:
  tlsVerification: true
  companyScope:
    - "ALPHA-TEST"
~~~

Đây là cấu trúc minh họa. Endpoint dùng miền .invalid và secret reference giả lập. Trong cấu hình thật, giá trị được cấp từ hệ thống quản lý cấu hình và vault đã duyệt.

### Kiểm thử

1. ERP SIT lấy credential theo workload identity.
2. Gửi yêu cầu xuất kho test với mã giao dịch duy nhất.
3. WMS SIT xác nhận đã nhận và trả trạng thái.
4. Gửi lại cùng thông điệp để kiểm tra chống trùng theo thiết kế.
5. Dùng identity SIT thử đọc secret PROD: phải bị từ chối.
6. Thử gọi endpoint ngoài phạm vi hoặc pháp nhân khác: phải bị từ chối.
7. Luân chuyển credential, xác nhận ứng dụng dùng version mới.
8. Kiểm tra log và trace: không xuất hiện token hoặc connection string.

### Tiêu chí chấp nhận

- Chỉ identity được duyệt truy cập được secret SIT.
- Không có đường truy cập từ SIT sang PROD ngoài ngoại lệ được phê duyệt.
- TLS xác minh đúng endpoint.
- API scope và company scope đúng.
- Giao dịch không bị nhân đôi khi retry.
- Rotation không làm mất hoặc nhân đôi giao dịch.
- Log có Connection ID, Correlation ID, environment và mã lỗi nhưng không chứa secret.
- Có owner, runbook và cảnh báo hết hạn credential.

## 18. Quản lý thay đổi endpoint và secret

Thay đổi endpoint hoặc secret có thể ảnh hưởng nhiều ứng dụng. Không nên sửa trực tiếp trong production mà thiếu ticket, đánh giá và kiểm thử.

### Những thay đổi cần quản lý

- Đổi hostname, IP, port, database hoặc schema.
- Chuyển API base URL hoặc OAuth authority.
- Thay client ID, secret, certificate hoặc key pair.
- Thay API scope, DB role, queue ACL hoặc quyền pháp nhân.
- Đổi TLS policy, CA chain hoặc trust bundle.
- Thay timeout, retry, connection pool hoặc batch window.
- Chuyển endpoint nhà cung cấp hoặc ngân hàng.
- Thu hồi tài khoản tích hợp cũ.

### Nội dung change request

- Connection ID và các môi trường bị ảnh hưởng.
- Lý do, nguồn yêu cầu và ngày hiệu lực.
- Endpoint/secret reference trước và sau (không ghi secret value).
- Các ứng dụng, pháp nhân, quy trình và giao diện phụ thuộc.
- Phân tích quyền, dữ liệu, bảo mật, thời gian ngừng và giao dịch đang chạy.
- Kế hoạch thử, cutover, rollback/forward recovery.
- Owner, người phê duyệt và người trực vận hành.
- Bằng chứng sau thay đổi và cập nhật inventory.

Nếu một certificate dùng chung cho nhiều dịch vụ, cần đánh giá tất cả consumer trước khi thay. Nếu endpoint chuyển từ sandbox sang production, phải có gate riêng và người có quyền xác nhận, không chỉ thay một URL.

## 19. Bằng chứng và tài liệu vận hành

Bộ hồ sơ cần giúp người vận hành biết **kết nối nào đang chạy, dùng danh tính nào, ai sở hữu, secret ở đâu và khi nào phải đổi** mà không phải đọc giá trị secret.

| Tài liệu | Nội dung |
|---|---|
| Connection inventory | Connection ID, source/target, môi trường, owner và trạng thái |
| Environment matrix | Endpoint/config reference và ranh giới từng môi trường |
| Secret inventory | Secret ID/reference, loại, owner, namespace, expiry, rotation policy |
| Certificate register | Mục đích, serial/fingerprint theo chính sách, ngày hết hạn và phụ thuộc |
| Access matrix | Identity, role, scope, company/tenant và quyền quản trị |
| Network diagram | Luồng kết nối, vùng mạng, allowlist và trust boundary |
| Release record | App version, config version, secret reference/version và approval |
| Test evidence | SIT/UAT/security/rotation test và log đã redacted |
| Runbook | Health check, reconnect, rotation, revoke, retry, escalation |
| Incident record | Phạm vi, containment, rotation, điều tra và hậu kiểm |

### Runbook cần trả lời

- Làm sao xác định lỗi do endpoint, TLS, credential, quyền hay hệ thống đích?
- Ai được phép đọc secret và ai có thể rotate?
- Làm sao xác minh secret mới hoạt động mà không log giá trị?
- Nếu đối tác không nhận credential mới thì xử lý overlap thế nào?
- Hàng đợi/giao dịch nào phải đối soát sau khi kết nối phục hồi?
- Khi secret bị lộ, ai có quyền revoke và ai phê duyệt khôi phục?
- Khi certificate sắp hết hạn, owner nào phối hợp nhà cung cấp?

## 20. Chỉ số giám sát

| KPI | Cách hiểu |
|---|---|
| Secret inventory coverage | Kết nối có secret reference và owner / tổng kết nối cần xác thực |
| Rotation compliance | Secret được rotate đúng chính sách / secret đến hạn |
| Expiring certificate backlog | Số chứng thư gần hết hạn chưa có kế hoạch gia hạn |
| Stale credentials | Credential không còn được dùng nhưng chưa thu hồi |
| Excessive access findings | Danh tính có quyền vượt nhu cầu đã xác định |
| Cross-environment access violations | Số lần workload truy cập sai namespace/endpoint |
| Authentication failure rate | Tỷ lệ xác thực thất bại theo connection/environment |
| Secret exposure incidents | Sự cố secret xuất hiện trong log, code, ticket hoặc backup |
| Connection reconciliation exceptions | Giao dịch bị treo sau lỗi kết nối, retry hoặc phục hồi |
| Break-glass usage | Số lần dùng quyền khẩn cấp và tỷ lệ hậu kiểm đúng hạn |

Mỗi chỉ số phải có nguồn, khoảng thời gian, mẫu số và owner. Không chỉ nhìn tỷ lệ rotation cao: nếu secret bị rotate nhưng ứng dụng không được cập nhật đúng, availability có thể giảm. Không chỉ nhìn số lỗi xác thực thấp: credential quá rộng vẫn là rủi ro dù chưa bị lạm dụng.

## 21. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng chung credential giữa DEV và PROD | Thử nghiệm có thể truy cập dữ liệu thật | Tách namespace, identity và secret |
| Commit password vào Git | Secret có thể tồn tại trong lịch sử và bản sao | Secret manager; rotate khi đã lộ |
| Đưa token vào log để debug | Người đọc log có thể chiếm quyền | Redaction, log metadata an toàn |
| Lưu private key trong thư mục dự án | Mất kiểm soát bản sao và quyền | HSM/KMS/vault theo chính sách |
| Cấp quyền admin cho tài khoản tích hợp | Tăng phạm vi thiệt hại khi bị lộ | Least privilege, scope và company restriction |
| Tắt TLS verification khi lỗi | Có thể kết nối nhầm hoặc bị giả mạo | Sửa trust chain/hostname đúng cách |
| Không theo dõi certificate expiry | Tích hợp ngừng hoạt động đột ngột | Inventory, alert và renewal rehearsal |
| Retry khi không biết giao dịch đã xử lý chưa | Có thể tạo giao dịch trùng | Tra cứu trạng thái và idempotency |
| Không có owner cho secret | Không ai chịu trách nhiệm rotate | Owner chính/dự phòng và lịch rà soát |
| Dùng cấu hình UAT với endpoint PROD | Giao dịch sai môi trường | Environment binding và fail-closed validation |
| Không thu hồi tài khoản nhà thầu | Quyền tồn tại sau khi hết nhiệm vụ | Joiner/mover/leaver và expiry |
| Rollback ứng dụng bằng secret đã revoke | Kết nối lỗi hoặc tái sử dụng credential nguy hiểm | Tách rollback phần mềm khỏi quyết định credential |
| Chỉ test kết nối ping | Không phát hiện quyền sai, giao dịch sai hoặc log lộ secret | SIT/UAT, negative tests và reconciliation |

## 22. Checklist nghiệm thu bảo vệ kết nối

### Thiết kế và inventory

- [ ] Mỗi kết nối có Connection ID, source/target, environment và owner.
- [ ] Secret được phân loại riêng với tham số cấu hình.
- [ ] Endpoint, tenant, company scope và protocol đúng môi trường.
- [ ] Có ma trận DEV/SIT/UAT/PRE-PROD/PROD.
- [ ] Có danh mục secret/certificate và thời hạn.
- [ ] Có ma trận identity, role, scope và quyền theo pháp nhân.

### Lưu trữ và truy cập

- [ ] Secret không nằm trong source code, repository, tài liệu chia sẻ hoặc log.
- [ ] Secret manager/vault được phê duyệt, có audit và rotation.
- [ ] Workload identity hoặc cơ chế xác thực phù hợp được sử dụng.
- [ ] Quyền tối thiểu và SoD được kiểm chứng.
- [ ] Truy cập cross-environment bị chặn.
- [ ] Break-glass có thời hạn, phê duyệt và hậu kiểm.

### Kiểm thử và phát hành

- [ ] TLS/certificate/hostname được xác minh.
- [ ] Credential expiry/revoke và rotation đã được thử.
- [ ] Pipeline bind đúng config/secret namespace.
- [ ] Log không chứa secret.
- [ ] Retry, duplicate và reconciliation được kiểm tra.
- [ ] Release record lưu app/config/secret reference version.
- [ ] Rollback không khôi phục credential đã bị thu hồi vì sự cố.

### Vận hành

- [ ] Có owner chính và dự phòng.
- [ ] Có alert hết hạn và bất thường truy cập.
- [ ] Runbook xử lý auth failure, rotation, revoke và reconnect.
- [ ] Có kế hoạch xử lý giao dịch tồn sau sự cố kết nối.
- [ ] Có quy trình thu hồi quyền khi nhân sự/nhà thầu rời dự án.
- [ ] Có bằng chứng sign-off của security, integration và system owner.

## 23. Bài tập vận dụng

### Đề bài

Một doanh nghiệp đang chuẩn bị release ERP từ UAT lên PROD. Trong danh mục kết nối có:

| Connection | Cấu hình hiện tại | Phát hiện |
|---|---|---|
| ERP–DB | UAT endpoint, secret reference UAT | Đúng môi trường |
| ERP–WMS | URL PROD, client secret reference UAT | Sai chéo môi trường |
| ERP–Bank | Sandbox endpoint, chứng thư test | Phù hợp UAT; chưa được dùng ở PROD |
| ERP–DMS | PROD endpoint, tài khoản dịch vụ dùng chung DEV/PROD | Không tách credential |
| Reporting | Tài khoản chỉ đọc | Được cấp thêm quyền ghi do yêu cầu debug |
| Certificate API | Còn 20 ngày hiệu lực | Chưa có lịch gia hạn hoặc owner dự phòng |

Quy tắc dự án yêu cầu:

- Không có kết nối UAT gọi PROD ngoài ngoại lệ được duyệt.
- Không dùng chung credential giữa môi trường.
- Tài khoản báo cáo chỉ được đọc.
- Chứng thư phải có owner, kế hoạch gia hạn và kiểm thử trước hạn.
- Mọi secret phải được cấp qua cơ chế được phê duyệt và không xuất hiện trong log.

**Yêu cầu người học:**

1. Xác định từng phát hiện là lỗi cấu hình, lỗi phân quyền, rủi ro secret hay vấn đề readiness phát hành.
2. Chỉ ra những kết nối nào phải chặn release cho tới khi được xử lý.
3. Đề xuất cách tách identity/secret cho ERP–WMS và ERP–DMS.
4. Nêu các bước rotation hoặc thay credential an toàn mà không làm mất giao dịch.
5. Thiết kế ít nhất bốn kịch bản SIT/security test, trong đó có truy cập sai môi trường và thử quyền ghi của tài khoản báo cáo.
6. Nêu bằng chứng cần lưu để cho phép release PROD.

### Gợi ý tự đối chiếu

- **ERP–WMS:** UAT dùng URL PROD là vi phạm ranh giới môi trường; phải thay endpoint UAT và secret reference UAT tương ứng, sau đó kiểm tra audience/scope và network rule.
- **ERP–DMS:** credential dùng chung DEV/PROD phải được tách, tạo identity/secret riêng, chuyển ứng dụng và thu hồi credential dùng chung sau khi xác nhận không còn consumer.
- **Reporting:** quyền ghi vượt nhu cầu; phải khôi phục quyền chỉ đọc và thử âm tính thao tác ghi.
- **Certificate:** cần owner, renewal plan, thời gian phối hợp đối tác, test chain/hostname và cảnh báo; còn 20 ngày không tự động là đạt readiness.
- **ERP–Bank:** sandbox phù hợp UAT; trước PROD phải có endpoint, credential/certificate và phê duyệt production riêng. Không tái sử dụng chứng thư test.
- **ERP–DB:** kiểm tra thêm quyền DB, TLS, namespace và log; cấu hình đúng môi trường chưa chứng minh đủ mọi kiểm soát.
- Release chỉ được xem xét khi các gate bắt buộc đạt, có sign-off và bằng chứng đúng phiên bản.

## 24. Ghi nhớ

Bảo vệ kết nối ERP đòi hỏi quản lý riêng **secret, tham số cấu hình, danh tính, quyền, endpoint và vòng đời phát hành**. Mỗi môi trường phải có kết nối và credential phù hợp; workload chỉ nhận quyền tối thiểu cần thiết; secret được cấp phát qua kho được duyệt, luân chuyển, giám sát và thu hồi có kiểm soát.

Một release an toàn không chỉ chứng minh ứng dụng kết nối được. Nó phải chứng minh kết nối đúng môi trường, đúng đối tác, đúng pháp nhân và quyền, mã hóa đầu cuối, không lộ thông tin xác thực, xử lý rotation/retry an toàn và có thể đối soát sau sự cố. Những kiểm soát này giúp ERP vận hành ổn định qua DEV, SIT, UAT, PRE-PROD và PROD, đồng thời hỗ trợ tích hợp, phân quyền, kiểm thử, cutover và bàn giao vận hành.

