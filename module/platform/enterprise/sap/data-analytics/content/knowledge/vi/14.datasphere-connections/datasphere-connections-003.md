# Cấu hình thông tin kết nối và kiểm thử quyền đọc

> **Trọng tâm bài học:** Nối cấu hình connection với danh tính hiệu lực, đối tượng được phép và bằng chứng đọc đúng chứng từ tới người tiêu thụ. **Nguyên tắc cốt lõi:** Kiểm riêng cấu hình, Validate, quyền đọc nguồn và đầu ra consumer; chỉ nhận từng phần khi tập khóa, số tiền có đơn vị và phạm vi của đúng lượt đã được đối chiếu, không suy từ một thông báo thành công.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuẩn bị phiếu cấu hình không chứa bí mật, gắn đúng tenant, space, connection type, feature và đối tượng nguồn.
- Phân biệt quyền quản lý connection, quyền truy cập dữ liệu tại nguồn, quyền mô hình hóa trong space và quyền tiêu thụ đầu ra.
- Xác nhận danh tính nguồn hiệu lực, không mặc định người mở Datasphere cũng là người được dùng để đọc hệ thống nguồn.
- Lập kỳ vọng độc lập cho hai phạm vi tài khoản nguồn được duyệt; so khóa, chứng từ, giá trị và currency.
- Phân loại từ chối truy cập, tập rỗng, giá trị bằng không và số tiền thiếu.
- Viết kết luận có giới hạn, giữ riêng cấu hình dự định, tính toán fixture và kết quả runtime.

## 1. Bối cảnh và giới hạn của bài học

Trong module SAP Data Analytics, connection là một mắt xích từ chứng từ tới sản phẩm dữ liệu. Sai endpoint, sai tài khoản nguồn hoặc sai đối tượng vẫn có thể tạo ra một bảng có tên cột quen thuộc và tổng tiền nhìn hợp lý. Vì vậy, cấu hình không kết thúc ở việc điền đủ ô; nó kết thúc ở một hồ sơ có thể trả lời: ai đã đọc, đọc đâu, đọc bằng đường nào, đọc phần nào và số liệu có khớp hợp đồng không.

**Phạm vi thực hành:** toàn bộ alias người dùng, space, đối tượng, mã chứng từ và số tiền bên dưới đều là dữ liệu tổng hợp. Không có endpoint hoạt động, mật khẩu, private key hoặc token. Không tạo connection thật, không thay quyền, không chạy Validate trên tenant, không triển khai remote table và không truy vấn SAP thật. Phần thao tác là quy trình cho sandbox đã được đơn vị phê duyệt; phần có thể tự chạy ngay chỉ là chương trình JavaScript tính trên hằng số.

Bài không thay thế việc chọn loại connection và chuẩn bị đường mạng. Hồ sơ đầu vào phải xác nhận hai việc đó trước. Nếu còn thiếu nguồn/release/feature hoặc chưa có xác nhận đường kết nối, giữ trạng thái chưa sẵn sàng, không điền một loại gần giống để thử.

## 2. Bốn lớp quyền phải có bằng chứng riêng

### 2.1. Quyền của người cấu hình không phải quyền của dữ liệu nguồn

SAP mô tả connection là đối tượng liên kết Datasphere với nguồn hoặc đích; các thuộc tính và feature phụ thuộc connection type. Công cụ Connections được dùng trong ngữ cảnh space. Không suy rằng một cấu hình trong space này tự xuất hiện hoặc tự có quyền tương đương trong space khác. Xem [Integrating Data via Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/eb85e157ab654152bd68a8714036e463.html).

Trong hồ sơ, tách các lớp sau:

| Lớp | Câu hỏi phải trả lời | Bằng chứng tối thiểu của tình huống |
|---|---|---|
| Quản lý connection | Ai được tạo, sửa hoặc validate đúng connection trong space? | Phân công người thực hiện và xác nhận scoped role cho nhiệm vụ |
| Đọc hệ thống nguồn | Danh tính nào thực thi việc đọc đối tượng nguồn? | Xác nhận tài khoản/identity nguồn và hợp đồng phạm vi của tài khoản đó |
| Sử dụng dữ liệu trong Datasphere | Ai được dùng connection và đối tượng nhập trong space? | Phạm vi space, feature, object, vai trò nhiệm vụ đã duyệt |
| Tiêu thụ báo cáo | Người xem được đọc đầu ra nào và những dòng nào? | Đường tiêu thụ, danh tính hiệu lực và chính sách dòng của sản phẩm đích |

Tài liệu [Privileges by App, Tool, Object, and Task](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/2d8b7d04dcae402f911d119437ce0a74.html) liệt kê tổ hợp privilege cho tạo/sửa/validate connection; đây là một nhiệm vụ khác nhập nguồn và tiêu thụ dữ liệu. Khi thiếu nút hoặc bị từ chối, đối chiếu đúng nhiệm vụ với người quản trị. Không tự tăng thành quyền toàn tenant hoặc mượn tài khoản rộng để vượt qua bước đang bị chặn.

Ma trận trong bài là **chính sách học tập tự dựng**, không phải bảng quyền mặc định của các role SAP. Tên role hoặc mẫu role chưa đủ để kết luận quyền hiệu lực khi người đó còn nhận quyền từ các gán khác.

### 2.2. Danh tính nguồn có thể khác danh tính người tiêu thụ

Một connection sử dụng thông tin xác thực đã cấu hình có thể đọc nguồn dưới một danh tính kỹ thuật được chỉ định. Không được tự suy rằng hai người mở cùng workbook làm nguồn thấy hai danh tính khác nhau. Một đường truyền danh tính người dùng, nếu sản phẩm và feature có hỗ trợ, cần cấu hình và bằng chứng riêng cho đúng tổ hợp; chữ “live” hoặc “remote” không tự xác nhận điều này.

Bài dùng hai **alias nguồn mô phỏng**:

- `SRC_RD_A`: được chủ nguồn duyệt đọc A100 trên đúng view học tập.
- `SRC_RD_AB`: được duyệt riêng cho phạm vi A100/B200, chỉ dùng ở lượt chuẩn rộng độc lập.

Hai alias không phải tài khoản đăng nhập thật. Connection chính `SAP_LAB_HANA_RD01` dự định gắn với `SRC_RD_A`. Dữ liệu chuẩn của `SRC_RD_AB` dùng để luyện phân biệt phạm vi, không phải đề nghị đổi credential của connection chính cho đến khi đủ tổng.

Người xem sản phẩm đích có alias `VIEW_A`. Đây là một danh tính khác `SRC_RD_A`, dù trong case đều có kỳ vọng A100. Cần chứng minh riêng rằng đầu ra cho VIEW_A được bảo vệ đúng thiết kế. Không dùng số của tài khoản nguồn rộng để xác nhận quyền của VIEW_A.

### 2.3. Quyền nguồn không tự đi theo mọi bản sao

Một lượt đọc nguồn theo đúng tài khoản chỉ chứng minh phạm vi tại lượt đọc đó. Nếu dữ liệu sau này được nạp vào bảng cục bộ hoặc xuất ra tệp, phải có hợp đồng quyền, audience, lưu giữ và thu hồi cho bản đó. Không được kết luận “nguồn đã giới hạn nên mọi người trong space chỉ thấy đúng phần của mình”.

[Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3) mô tả cơ chế kiểm soát dòng trong Datasphere. Khi dùng DAC, cần xác nhận đúng đối tượng được bảo vệ và ngữ cảnh tiêu thụ. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) nêu các giới hạn cần xét tại space nguồn. Đây là lý do tách vùng quản trị chính sách khỏi người chỉ cần báo cáo, không phải hướng dẫn thử lối truy cập khác.

### 2.4. Đọc không đồng nghĩa toàn bộ workflow không tạo metadata

Thử một câu đọc trên đối tượng được phép khác việc tạo connection, nhập định nghĩa nguồn hoặc triển khai một remote table trong Datasphere. Các bước sau có thể tạo hoặc thay đổi metadata tại đích dù mục tiêu nghiệp vụ là chỉ đọc nguồn. Chỉ người có nhiệm vụ đã duyệt mới được làm; người xem không cần được cấp quyền quản trị connection chỉ để chứng minh báo cáo.

Trong bài, mọi bước metadata đều ở mức phiếu và mô tả. Không có câu lệnh tạo tài khoản, GRANT, thay certificate, mở firewall hoặc tắt kiểm tra bảo vệ.

## 3. Hồ sơ cấu hình trước khi mở wizard

### 3.1. Chốt một đường cụ thể thay vì “kết nối SAP”

Tình huống CONN-RD-03 đã chọn ở cấp thiết kế:

