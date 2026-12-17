# Chuẩn bị dữ liệu mẫu cùng tài khoản kiểm thử phân quyền

> **Trọng tâm bài học:** Chuẩn bị fixture, persona và kỳ vọng độc lập để chứng minh từng người đọc đúng tập chứng từ được phép, không chỉ đúng một ô tổng. **Nguyên tắc cốt lõi:** Chốt chính sách, đường đọc và tập khóa trước observed; kiểm riêng cổng đối tượng, danh tính và dữ liệu, giữ rõ phần chuẩn bị với phần runtime chưa thực hiện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Lập manifest dữ liệu tổng hợp có grain, khóa, snapshot, currency và những dòng ranh giới đủ để làm lộ lỗi.
2. Thiết kế năm persona với cổng đối tượng và phạm vi công ty riêng, không đồng nhất role, filter báo cáo và chính sách dòng.
3. Tính tập khóa, số dòng/chứng từ và các tổng có đơn vị cho UT_A, UT_B, UT_AB trước khi nhận kết quả thử.
4. Phát hiện mất dòng 0, thừa phạm vi, khóa trùng, NULL và chênh lệch bù trừ bằng oracle chỉ dùng hằng số.
5. Chuẩn bị hồ sơ danh tính hiệu lực, run sheet và ca allow/deny được phê duyệt mà không thu thập bí mật hoặc tự mở rộng quyền.
6. Lập kết luận có giới hạn, quản lý phiên bản P1/P2 và phân công đóng tài khoản thử cùng các hiện vật đã lưu.

Một báo cáo trả về đúng 1.100 USD chưa chứng minh người xem chỉ thấy công ty được phép. Tập kết quả có thể đã mất một dòng bằng không, thêm chứng từ của công ty khác hoặc được đọc bằng một danh tính rộng quyền rồi lọc lại ở giao diện. Chuẩn bị kiểm thử vì thế phải tạo ra **bằng chứng có thể bác bỏ**, không chỉ một bộ dữ liệu thuận mắt và vài tên tài khoản.

Bài này thuộc chương **Không gian Datasphere** của SAP Data Analytics. Đầu ra là một gói chuẩn bị gồm dữ liệu hoàn toàn tổng hợp, hợp đồng ngữ nghĩa, hồ sơ các danh tính thử, ma trận cho phép–không cho phép và bộ số kỳ vọng độc lập. Gói này hỗ trợ kiểm chứng sản phẩm dữ liệu đi từ chứng từ SAP tới Datasphere và công cụ tiêu thụ; nó không thay thế quy trình cấp quyền của đơn vị.

> **Giới hạn thực hành:** Không có tài khoản SAP nào được tạo, cấp thêm quyền hoặc sử dụng trong bài. Tất cả danh tính, space, đối tượng, số chứng từ và quan sát đều là giả lập. JavaScript chỉ xử lý hằng số trong bộ nhớ, không có kết nối mạng, thông tin đăng nhập hay thao tác SAP. Phần tính toán fixture có thể kiểm tra độc lập; phần xác thực, quyền hiệu lực và runtime trên tenant vẫn chưa được thực hiện.

## 1. Chuẩn bị điều gì trước khi nói “phân quyền đã đúng”?

Kết quả chuẩn bị cần trả lời được sáu câu hỏi:

1. Mỗi dòng dữ liệu là gì, được nhận diện bằng khóa nào và thuộc phiên bản dữ liệu nào?
2. Chính sách nghiệp vụ cho từng danh tính đã được ai duyệt, và tách biệt thế nào với khả năng mở đối tượng?
3. Người thử sẽ đọc qua đúng đường nào: đối tượng nhận chia sẻ, analytic model được công bố hay một đường khác đã phê duyệt?
4. Trước khi thấy kết quả, tập khóa và số tiền mà từng danh tính được phép nhận là gì?
5. Ca nào phải trả dữ liệu, ca nào phải không trả dòng và ca nào phải không mở được đối tượng?
6. Tài khoản thử, tệp kết quả và bằng chứng được đóng vòng đời thế nào?

Các câu hỏi này không thể gộp thành “đã thêm người dùng vào space”. Theo [Outlining Spaces của SAP Learning](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2), scoped role gắn khả năng làm việc với một space; cùng một người có thể có vai trò khác nhau ở các space khác nhau. Vì vậy, hồ sơ phải chỉ rõ **người nào, quyền gì, ở đâu**, thay vì chỉ giữ tên role.

### 1.1. Bốn lớp phải ghi riêng

| Lớp | Câu hỏi cần xác nhận | Bằng chứng chuẩn bị | Điều không được suy ra |
|---|---|---|---|
| Danh tính | Nguồn thực sự nhận người dùng nào? | Tham chiếu xác nhận danh tính do quản trị viên cung cấp | Tên người đang mở trình duyệt luôn là danh tính nguồn |
| Quyền chức năng/đối tượng | Người đó có thể tiêu thụ đúng đối tượng không? | Ma trận tác vụ–role–space–object đã duyệt | Có quyền mở model là có quyền đọc mọi dòng |
| Chính sách dòng | Người đó được thấy công ty nào? | Danh mục entitlement được chủ dữ liệu duyệt | Một slicer công ty chính là kiểm soát bảo mật |
| Dữ liệu và ngữ nghĩa | Kết quả có đủ, không thừa và đúng tiền không? | Fixture, tập khóa và oracle độc lập | Tổng tiền khớp nghĩa là mọi dòng đều đúng |

Một test có thể qua lớp dữ liệu nhưng chưa qua lớp danh tính. Ví dụ, kết quả gồm đúng L01–L06 nhưng chưa có bằng chứng ai thực thi tại nguồn. Kết luận lúc đó là “số liệu khớp kỳ vọng mô phỏng, danh tính chưa xác minh”, không phải “phân quyền đạt”.

### 1.2. Phân biệt ba trạng thái không có số

- **Không mở được đối tượng:** phép đọc bị từ chối ở cổng đối tượng theo chính sách của ca thử. Không được thay bằng một bảng kết quả rỗng tự tạo.
- **Mở được nhưng không có dòng được phép:** ca dùng đúng đối tượng, đúng danh tính, có kết quả thực thi nhưng tập dòng rỗng theo chính sách.
- **Có dòng với số tiền bằng 0:** vẫn là dữ liệu nghiệp vụ hợp lệ và phải kiểm hiện diện bằng khóa.

Tên lỗi, cách hiển thị tập rỗng và dạng tổng trên tập rỗng phụ thuộc đường tiêu thụ. Bài chỉ định kỳ vọng ở cấp hợp đồng, không bịa một mã lỗi SAP áp dụng cho mọi client. Không có dòng không đồng nghĩa với đã đọc một khoản tiền 0.

## 2. Chốt ranh giới thử nghiệm Datasphere

### 2.1. Chọn đúng điểm đọc, không chọn điểm tiện nhất

Gói học tập có ba space giả lập:

| Space | Trách nhiệm trong thiết kế | Người tham gia dự kiến |
|---|---|---|
| AUTH_POLICY_LAB | Chủ chính sách quản lý bản entitlement đã duyệt | Người phụ trách truy cập, không phải viewer |
| AUTH_DATA_LAB | Nhận fixture tổng hợp, giữ logic chuẩn hóa và đối tượng được bảo vệ | Nhóm kỹ thuật được phân công |
| AUTH_REPORT_LAB | Nhận đúng đối tượng chia sẻ và cung cấp sản phẩm phân tích mục tiêu | Các persona tiêu thụ thử |

Đây là thiết kế minh họa, không phải bộ space chuẩn do SAP cấp sẵn. Bài không yêu cầu tạo ba space đó. Nếu đơn vị đã có kiến trúc được duyệt, hồ sơ dùng đúng kiến trúc ấy và ghi chênh lệch so với minh họa.

Theo [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html), permissions entity chứa định danh và tiêu chí dùng cho DAC. Việc DAC được cấu hình phải được kiểm cùng loại đối tượng và đường tiêu thụ, không coi một bảng entitlement trên giấy là cơ chế bảo vệ đã chạy.

**Không lấy phiên modeler trong space nguồn làm đại diện cho viewer.** SAP Learning nêu ranh giới thực thi DAC khi đối tượng được chia sẻ sang space khác hoặc được tiêu thụ bên ngoài space. Trong thiết kế này, nhóm kỹ thuật xác nhận cấu hình bảo vệ, còn các ca viewer gắn với đường đọc đã duyệt tại lớp tiêu thụ. Không yêu cầu viewer thử mở vùng thô hay tìm đường đọc khác để “kiểm cho chắc”.

### 2.2. Hợp đồng đường đọc của gói mẫu

| Thuộc tính | Giá trị giả lập đã chốt |
|---|---|
| KIT_ID | DSP_AUTH_008 |
| KIT_VERSION | 1.0 |
| OBJECT_CONTRACT | DOC_AMOUNT_AUTH_V1 |
| Đối tượng mục tiêu | AUTH_REPORT_LAB / AM_DOC_AUTH_V1 |
| Đối tượng kiểm chi tiết kèm theo | Một đầu ra kiểm soát giữ khóa, được chủ dữ liệu phê duyệt riêng |
| Điểm đối chiếu | Lượt tiêu thụ được phép, không phải đọc bảng thô |
| Dữ liệu | S1, chỉ dữ liệu tổng hợp do tình huống tự dựng |
| Chính sách | P1, ánh xạ chính xác persona tới công ty |
| Phạm vi nghiệp vụ | ERP_A, client 100, năm 2026, kỳ 011, POSTED |
| Đại lượng | AMOUNT_TXN có dấu, tách theo currency gốc |
| Quyền thử | Chỉ đọc; không sửa, deploy, cấp quyền, xuất rộng hoặc chia sẻ tiếp |
| Thời hạn giả lập | 2026-12-02, 09:00–11:00, UTC+07:00 |