| Thuộc tính | Giá trị mô phỏng đã chốt | Điều chưa được suy ra |
|---|---|---|
| Môi trường đích | `LAB_DSP_QA` | Không phải tenant sản xuất |
| Loại space | SAP HANA database space | Không áp nguyên các feature sang file space |
| Space nhận | `FIN_INGEST_QA` | Tên không tự tạo phạm vi công ty |
| Connection type | SAP HANA, nguồn SAP HANA Cloud giả lập | Không phải SAP ABAP hoặc S/4HANA Cloud connection |
| Feature cần dùng | Remote Tables, Remote Only cho lượt đọc kiểm soát | Không yêu cầu replication/CDC/model import |
| Đối tượng nguồn đã duyệt | `LAB_SRC.V_DOC_CONN_T01` | Không phải tên bảng chuẩn SAP hay internal artifact |
| Nguồn dữ kiện học tập | View giả lập trên fixture S1 | Không có view thật được tạo bởi bài |
| Danh tính nguồn chính | Alias `SRC_RD_A` | Không mặc định bằng người mở Data Builder |
| Người cấu hình | Alias `INT_QA` được giao nhiệm vụ | Không mặc định người đó có quyền dữ liệu toàn doanh nghiệp |
| Người xem đích | Alias `VIEW_A` | Phải có lượt kiểm đầu ra riêng |
| Mục đích | So số kiểm soát A100, năm 2026, kỳ 011 | Không tải toàn bộ lịch sử, không ghi nguồn |

[Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91) giải thích mỗi loại connection có tập feature nhất định. [Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html) là nơi đối chiếu tính năng trước khi cấu hình. Chọn Remote Only trong case là quyết định giảm phạm vi thao tác; nó không tự thay thế xác nhận quyền nguồn hoặc chính sách dòng của đích.

**Phạm vi của Data Access:** Trong tài liệu SAP HANA Cloud, `Remote Only` chọn cách truy cập cho **remote tables**, không tự tắt mọi feature mà connection type hỗ trợ hoặc thay quyền nguồn. Ví dụ, khả năng dùng replication flow phải được xét như một đường riêng; C1 không cấp phép dùng đường đó chỉ vì nó có mặt trong sản phẩm. Kiểm đúng thuộc tính đã lưu, nhiệm vụ được duyệt và đối tượng đích, không diễn giải `REMOTE_ONLY` trong manifest thành một cơ chế chặn mọi dạng sao chép.

### 3.2. Phiếu cấu hình không chứa secret

Mẫu sau là **manifest tài liệu**, không phải payload để nhập qua REST API hoặc CLI. Những khóa do bài đặt chỉ giúp người rà soát đối chiếu; không khẳng định đó là schema API của SAP.

```yaml
record_id: CONN-RD-03
record_version: C1
environment_alias: LAB_DSP_QA
space_id: FIN_INGEST_QA
space_storage_type: SAP_HANA_DATABASE
connection_technical_name: SAP_LAB_HANA_RD01
connection_business_name: Nguon chung tu tong hop A100 - QA
connection_type: SAP_HANA
source_category: CLOUD
source_system_alias: HANA_LAB_SOURCE
source_release_evidence: REF_RELEASE_01
endpoint_reference: REF_ENDPOINT_01
sql_service_reference: REF_SQL_SERVICE_01
transport_security_evidence: REF_TLS_01
authentication_method_reference: REF_AUTH_METHOD_01
credential_owner: SOURCE_ACCESS_OWNER
credential_reference: REF_CREDENTIAL_01
effective_source_identity_alias: SRC_RD_A
enabled_feature_in_scope: REMOTE_TABLES
remote_table_data_access: REMOTE_ONLY
approved_source_object: LAB_SRC.V_DOC_CONN_T01
approved_target_object_alias: RT_DOC_CONN_T01
source_policy_version: P1
target_consumer_policy_reference: REF_TARGET_POLICY_01
data_contract: DOC_READ_V1
expected_snapshot: S1
runtime_execution: NOT_EXECUTED
```

Không có host thật, số cổng thật, user thật hoặc giá trị mật khẩu. `REF_CREDENTIAL_01` là một mã tham chiếu giả lập, không phải đường dẫn tới kho bí mật. Khi áp dụng trong đơn vị, nội dung bí mật được người có thẩm quyền cung cấp trực tiếp qua cơ chế được duyệt của sản phẩm. Không đưa bí mật vào manifest, mã truy vấn, ảnh chụp hoặc bài tập.

[Tạo connection](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c2165842082c43fc85bad9f0c97572bb.html) cần các thuộc tính theo loại nguồn được chọn. Nguồn [SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md) phân biệt Cloud/on-premise, phương thức xác thực và tùy chọn truy cập dữ liệu. Không sao chép thuộc tính của loại nguồn khác hoặc lấy mặc định trên màn hình làm chính sách đã được duyệt.

### 3.3. Rà từng nhóm trường với đúng chủ xác nhận

| Nhóm trường | Người xác nhận trong case | Kiểm điều gì | Khi chưa có bằng chứng |
|---|---|---|---|
| Tenant/space | Chủ nền tảng đích | Đúng QA, đúng space và loại storage | Chưa cấu hình |
| Source/release/feature | Chủ tích hợp cùng chủ nguồn | Hỗ trợ đúng đường Remote Tables của case | Trả hồ sơ chọn loại connection |
| Endpoint/SQL service | Quản trị nguồn | Định danh dịch vụ đúng, không nhầm giao diện ứng dụng | Không đoán host/cổng |
| Bảo vệ truyền tải | Quản trị nền tảng | Cấu hình tin cậy được phê duyệt cho đúng dịch vụ | Dừng tại cổng bảo vệ |
| Cách xác thực | Chủ truy cập nguồn | Cơ chế được hỗ trợ và được đơn vị cho phép | Không chọn cách khác chỉ vì dễ nhập |
| Danh tính và quyền nguồn | Chủ dữ liệu/quản trị truy cập | SRC_RD_A, đúng view và chính sách A100 | Chưa gọi đó là lượt thử hợp lệ |
| Thuộc tính feature | Chủ tích hợp | Chỉ Remote Tables/Remote Only trong scope | Không nhận replication như mặc định |
| Output/consumer | Chủ sản phẩm đích | Đúng đối tượng, persona và chính sách đích | Chưa nghiệm thu báo cáo |

Một ảnh wizard chỉ chứng minh các giá trị đang hiện ở lúc chụp. Hồ sơ phải liên kết được với cấu hình đã lưu có hiệu lực. Nếu một trường được người có quyền khác đổi sau đó, cần version cấu hình và lượt kiểm mới.

### 3.4. Những điều không ghi vào biên bản

Không lưu mật khẩu, nội dung private key, token, chuỗi kết nối có secret hoặc toàn bộ diagnostic dump. Không yêu cầu người chạy gửi credential qua chat để “kiểm giúp”. Với lỗi xác thực, chỉ giữ mã lượt, loại cơ chế, alias danh tính, thời điểm và thông báo đã giảm thiểu theo chính sách.

Tên kỹ thuật, mô tả, ảnh chụp và log cũng có thể tiết lộ thông tin vận hành. Bằng chứng gửi người rà soát chỉ chứa phần họ được phép xem. Nếu một thông báo có dữ liệu thật hoặc bí mật ngoài dự kiến, dừng phân phối và chuyển đầu mối, không sao chép nguyên văn vào bài học hay phiếu công khai.

## 4. Quy trình cấu hình và kiểm đọc có cổng dừng

### 4.1. Luồng từ phiếu đến kết luận

```mermaid
flowchart TD
    A["Chot scope, object, identity va hop dong"] --> B["Ra phieu cau hinh C1 khong co secret"]
    B --> C{"Du phe duyet va bang chung dau vao?"}
    C -->|Chua| X["Giu BLOCKED, chuyen dung chu phu trach"]
    C -->|Du| D["Nguoi duoc giao luu cau hinh trong sandbox"]
    D --> E["Validate dung connection va feature"]
    E --> F{"Dung danh tinh, object va duong doc?"}
    F -->|Chua ro| X
    F -->|Dung| G["Doc mau nho theo ca duoc duyet"]
    G --> H["So khoa, so chung tu va tien theo currency"]
    H --> I{"Du bang chung du lieu va pham vi?"}
    I -->|Chua| Y["Giu ngoai le, khong doi quyen de ep khop"]
    I -->|Du| J["Kiem dau ra consumer rieng"]
    J --> K["Luu ket luan co gioi han va version"]
```

Đây là luồng quyết định học tập, không phải ảnh chụp màn hình hay tên trạng thái chính thức của sản phẩm. `BLOCKED` là trạng thái hồ sơ do case đặt. Một cổng chưa đạt phải được giữ rõ, không biến thành chú thích nhỏ dưới kết luận “thành công”.

### 4.2. Các bước cho sandbox đã được duyệt

1. **Đối chiếu scope:** người thực hiện xác nhận môi trường, space, type và feature từ C1. Nếu đang ở tenant khác thì dừng, không “thử nhanh rồi quay lại”.
2. **Mở đúng quy trình tạo/sửa connection:** chỉ người được giao nhiệm vụ quản lý connection làm bước này. Với cấu hình đã có, xác nhận owner và ảnh hưởng trước khi sửa.
3. **Điền các trường từ nguồn phê duyệt:** endpoint và thông tin xác thực đi qua cơ chế được duyệt; phiếu chỉ giữ tham chiếu và alias.
4. **Rà feature:** kiểm chế độ đọc nguồn, không tự bật replication hoặc các tính năng không thuộc lượt thử.
5. **Lưu và đối chiếu:** liên kết C1 với đối tượng đã lưu, ghi thời gian và phần người chạy không được phép quan sát.
6. **Validate:** ghi đúng connection, feature được kiểm và chi tiết kết quả tương ứng. Không lấy thông báo của connection khác hoặc một lần cũ làm bằng chứng.
7. **Đọc đúng đối tượng đã được duyệt:** nếu cần nhập định nghĩa remote table ở đích thì đó là bước riêng phải được duyệt; không mở rộng sang schema hoặc đối tượng khác.
8. **Thu observed tối thiểu:** chỉ cột và dòng trong kế hoạch, gắn run ID, identity, context và snapshot.
9. **So với expected độc lập:** kiểm cấu trúc/khóa trước tiền; áp cùng grain và đơn vị.
10. **Đánh giá consumer:** đường VIEW_A có phiên và bằng chứng riêng; không suy nó đạt vì source connection đạt.

Không có lời hứa rằng mọi connection type có cùng nút, cùng trường hoặc cùng hỗ trợ validation. Tài liệu [Integrating Data via Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/eb85e157ab654152bd68a8714036e463.html) phân biệt cả custom connection type; cần chọn đúng tài liệu của loại đang dùng. Case này chỉ xét connection type SAP cung cấp, không suy hành vi sang custom connection trong file space.

### 4.3. Validate trả lời câu gì và chưa trả lời câu gì?

| Quan sát | Có thể ghi | Không được ghi |
|---|---|---|
| Cấu hình đã được lưu | Đối tượng connection tồn tại ở đúng space/version đã xác nhận | Đã đọc dữ liệu đúng |
| Validate cho feature trong scope thành công | Bước kiểm kỹ thuật tương ứng đạt tại thời điểm đó | Mọi object nguồn đều đọc được; mọi người dùng đều đúng quyền |
| Metadata của view được phép xuất hiện | Có bằng chứng nhìn thấy định nghĩa theo đường đang xét | Có quyền đọc các dòng; số tiền đúng |
| Đọc mẫu trả đúng bộ số fixture | Ca dữ liệu mô phỏng hoặc sandbox cụ thể khớp kỳ vọng | Đã nghiệm thu toàn nguồn/toàn lịch sử/tải sản xuất |
| VIEW_A thấy đúng dữ liệu | Đường consumer đã kiểm có kết quả phù hợp trong context ghi nhận | Mọi bản sao/xuất tệp đều đã được bảo vệ |

Đừng biến một lỗi ở lớp sau thành lý do bỏ qua lớp trước. Ví dụ, Validate thành công nhưng đọc view bị từ chối có thể là một điều kiện quyền đối tượng hoặc cấu hình feature cần xác minh. Chưa đủ căn cứ nói hệ thống nguồn hỏng hoặc tăng quyền tổng quát.

### 4.4. Định nghĩa ca từ chối trước khi chạy

Trong kế hoạch, `DENY_CASE_01` đại diện cho một đối tượng synthetic được chủ nguồn chỉ định là không thuộc scope của SRC_RD_A. Không đưa tên object thật ngoài phạm vi vào bài; không liệt kê schema rồi chọn thử nhiều đối tượng để xem cái nào đọc được.

Chỉ người được phép chạy ca đã duyệt, một lần theo kế hoạch. Kỳ vọng là **từ chối**, không phải trả về một bảng dữ liệu. Nếu dữ liệu ngoài phạm vi xuất hiện, ngừng đọc thêm và chuyển bằng chứng tối thiểu; không tiếp tục truy vết hoặc tải về để “chứng minh rõ hơn”.

## 5. Fixture DOC_READ_V1 và số kỳ vọng

### 5.1. Hợp đồng cố định

Fixture là view học tập logic có các cột bên dưới. Chúng không phải tên trường của một bảng SAP chuẩn. Đơn vị tiền giữ nguyên; không có quy đổi tỷ giá.

- Khóa dòng: `SOURCE/CLIENT/LEDGER/COMPANY/FY/DOC/ITEM`.
- Khóa chứng từ: giống khóa dòng nhưng bỏ ITEM.
- Snapshot S1 là một ảnh dữ liệu; SNAPSHOT không được dùng để cộng nhiều bản của cùng dòng.
- Lát nghiệp vụ: SOURCE = ERP_SIM, CLIENT = 100, LEDGER = 0L, FY = 2026, PERIOD = 011, STATE = POSTED, SNAPSHOT = S1.
- Tập nghiệp vụ trước chính sách công ty gồm L01–L11.
- P1/SRC_RD_A: chỉ A100. P1/SRC_RD_AB: A100/B200. C300 không thuộc cả hai phạm vi.
- NET là số tiền có dấu; COST là chi phí có dấu; MARGIN = NET − COST.
- Giá trị trong bảng là tiền theo currency, chưa phải số cent; mỗi amount có tối đa hai số lẻ.
- Dung sai học tập: bằng nhau tại cent và bằng nhau về thuộc tính/khóa. Không nới dung sai để làm tổng khớp.
- Tất cả cột không ghi khác trong bảng có CLIENT = 100 và LEDGER = 0L.

| LINE | SOURCE | COMPANY | FY | PERIOD | DOC | ITEM | STATE | SNAPSHOT | CURRENCY | NET | COST |
|---|---|---|---|---|---|---|---|---|---|---:|---:|
| L01 | ERP_SIM | A100 | 2026 | 011 | D1001 | 10 | POSTED | S1 | USD | 1000.00 | 600.00 |
| L02 | ERP_SIM | A100 | 2026 | 011 | D1001 | 20 | POSTED | S1 | USD | 250.00 | 150.00 |
| L03 | ERP_SIM | A100 | 2026 | 011 | D1002 | 10 | POSTED | S1 | USD | -150.00 | -90.00 |
| L04 | ERP_SIM | A100 | 2026 | 011 | D1003 | 10 | POSTED | S1 | USD | 0.00 | 0.00 |
| L05 | ERP_SIM | A100 | 2026 | 011 | D1004 | 10 | POSTED | S1 | EUR | 80.00 | 50.00 |
| L06 | ERP_SIM | A100 | 2026 | 011 | D1005 | 10 | POSTED | S1 | EUR | 20.00 | 10.00 |
| L07 | ERP_SIM | B200 | 2026 | 011 | D1001 | 10 | POSTED | S1 | USD | 600.00 | 360.00 |
| L08 | ERP_SIM | B200 | 2026 | 011 | D2002 | 10 | POSTED | S1 | USD | -100.00 | -60.00 |
| L09 | ERP_SIM | B200 | 2026 | 011 | D2003 | 10 | POSTED | S1 | USD | 200.00 | 120.00 |
| L10 | ERP_SIM | B200 | 2026 | 011 | D2004 | 10 | POSTED | S1 | EUR | 120.00 | 75.00 |
| L11 | ERP_SIM | C300 | 2026 | 011 | D3001 | 10 | POSTED | S1 | USD | 400.00 | 240.00 |
| L12 | ERP_SIM | A100 | 2026 | 011 | D0012 | 10 | DRAFT | S1 | USD | 300.00 | 180.00 |
| L13 | ERP_SIM | A100 | 2026 | 012 | D0013 | 10 | POSTED | S1 | USD | 70.00 | 42.00 |
| L14 | ERP_SIM | A100 | 2025 | 011 | D0014 | 10 | POSTED | S1 | USD | 50.00 | 30.00 |
| L15 | ERP_SIM | A100 | 2026 | 011 | D0015 | 10 | POSTED | S0 | USD | 900.00 | 540.00 |
| L16 | ERP_OTHER | A100 | 2026 | 011 | D0016 | 10 | POSTED | S1 | USD | 500.00 | 300.00 |

LINE là nhãn tiện đọc của fixture, không thay đầy đủ khóa khi thiết kế thực. D1001 xuất hiện ở A100 và B200; chỉ đếm DOC sẽ gộp nhầm hai chứng từ khác công ty. L01/L02 cùng chứng từ nhưng khác item nên phải giữ cả hai.

### 5.2. Bộ số chuẩn của từng phạm vi

| Danh tính nguồn | Tập dòng | Số dòng | Số chứng từ đầy đủ | Phạm vi công ty |
|---|---|---:|---:|---|
| SRC_RD_A | L01–L06 | 6 | 5 | A100 |
| SRC_RD_AB | L01–L10 | 10 | 9 | A100, B200 |

| Danh tính | Currency | Dòng | Chứng từ | NET dương | NET âm | NET thuần | Tổng trị tuyệt đối NET | COST | MARGIN |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SRC_RD_A | USD | 4 | 3 | 1250.00 | -150.00 | 1100.00 | 1400.00 | 660.00 | 440.00 |
| SRC_RD_A | EUR | 2 | 2 | 100.00 | 0.00 | 100.00 | 100.00 | 60.00 | 40.00 |
| SRC_RD_AB | USD | 7 | 6 | 2050.00 | -250.00 | 1800.00 | 2300.00 | 1080.00 | 720.00 |
| SRC_RD_AB | EUR | 3 | 3 | 220.00 | 0.00 | 220.00 | 220.00 | 135.00 | 85.00 |