Analytic model có thể trả dữ liệu tổng hợp theo các chiều được chọn. **Không mặc định model này luôn trả một dòng cho mỗi chứng từ nguồn.** Nếu hợp đồng nghiệm thu cần kiểm từng khóa dòng, phải chuẩn bị một đầu ra chi tiết được phép hoặc một bằng chứng chi tiết độc lập phù hợp. Nếu chỉ có ba nhóm tổng hợp, kết luận chỉ ở cấp nhóm; không điền kết quả kiểm chi tiết chưa làm được.

[SAP Help về Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html?locale=en-US&state=PRODUCTION&version=cloud) phân biệt đối tượng và giao diện tiêu thụ. Vì thế, mọi lượt thử cần ghi loại đối tượng, client và mode thực tế; không thay analytic model bằng một view bên dưới mà vẫn giữ nguyên nhãn ca.

### 2.3. Luồng chuẩn bị và các cổng dừng

```mermaid
flowchart TD
    A["Chủ dữ liệu duyệt mục tiêu và phạm vi"] --> B["Chốt manifest fixture S1 và policy P1"]
    B --> C["Tính tập khóa và số kỳ vọng độc lập"]
    C --> D["Lập hồ sơ persona và đường đọc"]
    D --> E{"Đủ phê duyệt, dữ liệu và danh tính?"}
    E -->|"Chưa"| F["Giữ BLOCKED, không thử kết nối"]
    E -->|"Đủ"| G["Bàn giao gói thử chỉ đọc đã giới hạn"]
    G --> H["Người được phép ghi observed cho từng lượt"]
    H --> I["So quyền đối tượng, tập khóa và số tiền"]
    I --> J["Giữ ngoại lệ cùng giới hạn kết luận"]
    J --> K["Đóng tài khoản thử và xử lý bằng chứng theo policy"]
```

Sơ đồ mô tả trách nhiệm, không phải một task chain được triển khai trên tenant. Trong bài hiện tại chỉ chuẩn bị và tự kiểm bằng dữ liệu hằng số; cổng thực thi SAP vẫn ở trạng thái chưa chạy.

## 3. Chuẩn bị persona trước khi chuẩn bị màn hình

### 3.1. Danh tính giả lập và chính sách độc lập

| Persona | Được mở sản phẩm mục tiêu? | Công ty được phép trong P1 | Không được suy rộng | Vai trò trong kiểm thử |
|---|---|---|---|---|
| UT_A | Có, theo hồ sơ được duyệt | A100 | Không B200/C300 | Phạm vi hẹp thứ nhất |
| UT_B | Có, theo hồ sơ được duyệt | B200 | Không A100/C300 | Phạm vi hẹp thứ hai |
| UT_AB | Có, theo hồ sơ được duyệt | A100 và B200 | Không C300 | Hợp của hai phạm vi đã cho phép |
| UT_NONE | Có, theo hồ sơ được duyệt | Không có công ty nào | Không tự coi thiếu ánh xạ là toàn quyền | Ca không có entitlement |
| UT_OFF | Không | Không áp dụng | Không thay “bị từ chối” bằng “tổng 0” | Ca cổng đối tượng không được mở |

UT_A và các mã còn lại chỉ là alias của bài, không phải tên đăng nhập thật, email, account ID hay account mặc định của SAP. Khi chuyển gói này sang một sandbox đã được phê duyệt, quản trị viên giữ bảng ánh xạ alias–định danh thật trong nơi kiểm soát riêng. Người học không yêu cầu gửi mật khẩu, token hay toàn bộ danh mục người dùng.

Trong mô phỏng, UT_NONE có cổng đối tượng mở nhưng chính sách dòng không có entitlement, nên kỳ vọng là tập rỗng. Ở tenant thực, đội được ủy quyền phải xác nhận cách phản ánh trạng thái này của đúng client và cấu hình. Chỉ nhìn một màn hình trắng chưa chứng minh nguyên nhân là “không có entitlement”.

### 3.2. Phiếu danh tính không chứa bí mật

Một phiếu đủ dùng cho UT_A có các trường:

```text
PERSONA_ALIAS: UT_A
PURPOSE: Kiểm phạm vi A100 của DOC_AMOUNT_AUTH_V1
REQUEST_REF: REQ-LAB-008-A (giả lập)
APPROVAL_REF: APR-LAB-P1 (giả lập)
IDENTITY_MAPPING_REF: IAM-REF-A (tham chiếu được quản lý riêng)
OBJECT_ACCESS_EXPECTED: ALLOW_READ
ROW_POLICY_VERSION: P1
ALLOWED_COMPANIES: A100
TARGET_SPACE_OBJECT: AUTH_REPORT_LAB / AM_DOC_AUTH_V1
SOURCE_SPACE_MEMBERSHIP: Không có theo thiết kế viewer
ADDITIONAL_ROLES_CHECK: Chờ người quản trị xác nhận trước runtime
TEST_WINDOW: 2026-12-02T09:00:00+07:00 / 11:00:00+07:00
IDENTITY_RUNTIME_VERIFIED: Chưa chạy
CREDENTIALS_INCLUDED: Không
```

Hồ sơ của UT_AB phải giữ nguyên hai giá trị cụ thể A100 và B200. Không dùng dấu `*`, giá trị rỗng hay một nhãn “All” tùy ý để biểu diễn phạm vi. Đây là bài về danh sách giá trị đã chốt; không mô phỏng mọi loại cấu trúc permissions entity của Datasphere.

[SAP Learning về DAC](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3) yêu cầu định danh phù hợp identity provider. Không tự chuyển mọi ID sang chữ thường, cắt domain hay thay email bằng display name. Nếu định dạng chưa được xác nhận, đó là điểm chặn cổng danh tính, không phải lý do nới entitlement.

### 3.3. Kiểm quyền hiệu lực, không chỉ quyền “dự định cấp”

Một persona được ghi là consumer trên phiếu vẫn có thể đang thừa role khác hoặc được gắn với nhiều space hơn dự kiến. Người được ủy quyền cần xác nhận:

- Các role thực tế và phạm vi space tương ứng của danh tính thử.
- Role đến từ gán trực tiếp hay một cơ chế quản trị danh tính đã cấu hình.
- Có role rộng từ công việc cũ hay tư cách modeler trong nguồn không.
- Đường tiêu thụ sử dụng chính danh tính đó hay một tài khoản kỹ thuật cố định.
- Thời điểm xác nhận và phiên bản cấu hình gắn với RUN_ID.

[Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US) mô tả quan hệ role–space–user. Bài này không tạo scoped role; thông tin đó được dùng để chuẩn bị phiếu kiểm và yêu cầu xác nhận đúng người phụ trách.