Tự tính A100/USD: 1000 + 250 − 150 + 0 = 1100; COST = 600 + 150 − 90 + 0 = 660. Không tính 1100 USD + 100 EUR thành “1200 tiền”. Phần B200 giải thích chênh AB−A là 700 USD và 120 EUR, trên đúng L07–L10.

MARGIN dùng để kiểm thêm phép tính, không phải một nguồn độc lập thay thế NET/COST. Hai cột đều có lỗi giống nhau vẫn có thể cho margin nhìn đúng; kiểm từng cột và từng khóa theo hợp đồng.

### 5.3. Bốn trạng thái thường bị ghi nhầm

| Tình huống | Phải ghi | Không ghi |
|---|---|---|
| Tài khoản không có quyền object, lượt đọc bị từ chối | DENIED theo ca đã duyệt, không có kết quả dữ liệu để so | Tổng nguồn bằng 0 |
| Được phép đọc nhưng lát kỳ/công ty không có dòng | EMPTY cùng context; tổng vô hướng có thể có hành vi khác bảng nhóm | Connection bị lỗi hoặc giao dịch bằng 0 |
| Có L04 với NET/COST bằng 0 | Một dòng có thật, một khóa/chứng từ có thật | Có thể bỏ vì không ảnh hưởng tổng |
| NET của L02 chưa biết | NULL/thiếu giá trị, không công bố tổng hoàn chỉnh | Thay bằng 0 và nhận tổng đã biết là đủ |

Case không yêu cầu tạo tài khoản “không có quyền” để thử thật. Các trạng thái DENIED/EMPTY dưới đây chỉ là hồ sơ và quan sát giả lập; việc chuẩn bị persona thật thuộc quản trị viên trong một kế hoạch khác đã được duyệt.

## 6. Oracle tham chiếu chỉ tính trên hằng số

Chương trình sau không kết nối mạng, không đọc credential, không gọi SAP và không tạo tệp. Nó tạo S1 từ dữ kiện trong bài, tính expected và kiểm các observed sai dựng sẵn. Tất cả amount được lưu bằng số nguyên cent, trong miền an toàn của Number; đây không phải cách mặc định cho tiền lớn tùy ý.

So sánh khóa trước, kiểm NULL/trùng trước delta. Không lọc observed theo danh sách expected rồi mới so, vì cách đó xóa bằng chứng dòng vượt phạm vi. CURRENCY/PERIOD/STATE/SNAPSHOT được so như thuộc tính của dòng, không thêm vào khóa để biến lỗi đổi thuộc tính thành “một dòng khác”.

```javascript
"use strict";
const seed = [
 ["L01","ERP_SIM","A100","2026","011","D1001","10","POSTED","S1","USD",100000,60000],
 ["L02","ERP_SIM","A100","2026","011","D1001","20","POSTED","S1","USD",25000,15000],
 ["L03","ERP_SIM","A100","2026","011","D1002","10","POSTED","S1","USD",-15000,-9000],
 ["L04","ERP_SIM","A100","2026","011","D1003","10","POSTED","S1","USD",0,0],
 ["L05","ERP_SIM","A100","2026","011","D1004","10","POSTED","S1","EUR",8000,5000],
 ["L06","ERP_SIM","A100","2026","011","D1005","10","POSTED","S1","EUR",2000,1000],
 ["L07","ERP_SIM","B200","2026","011","D1001","10","POSTED","S1","USD",60000,36000],
 ["L08","ERP_SIM","B200","2026","011","D2002","10","POSTED","S1","USD",-10000,-6000],
 ["L09","ERP_SIM","B200","2026","011","D2003","10","POSTED","S1","USD",20000,12000],
 ["L10","ERP_SIM","B200","2026","011","D2004","10","POSTED","S1","EUR",12000,7500],
 ["L11","ERP_SIM","C300","2026","011","D3001","10","POSTED","S1","USD",40000,24000],
 ["L12","ERP_SIM","A100","2026","011","D0012","10","DRAFT","S1","USD",30000,18000],
 ["L13","ERP_SIM","A100","2026","012","D0013","10","POSTED","S1","USD",7000,4200],
 ["L14","ERP_SIM","A100","2025","011","D0014","10","POSTED","S1","USD",5000,3000],
 ["L15","ERP_SIM","A100","2026","011","D0015","10","POSTED","S0","USD",90000,54000],
 ["L16","ERP_OTHER","A100","2026","011","D0016","10","POSTED","S1","USD",50000,30000]
];
const fields = ["line","source","company","fy","period","doc","item",
                "state","snapshot","currency","net","cost"];
const S1 = seed.map(a => ({...Object.fromEntries(fields.map((f,i)=>[f,a[i]])),
                          client:"100",ledger:"0L"}));
const keyFields = ["source","client","ledger","company","fy","doc","item"];
const attrFields = ["period","state","snapshot","currency"];
const key = r => JSON.stringify(keyFields.map(f=>r[f]));
const docKey = r => JSON.stringify(keyFields.slice(0,-1).map(f=>r[f]));
const copy = rows => rows.map(r=>({...r}));
const policies = {SRC_RD_A:["A100"], SRC_RD_AB:["A100","B200"]};
function expected(rows, alias, snapshot="S1") {
  if (!Object.hasOwn(policies,alias)) throw Error("UNKNOWN_PERSONA");
  return rows.filter(r =>
    r.source==="ERP_SIM" && r.client==="100" && r.ledger==="0L" &&
    r.fy==="2026" && r.period==="011" && r.state==="POSTED" &&
    r.snapshot===snapshot && policies[alias].includes(r.company));
}
function index(rows) {
  const byKey = new Map(), issues=[];
  rows.forEach((r,i)=>{
    if (keyFields.some(f=>typeof r[f]!=="string" || r[f]==="")) {
      issues.push("BAD_KEY@"+i); return;
    }
    if (attrFields.some(f=>typeof r[f]!=="string" || r[f]===""))
      issues.push("BAD_ATTRIBUTE@"+i);
    if (!Number.isSafeInteger(r.net) || !Number.isSafeInteger(r.cost))
      issues.push("MISSING_OR_UNSAFE_AMOUNT@"+i);
    const k=key(r);
    if (byKey.has(k)) issues.push("DUPLICATE_KEY@"+r.line);
    else byKey.set(k,r);
  });
  return {byKey,issues};
}
function controls(rows) {
  const ix=index(rows);
  if (ix.issues.length) throw Error(ix.issues.join(","));
  const groups=new Map();
  for (const r of rows) {
    if (!groups.has(r.currency))
      groups.set(r.currency,{currency:r.currency,rows:0,docs:new Set(),
        positive:0,negative:0,net:0,absolute:0,cost:0});
    const g=groups.get(r.currency);
    g.rows++; g.docs.add(docKey(r)); g.net+=r.net;
    g.cost+=r.cost; g.absolute+=Math.abs(r.net);
    if(r.net>0) g.positive+=r.net;
    if(r.net<0) g.negative+=r.net;
  }
  return [...groups.values()].sort((a,b)=>a.currency.localeCompare(b.currency))
    .map(g=>({...g,docs:g.docs.size,margin:g.net-g.cost}));
}
function compare(exp,obs) {
  const a=index(exp),b=index(obs);
  if(a.issues.length) throw Error("BAD_EXPECTED:"+a.issues.join(","));
  if(b.issues.length) return {pass:false,issues:b.issues};
  const missing=[],unexpected=[],different=[];
  const deltaByCurrency={};
  for(const [k,e] of a.byKey) {
    if(!b.byKey.has(k)){missing.push(e.line);continue;}
    const o=b.byKey.get(k);
    const attrs=attrFields.filter(f=>e[f]!==o[f]);
    const dn=o.net-e.net,dc=o.cost-e.cost;
    if(attrs.length || dn!==0 || dc!==0)
      different.push({line:e.line,attrs,netDelta:attrs.includes("currency")?null:dn,
                      costDelta:attrs.includes("currency")?null:dc});
    if(!attrs.includes("currency")){
      if(!deltaByCurrency[e.currency])
        deltaByCurrency[e.currency]={signedNet:0,absoluteNet:0,signedCost:0,absoluteCost:0};
      const d=deltaByCurrency[e.currency];
      d.signedNet+=dn;d.absoluteNet+=Math.abs(dn);
      d.signedCost+=dc;d.absoluteCost+=Math.abs(dc);
    }
  }
  for(const [k,o] of b.byKey) if(!a.byKey.has(k)) unexpected.push(o.line);
  return {pass:!missing.length&&!unexpected.length&&!different.length,
          missing,unexpected,different,deltaByCurrency};
}
function assert(v,label){if(!v)throw Error(label);}
const A=expected(S1,"SRC_RD_A"),AB=expected(S1,"SRC_RD_AB");
const group=(rows,c)=>controls(rows).find(g=>g.currency===c);
assert(S1.length===16 && index(S1).issues.length===0,"S1");
assert(A.length===6 && new Set(A.map(docKey)).size===5,"A_KEYS");
assert(AB.length===10 && new Set(AB.map(docKey)).size===9,"AB_KEYS");
assert(group(A,"USD").net===110000 && group(A,"USD").cost===66000,"A_USD");
assert(group(A,"EUR").net===10000 && group(A,"EUR").cost===6000,"A_EUR");
assert(group(AB,"USD").net===180000 && group(AB,"USD").absolute===230000,"AB_USD");
assert(group(AB,"EUR").net===22000 && group(AB,"EUR").cost===13500,"AB_EUR");
assert(compare(A,copy(A)).pass && compare(AB,copy(AB)).pass,"BASE");
const missingZero=A.filter(r=>r.line!=="L04");
assert(group(missingZero,"USD").net===110000,"ZERO_NET");
assert(compare(A,missingZero).missing.join()==="L04","ZERO_MISSING");
const compensated=copy(A).map(r=>({...r,net:r.net+(r.line==="L01"?5000:r.line==="L02"?-5000:0)}));
const cr=compare(A,compensated);
assert(!cr.pass && cr.deltaByCurrency.USD.signedNet===0 &&
       cr.deltaByCurrency.USD.absoluteNet===10000,"COMPENSATING");
const outside=[...A.filter(r=>r.line!=="L01"),S1[6],S1[10]];
const or=compare(A,outside);
assert(group(outside,"USD").net===110000 && !or.pass &&
       or.missing.join()==="L01" && or.unexpected.length===2,"OUTSIDE");
const duplicate=[...copy(A),{...A[1]}];
assert(compare(A,duplicate).issues.some(x=>x.startsWith("DUPLICATE_KEY")),"DUPLICATE");
const missingAmount=copy(A).map(r=>({...r,net:r.line==="L02"?null:r.net}));
assert(compare(A,missingAmount).issues.some(x=>x.startsWith("MISSING_")),"NULL");
const wrongCurrency=copy(A).map(r=>({...r,currency:r.line==="L02"?"EUR":r.currency}));
const wr=compare(A,wrongCurrency);
assert(!wr.pass && wr.different[0].attrs.includes("currency") &&
       wr.different[0].netDelta===null,"CURRENCY");
const firstPage=A.slice(0,3);
assert(group(firstPage,"USD").net===110000 && !compare(A,firstPage).pass,"FIRST_PAGE");
const draft=[...A,S1[11]];
assert(group(draft,"USD").net===140000 && !compare(A,draft).pass,"DRAFT");
const period=[...A,S1[12]];
assert(group(period,"USD").net===117000 && !compare(A,period).pass,"PERIOD");
const otherSource=[...A,S1[15]];
assert(group(otherSource,"USD").net===160000 && !compare(A,otherSource).pass,"SOURCE");
const S2=S1.filter(r=>r.snapshot==="S1").map(r=>({...r,snapshot:"S2",
  net:r.line==="L02"?30000:r.net,cost:r.line==="L02"?18000:r.cost}));
S2.push({...S2[0],line:"L17",doc:"D1017",item:"10",net:4000,cost:2400});
const A2=expected(S2,"SRC_RD_A","S2");
assert(A2.length===7 && new Set(A2.map(docKey)).size===6,"S2_KEYS");
assert(group(A2,"USD").net===119000 && group(A2,"USD").cost===71400,"S2_MONEY");
assert(!compare(A,A2).pass,"SNAPSHOT");
assert(!compare(A,AB).pass,"CONSUMER_SCOPE");
console.log("FIXTURE_AND_VARIANTS_PASS");
console.log(JSON.stringify({A:controls(A),AB:controls(AB),A2:controls(A2)},null,2));
```

### 6.1. Cách đọc kết quả và giới hạn của oracle

Kết quả đầu tiên phải là `FIXTURE_AND_VARIANTS_PASS` nếu chương trình được chép nguyên vẹn vào runtime JavaScript phù hợp. Các số tiền in ra là **cent**: `110000` nghĩa là 1100.00 USD. Oracle chỉ xác nhận dữ kiện và phép so của bài; nó không xác nhận một connection, driver, quyền hay view thật.

`compare` không nhận kết quả DENIED như một mảng rỗng để so với expected. Trạng thái thực thi nằm ngoài bảng dữ liệu và phải được người chạy ghi riêng. Tương tự, oracle không biết danh tính nguồn của một bảng; đầu ra khớp không tự điền vào cột identity của manifest.

Tập observed synthetic không được “sửa sạch” trước khi so: không bỏ B200, không xóa bản sao và không đổi NULL thành 0. Khi trường tiền không hợp lệ hoặc khóa trùng, hàm chặn delta dòng. Tổng nhóm của dữ liệu lỗi có thể giúp điều tra nhưng không phải bằng chứng một cặp dòng hợp lệ đã được đối chiếu.

### 6.2. Kiểm tra độc lập không chỉ tin một chương trình

Người rà soát nên tự cộng ít nhất A100/USD, tính số chứng từ của D1001 và thử bỏ L04 bằng bảng gốc. Nếu chương trình và bảng sử dụng cùng một lỗi chép dữ liệu, việc chương trình chạy thành công chưa phát hiện được sai số đó.

Ba mốc độc lập dễ kiểm:

1. Sáu dòng A100 có năm chứng từ vì chỉ D1001 có hai item.
2. B200 có bốn dòng/bốn chứng từ; D1001/B200 khác D1001/A100.
3. Thêm L07 = 600 USD và L11 = 400 USD thay cho L01 = 1000 USD giữ NET thuần nhưng vi phạm tập khóa và phạm vi.

Không dùng tiền làm khóa hoặc áp `SUM(DISTINCT NET)` để “chống trùng”. Hai giao dịch hợp lệ cùng amount vẫn là hai dòng theo khóa. Kiểm nguồn đúng grain trước, rồi mới đánh giá tổng.

## 7. Ma trận kiểm đọc đã chốt trước observed

Mỗi hàng là một ca độc lập bắt đầu từ fixture gốc hoặc snapshot được chỉ định. Các kết quả dưới đây là **kỳ vọng mô phỏng**, không phải nhật ký đã chạy trên SAP.

| Ca | Đầu vào hoặc biến thể độc lập | Kỳ vọng và cửa quyết định |
|---|---|---|
| RD-01 | C1/P1/S1, SRC_RD_A, đúng view | 6 dòng/5 chứng từ; USD 1100/660/440 và EUR 100/60/40; đủ L01–L06 |
| RD-02 | Lượt chuẩn rộng được duyệt riêng SRC_RD_AB | 10 dòng/9 chứng từ; USD 1800/1080/720, EUR 220/135/85; không có C300 |
| RD-03 | Validate tốt nhưng chưa xác nhận identity nguồn | BLOCKED cổng danh tính; không gọi là ca dữ liệu đạt |
| RD-04 | Metadata thấy được, đọc object bị từ chối | DENIED, chưa có dữ liệu để so; chuyển chủ quyền/object, không đổi tài khoản |
| RD-05 | Ca DENY_CASE_01 đã được chủ nguồn duyệt | Từ chối theo kế hoạch; nếu có dữ liệu ngoài scope, dừng đọc thêm |
| RD-06 | Bỏ riêng L04 khỏi output A | 5 dòng/4 chứng từ; NET không đổi nhưng FAIL thiếu khóa |
| RD-07 | L01 NET +50, L02 NET −50 | Tổng USD khớp; absolute delta NET = 100 USD; FAIL hai dòng |
| RD-08 | Bỏ L01, thêm L07 và L11 | NET USD vẫn 1100; FAIL thiếu L01, thừa B200/C300, không suy quyền từ tổng |
| RD-09 | Thêm bản sao vật lý L02 | 7 dòng nhưng 6 khóa; NET USD 1350; chặn delta dòng vì khóa trùng |
| RD-10 | L02 NET = NULL | 6 dòng nhưng một tiền thiếu; không công bố NET đầy đủ, không thay bằng 0 |
| RD-11 | Chỉ đổi currency L02 sang EUR | Thuộc tính sai; nhóm USD 850, EUR 350; không bù delta chéo tiền |
| RD-12 | Bỏ điều kiện POSTED, thêm L12 | Output A 7 dòng; NET USD 1400; FAIL lát nghiệp vụ |
| RD-13 | Đọc thêm kỳ 012/L13 | NET USD 1170; FAIL kỳ dù tài khoản có thể vẫn đúng |
| RD-14 | Trộn ERP_OTHER/L16 | NET USD 1600; FAIL nguồn, không gộp mã công ty giống nhau |
| RD-15 | S2 thay L02 thành 300/180, thêm L17 = 40/24 USD | A2 7 dòng/6 chứng từ; USD 1190/714/476, EUR giữ 100/60/40; không so như S1 |
| RD-16 | C1 yêu cầu Remote Only nhưng Data Access có hiệu lực của remote tables là Remote and Replication | Cấu hình ngoài scope; chưa nhận dù mẫu số khớp |
| RD-17 | Chỉ nhận trang/mẫu L01–L03 | USD vẫn 1100 nhưng thiếu L04–L06 và nhóm EUR; FAIL độ phủ |
| RD-18 | Consumer VIEW_A nhận toàn bộ output AB | FAIL phạm vi đích; source connection đạt không thay cổng consumer |