[Authorization Overview trong tài liệu quản trị SAP](https://help.sap.com/doc/653e215be007410e80e64dfc537ef2d0/cloud/en-US/89ab8c0ed18c432d8fb87551823e7de7.pdf#page=164) là một nguồn xác nhận quan hệ người dùng, role và space cho người có quyền quản trị. Không cấp quyền quản trị cho viewer chỉ để họ tự thu toàn bộ thông tin ấy; người quản trị cung cấp phần bằng chứng cần thiết, tối thiểu và được phép.

### 3.4. Vai trò vận hành không phải mẫu thử viewer

| Người phụ trách | Việc làm trong gói chuẩn bị | Không dùng kết quả của họ thay cho |
|---|---|---|
| Chủ dữ liệu | Duyệt chính sách công ty, grain và ý nghĩa amount | Xác nhận kỹ thuật danh tính runtime |
| Quản trị truy cập | Xác nhận tài khoản, role, scope và hạn dùng | Kiểm số tiền theo chứng từ |
| Người giữ fixture | Chốt S1, manifest và số kỳ vọng | Phê duyệt quyền của chính mình |
| Người kiểm thử | Chạy đúng ca đã được duyệt, ghi observed | Tự cấp quyền hoặc mở rộng mục tiêu |
| Người rà soát | So expected–observed và giới hạn | Một ảnh chụp tổng không có ngữ cảnh |

Các tên chức năng trong bảng là trách nhiệm của tình huống, không phải ánh xạ một-một tới standard role SAP. Cách phân công thực tế cần tuân thủ chính sách phân tách nhiệm vụ của đơn vị.

## 4. Thiết kế fixture để lỗi không dễ ẩn

### 4.1. Hợp đồng dữ liệu S1

Fixture gồm 16 dòng lưu trữ. Mỗi dòng ghi một khoản tiền giao dịch của một dòng chứng từ. Đơn vị trong bảng là tiền gốc; không quy đổi USD sang EUR và không tạo một tổng tiền chung của hai đồng tiền.

Các thuộc tính SOURCE_ID, CLIENT_ID, COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID và ITEM_ID tạo khóa nghiệp vụ của một dòng **trong một snapshot**. Nếu lưu nhiều snapshot cùng lúc, khóa lưu trữ còn có SNAPSHOT_ID. LINE_ID là mã minh họa để đọc bài, không thay hợp đồng khóa nguồn.

Tập nghiệp vụ chính trước kiểm quyền là:

```text
SOURCE_ID = ERP_A
CLIENT_ID = 100
SNAPSHOT_ID = S1
FISCAL_YEAR = 2026
FISCAL_PERIOD = 011
DOCUMENT_STATE = POSTED
```

Đây là các điều kiện của ca báo cáo, không phải đều là tiêu chí DAC. Trong P1, chính sách dòng chỉ chọn COMPANY_CODE cho từng persona. Một dòng năm trước bị bộ lọc nghiệp vụ loại không chứng minh tài khoản bị hạn quyền theo năm.

### 4.2. Bảng nguồn đầy đủ để tái tính

| LINE_ID | SOURCE_ID | CLIENT_ID | SNAPSHOT_ID | COMPANY_CODE | FISCAL_YEAR | PERIOD | DOCUMENT_ID | ITEM_ID | STATE | CURRENCY | AMOUNT_TXN |
|---|---|---|---|---|---:|---|---|---|---|---|---:|
| L01 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7001 | 10 | POSTED | USD | 1000.00 |
| L02 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7001 | 20 | POSTED | USD | 250.00 |
| L03 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7002 | 10 | POSTED | USD | -150.00 |
| L04 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7003 | 10 | POSTED | USD | 0.00 |
| L05 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7004 | 10 | POSTED | EUR | 80.00 |
| L06 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7005 | 10 | POSTED | EUR | -20.00 |
| L07 | ERP_A | 100 | S1 | B200 | 2026 | 011 | D7001 | 10 | POSTED | USD | 600.00 |
| L08 | ERP_A | 100 | S1 | B200 | 2026 | 011 | D8002 | 10 | POSTED | USD | -100.00 |
| L09 | ERP_A | 100 | S1 | B200 | 2026 | 011 | D8003 | 10 | POSTED | USD | 200.00 |
| L10 | ERP_A | 100 | S1 | B200 | 2026 | 011 | D8004 | 10 | POSTED | EUR | 120.00 |
| L11 | ERP_A | 100 | S1 | C300 | 2026 | 011 | D9001 | 10 | POSTED | USD | 400.00 |
| L12 | ERP_A | 100 | S1 | A100 | 2026 | 010 | D6001 | 10 | POSTED | USD | 90.00 |
| L13 | ERP_A | 100 | S1 | A100 | 2025 | 011 | D5001 | 10 | POSTED | USD | 70.00 |
| L14 | ERP_A | 100 | S1 | A100 | 2026 | 011 | D7010 | 10 | DRAFT | USD | 500.00 |
| L15 | ERP_A | 100 | S0 | A100 | 2026 | 011 | D7001 | 10 | POSTED | USD | 900.00 |
| L16 | ERP_B | 100 | S1 | A100 | 2026 | 011 | D7001 | 10 | POSTED | USD | 1000.00 |

L01 và L15 có cùng khóa nghiệp vụ nhưng khác snapshot. L01 và L16 khác hệ nguồn. L01 và L07 khác công ty dù cùng mã chứng từ và item. Ba cặp này giúp phát hiện việc chọn thiếu ngữ cảnh hoặc đếm khóa chưa đủ thành phần.

Chưa áp chính sách dòng, đúng 11 dòng L01–L11 thỏa hợp đồng nghiệp vụ chính. Sau đó mới xét công ty của persona. C300 vẫn là dữ liệu ranh giới hợp lệ của fixture, nhưng không được phép cho UT_A, UT_B hoặc UT_AB. Không xóa L11 khỏi nguồn chuẩn chỉ để mọi test dễ đạt.

### 4.3. Vì sao chọn các dòng này?

| Dữ kiện có chủ đích | Lỗi chuẩn bị mà nó có thể làm lộ |
|---|---|
| L01 và L02 cùng chứng từ, khác item | Đánh đồng số dòng với số chứng từ |
| L04 bằng 0 | Mất dòng không làm thay đổi tổng tiền |
| L03/L06/L08 âm | Bỏ số âm hoặc dùng trị tuyệt đối như tổng chính |
| L05/L06/L10 bằng EUR | Cộng tiền khác currency, chỉ đổi nhãn hiển thị |
| D7001 lặp giữa A100/B200 và ERP_A/ERP_B | Dùng DOCUMENT_ID hoặc cặp DOCUMENT_ID/ITEM_ID thiếu phạm vi |
| L11 thuộc C300 | Không có ca ranh giới ngoài cả phạm vi rộng UT_AB |
| L12/L13/L14 | Nhầm kỳ, năm hoặc trạng thái với lỗi quyền |
| L15 thuộc S0 | Trộn bản cũ với S1 và tạo bản sao nghiệp vụ |

Không cần dùng dữ liệu khách hàng thật để có các đặc điểm này. Tạo bản tổng hợp thường rõ hơn việc lấy một mẫu sản xuất ngẫu nhiên rồi che vài cột. Che tên nhưng giữ số chứng từ hoặc tổ hợp hiếm vẫn có thể để lại thông tin nhạy cảm; bài không lấy dữ liệu sản xuất để ẩn danh.

### 4.4. Manifest của dữ liệu

```text
KIT_ID: DSP_AUTH_008
DATA_VERSION: S1
POLICY_VERSION: P1
SYNTHETIC_ONLY: YES
RAW_ROWS: 16
BUSINESS_SCOPE_ROWS_BEFORE_ROW_POLICY: 11
KEY_WITHIN_SNAPSHOT:
  SOURCE_ID, CLIENT_ID, COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID, ITEM_ID
STORAGE_KEY:
  SNAPSHOT_ID + KEY_WITHIN_SNAPSHOT
CURRENCIES: USD, EUR
AMOUNT_SCALE: 2
CONVERSION: NONE
STATE_INCLUDED: POSTED
REFERENCE_AS_OF: 2026-11-30T23:59:00+07:00
PII_OR_SECRETS: NONE
RUNTIME_STATUS: NOT_EXECUTED
```

Đối với một gói file thực tế, người giữ fixture có thể ghi checksum của đúng phiên bản được duyệt. Checksum kiểm việc file có thay đổi hay không, **không chứng minh file đủ ngữ nghĩa hoặc đúng phạm vi**. Trong bài, bảng 16 dòng và chương trình tự chứa chính là dữ kiện chuẩn để tái tính, không có checksum mẫu giả làm bằng chứng tải thật.

## 5. Đóng băng kỳ vọng trước khi có observed

### 5.1. Tập khóa dòng kỳ vọng

| Persona | LINE_ID được phép ở ca chính | Dòng | Chứng từ phân biệt |
|---|---|---:|---:|
| UT_A | L01, L02, L03, L04, L05, L06 | 6 | 5 |
| UT_B | L07, L08, L09, L10 | 4 | 4 |
| UT_AB | L01–L10 | 10 | 9 |
| UT_NONE | Tập rỗng | 0 | 0 |
| UT_OFF | Không có kết quả đọc hợp lệ vì cổng đối tượng đóng | Không áp dụng | Không áp dụng |

Số chứng từ dùng khóa SOURCE_ID, CLIENT_ID, COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID. UT_AB có 9 chứng từ, không phải 8: D7001 của A100 và D7001 của B200 là hai chứng từ khác nhau theo hợp đồng.

UT_A và UT_B không có dòng chung trong ca này; hợp của hai tập bằng đúng UT_AB. Đây là phép kiểm thiết kế hữu ích vì các phạm vi phân hoạch theo công ty. Không áp dụng công thức “cộng hai số distinct” cho những persona có phạm vi chồng lấn nếu chưa so tập khóa.

### 5.2. Bộ số theo tiền tệ

| Persona | Currency | Dòng | Chứng từ trong nhóm | Tổng dương | Tổng âm | Tổng có dấu | Tổng trị tuyệt đối |
|---|---|---:|---:|---:|---:|---:|---:|
| UT_A | USD | 4 | 3 | 1250.00 | -150.00 | 1100.00 | 1400.00 |
| UT_A | EUR | 2 | 2 | 80.00 | -20.00 | 60.00 | 100.00 |
| UT_B | USD | 3 | 3 | 800.00 | -100.00 | 700.00 | 900.00 |
| UT_B | EUR | 1 | 1 | 120.00 | 0.00 | 120.00 | 120.00 |
| UT_AB | USD | 7 | 6 | 2050.00 | -250.00 | 1800.00 | 2300.00 |
| UT_AB | EUR | 3 | 3 | 200.00 | -20.00 | 180.00 | 220.00 |

Tổng dương không tính L04 bằng 0 là khoản dương, nhưng số dòng nhóm USD của UT_A vẫn là 4. Tổng trị tuyệt đối giúp thấy các cặp bù trừ, nhưng không thay phép so theo khóa: hai dòng dương 1000 và 250 đổi thành 1050 và 200 vẫn giữ cả tổng có dấu lẫn tổng trị tuyệt đối.

Không viết “UT_A có tổng 1160” vì đó là phép cộng 1100 USD và 60 EUR. Chênh UT_AB–UT_A cũng phải tách đơn vị: 700 USD và 120 EUR, giải thích bằng đúng L07–L10.

### 5.3. Ma trận ca cho phép và không cho phép

Các ca dưới đây đều là **thiết kế thử nghiệm đã cho dữ kiện**, chưa được chạy trên SAP:

| CASE_ID | Persona/điều kiện | Kỳ vọng cổng đối tượng | Kỳ vọng dữ liệu | Điều chứng minh được nếu có bằng chứng đúng |
|---|---|---|---|---|
| AU-01 | UT_A, ca chính | ALLOW_READ | Đúng L01–L06 và bộ số của UT_A | Phạm vi A100 trên đường đọc đã chọn |
| AU-02 | UT_B, ca chính | ALLOW_READ | Đúng L07–L10 | Phạm vi B200 trên cùng hợp đồng |
| AU-03 | UT_AB, ca chính | ALLOW_READ | Đúng L01–L10, không L11 | Hợp A100/B200 nhưng không toàn bộ nguồn |
| AU-04 | UT_NONE, ca chính | ALLOW_READ | Tập rỗng theo P1 | Không có entitlement không bị hiểu thành toàn quyền |
| AU-05 | UT_OFF, đối tượng mục tiêu | DENY_OBJECT | Không có đầu ra dữ liệu hợp lệ | Cổng đối tượng phù hợp hồ sơ |
| AU-06 | UT_A, lọc thêm B200 trong cùng đối tượng | ALLOW_READ | Tập rỗng | Bộ lọc nghiệp vụ không mở thêm quyền |
| AU-07 | UT_AB, lọc thêm A100 | ALLOW_READ | Bằng đúng tập UT_A của AU-01 | Vùng giao nhau nhất quán |
| AU-08 | UT_A, giữ riêng D7003 của A100 | ALLOW_READ | Một dòng L04, 0 USD | Dòng 0 phân biệt với không có dòng |
| AU-09 | UT_B, giữ riêng D7001 | ALLOW_READ | Chỉ L07, 600 USD | Mã chứng từ không được coi là toàn cục |
| AU-10 | UT_A, chỉ EUR | ALLOW_READ | L05/L06, 60 EUR | Currency giữ đúng khi lọc |
| AU-11 | UT_A nhưng danh tính nguồn chưa xác nhận | Chưa đủ bằng chứng | Không kết luận từ số dù khớp | Cổng danh tính độc lập với cổng dữ liệu |
| AU-12 | Cùng UT_A nhưng object/version khác | Không phải ca tương đương | Dừng so với expected gốc | Hợp đồng đối tượng không bị đổi ngầm |

AU-06 là một ca âm được mô tả trước cho đúng sản phẩm mục tiêu, không phải cho phép thử bất kỳ đường truy cập nào khác. Khi chuyển sang sandbox thực, phải có duyệt ca này và người thực hiện đủ ủy quyền; bài hiện tại chỉ tính tập rỗng trên hằng số.

Nếu thông báo lỗi kết nối, hết phiên hoặc chờ xử lý xuất hiện ở AU-04, không ghi đạt ca “không có entitlement”. Chưa có một kết quả đọc thành công là chưa có bằng chứng về tập dòng rỗng.

## 6. Oracle tự chứa để kiểm gói chuẩn bị

Chương trình dưới đây có hai nhiệm vụ: tính bộ số từ fixture và chứng minh các ca sai bị phát hiện. Nó **không mô phỏng đầy đủ engine DAC của SAP**. Hàm chọn dòng theo persona là oracle của chính sách P1 đã viết ra, không phải một giải pháp bảo mật để chèn vào report.

AMOUNT_TXN được lưu bằng số nguyên theo cent trong mã, tránh dựa vào phép so số thực nhị phân. Khi in bộ số, chia 100 để đọc USD/EUR. Cột trong bảng nguồn vẫn là số tiền có hai chữ số thập phân.

```javascript
"use strict";

// Mọi giá trị là hằng số tổng hợp. Không I/O, mạng hoặc SAP SDK.
const columns = [
  "id", "source", "client", "snap", "company", "year",
  "period", "doc", "item", "state", "currency", "minor"
];
const raw = [
  ["L01","ERP_A","100","S1","A100",2026,"011","D7001","10","POSTED","USD",100000],
  ["L02","ERP_A","100","S1","A100",2026,"011","D7001","20","POSTED","USD",25000],
  ["L03","ERP_A","100","S1","A100",2026,"011","D7002","10","POSTED","USD",-15000],
  ["L04","ERP_A","100","S1","A100",2026,"011","D7003","10","POSTED","USD",0],
  ["L05","ERP_A","100","S1","A100",2026,"011","D7004","10","POSTED","EUR",8000],
  ["L06","ERP_A","100","S1","A100",2026,"011","D7005","10","POSTED","EUR",-2000],
  ["L07","ERP_A","100","S1","B200",2026,"011","D7001","10","POSTED","USD",60000],
  ["L08","ERP_A","100","S1","B200",2026,"011","D8002","10","POSTED","USD",-10000],
  ["L09","ERP_A","100","S1","B200",2026,"011","D8003","10","POSTED","USD",20000],
  ["L10","ERP_A","100","S1","B200",2026,"011","D8004","10","POSTED","EUR",12000],
  ["L11","ERP_A","100","S1","C300",2026,"011","D9001","10","POSTED","USD",40000],
  ["L12","ERP_A","100","S1","A100",2026,"010","D6001","10","POSTED","USD",9000],
  ["L13","ERP_A","100","S1","A100",2025,"011","D5001","10","POSTED","USD",7000],
  ["L14","ERP_A","100","S1","A100",2026,"011","D7010","10","DRAFT","USD",50000],
  ["L15","ERP_A","100","S0","A100",2026,"011","D7001","10","POSTED","USD",90000],
  ["L16","ERP_B","100","S1","A100",2026,"011","D7001","10","POSTED","USD",100000]
];
const rows = raw.map(values =>
  Object.fromEntries(columns.map((name, index) => [name, values[index]]))
);
const policy = {
  UT_A: ["A100"], UT_B: ["B200"], UT_AB: ["A100","B200"], UT_NONE: []
};
const objectAccess = {
  UT_A: true, UT_B: true, UT_AB: true, UT_NONE: true, UT_OFF: false
};
const lineKey = r => JSON.stringify([
  r.source, r.client, r.company, r.year, r.doc, r.item
]);
const docKey = r => JSON.stringify([
  r.source, r.client, r.company, r.year, r.doc
]);
const storageKey = r => JSON.stringify([r.snap, lineKey(r)]);
const inBusinessScope = r =>
  r.source === "ERP_A" && r.client === "100" && r.snap === "S1" &&
  r.year === 2026 && r.period === "011" && r.state === "POSTED";
function assert(ok, message) {
  if (!ok) throw new Error(message);
}
function equal(actual, expected, message) {
  assert(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function expectedFor(persona) {
  assert(Object.hasOwn(objectAccess, persona), "UNKNOWN_PERSONA");
  assert(objectAccess[persona], "EXPECTED_DENY_OBJECT");
  return rows.filter(r => inBusinessScope(r) && policy[persona].includes(r.company));
}
function controls(input) {
  const groups = new Map();
  for (const r of input) {
    assert(typeof r.currency === "string" && r.currency.length === 3, "BAD_CURRENCY");
    assert(r.minor === null || Number.isSafeInteger(r.minor), "BAD_MINOR_AMOUNT");
    if (!groups.has(r.currency)) {
      groups.set(r.currency, {
        currency: r.currency, lines: 0, docs: new Set(),
        known: 0, missing: 0, signed: 0, positive: 0, negative: 0, absolute: 0
      });
    }
    const g = groups.get(r.currency);
    g.lines++;
    g.docs.add(docKey(r));
    if (r.minor === null) { g.missing++; continue; }
    g.known++;
    g.signed += r.minor;
    g.positive += Math.max(r.minor, 0);
    g.negative += Math.min(r.minor, 0);
    g.absolute += Math.abs(r.minor);
    assert([g.signed,g.positive,g.negative,g.absolute].every(Number.isSafeInteger),
      "AMOUNT_OUT_OF_SAFE_RANGE");
  }
  return [...groups.values()].sort((a,b) => a.currency.localeCompare(b.currency))
    .map(g => ({
      ...g, docs: g.docs.size,
      approvedSigned: g.missing === 0 ? g.signed : null
    }));
}
const EXPECTED_IDS = {
  UT_A: ["L01","L02","L03","L04","L05","L06"],
  UT_B: ["L07","L08","L09","L10"],
  UT_AB: ["L01","L02","L03","L04","L05","L06","L07","L08","L09","L10"],
  UT_NONE: []
};
assert(rows.length === 16, "RAW_ROW_COUNT");
assert(new Set(rows.map(storageKey)).size === 16, "RAW_STORAGE_KEY_DUPLICATE");
assert(rows.filter(inBusinessScope).length === 11, "BUSINESS_SCOPE_ROW_COUNT");
for (const [persona, ids] of Object.entries(EXPECTED_IDS)) {
  const expected = expectedFor(persona);
  equal(expected.map(r => r.id), ids, "BAD_EXPECTED_IDS_" + persona);
  assert(new Set(expected.map(lineKey)).size === expected.length, "BASE_DUPLICATE");
}
const expectedA = expectedFor("UT_A");
const expectedB = expectedFor("UT_B");
const expectedAB = expectedFor("UT_AB");
equal(controls(expectedA).map(g => [g.currency,g.lines,g.docs,g.signed,g.absolute]),
  [["EUR",2,2,6000,10000],["USD",4,3,110000,140000]], "A_CONTROLS");
equal(controls(expectedB).map(g => [g.currency,g.lines,g.docs,g.signed,g.absolute]),
  [["EUR",1,1,12000,12000],["USD",3,3,70000,90000]], "B_CONTROLS");
equal(controls(expectedAB).map(g => [g.currency,g.lines,g.docs,g.signed,g.absolute]),
  [["EUR",3,3,18000,22000],["USD",7,6,180000,230000]], "AB_CONTROLS");
equal(controls(expectedFor("UT_NONE")), [], "EMPTY_IS_NOT_A_ZERO_ROW");
assert(new Set(expectedAB.map(docKey)).size === 9, "FULL_DOC_KEY_REQUIRED");

// So một đầu ra giả lập giữ đúng các cột theo hợp đồng.
// Không lọc observed theo policy trước khi so: như vậy sẽ che dòng thừa.
function compare(expected, observed) {
  const issues = [];
  const expectedMap = new Map(expected.map(r => [lineKey(r), r]));
  const actualMap = new Map();
  for (const r of observed) {
    equal(Object.keys(r).sort(), [...columns].sort(), "SCHEMA_MISMATCH");
    const key = lineKey(r);
    if (!actualMap.has(key)) actualMap.set(key, []);
    actualMap.get(key).push(r);
  }
  let absDeltaMinor = 0;
  for (const [key, list] of actualMap) {
    if (list.length !== 1) issues.push("DUPLICATE_KEY:" + key);
    if (!expectedMap.has(key)) issues.push("UNEXPECTED_KEY:" + key);
  }
  for (const [key, e] of expectedMap) {
    const list = actualMap.get(key) || [];
    if (list.length === 0) { issues.push("MISSING_KEY:" + e.id); continue; }
    if (list.length !== 1) continue;
    const a = list[0];
    let sameAttributes = true;
    for (const name of columns.filter(n => n !== "minor")) {
      if (a[name] !== e[name]) {
        issues.push("ATTRIBUTE:" + e.id + ":" + name);
        sameAttributes = false;
      }
    }
    if (a.minor === null) {
      issues.push("MISSING_AMOUNT:" + e.id);
    } else if (!Number.isSafeInteger(a.minor)) {
      issues.push("INVALID_AMOUNT:" + e.id);
    } else if (sameAttributes && a.minor !== e.minor) {
      issues.push("AMOUNT:" + e.id);
      absDeltaMinor += Math.abs(a.minor - e.minor);
    }
  }
  return { pass: issues.length === 0, issues, absDeltaMinor };
}
equal(compare(expectedA, expectedA), {pass:true,issues:[],absDeltaMinor:0}, "BASE_A");
assert(compare(expectedFor("UT_NONE"), []).pass, "BASE_NONE");

const withoutZero = expectedA.filter(r => r.id !== "L04");
assert(!compare(expectedA, withoutZero).pass, "MISSING_ZERO_MUST_FAIL");
equal(controls(withoutZero).find(g => g.currency === "USD").signed, 110000,
  "MISSING_ZERO_NET_UNCHANGED");

const compensated = expectedA.map(r =>
  r.id === "L01" ? {...r, minor:r.minor+5000} :
  r.id === "L02" ? {...r, minor:r.minor-5000} : {...r}
);
equal(compare(expectedA, compensated).absDeltaMinor, 10000, "COMPENSATING_DELTA");
equal(controls(compensated), controls(expectedA), "AGGREGATES_CAN_ALL_MATCH");

const wrongScope = [
  ...expectedA.filter(r => !["L01","L02","L03"].includes(r.id)),
  ...rows.filter(r => ["L07","L08","L09","L11"].includes(r.id))
];
assert(!compare(expectedA, wrongScope).pass, "WRONG_SCOPE_MUST_FAIL");
equal(controls(wrongScope).map(g => [g.currency,g.signed]),
  controls(expectedA).map(g => [g.currency,g.signed]), "WRONG_SCOPE_NET_MATCH");

const duplicateZero = [...expectedA, {...expectedA.find(r => r.id === "L04")}];
assert(!compare(expectedA, duplicateZero).pass, "DUPLICATE_ZERO_MUST_FAIL");
const missingAmount = expectedA.map(r => r.id === "L02" ? {...r,minor:null} : {...r});
assert(!compare(expectedA, missingAmount).pass, "NULL_MUST_FAIL");
const usdMissing = controls(missingAmount).find(g => g.currency === "USD");
equal([usdMissing.known,usdMissing.missing,usdMissing.signed,usdMissing.approvedSigned],
  [3,1,85000,null], "DO_NOT_APPROVE_PARTIAL_SUM");
const wrongCurrency = expectedA.map(r =>
  r.id === "L05" ? {...r,currency:"USD"} : {...r}
);
assert(!compare(expectedA, wrongCurrency).pass, "WRONG_CURRENCY_MUST_FAIL");
let denied = false;
try { expectedFor("UT_OFF"); }
catch (e) { denied = e.message === "EXPECTED_DENY_OBJECT"; }
assert(denied, "OBJECT_DENY_IS_NOT_EMPTY_RESULT");

console.log("FIXTURE_ORACLE_PASS");
for (const persona of ["UT_A","UT_B","UT_AB","UT_NONE"]) {
  const result = expectedFor(persona);
  console.log(JSON.stringify({
    persona, ids: result.map(r => r.id),
    lines: result.length, docs: new Set(result.map(docKey)).size,
    groupsInMinorUnits: controls(result)
  }));
}
console.log("SYNTHETIC_NEGATIVE_CASES_PASS; SAP_RUNTIME_NOT_EXECUTED");
```

### 6.1. Đọc kết quả đúng mức

Nếu chương trình chạy xong, nó in FIXTURE_ORACLE_PASS và các nhóm tiền ở đơn vị cent. Điều đó xác nhận tính nhất quán của phép tính trên hằng số, **không xác nhận** rằng role, DAC, connector hay identity của tenant đã đúng.

Hàm compare giữ observed nguyên trạng. Nó không gọi lại policy để lọc observed rồi mới so, vì lọc như vậy sẽ xóa chính các dòng vượt phạm vi cần phát hiện. Hàm cũng không dùng SUM(DISTINCT amount) hoặc một số tiền như khóa.

Đối với khóa trùng, không tính một delta dòng từ tổng các bản sao. Chương trình giữ DUPLICATE_KEY và dừng phép so tiền của khóa đó. Với currency hoặc thuộc tính ngữ cảnh khác nhau, giữ lỗi thuộc tính, không bù trừ amount giữa hai đơn vị khác nhau.

### 6.2. Các kiểm soát ngoài khả năng của chương trình

- Chương trình không biết ai đã được identity provider xác thực.
- Nó không biết quyền đến từ role nào, có role thừa hay không.
- Nó không xác nhận tenant đang dùng P1, S1 và đúng object version.
- Nó không biết client đang hiển thị cache hay kết quả của lượt hiện tại.
- Nó không xác nhận file được lưu ở đâu, ai mở được hay ai được nhận.
- Nó không quyết định một ca âm đã được tổ chức cho phép thực hiện trên hệ thống thật.

Các cổng này phải có bằng chứng riêng. Một tập observed được người viết tự dựng để khớp expected không phải là kết quả kiểm thử quyền.

## 7. Những biến thể phải làm hỏng gói thử nếu chuẩn bị đúng

Mỗi biến thể sau bắt đầu từ ca UT_A gốc, **không cộng dồn**:

| Biến thể giả lập | Điều nhìn qua có thể gây nhầm | Kết quả bắt buộc |
|---|---|---|
| Bỏ L04 | Tổng USD vẫn 1100, EUR vẫn 60 | FAIL độ phủ; còn 5 dòng/4 chứng từ |
| L01 tăng 50 USD, L02 giảm 50 USD | Cả net, tổng dương và absolute đều như cũ | FAIL tiền theo khóa; tổng abs delta = 100 USD |
| Bỏ L01/L02/L03; thêm L07/L08/L09/L11 | Net USD vẫn 1100 và EUR vẫn 60 | FAIL thiếu ba khóa, thừa bốn khóa ngoài quyền; 7 dòng thay vì 6 |
| Lặp thêm L04 | Tổng tiền không đổi | FAIL khóa trùng; 7 dòng, không tính delta như cặp hợp lệ |
| L02 thiếu amount | Phần biết còn 850 USD có thể bị coi là doanh thu đủ | FAIL giá trị thiếu; tổng được duyệt phải chưa xác định |
| Đổi currency của L05 sang USD | Tập khóa vẫn đủ | FAIL thuộc tính; không lấy 80 EUR bù vào USD |
| Output đúng số nhưng metadata nói S0 | Người xem có thể chỉ nhìn amount | BLOCKED ngữ cảnh; chưa là phép so S1 |
| Output đúng L01–L06 nhưng effective identity chưa rõ | Số trông đúng cho UT_A | BLOCKED danh tính, chưa ghi quyền đạt |
| Schema có cột ngoài danh sách được duyệt | Giao diện có thể ẩn cột đó | FAIL hợp đồng hiện vật; không coi DAC là cơ chế lọc cột |
| UT_OFF được thay bằng một bảng rỗng thủ công | Có thể đánh dấu “không thấy dữ liệu” | Không có bằng chứng DENY_OBJECT; giữ chưa thực hiện |

Trong ca sai phạm vi, tổng tiền khớp do các số sau bằng nhau:

```text
Các dòng UT_A bị mất: L01 + L02 + L03 = 1000 + 250 - 150 = 1100 USD.
Các dòng ngoài quyền bị thêm: L07 + L08 + L09 + L11 = 600 - 100 + 200 + 400 = 1100 USD.
L04/L05/L06 còn lại: 0 USD và 60 EUR.
```

Đây là tình huống tổng hợp để kiểm bộ so, không phải chỉ dẫn tìm dữ liệu ngoài quyền. Nếu một lượt được phép trên sandbox thật bất ngờ lộ dòng ngoài phạm vi, người thử dừng đọc thêm, không phân phối kết quả và chuyển bằng chứng tối thiểu theo quy trình của đơn vị.

## 8. Sản phẩm mẫu: gói chuẩn bị kiểm thử DSP_AUTH_008

### 8.1. Bốn thành phần tối thiểu

| Thành phần | Nội dung | Người giữ/chịu trách nhiệm |
|---|---|---|
| Fixture manifest | S1, cấu trúc, số dòng, khóa, đơn vị, giả định | Người giữ bộ số |
| Policy manifest | P1, persona, công ty, cổng đối tượng, chủ duyệt | Chủ dữ liệu và quản trị truy cập |
| Expected pack | Tập khóa, bộ số và ca độc lập đã tính trước | Người chuẩn bị, được rà soát |
| Run sheet | Cấu hình được phép, observed còn trống, điểm dừng, đóng vòng đời | Người chạy thử theo phân công |

Không để expected chỉ tồn tại trong một ảnh chụp không đọc lại được. Không dùng một file xuất từ chính đối tượng đang bị kiểm làm nguồn duy nhất cho cả expected và observed. Bộ hằng số của bài giúp tách hai vai trò này; với dữ liệu thật cần chọn nguồn chuẩn độc lập và được cấp phép tương ứng.

### 8.2. Mẫu run sheet trước thực thi

```text
RUN_ID: AU-01-R1 (giả lập)
KIT / DATA / POLICY: DSP_AUTH_008 / S1 / P1
PERSONA: UT_A
OBJECT_CONTRACT: DOC_AMOUNT_AUTH_V1
TARGET: AUTH_REPORT_LAB / AM_DOC_AUTH_V1
READ_PATH: Đường tiêu thụ được phê duyệt, xác nhận trước runtime
IDENTITY_EVIDENCE_REF: Chưa có, không điền bí mật
BUSINESS_FILTER: ERP_A/100/2026/011/POSTED/S1
EXPECTED_OBJECT_RESULT: ALLOW_READ
EXPECTED_LINE_IDS: L01,L02,L03,L04,L05,L06
EXPECTED_DOC_COUNT: 5
EXPECTED_MONEY: USD 1100.00; EUR 60.00
EXPECTED_DUPLICATE_KEY_COUNT: 0
EXPECTED_MISSING_KEY_COUNT: 0
EXPECTED_UNEXPECTED_KEY_COUNT: 0
EXPECTED_ABS_DELTA_BY_CURRENCY: USD 0.00; EUR 0.00
OBSERVED: Chưa thực hiện
RUNTIME_CONCLUSION: NOT_EXECUTED
OPEN_GATES: Danh tính, cấu hình quyền hiệu lực, object/version, kết quả runtime
```

Có thể chia trạng thái thành READY, BLOCKED, NOT_EXECUTED, PASS_WITHIN_SCOPE hoặc FAIL_WITH_EVIDENCE theo quy ước của gói. Đây là nhãn học tập, không phải status SAP. “READY” chỉ nghĩa là đã đủ điều kiện chuẩn bị để người có thẩm quyền chạy một ca; không có nghĩa hệ thống đạt phân quyền.

### 8.3. Lý do của các quyết định thiết kế

1. **Tách fixture khỏi tài khoản thật.** Bộ số có thể rà soát, sao chép phục vụ học và chạy oracle mà không cần bí mật hay quyền truy cập nguồn sản xuất. Chuẩn bị không bị lệ thuộc việc chia sẻ credential.
2. **Có hai phạm vi hẹp và một hợp phạm vi rộng.** UT_A/UT_B giúp nhìn riêng từng công ty; UT_AB kiểm hợp cho phép, còn C300 chứng minh UT_AB không phải “toàn hệ thống”.
3. **Giữ nhiều dấu hiệu hơn một grand total.** Dòng 0, số âm, mã chứng từ lặp theo phạm vi và hai currency buộc người thử so khóa, grain và đơn vị trước kết luận.
4. **Tách cổng đối tượng khỏi cổng dòng.** UT_NONE và UT_OFF không cùng kỳ vọng, nên một lỗi đăng nhập hoặc một bảng rỗng không thể thay thế tất cả ca âm.
5. **Không dùng người thiết kế làm viewer.** Hồ sơ effective identity và đường tiêu thụ được giữ riêng; một preview rộng quyền không thể trở thành bằng chứng cho UT_A bằng cách thêm filter A100.

### 8.4. Sản phẩm đầu ra đã chuẩn bị, chưa giả làm đã chạy

Ở trạng thái hoàn tất chuẩn bị, gói DSP_AUTH_008 có:

- 16 dòng nguồn tổng hợp và hợp đồng nghiệp vụ chọn 11 dòng trước chính sách.
- Năm persona với cổng đối tượng rõ ràng.
- Kỳ vọng UT_A 6/5, UT_B 4/4, UT_AB 10/9 và hai loại ca không có dữ liệu khác nhau.
- Bộ số USD/EUR ở mục 5.2 và oracle xử lý các biến thể sai.
- Người chịu trách nhiệm danh tính, policy, fixture và rà soát.
- Run sheet giữ observed chưa thực hiện, không chép expected sang cột observed.

Nếu người rà soát yêu cầu một báo cáo đã thực thi SAP, gói này chưa đáp ứng yêu cầu đó. Cần hoàn thành cổng ủy quyền, danh tính, cấu hình và thực thi trên sandbox được phép; không đổi nhãn hiện tại để làm như đã có bằng chứng.

### 8.5. Nghiệm thu gói chuẩn bị theo đầu ra cụ thể

Kịch bản bắt đầu từ yêu cầu kiểm phạm vi công ty trên DOC_AMOUNT_AUTH_V1, đi qua hợp đồng đường đọc ở mục 2, năm hồ sơ persona ở mục 3, fixture/manifest ở mục 4 và bộ expected ở mục 5. Sản phẩm bàn giao là bốn thành phần mục 8.1 cùng run sheet đã điền mục 8.2; oracle mục 6 giúp người rà soát tái tính. Người nhận dùng gói này để chuẩn bị lượt được ủy quyền, không coi bảng số kỳ vọng là log SAP.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| S1/P1 và DOC_AMOUNT_AUTH_V1 với năm persona | Rà manifest, tái tính tập khóa và bộ số độc lập | Có 16 dòng lưu trữ/11 dòng nghiệp vụ trước policy; UT_A 6 dòng/5 chứng từ/1100 USD/60 EUR, UT_B 4/4/700 USD/120 EUR, UT_AB 10/9/1800 USD/180 EUR. Mỗi dòng đúng một khóa; không có C300 trong ba phạm vi |
| Biến thể riêng của UT_A: bỏ L04, hoặc tăng L01 50 USD đồng thời giảm L02 50 USD | So tập khóa và amount theo từng khóa, không chỉ net | Ca bỏ L04 bị từ chối vì còn 5 dòng/4 chứng từ; ca bù trừ bị từ chối với abs delta 100 USD dù các tổng vẫn khớp. Hai biến thể không cộng dồn |
| Hồ sơ UT_NONE và UT_OFF đã có expected khác nhau | Rà ma trận AU-04/AU-05 và mẫu ghi trạng thái | UT_NONE có kỳ vọng đọc thành công nhưng không dòng; UT_OFF có kỳ vọng từ chối đối tượng. Lỗi đăng nhập hoặc bảng rỗng dựng tay không được ghi thành bằng chứng đạt của cả hai |
| Expected đã tính xong nhưng danh tính/quyền hiệu lực và runtime còn chưa xác minh | Kiểm cổng bàn giao trước một lượt sandbox thực | Ghi rõ phần tính toán đã kiểm, runtime NOT_EXECUTED và cổng còn mở; chưa gọi gói READY cho thực thi khi các phê duyệt/xác nhận bắt buộc còn thiếu, không sao expected sang observed |

**Ngoại lệ của chính sản phẩm bàn giao:** nếu chỉ được phép nhận đầu ra nhóm từ analytic model, giữ bộ số nhóm và hạ mức kết luận tương ứng; yêu cầu bằng chứng chi tiết được phép khi mục tiêu vẫn cần so khóa, không dựng chi tiết từ tổng. Nếu thiếu xác nhận identity hoặc object/version, giữ BLOCKED ở đúng cổng. Nếu phát hiện dòng ngoài phạm vi trong lượt được phép, dừng đọc thêm và chuyển bằng chứng tối thiểu; không mở rộng mục tiêu thử để hoàn tất hồ sơ.

## 9. Tổ chức lượt thử và bằng chứng mà không làm tăng rủi ro

### 9.1. Trước lượt thử được ủy quyền

Người chạy xác nhận với người phụ trách: đúng môi trường sandbox, đúng object/version, fixture S1 đã có theo quy trình được duyệt và persona vẫn còn trong thời hạn. Không đưa fixture vào nguồn khác hoặc tạo tài khoản để tự giải quyết điểm thiếu.

Mỗi persona có lượt riêng. Cơ chế tách phiên phải theo quy trình của công cụ và tổ chức, nhằm tránh dùng lại kết quả hay danh tính trước đó. Không lấy việc mở một cửa sổ mới làm bằng chứng duy nhất rằng identity tại nguồn đã đổi.

Nếu chưa có quyền đọc một phần bằng chứng, ghi rõ và nhờ người có trách nhiệm xác nhận tối thiểu. Không yêu cầu toàn bộ audit log, danh sách người dùng hay bảng quyền thật để đổi lấy một test nhỏ.

### 9.2. Trong lượt thử

- Bắt đầu bằng RUN_ID, persona, thời gian và đúng target đã chốt.
- Chỉ đọc các cột kiểm soát của gói; không thêm dữ liệu cá nhân hoặc trường bí mật.
- Ghi cổng đối tượng thành công/thất bại trước khi so dòng.
- Giữ observed nguyên bản trong phạm vi được phép; không lọc bỏ dòng ngoài kỳ vọng rồi mới báo số.
- Đối chiếu thiếu/thừa/trùng và amount theo khóa trước tổng nhóm.
- Chỉ lặp lại ca khi có lý do rõ ràng và phiên bản/bộ lọc vẫn được ghi nhận.

Nếu xuất hiện dữ liệu không thuộc fixture hoặc không thuộc phạm vi được phép, dừng ca. Không tiếp tục duyệt dữ liệu để xác định “còn lộ những gì”. Bằng chứng dùng mã ca, định danh đối tượng, thời gian và thông tin tối thiểu theo quy trình sự cố.

### 9.3. Sau lượt thử và khi thay đổi quyền

Hồ sơ lifecycle cần phân biệt:

| Việc cần đóng | Kỳ vọng được chuẩn bị | Phần cần xác nhận thực |
|---|---|---|
| Tư cách tài khoản thử | Không tồn tại quá hạn nếu không có gia hạn được duyệt | Người quản trị xác nhận quy trình thu hồi/đóng đã hoàn thành |
| Entitlement của gói | P1 kết thúc cùng mục đích thử, không tái dùng ngầm | Đã xử lý đúng nơi quản lý quyền |
| Phiên/đường đọc | Không coi phiên cũ là bằng chứng cho quyền mới | Một lượt được phép sau thay đổi, nếu nằm trong kế hoạch |
| Tệp observed | Chỉ giữ trong nơi được duyệt và thời hạn đã chốt | Ai có thể mở, có bản sao nào cần xử lý |
| Bằng chứng | Đủ tái lập nhưng tối thiểu | Không chứa token, mật khẩu hoặc dữ liệu ngoài audience |

Thu hồi tại nguồn không tự xóa mọi tệp kết quả đã lưu. Ngược lại, xóa một tệp không chứng minh tài khoản nguồn đã hết quyền. Hai việc có người phụ trách và bằng chứng riêng. Không tự xóa tài khoản, tệp dùng chung hoặc tài nguyên ngoài gói thử.

Nếu thay P1 thành P2, chốt expected mới trước khi chạy lại. Không sửa expected của AU-01-R1 sau khi thấy observed rồi để nguyên RUN_ID, vì như vậy mất khả năng giải thích chính sách nào đã được kiểm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách chuẩn bị lại |
|---|---|---|
| Chỉ dùng một persona có quyền rộng | Mẫu thử không đại diện phạm vi hẹp; lỗi cho UT_A thấy B200 có thể không bị phát hiện | Có các phạm vi hẹp, hợp phạm vi và ca không entitlement |
| Cho viewer vào space nguồn để dễ thử | Đường kiểm không còn đại diện cho người tiêu thụ mục tiêu | Giữ đúng đường tiêu thụ và nhờ người kỹ thuật xác nhận phần nguồn |
| Gọi mọi trường hợp không số là PASS | Lỗi xác thực, object deny, tập rỗng và dòng 0 bị trộn | Mỗi loại có expected và bằng chứng riêng |
| Dùng tên hiển thị làm ID entitlement | Display name không đủ chứng minh identity provider nhận đúng ID | Ghi tham chiếu định danh được xác nhận, không tự chuẩn hóa tùy ý |
| Chỉ ghi role dự định mà không rà role hiệu lực | Role cũ hoặc phạm vi space khác có thể làm test rộng hơn | Có xác nhận hiệu lực gắn thời điểm và RUN_ID |
| Tạo expected từ observed rồi chỉnh cho khớp | Cùng một lỗi chọn kỳ hoặc công ty bị sao sang hai phía, khiến kết quả sai vẫn qua phép so | Đóng băng policy, fixture và expected trước lượt |
| Bỏ dòng 0 khỏi mẫu | Mất chứng từ bằng không sẽ không bị tổng phát hiện | Giữ L04 và test tập khóa |
| Đếm DOCUMENT_ID riêng lẻ | D7001 ở hai công ty bị gộp | Dùng khóa chứng từ đủ phạm vi |
| Dùng số tiền làm khóa hoặc DISTINCT amount | Amount không nhận diện giao dịch; hai khóa hợp lệ cùng số tiền có thể bị gộp và mất độ phủ | So bằng khóa dòng đã chốt |
| Lọc observed về công ty dự kiến trước so | Dòng vượt phạm vi bị xóa khỏi bằng chứng | So observed nguyên trạng trong phạm vi được phép |
| Đổi NULL thành 0 để dễ tổng hợp | Che số chưa biết và làm bộ số có vẻ đầy đủ | Giữ số thiếu, known count và cổng chưa duyệt |
| Gộp USD/EUR để có một số đối chiếu | Mất đơn vị, chênh lệch có thể bù sai | So từng currency, không quy đổi ngầm |
| Đánh dấu runtime đạt từ oracle JavaScript | Chưa kiểm bất kỳ role, DAC hay identity thật nào | Tách oracle PASS khỏi SAP runtime NOT_EXECUTED |
| Giữ tài khoản/tệp thử vô thời hạn | Thiếu owner/hạn dùng khiến quyền và bản sao tồn tại sau mục đích đã duyệt, tạo rủi ro truy cập kéo dài | Chuẩn bị owner, hạn dùng, gia hạn và bằng chứng đóng |

## Bài thực hành

Mọi bài dùng lại fixture gốc độc lập; không cộng dồn biến thể.

### Bài 1 — Hoàn thiện expected

Từ bảng nguồn và policy P1, lập tập LINE_ID, số dòng, số chứng từ và tiền theo currency của UT_A, UT_B, UT_AB. Giải thích vì sao UT_AB không có 8 chứng từ và vì sao không được cộng 1100 USD với 60 EUR thành một chỉ tiêu tiền.

### Bài 2 — Ca âm nào đang bị nhầm?

Ba run sheet đều ghi “không thấy dữ liệu”:

- R-A: UT_OFF nhận kết quả đối tượng bị từ chối theo hồ sơ.
- R-B: UT_NONE đọc thành công đúng đối tượng, tập dòng rỗng theo P1.
- R-C: UT_A không có bằng chứng kết thúc truy vấn vì phiên hết hạn.

Phân loại trạng thái và nêu phần nào chưa đủ để nghiệm thu.

### Bài 3 — Tổng đúng nhưng sai tập quyền

Observed giả lập của UT_A vẫn 1100 USD và 60 EUR. Chi tiết giữ L04/L05/L06 và thêm L07/L08/L09/L11, không còn L01/L02/L03. Lập danh sách missing/unexpected và kết luận. Không cần truy cập thêm dữ liệu ngoài fixture.

### Bài 4 — Bộ đếm và amount chưa đủ

Một observed khác có đủ sáu LINE_ID, tổng dương/âm/net/absolute theo currency đều đúng, nhưng L01 = 1050 USD và L02 = 200 USD. Hãy tính signed delta, abs delta và giải thích vì sao các số tổng kiểm soát vẫn không đủ.

### Bài 5 — Chưa xác minh danh tính

Người thiết kế mở đúng object và lấy ra L01–L06. Họ đã thêm filter A100 nhưng chưa có xác nhận danh tính nguồn. Viết kết luận chuẩn bị gồm: điều đã biết, cổng còn thiếu và hành động không được làm để lấy PASS.

### Bài 6 — Thay policy và đóng vòng đời

P2 thu hẹp UT_AB chỉ còn A100 sau thời hạn thử P1. Hãy nêu kỳ vọng mới và cách đặt run sheet/phiên bản. Chỉ ra vì sao việc thu hẹp ở nguồn không đồng nghĩa mọi tệp kết quả P1 đã được thu hồi.

### Bài 7 — Thiếu amount và hợp đồng chi tiết

Trong ca UT_A độc lập, L02 có amount NULL. Công cụ vẫn hiện 850 USD và 60 EUR. Đồng thời, một màn hình khác chỉ trả hai dòng tổng hợp theo currency. Nêu kết luận tương ứng cho từng màn hình; không tự biến hai nhóm tổng thành sáu dòng chứng từ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1:** UT_A = L01–L06, 6 dòng/5 chứng từ, 1100 USD/60 EUR. UT_B = L07–L10, 4/4, 700 USD/120 EUR. UT_AB = L01–L10, 10/9, 1800 USD/180 EUR. D7001/A100 và D7001/B200 khác khóa chứng từ. USD và EUR là hai đơn vị khác nhau; không có quy đổi được phê duyệt trong hợp đồng.

**Bài 2:** R-A là bằng chứng cổng đối tượng của ca UT_OFF nếu đúng danh tính/target và quy trình đã duyệt. R-B là ca đọc thành công, không dòng theo P1; khác với object deny. R-C chưa có kết quả đọc, nên chưa kết luận chính sách dòng đúng hoặc sai. Chưa xác minh điều kiện của lượt nào thì lượt ấy vẫn bị chặn tương ứng.

**Bài 3:** Missing L01/L02/L03; unexpected L07/L08/L09/L11. Có 7 dòng thay vì 6, gồm B200 và C300 ngoài quyền UT_A. Tổng USD của ba dòng bị mất và bốn dòng thêm đều 1100 nên net không phát hiện. Kết luận FAIL phạm vi và độ phủ trên observed giả lập này; với runtime thật phải dừng đọc thêm và báo đầu mối bằng bằng chứng tối thiểu.

**Bài 4:** Delta L01 = +50 USD, L02 = -50 USD; signed delta nhóm = 0 nhưng abs delta = 100 USD. Cả hai số vẫn dương nên tổng dương và absolute chung không đổi. Cần so amount theo từng khóa, không chỉ nhiều biến thể của cùng một tổng.

**Bài 5:** Đã biết output tự chọn khớp expected UT_A và object được ghi đúng tên. Chưa biết effective identity và quyền hiệu lực của đường đọc, nên chưa nghiệm thu persona UT_A. Không dùng tài khoản rộng rồi lọc A100 thay viewer, không tự cấp rộng quyền, không chép expected vào observed. Ghi BLOCKED danh tính và yêu cầu người được phân công xác nhận tham chiếu cần thiết.

**Bài 6:** P2/UT_AB có kỳ vọng bằng UT_A gốc: 6 dòng/5 chứng từ, 1100 USD/60 EUR. Tạo RUN_ID mới với policy P2, giữ lịch sử P1 và không sửa kết quả cũ. Người quản trị xác nhận thay đổi quyền, còn chủ hiện vật kiểm bản đã lưu và audience/thời hạn riêng; quyền nguồn mới không tự xóa tệp đã phân phối.

**Bài 7:** Dữ liệu chi tiết có sáu dòng nhưng chỉ năm amount đã biết; riêng USD có 3 known/1 missing, phần biết 850 USD, chưa có tổng USD hoàn chỉnh được duyệt. EUR 60 không bù được dữ liệu USD thiếu. Màn hình hai dòng currency chỉ hỗ trợ kết luận cấp nhóm theo hợp đồng; nếu cam kết nghiệm thu mức dòng thì cần đầu ra chi tiết được phép hoặc hạ mức kết luận, không bịa khóa từ tổng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hồ sơ persona phải có cả cổng đối tượng và chính sách dòng?
2. Fixture 16 dòng nhưng ca nghiệp vụ chỉ chọn 11 dòng trước policy. Năm dòng còn lại kiểm những ngữ cảnh nào?
3. Việc UT_AB không thấy C300 có chứng minh UT_A đúng không?
4. Một checksum file khớp chứng minh và không chứng minh điều gì?
5. Vì sao không dùng cùng phiên modeler trong space nguồn để thay viewer?
6. Khi observed có khóa trùng, có nên cộng các bản sao rồi so delta với nguồn không?
7. Một bảng kết quả đúng có đủ bằng chứng danh tính hiệu lực, thời điểm và audience bản sao không?
8. Điều gì phải được giữ lại khi thay đổi từ P1 sang P2?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Cổng đối tượng quyết định có thể thực hiện phép đọc; policy dòng quyết định dữ liệu trong một phép đọc được phép. Object deny, tập rỗng và dòng 0 không cùng nghĩa.
2. L12 kỳ khác, L13 năm khác, L14 DRAFT, L15 snapshot cũ, L16 nguồn khác. Không dùng các dòng bị bộ lọc nghiệp vụ loại để tự chứng minh giới hạn DAC theo các thuộc tính ấy.
3. Không. UT_A có thể vẫn thấy B200 dù UT_AB không thấy C300. Mỗi persona có tập expected riêng và cùng vùng giao nhau cần đối chiếu riêng.
4. Nó chứng minh byte của hiện vật trùng với bản được lấy hash theo đúng quy trình; không chứng minh grain, policy, giá trị hay audience đã đúng.
5. Quyền và ranh giới kiểm khác đường tiêu thụ mục tiêu. Cần định danh cùng role/scope thực của viewer, không chỉ một output đã lọc giống expected.
6. Không dùng nó làm delta của một cặp dòng hợp lệ. Giữ DUPLICATE_KEY, điều tra ở đúng đầu mối; tổng nhóm chỉ là dữ kiện bổ sung.
7. Không. Các cổng ấy có bằng chứng độc lập. Đặc biệt, bản dữ liệu đã lưu có quyền mở và vòng đời riêng với quyền nguồn.
8. Giữ policy/version cũ, RUN_ID và observed gốc, lý do thay đổi, phê duyệt và expected mới. Không sửa expected cũ theo kết quả mới rồi xóa lịch sử.

</details>

## Checklist nghiệm thu gói chuẩn bị

- [ ] Tất cả dữ liệu của gói là tổng hợp; manifest không chứa dữ liệu cá nhân hoặc secret.
- [ ] Mục tiêu, sandbox, đường đọc, object/version và mức chi tiết cần nghiệm thu đã được duyệt.
- [ ] Có người phụ trách policy, tài khoản, fixture, chạy thử và rà soát.
- [ ] Alias persona được tách khỏi định danh thật; không có mật khẩu/token trong phiếu.
- [ ] Quyền hiệu lực và tư cách space nguồn của viewer được kiểm riêng, không chỉ role dự định.
- [ ] Fixture có 16 dòng và khóa lưu trữ duy nhất; nghiệp vụ chính chọn 11 dòng trước row policy.
- [ ] Expected được tính trước observed, dùng khóa dòng/chứng từ đầy đủ và giữ currency.
- [ ] UT_A/UT_B/UT_AB lần lượt là 6/5, 4/4 và 10/9 về dòng/chứng từ.
- [ ] UT_NONE và UT_OFF có kỳ vọng khác nhau, không được gộp về tổng 0.
- [ ] Có ca mất dòng 0, bù trừ, trùng khóa, thiếu amount, sai currency và vượt phạm vi.
- [ ] Bộ so không lọc observed theo expected trước kiểm và không dùng amount làm khóa.
- [ ] Trạng thái oracle, chuẩn bị và runtime được ghi riêng; chưa chạy SAP vẫn là NOT_EXECUTED.
- [ ] Mỗi ca âm có mục tiêu cụ thể đã được phê duyệt, không biến thành thử đường truy cập tùy ý.
- [ ] Bằng chứng, audience, hạn lưu, gia hạn và trách nhiệm đóng tài khoản/tệp đã được ghi.
- [ ] Có điểm dừng khi lộ dữ liệu hoặc thiếu ngữ cảnh; không tự mở rộng quyền để tiếp tục.
- [ ] Kết luận và ngoại lệ nằm cạnh nhau; không dùng READY của gói thay cho PASS phân quyền hệ thống.

## 10. Tổng kết

Một gói kiểm thử phân quyền tốt làm cho kết luận sai khó xảy ra: chính sách được duyệt độc lập, fixture có ranh giới dễ kiểm, persona đại diện đúng đường tiêu thụ và bộ số không chỉ có grand total. L04 giúp bắt mất dòng 0; D7001 ở nhiều phạm vi bắt khóa thiếu; hai currency chặn phép bù sai đơn vị; các biến thể bù trừ buộc người thử kiểm từng khóa.

Trong DSP_AUTH_008, việc chuẩn bị đạt khi người rà soát tự tính lại được expected và biết chính xác cổng nào còn chưa thực hiện. Từ đó mới bàn giao cho người được ủy quyền chạy trên sandbox. Không biến một chương trình hằng số, một tên role hay một màn hình có số thành bằng chứng rằng hệ thống SAP thật đã được nghiệm thu.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức dùng để xác minh khái niệm sản phẩm. Fixture, persona, thời hạn hai giờ, tên space/object, mã ca và quy trình hồ sơ trong bài là thiết kế học tập tự xây dựng, không phải cấu hình chuẩn hoặc kết quả SAP đã thực thi. Khi áp dụng, đối chiếu đúng phiên bản tenant, loại space, đối tượng và đường tiêu thụ.

1. [SAP Learning — Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2): môi trường space, scoped-role context và sự khác nhau của người dùng ứng dụng với database user.
2. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): permissions entity, định danh theo identity provider và ranh giới thực thi khi chia sẻ/tiêu thụ.
3. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): đối tượng bảo vệ, tiêu chí và thiết kế permissions entity; nội dung xác minh qua chỉ mục SAP khi trang tương tác không hiện văn bản.
4. [SAP Help — Create a Scoped Role to Assign Privileges to Users in Spaces](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/b5c4e0b6c462414783ebbfc053815521.html?locale=en-US): quan hệ role, người dùng và phạm vi space; bài không thực hiện quy trình cấp quyền.
5. [SAP Help — Standard Roles Delivered with SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a50a51d80d5746c9b805a2aacbb7e4ee.html?locale=en-US&state=PRODUCTION&version=cloud): tra đúng vai trò và phạm vi tiêu thụ thay vì suy từ tên gọi chung.
6. [SAP Help — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): phân biệt vùng chức năng và hành động được phép, không đồng nhất với tiêu chí dòng.
7. [SAP Help — Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html?locale=en-US&state=PRODUCTION&version=cloud): loại đối tượng và giao diện bên ngoài space, điều kiện cần ghi trong hợp đồng đường đọc.
8. [SAP — Administering SAP Datasphere, mục View Authorizations by User, Role, or Space](https://help.sap.com/doc/653e215be007410e80e64dfc537ef2d0/cloud/en-US/89ab8c0ed18c432d8fb87551823e7de7.pdf#page=164): nguồn xác nhận quan hệ user–role–space cho người quản trị được phép; không phải yêu cầu cấp quyền này cho viewer.
9. [SAP Help — Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/a2c5486c03174620be9de3c8c769ce54.html?locale=en-US&state=PRODUCTION&version=cloud): quyền tiêu thụ và lọc theo định danh trên đúng đường live được hỗ trợ.