Ký hiệu bộ tiền trong ma trận là NET/COST/MARGIN, luôn đi với currency. RD-12 đến RD-14 không tự chứng minh quyền công ty đã sai; đây là khác biệt ngữ cảnh/lát dữ liệu. RD-08 và RD-18 có dòng ngoài chính sách công ty nên là ngoại lệ phạm vi cần dừng phân phối.

Nếu chỉ được phép thu đầu ra tổng hợp, cần có khóa nhóm và bộ số nhóm tương ứng. Không thể tuyên bố đã kiểm đủ khóa dòng chỉ từ tổng. Hoặc xin bằng chứng chi tiết qua quy trình được duyệt, hoặc hạ mức kết luận; không tự mở rộng quyền.

## 8. Sản phẩm mẫu: hồ sơ CONN-RD-03 đầu-cuối

### 8.1. Phân tách bốn loại kết quả

Gói mẫu gồm phiếu C1, hợp đồng DOC_READ_V1, fixture S1/P1, expected RD-01/RD-02 và các biến thể RD-06–RD-18. Phiếu runtime bên dưới được **điền bằng trạng thái chưa thực thi**, không bằng các số oracle rồi gắn nhãn quan sát thực.

```text
RUN_ID: CONN-RD-03-A-01
OBJECT: LAB_SRC.V_DOC_CONN_T01
TARGET_ALIAS: RT_DOC_CONN_T01 / FIN_INGEST_QA
CONFIG_VERSION: C1
EXPECTED_SOURCE_IDENTITY: SRC_RD_A
SOURCE_IDENTITY_OBSERVED: NOT_EXECUTED
DATA_CONTRACT: DOC_READ_V1
POLICY: P1
SNAPSHOT_EXPECTED: S1
SOURCE_CONTEXT: ERP_SIM / 100 / 0L / 2026 / 011 / POSTED

EXPECTED_KEYS: L01-L06, each once
EXPECTED_ROWS_DOCUMENTS: 6 / 5
EXPECTED_USD_NET_COST_MARGIN: 1100.00 / 660.00 / 440.00
EXPECTED_EUR_NET_COST_MARGIN: 100.00 / 60.00 / 40.00

CONFIGURATION_READBACK: NOT_EXECUTED
VALIDATE_FEATURE_RESULT: NOT_EXECUTED
SOURCE_OBJECT_READ: NOT_EXECUTED
DATA_COMPARISON_RUNTIME: NOT_EXECUTED
TARGET_CONSUMER_CHECK: NOT_EXECUTED
FIXTURE_CALCULATION: reference result supplied in lesson
DECISION: READY_FOR_REVIEW_OF_TEST_PACKAGE, not runtime PASS
OPEN_ITEMS: approved sandbox; effective identity evidence;
            exact saved configuration; permitted observed output;
            independent consumer run
```

Thông tin này đủ để người khác biết phải thu bằng chứng gì, không khiến họ tưởng connection thật đã sẵn sàng. `READY_FOR_REVIEW_OF_TEST_PACKAGE` chỉ nói gói chuẩn bị có thể được rà soát, không phải trạng thái sản phẩm SAP.

**Đầu ra của gói đã điền:** C1 ở mục 3.2 xác định cấu hình, DOC_READ_V1/P1/S1 cùng bảng mục 5 chốt expected, oracle mục 6 kiểm phần tính toán, còn phiếu RUN_ID giữ trạng thái runtime. Bảng dưới nối chúng với bốn cửa bàn giao; đây vẫn là hồ sơ học tập, không phải kết quả đã quan sát trên tenant.

| Cửa và lượt riêng | Đầu ra kỳ vọng phải giữ | Trạng thái hiện tại của gói |
|---|---|---|
| Nguồn chính RD-01 / SRC_RD_A | L01–L06 mỗi khóa một lần; 6 dòng/5 chứng từ; USD NET/COST/MARGIN 1100/660/440, EUR 100/60/40 | Expected đã cung cấp; identity, read và đối chiếu runtime chưa thực hiện |
| Nguồn rộng RD-02 / SRC_RD_AB | L01–L10 mỗi khóa một lần; 10 dòng/9 chứng từ; USD 1800/1080/720, EUR 220/135/85 | Là lượt riêng cần phê duyệt; không dùng thay RD-01 |
| Ca từ chối DENY_CASE_01 | Trạng thái từ chối đúng ca, không có bảng dữ liệu để diễn giải thành tổng 0 | Kỳ vọng đã chốt; chưa thực thi và không thử object khác |
| Consumer VIEW_A | Cùng phạm vi A100 và hợp đồng số liệu trên đúng đường tiêu thụ đã duyệt | Chưa xác minh; kết quả nguồn không tự chuyển cửa này sang đạt |

Nếu chỉ được phép kiểm output tổng hợp, dùng đúng grain nhóm và nêu giới hạn ở kết luận; không nhận mức dòng từ bảng tổng. Cấu hình, identity hoặc feature thay đổi tạo version/lượt mới, không sửa expected S1 để khớp observed.

### 8.2. Bốn quyết định thiết kế và lý do

| Quyết định | Lý do | Bằng chứng mà case tạo được |
|---|---|---|
| Cấu hình chính gắn phạm vi SRC_RD_A | Mục tiêu là A100; không dùng quyền rộng hơn để che lỗi | Expected chỉ L01–L06; RD-08/RD-18 bắt dữ liệu vượt phạm vi dù tổng khớp |
| Chốt feature và Data Access đúng cho lượt đọc | Khả năng kỹ thuật của type không đồng nghĩa được phép dùng mọi feature; replication tạo trách nhiệm bản sao khác remote | C1 ghi Remote Tables/Remote Only; RD-16 kiểm chính thuộc tính này, các đường khác ngoài scope |
| Giữ cả khóa đầy đủ và money có currency | Tổng không đo sự hiện diện của dòng 0 hoặc trùng chứng từ khác công ty | RD-06/RD-07/RD-09/RD-11/RD-17 có kết luận khác nhau |
| Tách validate, đọc nguồn và consumer | Mỗi bước dùng quyền, danh tính và mức bằng chứng khác | Manifest không tự điền identity; RD-03/RD-04/RD-18 có cổng riêng |

Không chọn account rộng rồi chỉ lọc A100 ở phía nhận để xác nhận “connection chỉ đọc A100”. Cách đó đo một thiết kế khác. Nếu nghiệp vụ thực sự cần tài khoản tích hợp rộng và row policy tại đích, phải duyệt lại hợp đồng và thử riêng từng ranh giới; không tái sử dụng kết luận của C1.

### 8.3. Điều kiện chấp nhận có thể bác bỏ

| Given | When | Then |
|---|---|---|
| C1/P1/S1, đúng identity và object đã có bằng chứng | Đọc RD-01 và so khóa/thuộc tính/amount | Đúng sáu khóa một lần; 6/5; USD 1100/660/440, EUR 100/60/40; không có dòng ngoài scope |
| Cùng C1 nhưng chỉ có Validate xanh, chưa có identity hoặc observed | Rà hồ sơ trước kết luận | Giữ BLOCKED ở phần thiếu; không điền runtime PASS từ số oracle |
| Output bị mất L04 hoặc đổi bù trừ L01/L02 | Chạy cổng khóa và delta dòng trước tổng | Từ chối ca sai, giữ mã khóa và giới hạn bằng chứng; không loại dòng 0 hoặc nới dung sai |
| Đã có đầu ra nguồn phù hợp nhưng chưa thử VIEW_A | Đánh giá phạm vi báo cáo được bàn giao | Chỉ nhận phần nguồn đã kiểm; phần consumer vẫn chưa xác minh, không phát hành kết luận chung |

Kết luận phải đi cùng ngoại lệ. Ví dụ: “Dữ liệu RD-01 trong lượt sandbox đã ghi nhận khớp ở cấp dòng; chưa có bằng chứng cho đường VIEW_A và chưa kiểm snapshot khác” khác hoàn toàn “connection đã chuẩn”. Bài học chỉ cung cấp **kỳ vọng** cho câu đầu, chưa có lượt sandbox nào để điền kết quả đó.

### 8.4. Ngoại lệ và hành động tiếp theo

- **Thiếu identity:** chuyển đúng người quản trị được phép xác nhận, gắn với RUN_ID; không yêu cầu password hoặc thử tài khoản khác.
- **Thấy object nhưng đọc bị từ chối:** giữ trạng thái lỗi nguyên lớp, kiểm với chủ quyền nguồn/feature; không kéo thêm view khác làm chuẩn thay.
- **Output ngoài phạm vi:** dừng đọc thêm, chưa phân phối, bằng chứng tối thiểu theo quy trình bảo mật; không tự dò mọi công ty để xem mức lộ.
- **Khác snapshot:** tạo một lượt mới có expected cùng mốc hoặc tái lập S1 nếu được giữ và được phép; không cộng S1/S2.
- **Mẫu bị giới hạn dòng:** ghi sample/incomplete; không dùng L01–L03 vừa đủ NET USD để nghiệm thu sáu dòng.
- **Thiếu quyền quan sát log nguồn:** giữ phần identity chưa xác minh; không mở rộng quyền của người học chỉ để tự thu log.
- **Nguồn bị đổi quyền sau kiểm:** kết luận cũ giữ lịch sử; cần validation/readback và ca thích hợp sau thay đổi theo phê duyệt.
- **Hồ sơ quá nhiều dữ liệu nhạy cảm:** giảm gói bằng chứng hoặc nhờ người được phép xác nhận tại chỗ; không gửi toàn bộ kết quả ra ngoài audience.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân/hệ quả cần xét | Cách xử lý đúng phạm vi |
|---|---|---|
| Connection cùng business name nên được xem là cùng nguồn | Tên hiển thị có thể giống; tenant, space hoặc technical name khác | Chốt locator và C1 của chính lượt |
| Chọn credential có sẵn vì Validate được | Có thể là danh tính rộng hoặc khác môi trường | Xác nhận alias và owner qua cơ chế được duyệt, không tự đổi tài khoản |
| Validate thành công rồi ghi dữ liệu đạt | Kiểm kỹ thuật không xác nhận khóa, amount hoặc chính sách consumer | Thu ca đọc được phép và đối chiếu riêng |
| Thấy metadata là đủ | Quyền nhìn định nghĩa không đồng nghĩa đọc output | Ghi riêng metadata/read result; nếu denied thì không ghi 0 |
| Dùng người tạo connection làm bằng chứng cho viewer | Hai nhiệm vụ và đường identity khác nhau | Dùng đúng persona ở đường tiêu thụ đã duyệt |
| Đếm riêng DOC | D1001/A100 và D1001/B200 bị gộp; số chứng từ sai | Dùng khóa chứng từ đầy đủ trước khi đếm |
| Bỏ dòng 0 | Bộ lọc loại giá trị 0 làm L04/D1003 mất hẳn dù tổng A100 còn đúng | So tập khóa và số dòng/chứng từ; giữ L04 với amount 0 theo hợp đồng |
| Chỉ nhìn net | L01 +50 và L02 −50 bù nhau; tổng khớp nhưng hai giá trị dòng sai | So amount theo khóa, signed và absolute delta riêng từng currency |
| Dùng currency/period làm khóa vá lỗi | Thuộc tính bị đổi thành hai “dòng khác”, khó chỉ ra lỗi | Giữ khóa hợp đồng ổn định, so thuộc tính riêng |
| Chỉ nhận trang đầu | Mẫu L01–L03 có USD đúng nhưng thiếu EUR và dòng 0 | Xác nhận giới hạn/phân trang được hỗ trợ và độ phủ; chưa đủ thì chưa nhận |
| Đổi NULL thành 0 | Amount chưa biết bị giấu thành giá trị có thật | Mang cờ thiếu, chặn công bố tổng hoàn chỉnh |
| Bật thêm replication cho tiện về sau | Ngoài scope C1, tạo khả năng bản sao và trách nhiệm khác | Duyệt riêng thiết kế thay đổi; không tự bật |
| Lọc observed theo expected trước so | Dòng ngoài quyền bị loại khỏi bằng chứng | So raw observed trong phạm vi được phép trước mọi “làm sạch” |
| Sửa expected sau khi thấy output | Mất độc lập và hợp thức hóa lỗi | Đóng băng expected/version; thay hợp đồng phải tạo lượt mới |
| Nới quyền hoặc tắt bảo vệ khi lỗi | Làm thay đổi đối tượng được kiểm và có thể tạo rủi ro | Dừng đúng cổng, chuyển chủ phụ trách; thử lại sau thay đổi đã duyệt |

Các nguyên nhân trong bảng là giả thuyết hoặc cơ chế của ca học tập, không phải kết luận chẩn đoán một hệ thống cụ thể. Một tổng lệch chưa cho biết connection, quyền hay mapping là nguyên nhân; phải theo bằng chứng đến điểm sai đầu tiên.

### Kiểm lại sau sửa cấu hình có kiểm soát

Sau thay đổi được duyệt, cần liên kết version C2 với C1 và nêu trường nào đổi, vì sao, ai xác nhận, phần nào bị ảnh hưởng. Không sửa đè biên bản A-01 để nó trông như chưa từng lỗi.

Người được giao kiểm lại các cổng liên quan: cấu hình có hiệu lực, validation đúng feature, identity, object và một bộ ca số liệu phù hợp. Nếu thay identity hoặc phạm vi nguồn, phải tính expected mới hoặc xác nhận expected cũ còn đúng. Nếu chỉ đổi mô tả hiển thị, không tự suy logic hoặc chính sách dòng đổi theo.

Khi ngừng dùng connection, không tự xóa đối tượng để “dọn sạch” trong bài. Cần xem dependency, lịch, consumer và bản dữ liệu đã nạp; việc quản lý vòng đời là một thay đổi riêng của chủ vận hành. Không suy rằng xóa connection sẽ xóa mọi bản sao dữ liệu đã tồn tại.

## Bài thực hành

Tất cả bài dưới đây chỉ dùng fixture và hồ sơ trong tài liệu. Không cần endpoint, account thật hoặc SAP runtime. Mỗi bài bắt đầu từ S1 gốc trừ khi nêu S2.

### Bài 1 — Tách cổng quyền

INT_QA lưu được connection C1 và Validate có kết quả tốt cho feature Remote Tables. Nguồn chưa có bằng chứng danh tính thực thi; VIEW_A chưa được kiểm. Hãy viết ba dòng trạng thái thể hiện điều đã biết, điều chưa biết và việc tiếp theo. Không yêu cầu gửi credential.

### Bài 2 — Tính kỳ vọng trước observed

Tính số dòng, số chứng từ và NET/COST/MARGIN từng currency cho SRC_RD_A và SRC_RD_AB. Giải thích vì sao D1001 của hai công ty không được gộp, và vì sao không có tổng tiền 1200 cho phạm vi A100.

### Bài 3 — Tổng đúng khi thiếu dòng

Output A chỉ còn L01/L02/L03/L05/L06. Tính số dòng/chứng từ và số tiền; kết luận phần nào đạt, phần nào không đạt. Không tự suy nguyên nhân do quyền.

### Bài 4 — Ngoài phạm vi nhưng cùng NET

Output A giữ L02–L06, thêm L07 và L11, bỏ L01. Liệt kê missing/unexpected và kiểm NET USD. Nêu việc phải dừng khi đây là dữ liệu runtime thật trong một lượt được phép.

### Bài 5 — Khóa trùng và amount thiếu

Hai biến thể độc lập: (a) thêm một bản sao L02; (b) NET của L02 là NULL. Nêu cổng phải thất bại và vì sao không dùng DISTINCT hoặc COALESCE để làm output “đẹp”.

### Bài 6 — Thay snapshot

S2 thay NET/COST L02 từ 250/150 thành 300/180, thêm L17 ở A100/USD, D1017/item10, POSTED/kỳ011 với 40/24; các dòng S1 hợp lệ khác giữ nguyên và đổi nhãn snapshot thành S2. Tính kỳ vọng A2, nêu cách so hợp lệ khi nguồn đã sang S2 nhưng output đích còn S1.

### Bài 7 — Bàn giao consumer

Lượt nguồn dưới SRC_RD_AB được phê duyệt riêng đã khớp AB. Người xem VIEW_A cần A100 nhưng đầu ra họ nhận là toàn AB; nhóm đề nghị chỉ đặt slicer A100 rồi ghi đạt. Viết kết luận và hai đầu mối phải xác nhận trước lượt thử lại, không đề xuất cấp rộng quyền.

### Đáp án và lập luận

<details>
<summary>Mở lời giải Bài 1–7</summary>

**Bài 1.** Cấu hình đã lưu/validation có kết quả cho feature đúng tại thời điểm ghi nhận, nếu có bằng chứng readback tương ứng. Identity nguồn, dữ liệu và VIEW_A chưa xác minh; chưa có runtime PASS tổng thể. Việc tiếp theo là chủ truy cập xác nhận danh tính của đúng RUN_ID và người chạy được phép thu observed tối thiểu để so; không gửi password hoặc mượn tài khoản khác.

**Bài 2.** SRC_RD_A: 6 dòng/5 chứng từ, USD 1100/660/440, EUR 100/60/40. SRC_RD_AB: 10 dòng/9 chứng từ, USD 1800/1080/720, EUR 220/135/85. COMPANY là thành phần khóa nên D1001/B200 không phải D1001/A100. 1100 USD và 100 EUR là hai đơn vị; không có quy đổi trong hợp đồng nên không tạo tổng tiền 1200 có nghĩa.

**Bài 3.** Còn 5 dòng/4 chứng từ vì L04/D1003 mất hẳn; money theo hai currency không đổi. Ca không đạt độ phủ khóa và không đạt nghiệm thu cấp dòng. Tổng khớp chỉ là một phép đo, không chứng minh quyền đã gây mất L04; cần xác minh context, giới hạn output và đường đọc trước khi quy nguyên nhân.

**Bài 4.** Missing L01; unexpected L07/B200 và L11/C300. NET USD = 250 −150 +0 +600 +400 = 1100. Output có 7 dòng và 7 chứng từ theo khóa đầy đủ, không phải 6/5. Runtime thật: ngừng đọc thêm, chưa phân phối, giữ bằng chứng tối thiểu và chuyển đầu mối bảo mật/chủ dữ liệu; không mở các đường khác để khám phá thêm.

**Bài 5.** (a) 7 dòng nhưng 6 khóa, NET USD 1350; thất bại uniqueness trước delta dòng. DISTINCT toàn dòng có thể giấu bản sao mà chưa sửa nguyên nhân, DISTINCT theo tiền lại có thể mất giao dịch hợp lệ. (b) Một amount chưa biết phải chặn tổng đầy đủ; phần NET USD còn biết là 850, không phải số được duyệt. COALESCE 0 đổi nghĩa thiếu dữ liệu thành tiền thật, không chữa chất lượng.

**Bài 6.** A2 có 7 dòng/6 chứng từ. USD NET = 1100 +50 +40 =1190; COST =660 +30 +24 =714; MARGIN=476. EUR vẫn 100/60/40. So cả hai phía trên S1 nếu được giữ và được phép, hoặc tính oracle S2 rồi đọc lại đích cùng S2. Không cộng S1/S2 và không nới dung sai vì lệch snapshot không phải lỗi làm tròn.

**Bài 7.** Source AB đạt trong lượt riêng không chứng minh VIEW_A được giới hạn A100. Đầu ra consumer vượt phạm vi nên chưa nghiệm thu và chưa phân phối; slicer không thay kiểm soát quyền. Chủ dữ liệu/quản trị truy cập xác nhận identity và policy của đường consumer; chủ mô hình/tiêu thụ xác nhận object cùng cơ chế bảo vệ đích, rồi chạy lại ca VIEW_A được duyệt. Không dùng account rộng hơn hoặc sửa bộ số expected để hợp thức hóa AB.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tồn tại connection đúng tên trong space chưa chứng minh nó trỏ đúng nguồn và identity?
2. Sự khác nhau giữa quyền tạo/validate connection với quyền đọc view nguồn và quyền consume là gì?
3. Khi nào metadata thấy được nhưng chưa có kết quả dữ liệu hợp lệ để so?
4. Vì sao không thêm CURRENCY vào khóa chỉ để tránh một ca amount khác loại tiền?
5. Mẫu L01–L03 có NET USD đúng 1100; nó còn thiếu bằng chứng nào?
6. Một cổng DENIED khác một output EMPTY hay một dòng NET=0 như thế nào?
7. Nếu chưa được phép xem bằng chứng identity phía nguồn, có được ghi đạt vì output khớp không?

<details>
<summary>Mở gợi ý trả lời tự kiểm</summary>

1. Locator phải gồm môi trường, space, technical name, loại connection và version/cấu hình có hiệu lực. Business name hoặc ảnh cũ không chỉ ra endpoint hay danh tính thực dùng của lượt đọc.
2. Đây là ba nhiệm vụ ở các lớp khác nhau; phải xác nhận theo user–task–space/object và đường chạy. Một quyền quản lý cấu hình không tự cấp đúng dữ liệu, một quyền consumer không cần được mở thành quản trị connection.
3. Khi mới nhìn thấy định nghĩa hoặc source browser nhưng lượt đọc còn bị từ chối/chưa chạy/chưa có identity/context. Trạng thái metadata là một bằng chứng hẹp, không thay số liệu.
4. Trong hợp đồng fixture, currency là thuộc tính phải giữ, không phải thành phần khóa. Thêm nó sau khi thấy lỗi che mất khả năng gọi đúng “cùng dòng bị đổi currency”; phải kiểm thuộc tính và tránh delta chéo đơn vị.
5. Thiếu L04–L06, chứng từ và toàn bộ nhóm EUR. Cần độ phủ, tần suất khóa, cột/amount, giới hạn/phân trang và cùng snapshot, không chỉ một tổng.
6. DENIED không cho phép đọc object theo ca; EMPTY là lượt đọc hợp lệ nhưng tập điều kiện không có dòng; NET=0 là giá trị của một dòng hoặc nhóm có dữ liệu. Phải giữ trạng thái thực thi và số dòng riêng.
7. Không. Giữ identity chưa xác minh, chuyển người có thẩm quyền xác nhận gắn RUN_ID; không xin thêm quyền chỉ để người học tự xem hoặc đổi account để tiếp tục.

</details>

## Checklist nghiệm thu hồ sơ kết nối

- [ ] Đúng tenant QA, space, storage type, connection type, feature và technical name.
- [ ] Phiếu C1 liên kết cấu hình dự định với cấu hình có hiệu lực; phần chưa readback ghi rõ.
- [ ] Endpoint/dịch vụ/TLS/authentication có tham chiếu phê duyệt, không chứa bí mật.
- [ ] Từng RUN_ID có expected source identity và bằng chứng observed hoặc trạng thái còn thiếu.
- [ ] Quyền quản lý connection, đọc nguồn, dùng đối tượng trong space và consume được tách riêng.
- [ ] Lát DOC_READ_V1/P1/S1 được chốt trước observed; không sửa expected sau khi thấy kết quả.
- [ ] SRC_RD_A đúng L01–L06, 6 dòng/5 chứng từ; SRC_RD_AB đúng L01–L10, 10/9 trong lượt độc lập.
- [ ] Money giữ currency; A USD 1100/660/440 và EUR 100/60/40, không tạo tổng trộn.
- [ ] Uniqueness/NULL chạy trước delta; so tập khóa hai chiều và thuộc tính từng dòng.
- [ ] Ca mất dòng 0, bù trừ, trùng, currency sai, trang đầu và thừa phạm vi đều có expected.
- [ ] Ca từ chối thuộc kế hoạch duyệt, không thử object ngoài scope để dò quyền.
- [ ] Data Access của remote tables giữ Remote Only đúng C1; feature/đường replication khác không bị tự đưa vào scope.
- [ ] Source read và consumer VIEW_A có trạng thái riêng; bản dữ liệu lưu/xuất có trách nhiệm riêng.
- [ ] Oracle/quan sát giả lập/runtime được ghi tách; chưa chạy SAP không được điền runtime PASS.
- [ ] Gói bằng chứng tối thiểu, đúng audience, không password/token/private key hay dữ liệu thật ngoài phạm vi.
- [ ] Ngoại lệ, chủ xử lý, điều kiện thử lại và giới hạn kết luận nằm cạnh quyết định.

## 9. Kết luận

Cấu hình connection để phục vụ báo cáo là bài toán nối đúng **cấu hình – danh tính – đối tượng – tập chứng từ – người tiêu thụ**. Validate là một bước kỹ thuật quan trọng nhưng không thay việc so khóa, số tiền và quyền ở đúng đường đọc.

Trong CONN-RD-03, con số chuẩn của A100 chỉ có nghĩa khi sáu khóa L01–L06 còn nguyên, tiền giữ USD/EUR và SRC_RD_A được xác nhận. Một output khác có thể cùng NET USD 1100 nhưng thiếu dòng 0, mất EUR hoặc chứa B200/C300. Hồ sơ tốt phải phân biệt được những tình huống ấy trước khi ai đó dùng số trên báo cáo.

## Tài liệu tham khảo

Các nguồn chính thức sau hỗ trợ hành vi sản phẩm; fixture, alias, phiếu C1, oracle, mã trạng thái và các tiêu chí của bài là thiết kế học tập tự xây dựng. Trang SAP Help tương tác có thể không trả văn bản trực tiếp; nguồn tương ứng được đối chiếu qua chỉ mục chính thức. SAP Learning và kho SAP-docs được đọc trực tiếp. Khi áp dụng, kiểm lại đúng phiên bản, loại space, nguồn và feature.

1. [SAP Help — Integrating Data via Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/eb85e157ab654152bd68a8714036e463.html): connection type, feature và vai trò trong tích hợp; không đồng nhất tạo connection với quyền dữ liệu.
2. [SAP Help — Create a Connection](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c2165842082c43fc85bad9f0c97572bb.html): quy trình và thuộc tính theo loại nguồn.
3. [SAP Learning — Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91): connection theo space, provisioning scenario và feature.
4. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html): ma trận hỗ trợ cần tra trước cấu hình.
5. [SAP-docs — SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md): Cloud/on-premise, cơ chế xác thực và Remote Only so với Remote and Replication theo đường hỗ trợ.
6. [SAP Help — Privileges by App, Tool, Object, and Task](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/2d8b7d04dcae402f911d119437ce0a74.html): tra quyền cho từng nhiệm vụ, không gộp quản lý connection với mô hình hóa/consume.
7. [SAP Help — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): phạm vi quyền, đọc đầu ra và giới hạn của từng hành động.
8. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): chính sách dòng và ngữ cảnh đối tượng được bảo vệ.
9. [SAP-docs — Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): ranh giới bảo vệ cần xét trong thiết kế space và đường tiêu thụ.
10. [SAP Help — Importing Tables and Views from Sources](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/7c4acd33e39a451e99c87f0661772443.html): bước nhập đối tượng từ nguồn và quan hệ với loại nguồn; không nhầm với chỉ nhìn metadata.
