# Tạo remote table và xác minh cấu trúc dữ liệu nguồn

> **Trọng tâm bài học:** Tạo định nghĩa remote table từ đúng đối tượng nguồn đã được duyệt, rồi chứng minh định nghĩa đó giữ nguyên grain, khóa, kiểu và giá trị của dữ liệu cần tiếp nhận. **Nguyên tắc cốt lõi:** Import thành công, schema nhìn đúng và tổng tiền khớp là ba bằng chứng khác nhau; chỉ kết luận đạt trong phạm vi danh tính, checkpoint, tập khóa và từng đơn vị tiền đã được kiểm chứng.

## Mục tiêu học tập

- Phân biệt nhập định nghĩa, truy cập Remote và đọc replica; ghi đúng giới hạn của Save, Deploy, Preview và Validate.
- Lập hợp đồng cho đúng locator nguồn/đích, connection, grain và khóa ghép bảy thành phần trước khi import.
- Đối chiếu 16 cột theo kiểu, độ dài, precision, scale, nullable và vai trò khóa; kiểm mã chuỗi dài, số 0 đầu và NULL/rỗng bằng giá trị cụ thể.
- Tính lại số dòng, chứng từ, amount ba chữ số lẻ và quantity của TECH_AB, U_AB, U_A bằng fixture S1, không cộng khác currency hoặc nhầm phạm vi.
- Phát hiện thiếu/thừa/trùng khóa, sai thuộc tính, mất scale và bù trừ tiền bằng phép so hai chiều cùng delta theo từng currency.
- Lập hồ sơ xử lý drift SUBITEM hoặc snapshot S2, nêu tác động consumer, cửa dừng và phần SAP runtime còn NOT_EXECUTED trước bàn giao.

Một remote table xuất hiện trong Data Builder chưa chứng minh rằng bạn đang đọc đúng đối tượng nguồn, giữ đúng khóa dòng hay nhận đúng độ chính xác của số tiền. Trong chuỗi **SAP Data Analytics**, sai lệch ở cửa tiếp nhận này có thể đi tiếp qua mô hình Datasphere, BW/4HANA và báo cáo SAC mà vẫn tạo ra một tổng trông hợp lý. Bài này tập trung vào **hồ sơ nguồn → định nghĩa remote table → dữ liệu đọc được**, không mở rộng sang xây toàn bộ mô hình báo cáo hay tối ưu replication.

Sau bài học, bạn cần giải thích được: remote table trỏ tới đâu; cột nào định danh một dòng; kiểu, độ dài, precision, scale và khả năng thiếu giá trị có phù hợp hợp đồng; kết quả đọc thuộc danh tính và mốc nguồn nào; thay đổi schema nào phải chặn bàn giao. Phần tạo đối tượng được mô tả để thực hành trên sandbox đã được phê duyệt. **Bài không kết nối, tạo remote table, cấp quyền hay chạy truy vấn trên SAP thật.**

## 1. Phân biệt nhập định nghĩa với nhập số liệu

### 1.1. Remote table là một cửa đọc, không phải bản sao mặc định

[SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f) mô tả remote table là đối tượng ảo để đọc dữ liệu ở nguồn. Trạng thái mặc định khi import là federation, chưa sao chép dữ liệu vào Datasphere. Muốn dùng bản sao, phải xem riêng khả năng và cấu hình replication của đường kết nối.

Vì vậy có ba câu hỏi độc lập:

| Câu hỏi | Bằng chứng phù hợp | Điều chưa được chứng minh |
|---|---|---|
| Đối tượng đã được tạo trong repository chưa? | Định danh space/object, kết quả import và trạng thái định nghĩa | Dữ liệu đủ, đúng hoặc mới |
| Runtime đang đọc nguồn hay replica? | Data Access và thông tin vận hành của đúng remote table | Ý nghĩa amount, độ phủ khóa |
| Kết quả đúng hợp đồng chưa? | Schema đã đối chiếu, tập khóa, giá trị và ngữ cảnh đọc | Khả năng chịu tải hay SLA sản xuất |

Ví dụ, một đối tượng tên `RT_DOC_ITEM` có thể đang đọc một SQL view được duyệt ở nguồn, nhưng tên ấy không cho biết view có lọc client hay không. Một bản replica có thể đọc thành công trong lúc nguồn tạm không sẵn sàng; điều đó không tự chứng minh dữ liệu vừa được cập nhật. Ngược lại, chế độ Remote không có nghĩa hai truy vấn chạy cách nhau vài phút luôn nhìn cùng một snapshot.

### 1.2. Những thông tin phải giữ tách biệt

Trong hồ sơ của bài, ghi riêng:

- **Locator nguồn:** hệ thống, loại đối tượng, schema/path và tên kỹ thuật đã được chủ nguồn duyệt.
- **Locator Datasphere:** môi trường, Space ID, technical name và loại object.
- **Connection:** tên kỹ thuật, loại kết nối, feature Remote Tables được xác nhận và người phụ trách.
- **Cấu trúc:** cột, kiểu, độ dài, precision/scale, nullable, khóa được đề xuất và mapping qua adapter.
- **Ngữ nghĩa:** một dòng đo điều gì, amount thuộc loại tiền nào, dấu gì, ngày/kỳ nào được dùng.
- **Ngữ cảnh đọc:** danh tính hiệu lực tại nguồn, phạm vi được phép, trạng thái Data Access và mốc dữ liệu.

[SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) là điểm tra feature theo loại connection. Không suy rằng connection dùng được trong replication flow thì cũng dùng được cho remote table, hoặc rằng một object đọc được theo đường SQL cũng giữ toàn bộ ngữ nghĩa của một BW Query hay analytic model.

### 1.3. Giới hạn thực hành của bài

Tình huống RT-SCHEMA-05 bên dưới dùng một **SQL view giả lập đã được duyệt ở nguồn**, không phải tên bảng SAP chuẩn. Bộ số, kiểu nguồn, chính sách công ty và các mã trạng thái nghiệm thu do bài tự quy định. Chúng không phải sơ đồ ACDOCA, CDS view phát hành hay ma trận chứng nhận kết nối của SAP.

Người học không cần tenant để kiểm phần tính toán: oracle JavaScript chỉ xử lý hằng số trong bộ nhớ. Nếu có sandbox hợp lệ, người quản trị và chủ dữ liệu phải xác nhận đường đọc trước. Không dùng bài làm lý do tìm bảng nội bộ, thử nguồn khác khi bị từ chối, tắt bảo vệ kết nối hoặc xin tài khoản rộng hơn để có đủ số.

## 2. Hợp đồng trước khi mở Import Remote Tables

### 2.1. Hồ sơ RT-SCHEMA-05

Nhóm phân tích cần tiếp nhận các dòng chứng từ tổng hợp của hai công ty để làm nguồn cho báo cáo đối soát. Mục tiêu của lượt này là **giữ nguyên hình dạng và giá trị của dữ liệu nguồn được phép**, chưa làm giàu tên sản phẩm và chưa tổng hợp thành doanh thu công ty.

| Thành phần | Giá trị của tình huống |
|---|---|
| Mã hồ sơ | RT-SCHEMA-05/V1 |
| Môi trường | LAB_DSP, hoàn toàn giả lập |
| Space tiếp nhận | FIN_INBOUND |
| Connection đã được duyệt | CONN_HANA_DOC_LAB |
| Đối tượng nguồn | DOC_LAB.V_DOC_ITEM_V1, SQL view giả lập không có input parameter |
| Remote table dự kiến | FIN_INBOUND.RT_DOC_ITEM_V1 |
| Loại sử dụng ban đầu | Relational Dataset để tiếp nhận; chưa gọi là báo cáo đã được chứng nhận |
| Chế độ cần kiểm | Remote; không bật replication trong bài này |
| Danh tính nguồn mô phỏng | TECH_AB, chỉ được đọc object đã duyệt cho A100/B200 |
| Bộ số chuẩn | S1, SOURCE_AS_OF = 2026-11-30T23:55:00+07:00 |
| Thời điểm quan sát của ca độ mới | 2026-12-01T00:15:00+07:00 |
| Mức cam kết | Khóa và giá trị từng dòng, sau đó kiểm nhóm tiền; không chỉ so tổng |
| Ngoài phạm vi | Đổi nguồn, cấp quyền, nhập dữ liệu thật, replication, chia sẻ ra ngoài space, deploy sản xuất |

SOURCE_AS_OF là thuộc tính trong manifest của bộ số, **không phải cột hệ thống tự sinh cho mọi remote table**. Trong vận hành thật phải có nguồn bằng chứng được phép cho mốc đó. Không lấy ngày chứng từ hoặc giờ bấm Preview thay nó.

TECH_AB là alias trong đề, không phải tài khoản thật. Phạm vi nguồn đã được chủ dữ liệu duyệt độc lập với phạm vi báo cáo. Một consumer chỉ cần A100 không được tự đặt vào FIN_INBOUND rồi dựa vào filter báo cáo để giới hạn; thiết kế quyền tiêu thụ là bước riêng, do đúng người chịu trách nhiệm xác nhận.

### 2.2. Grain và khóa

Một dòng trong hợp đồng đại diện cho **một item của một chứng từ trong một nguồn/client/ledger/công ty/năm tài chính**. Khóa dòng đầy đủ là:

```text
SOURCE + CLIENT + LEDGER + COMPANY + FISCAL_YEAR + DOCUMENT + ITEM
```

Khóa chứng từ bỏ ITEM nhưng giữ sáu thành phần còn lại. `FISCAL_PERIOD`, `CURRENCY` và `PRODUCT` là thuộc tính cần so, không phải những cột tùy ý thêm vào khóa sau khi thấy sai lệch. Nếu một dòng bị đổi kỳ hoặc currency, hợp đồng hiện tại muốn phát hiện thuộc tính bị đổi của **cùng một khóa**, không biến nó thành một giao dịch mới để che lỗi.

`LINE_ID` trong fixture chỉ giúp người học trỏ tới dòng. Nó không có trong schema nguồn và không thay thế khóa nghiệp vụ. Hai dòng có DOCUMENT = D001 tại A100 và B200 không phải bản sao; hai item trong D001/A100 cũng không phải hai chứng từ khác nhau. Khóa phải theo hợp đồng thực của nguồn được duyệt, không sao chép từ tên cột của ví dụ.

### 2.3. Schema kỳ vọng, không phải mapping mặc định của mọi adapter

Bảng sau là **hợp đồng nguồn của bài**, chưa phải metadata đã quan sát trên Datasphere. Người chạy phải điền cột thực tế cho đúng connection/adapter/version rồi mới kết luận mapping phù hợp. Ký hiệu `String(n)` là độ dài hợp đồng; biểu diễn kỹ thuật ở nguồn và trong Datasphere có thể dùng tên kiểu khác nhưng cần chứng minh cùng miền dữ liệu cần giữ.

| Cột | Kiểu/miền hợp đồng | Nullable của cấu trúc | Vai trò và điều cần đối chiếu |
|---|---|---|---|
| SOURCE | String(8) | Không | Khóa; SYN trong fixture, không tự bỏ vì hiện chỉ có một nguồn |
| CLIENT | String(3) | Không | Khóa; giữ `100` khác `200` |
| LEDGER | String(2) | Không | Khóa; giữ nguyên `0L` |
| COMPANY | String(4) | Không | Khóa; không đổi thành số hoặc loại theo tên hiển thị |
| FISCAL_YEAR | String(4) | Không | Khóa; mã năm tài chính |
| FISCAL_PERIOD | String(3) | Không | Thuộc tính; `011` không thành `11` khi xuất/nhập bằng văn bản |
| DOCUMENT | String(20) | Không | Khóa; có mã dài `9007199254740993`, tuyệt đối giữ chuỗi |
| ITEM | String(6) | Không | Khóa; giữ `000010`, `000020` |
| POSTING_DATE | Date | Không | Ngày nghiệp vụ; không tự gán timezone như timestamp |
| STATE | String(8) | Không | POSTED hoặc DRAFT trong fixture; không suy từ tên object |
| PRODUCT | String(8) | Không | Thuộc tính; `0010` và `10` là hai mã khác nhau |
| AMOUNT | Decimal(17,3) | Có | Tiền đã ghi nhận theo đơn vị currency, ba số lẻ trong bài |
| CURRENCY | String(3) | Không | Mã tiền đi cùng AMOUNT, không phải hậu tố trang trí |
| QTY | Decimal(13,3) | Có | Số lượng; giữ dấu và phần lẻ |
| UOM | String(3) | Không | Đơn vị của QTY; toàn bộ fixture dùng EA |
| NOTE | String(80) | Có | Mô tả tùy chọn; NULL và chuỗi rỗng được giữ phân biệt |

**Nullable về cấu trúc không đồng nghĩa được phép thiếu theo nghiệp vụ.** Schema cho phép AMOUNT NULL để biểu diễn ngoại lệ tiếp nhận, nhưng hợp đồng công bố bộ tiền POSTED yêu cầu không thiếu AMOUNT. Ngược lại, NOTE NULL không phải một giao dịch hỏng. Không sửa nullable hoặc thay mọi NULL bằng 0 chỉ để một phép tổng trả số.

### 2.4. Precision, scale và biên giá trị

Theo [SAP HANA Cloud — Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC), với `DECIMAL(p,s)`, precision đếm tổng chữ số, scale là chữ số phần lẻ; tài liệu HANA giới hạn precision tới 38. Kiểu dấu phẩy động nhị phân không biểu diễn chính xác mọi phân số thập phân. Vì vậy bài cố định p và s, không dùng tên `DECIMAL` thiếu ngữ cảnh hoặc DOUBLE như cách thay thế tương đương cho tiền.

Với AMOUNT(17,3), phần nguyên có 14 chữ số. Giá trị dương lớn nhất theo miền khai báo là `99999999999999.999`. Fixture nhỏ không kiểm hết miền đó: hồ sơ thật cần ca biên được chủ nguồn duyệt và bằng chứng mapping. Không gửi lượng dữ liệu lớn lên hệ thống chỉ để tự tìm biên.

Ba kiểm tra khác nhau phải được ghi riêng:

1. **Kiểu đã ánh xạ:** tên kiểu/p/s của cột đọc được có đúng yêu cầu không?
2. **Giá trị được giữ:** `250.375` có còn đúng khi đọc về không?
3. **Phép tính phía sau:** SUM, CAST hoặc formatting của lớp tiêu thụ có đổi độ chính xác không?

Bài này nghiệm thu hai cửa đầu. Tổng tham chiếu dùng số nguyên theo một phần nghìn đơn vị tiền để không đưa sai số nhị phân vào oracle. Điều đó không tuyên bố JavaScript là engine HANA hoặc chứng minh kiểu trả về của SUM trong tenant.

## 3. Quy trình tạo đối tượng có điểm dừng rõ

### 3.1. Trước Import and Deploy

[SAP-docs — Import Remote Tables](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/import-remote-tables-fd04efb.md) mô tả đường Data Builder hoặc Repository Explorer, chọn connection, chọn object, rà tên rồi Import and Deploy. Import là hành động tạo/triển khai, không chỉ xem danh sách. Vì vậy cần duyệt đích và đối tượng trước bước xác nhận; không chọn cả schema để tiết kiệm thao tác.

Trong sandbox được phép, đi theo trình tự sau. Đây là hướng dẫn học tập, **không phải nhật ký bài đã chạy**:

| Bước | Thao tác trong phạm vi được duyệt | Bằng chứng phải giữ | Dừng khi |
|---|---|---|---|
| P0 | Chốt LAB_DSP/FIN_INBOUND và phiếu RT-SCHEMA-05 | Phiên bản hợp đồng, người duyệt, không có secret | Không rõ space, owner hoặc audience |
| P1 | Xác nhận connection hỗ trợ Remote Tables và object đã duyệt | Loại/feature, đường đọc, alias danh tính nguồn | Connection chỉ hỗ trợ feature khác hoặc chưa xác nhận danh tính |
| P2 | Chọn Import Remote Tables tại đúng space | Connection và source path đã chọn | Chỉ có tên nghiệp vụ tương tự, không đúng path |
| P3 | Chọn duy nhất DOC_LAB.V_DOC_ITEM_V1 | Loại object, tên nguồn đầy đủ, schema kỳ vọng V1 | Không thấy object được duyệt; không tự tìm bảng thay thế |
| P4 | Rà danh sách và đặt technical/business name rõ nghĩa | RT_DOC_ITEM_V1 và mô tả đã duyệt | Trùng tên, không biết object đã tồn tại thuộc lượt nào |
| P5 | Xác nhận Import and Deploy khi được phép | Kết quả riêng của đúng object | Có lỗi/không rõ trạng thái, không bấm lặp mù |
| P6 | Mở editor, đối chiếu Remote và Columns | Source Object, Data Access, schema observed | Path hoặc kiểu không hợp đồng |
| P7 | Đọc mẫu được phép và so bộ số S1 | Manifest lượt đọc, khóa/thuộc tính/tiền | Có dòng ngoài phạm vi, thiếu identity hoặc snapshot |
| P8 | Kết luận đúng mức bằng chứng | Bảng expected/observed, ngoại lệ và điều kiện tiếp | Chưa đủ để cam kết chi tiết hoặc runtime |

Nếu wizard liệt kê đối tượng ở **Already in the Repository**, không tạo thêm tên khác ngay để vượt qua tình huống. Xác định object hiện có thuộc owner và hợp đồng nào, có được dùng lại không, và ai phê duyệt thay đổi. Một bản sao tên khác có thể tạo trách nhiệm vận hành khác mà không giải quyết sai nguồn.

### 3.2. Những điểm cần đọc lại trong editor

[SAP-docs — Review and Edit Imported Table Properties](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/review-and-edit-imported-table-properties-75cea7b.md) mô tả Source Object, Data Access, thông tin replica, Columns và các thuộc tính đầu vào. Technical Name của remote table là thuộc tính không sửa trực tiếp tại đây; Business Name có thể đổi. Chọn tên trước import, không trông chờ đổi nhãn sau đó sẽ đổi locator hay nguồn.

Hồ sơ observed tối thiểu cho bài gồm:

```text
RUN_ID: RT05-S1-READ-01 (mô phỏng)
CONTRACT: RT-SCHEMA-05/V1
DATASPHERE_OBJECT: LAB_DSP / FIN_INBOUND / Remote Table / RT_DOC_ITEM_V1
CONNECTION: CONN_HANA_DOC_LAB
SOURCE_OBJECT: DOC_LAB.V_DOC_ITEM_V1
SOURCE_IDENTITY_ALIAS: TECH_AB
SOURCE_SCOPE: A100,B200 theo phê duyệt của fixture
DATA_ACCESS_EXPECTED: Remote
SCHEMA_EXPECTED: SCHEMA_V1, 16 cột
SOURCE_AS_OF_EXPECTED: 2026-11-30T23:55:00+07:00
ACTUAL_RUNTIME: NOT_EXECUTED
```

Không điền mật khẩu, token, chuỗi kết nối có secret hoặc địa chỉ nội bộ nhạy cảm vào tài liệu chia sẻ. Mã alias phải có người quản lý giữ liên kết với danh tính thật tại nơi được phép; tài liệu học tập không cần liên kết ấy.

Nếu source là HANA view có input parameter thì contract cần bổ sung tham số và giá trị có hiệu lực theo đường kết nối được hỗ trợ. Đừng dùng default mà không ghi nhận. Case hiện tại cố ý không có parameter, nên việc xuất hiện yêu cầu parameter là **khác đối tượng hoặc khác hợp đồng**, cần dừng xác minh chứ không tự điền giá trị bất kỳ.

### 3.3. Save, Deploy, Preview và Validate không thay nhau

- **Save:** bản định nghĩa đã lưu không tự là bằng chứng dữ liệu runtime.
- **Deploy:** runtime có thể được tạo nhưng kết quả vẫn cần đối chiếu.
- **Preview:** trả một kết quả trong ngữ cảnh cụ thể; số dòng hiện trên màn hình có thể chưa bao phủ toàn tập.
- **Validate/Refresh cấu trúc:** đối chiếu thay đổi định nghĩa nguồn, không tự chứng minh từng amount còn đúng nghĩa.

[SAP Help — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html) giải thích việc quan sát dữ liệu đầu ra và ngữ cảnh công cụ. Khi ghi bằng chứng, nêu cách lấy mẫu, điều kiện chọn, thứ tự và giới hạn kết quả. Không gọi một màn hình mười dòng là toàn bộ object nếu không có bằng chứng phạm vi đầy đủ.

### 3.4. Sơ đồ các cửa kiểm chứng

Sơ đồ nối hợp đồng với sản phẩm nghiệm thu, không phải lệnh tự động tạo đối tượng. Nhánh Import and Deploy chỉ dành cho sandbox có phê duyệt; ở lượt học bằng fixture, ghi NOT_EXECUTED cho mọi bước SAP runtime và chỉ nghiệm thu phần thiết kế/tính toán đã có bằng chứng.

```mermaid
flowchart TD
    A["Chốt hợp đồng V1, grain và phạm vi TECH_AB"] --> B["Xác nhận locator, connection, feature và identity được duyệt"]
    B --> C["Lập và thực hiện kế hoạch Import and Deploy được phép"]
    C --> D["Đọc lại source path, Data Access và schema 16 cột"]
    D --> E{"Schema, key và mapping khớp hợp đồng?"}
    E -->|Không| X["Dừng bàn giao, ghi drift và chuyển owner xét contract"]
    E -->|Có| F["So hai chiều tập khóa và tần suất từng khóa"]
    F --> G["So thuộc tính, giá trị và delta riêng mỗi currency"]
    G --> H["Đối chiếu identity, checkpoint và độ phủ bằng chứng"]
    H --> I{"Đủ mọi cửa kiểm trong phạm vi cam kết?"}
    I -->|Không| Y["Giữ ngoại lệ hoặc NOT_EXECUTED, không suy PASS"]
    I -->|Có| J["Lập phiếu kết luận có giới hạn và gói bằng chứng"]
    X --> K["Chốt kế hoạch có duyệt rồi kiểm lại từ hợp đồng"]
    K --> A
```

Không đi từ Deploy thẳng đến kết luận: nhánh schema chặn cả thay đổi kỹ thuật lẫn khác contract, còn nhánh khóa/value chặn ca mất dòng 0 hoặc bù trừ mà tổng vẫn đúng. Nếu chỉ có preview mẫu, cửa độ phủ chưa đạt cho cam kết toàn object, dù các dòng nhìn thấy đều khớp.

## 4. Fixture S1: cấu trúc nhìn đúng vẫn có thể sai số

### 4.1. Dữ liệu nguồn tổng hợp

Mọi dòng có SOURCE = SYN, LEDGER = 0L. CLIENT mặc định 100, FISCAL_YEAR = 2026, FISCAL_PERIOD = 011, STATE = POSTED trừ nơi ghi khác trong bảng. DOCUMENT và ITEM là chuỗi. Cột `Khác chuẩn chính` giải thích dữ kiện của dòng, **không phải lý do được xóa nó khỏi đối tượng tiếp nhận**.

| LINE_ID | COMPANY | DOCUMENT | ITEM | POSTING_DATE | PRODUCT | AMOUNT | CURRENCY | QTY | NOTE | Khác chuẩn chính |
|---|---|---|---|---|---|---:|---|---:|---|---|
| L01 | A100 | D001 | 000010 | 2026-11-01 | 0010 | 1000.125 | EUR | 2.500 | hàng thường | Không |
| L02 | A100 | D001 | 000020 | 2026-11-01 | 10 | 250.375 | EUR | 1.000 | chuỗi rỗng `""` | Không |
| L03 | A100 | D002 | 000010 | 2026-11-03 | 0010 | -100.500 | EUR | -0.250 | đảo | Giữ dấu âm |
| L04 | A100 | D003 | 000010 | 2026-11-04 | P03 | 0.000 | EUR | 0.000 | số không | Dòng hợp lệ bằng 0 |
| L05 | A100 | D004 | 000010 | 2026-11-05 | P04 | 80.005 | USD | 4.000 | lẻ ba số | Không |
| L06 | A100 | 9007199254740993 | 000010 | 2026-11-06 | P99 | 50.000 | EUR | 0.125 | `NULL` | DOCUMENT dài, NOTE thiếu được phép |
| L07 | B200 | D001 | 000010 | 2026-11-07 | 0010 | 700.000 | EUR | 3.000 | công ty khác | D001 không trùng chứng từ A100 |
| L08 | B200 | D005 | 000010 | 2026-11-08 | P05 | -50.000 | EUR | -0.500 | đảo | Giữ dấu âm |
| L09 | B200 | D006 | 000010 | 2026-11-09 | P06 | 40.005 | USD | 2.000 | lẻ ba số | Không |
| L10 | B200 | D007 | 000010 | 2026-11-10 | P07 | 150.000 | EUR | 1.000 | hàng thường | Không |
| L11 | A100 | D001 | 000010 | 2025-11-01 | 0010 | 200.000 | EUR | 1.000 | năm trước | FISCAL_YEAR = 2025 |
| L12 | A100 | D009 | 000010 | 2026-12-01 | P08 | 300.000 | EUR | 1.000 | kỳ sau | FISCAL_PERIOD = 012 |
| L13 | A100 | D010 | 000010 | 2026-11-13 | P09 | 400.000 | EUR | 1.000 | chưa ghi nhận | STATE = DRAFT |
| L14 | B200 | D001 | 000010 | 2026-11-14 | 0010 | 500.000 | EUR | 1.000 | client khác | CLIENT = 200 |
| L15 | B200 | D011 | 000010 | 2026-11-15 | P11 | 15.005 | USD | 0.125 | lẻ ba số | Không |
| L16 | C300 | D012 | 000010 | 2026-11-16 | P12 | 500.000 | EUR | 1.000 | ngoài TECH_AB | Không được trả về cho TECH_AB |

UOM của mọi dòng là EA. Đây là lựa chọn riêng của fixture; khi nguồn thật có nhiều UOM thì phải tách nhóm hoặc có quy tắc đổi đơn vị được duyệt. AMOUNT là số tiền theo đơn vị CURRENCY đã khai báo, không chia/nhân theo số chữ số lẻ của mã tiền. Không dùng bộ số này để suy quy tắc scale của một trường ABAP CURR cụ thể.

Có hai lớp phạm vi phải phân biệt:

1. **Source object cho TECH_AB:** L01–L15; giữ cả năm trước, kỳ sau, DRAFT và client 200 vì hợp đồng object mô phỏng chỉ giới hạn công ty A100/B200. L16 nằm trong bộ dữ kiện quản trị để thử ranh giới, không phải dữ liệu được yêu cầu đọc thêm bằng TECH_AB.
2. **Lát đối soát nghiệp vụ chính:** trong L01–L15, chọn CLIENT 100, năm 2026, kỳ 011, POSTED. Kết quả là L01–L10 và L15. Không tự lấy tháng từ POSTING_DATE thay cho hợp đồng kỳ tài chính.

Nếu source object thật chỉ chứa lát nghiệp vụ hẹp ngay từ đầu, phải ghi hợp đồng khác; không chờ đến khi số không khớp mới đổi mô tả object. Việc không có C300 ở một kết quả cũng chưa đủ chứng minh quyền nguồn: cần chính sách và danh tính đã xác nhận, không chỉ một fixture không có dòng C300.

### 4.2. Bridge số dòng và chứng từ

| Mốc | Tập được phép trong bài | Dòng | Chứng từ phân biệt | Ý nghĩa |
|---|---|---:|---:|---|
| Dữ kiện quản trị tổng hợp | L01–L16 | 16 | 15 | Toàn bộ fixture, không phải phạm vi TECH_AB |
| Source/remote theo TECH_AB | L01–L15 | 15 | 14 | Cửa tiếp nhận phải giữ nguyên tập này |
| Lát nghiệp vụ U_AB mô phỏng | L01–L10, L15 | 11 | 10 | Sau bộ lọc nghiệp vụ chính |
| Lát nghiệp vụ U_A mô phỏng | L01–L06 | 6 | 5 | Chỉ A100, quyền tiêu thụ mô phỏng riêng |
| Phần B200 của lát chính | L07–L10, L15 | 5 | 5 | Phần chênh U_AB–U_A |

U_A/U_AB là chính sách của đầu ra phân tích mô phỏng, không phải cơ chế được tạo bằng filter JavaScript hoặc thuộc tính remote table. Oracle chỉ tính số kỳ vọng, **không triển khai phân quyền**. Khi kiểm thật phải dùng đường tiêu thụ đã duyệt và xác nhận identity ở từng tầng.

### 4.3. Bộ số tiền chuẩn

Các số trong bảng sau giữ ba chữ số lẻ như nguồn, không làm tròn về hai số theo hình thức hiển thị báo cáo:

| Phạm vi | Currency | Dòng | Chứng từ | Dương | Âm | Net | Trị tuyệt đối |
|---|---|---:|---:|---:|---:|---:|---:|
| TECH_AB toàn object | EUR | 12 | 11 | 3550.500 | -150.500 | 3400.000 | 3701.000 |
| TECH_AB toàn object | USD | 3 | 3 | 135.015 | 0.000 | 135.015 | 135.015 |
| U_A lát chính | EUR | 5 | 4 | 1300.500 | -100.500 | 1200.000 | 1401.000 |
| U_A lát chính | USD | 1 | 1 | 80.005 | 0.000 | 80.005 | 80.005 |
| U_AB lát chính | EUR | 8 | 7 | 2150.500 | -150.500 | 2000.000 | 2301.000 |
| U_AB lát chính | USD | 3 | 3 | 135.015 | 0.000 | 135.015 | 135.015 |

Tổng QTY trong lát U_A là 7.375 EA, U_AB là 13.000 EA. Không có một “tổng tiền U_AB = 2135.015” hợp lệ vì EUR và USD không cùng đơn vị. Dòng L04 không đóng góp tiền hay lượng nhưng vẫn góp một khóa dòng và một chứng từ; bỏ nó làm sai độ phủ dù mọi tổng tiền giữ nguyên.

TECH_AB/EUR bao gồm thêm L11/L12/L13/L14 = 200+300+400+500 = 1400 EUR so với lát nghiệp vụ U_AB. Bridge này giải thích chênh lệch bằng đúng khóa và bộ lọc. Không gọi 3400 so với 2000 là lỗi remote table khi hai lần đọc đang hỏi hai phạm vi khác nhau.

## 5. Nghiệm thu cấu trúc bằng giá trị, không chỉ ảnh metadata

### 5.1. Giữ mã chuỗi và khóa ghép

Ở RT-SCHEMA-05, PRODUCT `0010` khác PRODUCT `10`; ITEM `000010` không được đổi thành số 10 rồi định dạng lại thành sáu chữ số để coi là giữ nguyên nguồn. Một thao tác định dạng có thể tạo lại vẻ ngoài nhưng không chứng minh dữ liệu chưa mất hoặc hai mã chưa bị gộp trước đó.

DOCUMENT dài được chọn có chủ ý. Trong JavaScript, đưa nó qua Number có thể làm mất định danh chính xác, nên oracle giữ chuỗi. Cửa remote table phải so **đúng chuỗi** từ nguồn tới object, không kiểm bằng việc nó trông giống trên màn hình. Nếu consumer phía sau cần JSON/CSV/Excel, đó là một đường chuyển kiểu mới cần thử riêng.

Một khóa được đánh dấu trong metadata là lời khai thiết kế cần kiểm bằng dữ liệu. Không chữa hai dòng D001/A100 và D001/B200 bằng cách xóa bớt hoặc dùng DISTINCT trên DOCUMENT. Cần đúng khóa đầy đủ, số lần mỗi khóa xuất hiện và ca NULL trong thành phần khóa. Việc set key không biến dữ liệu trùng thành dữ liệu đúng.

### 5.2. Giữ ba số lẻ ở cửa tiếp nhận

L01 và L02 được chọn sao cho phần lẻ của hai dòng cộng thành 0.500. Nếu cả hai bị cắt về hai số lẻ:

```text
L01: 1000.125 -> 1000.120, delta -0.005 EUR
L02:  250.375 ->  250.370, delta -0.005 EUR
U_A/EUR: 1200.000 -> 1199.990
U_A/USD:   80.005 ->   80.000
```

Không tự nới dung sai thành 0.01 để chấp nhận. Hợp đồng tiếp nhận yêu cầu giữ ba số lẻ, tức delta bằng 0 ở từng khóa. Nếu báo cáo chỉ muốn hiển thị hai số, xử lý ở lớp đã được chủ chỉ tiêu chốt và vẫn giữ giá trị nền để đối chiếu. Thu hẹp scale trước khi công bố có thể ảnh hưởng tổng; không được coi đó là thay đổi thuần giao diện.

[SAP HANA Cloud — TO_DECIMAL](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/to-decimal-function-data-type-conversion) là tham chiếu về chuyển precision/scale. Không dùng CAST hoặc TO_DECIMAL thiếu scale để “sửa” mismatch do adapter. Trước hết ghi giá trị nguồn, metadata hai phía, thao tác chuyển đổi và kết quả thực tế trong sandbox được phép. Cắt chữ số và làm tròn là hai hợp đồng khác nhau.

### 5.3. NULL, chuỗi rỗng và số không

Ba ca của fixture:

- NOTE ở L02 là chuỗi rỗng, NOTE ở L06 là NULL: cả hai được phép, nhưng không được tự gộp nếu hợp đồng muốn giữ khác biệt.
- AMOUNT ở L04 là 0.000: là giá trị biết, không phải thiếu.
- Biến thể riêng AMOUNT L02 = NULL: schema có thể cho phép, nhưng cửa tiền đầy đủ của lát POSTED không đạt.

Với biến thể L02 thiếu tiền, U_A vẫn có 6 dòng/5 chứng từ. EUR có 5 dòng nhưng chỉ 4 amount đã biết, tổng phần biết là `949.625`; đó không phải tổng EUR đã duyệt. Giữ khóa L02, số lượng giá trị thiếu và trạng thái INCOMPLETE; không dùng COALESCE(AMOUNT,0) để biến phần biết thành tổng đầy đủ.

Một preview rỗng cũng không phải “amount bằng 0”. Có thể không có dòng thỏa bộ lọc, sai identity, object bị từ chối hoặc lỗi kết nối. Hồ sơ phải ghi lỗi/tập rỗng/NULL/số 0 tách biệt; không suy nguyên nhân từ một ô trống trên màn hình.

### 5.4. Ngày, kỳ và timestamp

POSTING_DATE có kiểu Date trong hợp đồng. SOURCE_AS_OF là timestamp có offset trong manifest. Khi kiểm ngày 2026-11-01, không tự chuyển nó sang UTC rồi làm lệch ngày nghiệp vụ. Khi tính tuổi nguồn, phải dùng timestamp có timezone, không lấy chữ `23:55` trừ chữ `00:15` như hai giờ cùng ngày.

Trong ca độ mới: từ 2026-11-30T23:55+07:00 tới 2026-12-01T00:15+07:00 là **20 phút**. Đây là kỳ vọng tính toán của fixture, chưa chứng minh data federation mang lại snapshot nhất quán. Lượt thật có thể cần một checkpoint hoặc bộ tham chiếu được chủ nguồn cung cấp để hai lần đọc có thể so cùng mốc.

### 5.5. Tiền tệ là thuộc tính cần giữ, không chỉ cột SUM

Nếu L05 bị gán EUR thay USD, amount `80.005` vẫn không đổi nhưng hợp đồng thất bại. EUR U_A trông tăng thành 1280.005, USD biến mất. Không được coi đây là chênh quy đổi vì fixture không có phép quy đổi nào.

Nếu currency ở một phía khác, bộ so phải ghi sai thuộc tính trước và **không trừ amount EUR với USD**. Khi currency khớp, delta theo khóa mới mang đơn vị hợp lệ; signed delta và abs delta được tổng hợp riêng từng đồng tiền. Hai khoản -0.005 EUR và +0.005 USD không tạo delta 0.

## 6. Kiểm drift cấu trúc trước khi cập nhật định nghĩa

### 6.1. Có metadata mới không có nghĩa được tự nhận tất cả

Nguồn có thể thêm cột, đổi độ dài, thay khóa hoặc đổi ý nghĩa mà vẫn giữ tên cũ. Cần phân biệt:

| Loại thay đổi | Ví dụ độc lập của RT-SCHEMA-05 | Điều phải xem lại |
|---|---|---|
| Thêm cột tùy chọn | SOURCE_NOTE String(40), không thuộc output V1 | Có được phép nhận cột và audience có cần không |
| Thêm thành phần khóa | SUBITEM String(3), tách một item thành hai | Grain/khóa mới, uniqueness, consumer và bản V2 |
| Đổi scale | AMOUNT(17,3) thành AMOUNT(18,4) | Miền giá trị mới, quy tắc giữ/round, contract amount |
| Giảm độ dài | DOCUMENT(20) thành DOCUMENT(10) | Mã dài, khả năng mất khóa và nguồn thay thế được duyệt |
| Bỏ/đổi tên cột | CURRENCY bị bỏ hoặc đổi thành TXN_CURRENCY | Mapping nguồn, views phụ thuộc và hợp đồng đơn vị |
| Đổi nullable | AMOUNT có thể thiếu ở dòng POSTED | Cổng completeness và người xử lý dữ liệu |
| Đổi nghĩa không đổi schema | AMOUNT chuyển từ net sang gross | Hợp đồng chỉ tiêu, không thể chỉ nhìn Validate cấu trúc |
| Đổi nguồn cùng tên | Connection trỏ schema khác nhưng cột giống | Locator/owner/identity/checkpoint và toàn bộ số kiểm |

Đây là phân loại rủi ro của bài, không phải danh sách đầy đủ về mọi thay đổi được hỗ trợ bởi adapter. Khi có thay đổi thật, tra đúng tài liệu connection và loại remote source. Không tự sửa kiểu ở editor để khớp hình thức trong lúc nguồn còn khác hợp đồng.

### 6.2. Validate Remote Tables và Refresh ở editor

Tài liệu [SAP — Acquiring, Preparing, and Modeling Data, mục xử lý thay đổi remote tables](https://help.sap.com/doc/aa5cd4412124489490cb864a6139526c/cloud/en-US/678695d903b546e5947af69e56ed42b8.pdf#page=160) phân biệt kiểm nhiều remote table với tích hợp thay đổi tại Table Editor. Các trạng thái như Changes to Deploy, Runtime Error hoặc Design Time Error là tín hiệu cần xử lý theo trường hợp; Validate không tự là biên bản cập nhật hoàn tất. Phải rà lại thay đổi hiện thời và tác động trước khi triển khai lại.

Trong case, hồ sơ drift có bốn trạng thái do người học quản lý, không phải tên trạng thái SAP:

1. **DETECTED:** có khác biệt nguồn/định nghĩa hoặc khác contract; chưa quyết định nhận.
2. **REVIEWED:** biết cột/khóa/ý nghĩa nào thay đổi, biết consumer nào chịu tác động.
3. **APPROVED_FOR_LAB:** chủ nguồn, chủ dữ liệu và người phụ trách runtime đồng ý một kế hoạch trong sandbox.
4. **VERIFIED_AFTER_CHANGE:** bằng chứng runtime/khóa/giá trị/quyền sau thay đổi phù hợp hợp đồng được chọn.

Không chuyển thẳng DETECTED → VERIFIED vì một status metadata trở lại xanh. Nếu chỉ làm bài trên fixture thì chỉ xác nhận tính toán và thiết kế, chưa điền VERIFIED cho tenant thật.

### 6.3. Ca thêm SUBITEM: tổng cũ đúng nhưng khóa cũ không còn đủ

Biến thể độc lập của L02: nguồn V2 tách `D001/000020` thành SUBITEM 001 = 150.125 EUR và 002 = 100.250 EUR. Tổng vẫn 250.375 EUR. Nếu chỉ dùng khóa V1, hai dòng xuất hiện cùng khóa và bị coi là trùng; nếu dùng SUM/DISTINCT tùy tiện, có thể làm mất ý nghĩa nguồn mới.

Cách xử lý đúng:

- Ghi nguồn đã thay grain; không nói V1 giữ nguyên chỉ vì tổng EUR không đổi.
- Yêu cầu contract V2 quyết định SUBITEM có thuộc khóa không và consumer cần grain nào.
- Nếu có lớp tổng về item V1, nó là phép biến đổi riêng phải được phê duyệt; cần chứng minh tổng và các thuộc tính giữ được, không gọi là remote table thô.
- Giữ lịch sử bộ số trước/sau, danh sách phụ thuộc và điều kiện bàn giao V1/V2.

Một phần mở rộng khóa có thể làm thay số dòng mà không làm thay tiền. Vì thế kiểm số dòng phải đi cùng hợp đồng grain; không ép số dòng cũ khi nguồn đã được duyệt chuyển grain mới, cũng không tự chấp nhận grain mới khi consumer vẫn cam kết item V1.

### 6.4. Ca dữ liệu S2: không có schema drift vẫn phải so lại

Một ca độc lập khác giữ nguyên SCHEMA_V1 nhưng cập nhật dữ liệu:

- L02 từ 250.375 thành 260.375 EUR.
- Bỏ L08 theo một thay đổi nguồn đã được duyệt trong mô phỏng.
- Thêm L17: A100, D013, ITEM 000010, ngày 2026-11-17, POSTED, kỳ 011, PRODUCT P13, AMOUNT 20.005 EUR, QTY 0.125 EA, NOTE mới; các thành phần mặc định như S1.

S2 là **bản thay thế** S1 của cùng hợp đồng, không append hai snapshot:

| Lát | Dòng/chứng từ S2 | EUR S2 | USD S2 | Giải thích chênh EUR |
|---|---|---:|---:|---|
| U_A | 7/6 | 1230.005 | 80.005 | +10.000 và +20.005 |
| U_AB | 11/10 | 2080.005 | 135.015 | +10.000, +20.005 và bỏ -50.000 |

S1 và S2 có cùng số dòng U_AB nhưng khác tập khóa và số tiền. Điều này cho thấy kiểm schema + row count không đủ nghiệm thu dữ liệu. Ngược lại, khi remote đang đọc live, thay đổi đúng nguồn có thể giải thích chênh lệch; phải căn chỉnh checkpoint trước khi quy lỗi cho adapter.

### 6.5. Dependency và trách nhiệm sau drift

[SAP Help — Modifying Objects That Have Dependent Objects](https://help.sap.com/docs/sap_datasphere/c8a54ee704e94e15926551293243fd1d/f315863264db489593c7f54f1f7fd83e.html) mô tả việc kiểm tác động lên đối tượng phụ thuộc khi thay đổi. Trong hồ sơ RT05, mỗi consumer cần được đánh dấu: dùng khóa nào, đọc AMOUNT với scale nào, lấy CURRENCY ở đâu và có giữ bản sao hay không. Lineage bị giới hạn quyền quan sát phải ghi chưa xác nhận, không coi chỗ trống là không có dependency.

Thay tên cột hoặc giảm độ dài không được giải quyết bằng cách deploy lại riêng remote table rồi để báo cáo tự hỏng. Hồ sơ tối thiểu gồm bản V1 đã được chấp nhận, thay đổi dự kiến, người duyệt, cửa dừng, phần dữ liệu/runtime cần kiểm lại và phương án trở lại phù hợp. Khôi phục định nghĩa không tự khôi phục dữ liệu hoặc quyền/bản xuất đã tồn tại.

## 7. Oracle tự chứa cho khóa, giá trị và cấu trúc

Đoạn JavaScript sau không có network, không đọc tệp, không chứa danh tính hoặc địa chỉ thật, không tạo đối tượng và không chạy lệnh SAP. Nó chỉ tính trên fixture tổng hợp; có thể chạy bằng một JavaScript runtime hỗ trợ BigInt. Đơn vị tiền trong tính toán là **một phần nghìn** của từng currency, không phải cent.

Mỗi biến thể bắt đầu lại từ S1 hoặc S2 đã chỉ rõ; không cộng dồn các ca. Oracle từ chối khóa trùng/thiếu, so thuộc tính trước delta và giữ delta riêng từng currency. Việc lọc các mảng expected chỉ là định nghĩa chính sách mô phỏng, không phải bằng chứng cơ chế authorization.

```javascript
"use strict";
const eq=(a,b,label)=>{if(JSON.stringify(a)!==JSON.stringify(b))
  throw new Error(label+": "+JSON.stringify(a)+" != "+JSON.stringify(b));};
const ok=(x,label)=>{if(!x)throw new Error(label);};
const clone=x=>JSON.parse(JSON.stringify(x));
const raw=[
 ["L01","A100","D001","000010","2026-11-01","0010","1000.125","EUR","2.500","hàng thường"],
 ["L02","A100","D001","000020","2026-11-01","10","250.375","EUR","1.000",""],
 ["L03","A100","D002","000010","2026-11-03","0010","-100.500","EUR","-0.250","đảo"],
 ["L04","A100","D003","000010","2026-11-04","P03","0.000","EUR","0.000","số không"],
 ["L05","A100","D004","000010","2026-11-05","P04","80.005","USD","4.000","lẻ ba số"],
 ["L06","A100","9007199254740993","000010","2026-11-06","P99","50.000","EUR","0.125",null],
 ["L07","B200","D001","000010","2026-11-07","0010","700.000","EUR","3.000","công ty khác"],
 ["L08","B200","D005","000010","2026-11-08","P05","-50.000","EUR","-0.500","đảo"],
 ["L09","B200","D006","000010","2026-11-09","P06","40.005","USD","2.000","lẻ ba số"],
 ["L10","B200","D007","000010","2026-11-10","P07","150.000","EUR","1.000","hàng thường"],
 ["L11","A100","D001","000010","2025-11-01","0010","200.000","EUR","1.000","năm trước"],
 ["L12","A100","D009","000010","2026-12-01","P08","300.000","EUR","1.000","kỳ sau"],
 ["L13","A100","D010","000010","2026-11-13","P09","400.000","EUR","1.000","chưa ghi nhận"],
 ["L14","B200","D001","000010","2026-11-14","0010","500.000","EUR","1.000","client khác"],
 ["L15","B200","D011","000010","2026-11-15","P11","15.005","USD","0.125","lẻ ba số"],
 ["L16","C300","D012","000010","2026-11-16","P12","500.000","EUR","1.000","ngoài TECH_AB"]
];
const S1=raw.map(([id,company,document,item,date,product,amount,currency,qty,note])=>({
 id,source:"SYN",client:id==="L14"?"200":"100",ledger:"0L",company,
 year:id==="L11"?"2025":"2026",period:id==="L12"?"012":"011",
 document,item,date,state:id==="L13"?"DRAFT":"POSTED",product,
 amount,currency,qty,uom:"EA",note
}));
const keyFields=["source","client","ledger","company","year","document","item"];
const docFields=keyFields.slice(0,-1);
const tuple=(r,fields)=>JSON.stringify(fields.map(f=>r[f]));
const key=r=>tuple(r,keyFields);
const milli=s=>{
 if(typeof s!=="string"||!/^[-]?\d+\.\d{3}$/.test(s))throw new Error("BAD_DECIMAL");
 const sign=s[0]==="-"?-1n:1n;
 const [i,f]=s.replace(/^-/ ,"").split(".");
 return sign*(BigInt(i)*1000n+BigInt(f));
};
const fmt=n=>{
 const sign=n<0n?"-":"";const a=n<0n?-n:n;
 return sign+(a/1000n)+"."+(a%1000n).toString().padStart(3,"0");
};
const allowed=rows=>rows.filter(r=>["A100","B200"].includes(r.company));
const scoped=(rows,persona="AB")=>allowed(rows).filter(r=>
 r.client==="100"&&r.year==="2026"&&r.period==="011"&&r.state==="POSTED"
 &&(persona==="AB"||r.company==="A100"));
function index(rows){
 const map=new Map();const invalid=[];const duplicates=[];
 for(const r of rows){
  if(keyFields.some(f=>typeof r[f]!=="string"||r[f]==="")){invalid.push(r.id);continue;}
  const k=key(r);if(map.has(k))duplicates.push(k);else map.set(k,r);
 }
 return {map,invalid,duplicates};
}
function controls(rows){
 const idx=index(rows);ok(!idx.invalid.length&&!idx.duplicates.length,"INVALID_KEYS");
 const groups=new Map();
 for(const r of rows){
  const c=r.currency;ok(typeof c==="string"&&c!=="","BAD_CURRENCY");
  if(!groups.has(c))groups.set(c,{rows:0,docs:new Set(),known:0,missing:0,
    net:0n,positive:0n,negative:0n,absolute:0n});
  const g=groups.get(c);g.rows++;g.docs.add(tuple(r,docFields));
  if(r.amount===null){g.missing++;continue;}
  const n=milli(r.amount);g.known++;g.net+=n;
  if(n>0n)g.positive+=n;else g.negative+=n;
  g.absolute+=n<0n?-n:n;
 }
 return [...groups].sort(([a],[b])=>a.localeCompare(b)).map(([currency,g])=>({
  currency,rows:g.rows,docs:g.docs.size,known:g.known,missing:g.missing,
  net:fmt(g.net),positive:fmt(g.positive),negative:fmt(g.negative),absolute:fmt(g.absolute)
 }));
}
const attrs=["period","date","state","product","currency","uom","note"];
function compare(expected,observed){
 const a=index(expected),b=index(observed);
 if(a.invalid.length||a.duplicates.length||b.invalid.length||b.duplicates.length)
  return {pass:false,reason:"INVALID_KEYS"};
 const missing=[],unexpected=[],changed=[],delta=new Map();
 for(const [k,e] of a.map){
  const o=b.map.get(k);if(!o){missing.push(e.id);continue;}
  const different=attrs.filter(f=>e[f]!==o[f]);
  if(e.amount===null||o.amount===null){changed.push([e.id,"MISSING_AMOUNT"]);continue;}
  if(different.length)changed.push([e.id,"ATTR",different]);
  const q=milli(o.qty)-milli(e.qty);if(q!==0n)changed.push([e.id,"QTY"]);
  if(e.currency!==o.currency)continue;
  const d=milli(o.amount)-milli(e.amount);
  if(d!==0n)changed.push([e.id,"AMOUNT"]);
  if(!delta.has(e.currency))delta.set(e.currency,{signed:0n,absolute:0n});
  const g=delta.get(e.currency);g.signed+=d;g.absolute+=d<0n?-d:d;
 }
 for(const [k,o] of b.map)if(!a.map.has(k))unexpected.push(o.id);
 const deltaByCurrency=Object.fromEntries([...delta].sort(([a],[b])=>a.localeCompare(b))
  .map(([c,g])=>[c,{signed:fmt(g.signed),absolute:fmt(g.absolute)}]));
 return {pass:!missing.length&&!unexpected.length&&!changed.length,
  missing,unexpected,changed,deltaByCurrency};
}
const A=scoped(S1,"A"),AB=scoped(S1),TECH=allowed(S1);
eq([S1.length,TECH.length,A.length,AB.length],[16,15,6,11],"row counts");
eq([index(A).map.size,new Set(A.map(r=>tuple(r,docFields))).size],[6,5],"A keys/docs");
eq([index(AB).map.size,new Set(AB.map(r=>tuple(r,docFields))).size],[11,10],"AB keys/docs");
eq(controls(A).map(g=>[g.currency,g.rows,g.docs,g.net,g.absolute]),
 [["EUR",5,4,"1200.000","1401.000"],["USD",1,1,"80.005","80.005"]],"A money");
eq(controls(AB).map(g=>[g.currency,g.rows,g.docs,g.net,g.absolute]),
 [["EUR",8,7,"2000.000","2301.000"],["USD",3,3,"135.015","135.015"]],"AB money");
eq(controls(TECH).map(g=>[g.currency,g.rows,g.docs,g.net,g.positive,g.negative,g.absolute]),
 [["EUR",12,11,"3400.000","3550.500","-150.500","3701.000"],
 ["USD",3,3,"135.015","135.015","0.000","135.015"]],"TECH money");
eq(fmt(A.reduce((s,r)=>s+milli(r.qty),0n)),"7.375","A qty");
eq(fmt(AB.reduce((s,r)=>s+milli(r.qty),0n)),"13.000","AB qty");
ok(compare(TECH,clone(TECH)).pass,"baseline read");
const noZero=A.filter(r=>r.id!=="L04");
eq(compare(A,noZero).missing,["L04"],"missing zero key");
eq(controls(noZero).map(g=>g.net),controls(A).map(g=>g.net),"zero totals unchanged");
const offset=clone(A);offset.find(r=>r.id==="L01").amount="1000.120";
offset.find(r=>r.id==="L02").amount="250.380";
const off=compare(A,offset);ok(!off.pass,"offset must fail");
eq(off.deltaByCurrency.EUR,{signed:"0.000",absolute:"0.010"},"offset delta");
const cross=clone(A);cross.find(r=>r.id==="L01").amount="1000.120";
cross.find(r=>r.id==="L05").amount="80.010";
const cx=compare(A,cross);ok(!cx.pass,"cross-currency fail");
eq(cx.deltaByCurrency.EUR,{signed:"-0.005",absolute:"0.005"},"EUR delta");
eq(cx.deltaByCurrency.USD,{signed:"0.005",absolute:"0.005"},"USD delta");
const truncated=clone(AB).map(r=>({...r,amount:r.amount.slice(0,-1)+"0"}));
eq(controls(truncated).map(g=>g.net),["1999.990","135.000"],"scale loss");
ok(!compare(AB,truncated).pass,"scale must fail");
const duplicate=[...clone(A),clone(A[1])];
eq(compare(A,duplicate).reason,"INVALID_KEYS","replay duplicate");
const missingKey=clone(A);missingKey[0].item=null;
eq(compare(A,missingKey).reason,"INVALID_KEYS","null key");
const missingAmount=clone(A);missingAmount.find(r=>r.id==="L02").amount=null;
eq(controls(missingAmount).find(g=>g.currency==="EUR").net,"949.625","known part");
eq(controls(missingAmount).find(g=>g.currency==="EUR").missing,1,"missing count");
ok(!compare(A,missingAmount).pass,"missing amount fail");
const wrongCurrency=clone(A);wrongCurrency.find(r=>r.id==="L05").currency="EUR";
ok(!compare(A,wrongCurrency).pass,"currency attribute fail");
ok(!("USD" in compare(A,wrongCurrency).deltaByCurrency),"no cross unit subtraction");
const wrongCode=clone(A);wrongCode.find(r=>r.id==="L01").product="10";
ok(!compare(A,wrongCode).pass,"leading zero product fail");
const wrongNote=clone(A);wrongNote.find(r=>r.id==="L06").note="";
ok(!compare(A,wrongNote).pass,"null note is not empty");
const extraScope=[...clone(TECH),clone(S1.find(r=>r.id==="L16"))];
eq(compare(TECH,extraScope).unexpected,["L16"],"extra company");
const page=A.slice(0,3);ok(!compare(A,page).pass,"sample is not whole");
const S2=clone(S1).filter(r=>r.id!=="L08");
S2.find(r=>r.id==="L02").amount="260.375";
S2.push({...clone(S1[0]),id:"L17",document:"D013",item:"000010",date:"2026-11-17",
 product:"P13",amount:"20.005",qty:"0.125",note:"mới"});
eq([scoped(S2,"A").length,scoped(S2).length],[7,11],"S2 rows");
eq(controls(scoped(S2,"A")).map(g=>g.net),["1230.005","80.005"],"A S2");
eq(controls(scoped(S2)).map(g=>g.net),["2080.005","135.015"],"AB S2");
ok(!compare(AB,scoped(S2)).pass,"same count is not same data");
const append=[...clone(TECH),...allowed(S2)];
eq(compare(allowed(S2),append).reason,"INVALID_KEYS","not append snapshots");
const v1=[{name:"DOCUMENT",type:"String",length:20,nullable:false,key:true},
 {name:"AMOUNT",type:"Decimal",precision:17,scale:3,nullable:true,key:false},
 {name:"CURRENCY",type:"String",length:3,nullable:false,key:false}];
function schemaDiff(expected,observed){
 const a=new Map(expected.map(c=>[c.name,c])),b=new Map(observed.map(c=>[c.name,c]));
 const missing=[...a.keys()].filter(n=>!b.has(n));
 const added=[...b.keys()].filter(n=>!a.has(n));
 const changed=[...a.keys()].filter(n=>b.has(n)&&
  ["type","length","precision","scale","nullable","key"].some(p=>a.get(n)[p]!==b.get(n)[p]));
 return {missing,added,changed};
}
const v2=clone(v1);v2.find(c=>c.name==="AMOUNT").scale=4;
eq(schemaDiff(v1,v2),{missing:[],added:[],changed:["AMOUNT"]},"scale drift");
const noCurr=v1.filter(c=>c.name!=="CURRENCY");
eq(schemaDiff(v1,noCurr).missing,["CURRENCY"],"missing currency schema");
const addedKey=[...clone(v1),{name:"SUBITEM",type:"String",length:3,nullable:false,key:true}];
eq(schemaDiff(v1,addedKey).added,["SUBITEM"],"new key field");
const age=(Date.parse("2026-12-01T00:15:00+07:00")-
 Date.parse("2026-11-30T23:55:00+07:00"))/60000;
eq(age,20,"age across date boundary");
console.log("RT-SCHEMA-05: ALL SYNTHETIC CHECKS PASS; SAP runtime NOT_EXECUTED");
```

`schemaDiff` chỉ minh họa so metadata trên ba cột được trích từ hợp đồng, không phải bộ kiểm schema đầy đủ hay API gọi Datasphere. Khi làm hồ sơ thật phải so đủ 16 cột và mọi thuộc tính cần cam kết. `id` giúp báo vị trí sai; khóa so vẫn là bảy thành phần. Không lọc observed theo expected trước phép so, vì làm vậy sẽ xóa dấu vết L16 ngoài quyền.

Một oracle PASS chỉ chứng minh chương trình khớp những kỳ vọng đã viết trên fixture. Nó không xác minh tên field thực, mapping adapter, giới hạn preview, quyền nguồn, trạng thái Data Access hay tính nhất quán snapshot của tenant. Các cửa đó cần bằng chứng khác.

## 8. Sản phẩm mẫu: hồ sơ tiếp nhận đã điền

### 8.1. Bốn quyết định thiết kế

| Quyết định | Lý do của RT-SCHEMA-05 | Bằng chứng cụ thể |
|---|---|---|
| Nhập đúng SQL view đã được duyệt, không bảng nội bộ tương tự | Object view có hợp đồng phạm vi và ý nghĩa do chủ nguồn chịu trách nhiệm | DOC_LAB.V_DOC_ITEM_V1, TECH_AB, L01–L15 |
| Giữ raw key, amount ba số lẻ và NOTE nguyên trạng ở cửa tiếp nhận | Remote table là bằng chứng nguồn cho các lớp sau, chưa phải lớp làm đẹp | DOCUMENT dài, `0010`/`10`, L02 rỗng/L06 NULL, scale-loss test |
| So toàn object trước, lát nghiệp vụ sau | Tránh gán nhầm chênh bộ lọc cho lỗi mapping hay dữ liệu mất | 15 dòng/3400 EUR → 11 dòng/2000 EUR, USD giữ 135.015 |
| Tách schema, dữ liệu và runtime; chặn tự nhận drift | Schema xanh hoặc row count bằng nhau vẫn có thể sai nguồn, grain hoặc giá trị | S1/S2 cùng 11 dòng U_AB nhưng khác khóa và EUR; SUBITEM là contract mới |

Không có quyết định nào yêu cầu đổi giá trị chứng từ nguồn. Nếu nhận sai scale, sửa đúng mapping/đường dữ liệu được duyệt rồi chạy lại so; không cộng phần chênh vào một dòng điều chỉnh giả để tổng khớp.

### 8.2. Phiếu kết luận mẫu

```text
CASE: RT-SCHEMA-05 / V1 / S1
PHẠM VI: LAB_DSP / FIN_INBOUND / RT_DOC_ITEM_V1, nguồn view đã duyệt.
BẰNG CHỨNG THIẾT KẾ:
  Grain, khóa bảy thành phần, 16 cột và AMOUNT(17,3) đã mô tả.
  Chế độ kỳ vọng Remote; chưa có observed SAP.
BẰNG CHỨNG TÍNH TOÁN:
  TECH_AB: 15 dòng / 14 chứng từ.
  EUR: 3400.000; USD: 135.015, không trộn đơn vị.
  Lát chính U_AB: 11 dòng / 10 chứng từ, EUR 2000.000 / USD 135.015.
  U_A: 6 dòng / 5 chứng từ, EUR 1200.000 / USD 80.005.
  Các ca thiếu 0, replay, scale, bù trừ, sai currency và S2 đã kiểm trên fixture.
RUNTIME:
  Import/Deploy/Preview/Validate, source identity, schema observed: NOT_EXECUTED.
KẾT LUẬN:
  Gói chuẩn bị đủ để tổ chức lượt sandbox có phê duyệt.
  Chưa kết luận remote table thật đã được tạo, mapping đúng hoặc được nghiệm thu.
ĐIỀU KIỆN TIẾP:
  Người phụ trách cung cấp đúng locator/identity/checkpoint và observed được phép.
  So schema đầy đủ, khóa và giá trị; giữ ngoại lệ bên cạnh kết luận.
```

### 8.3. Các nhánh ngoại lệ

**Không thấy object đã duyệt:** giữ BLOCKED của hồ sơ, chuyển owner connection/nguồn xác nhận. Không tìm bảng cùng tên hoặc đổi credential. Danh sách object rỗng có thể liên quan quyền hoặc feature; không đủ căn cứ kết luận object không tồn tại.

**Có dữ liệu ngoài A100/B200:** dừng đọc thêm, không phân phối kết quả. Giữ mã ca/định danh lượt và bằng chứng tối thiểu theo chính sách; chuyển đúng chủ dữ liệu và quản trị truy cập. Không mở rộng phạm vi thử để xem còn lộ gì.

**Metadata đúng, AMOUNT mất chữ số:** giữ fail ở cửa giá trị; ghi cặp nguồn/observed và vị trí chuyển kiểu. Không đánh dấu mapping đạt chỉ vì p/s trong editor trông đúng. Nếu chưa có observed nguồn cùng mốc, giữ chưa xác minh thay vì quy lỗi adapter.

**Chỉ nhận được dữ liệu tổng hợp:** chưa đủ nghiệm thu mức dòng của RT-SCHEMA-05. Hoặc bổ sung bằng chứng chi tiết được phép, hoặc chủ hợp đồng hạ mức cam kết một cách tường minh. Không dựng một danh sách chứng từ từ vài tổng nhóm.

### 8.4. Điều kiện nghiệm thu của sản phẩm mẫu

Các điều kiện Given–When–Then dưới đây áp dụng độc lập cho fixture; chúng xác định rõ vì sao phiếu kết luận được chấp nhận ở mức thiết kế/tính toán nhưng chưa phải biên bản nghiệm thu tenant.

| Given — dữ kiện đã chốt | When — việc kiểm | Then — đầu ra phải ghi |
|---|---|---|
| V1/S1, schema 16 cột, TECH_AB chỉ A100/B200 | So đủ khóa và từng giá trị của L01–L15 | Khớp 15 dòng/14 chứng từ; EUR 3400.000 và USD 135.015 riêng; SAP runtime vẫn NOT_EXECUTED nếu chưa thực hiện |
| U_AB giữ đủ khóa nhưng amount bị cắt về hai số lẻ | So giá trị ba số lẻ và tổng riêng currency | FAIL bảo toàn giá trị; EUR 1999.990, USD 135.000; giữ cặp nguồn/observed, không điều chỉnh giả cho khớp tổng |
| U_A mất riêng L04 có amount và quantity bằng 0 | So khóa trước khi đọc tổng | FAIL thiếu khóa L04, chỉ còn 5 dòng/4 chứng từ dù net không đổi; không cấp nghiệm thu toàn tập |
| Nguồn thêm SUBITEM và tách riêng L02 thành hai dòng | So grain/khóa V1 và tác động consumer | Dừng bàn giao V1 vì khóa cũ lặp; giữ tổng 250.375 EUR làm bằng chứng, yêu cầu contract V2 và kế hoạch được duyệt trước thay đổi |

## 9. Ma trận nghiệm thu có thể tái lập

Mỗi hàng là một ca riêng. Cột kết quả bên dưới là kỳ vọng fixture, không phải trạng thái SAP đã chạy. Với lượt thật, thêm observed, RUN_ID, metadata/identity/checkpoint và người rà soát; không điền PASS trước.

| Mã | Đầu vào/thay đổi độc lập | Kiểm tra quyết định | Kỳ vọng và hành động |
|---|---|---|---|
| RT01 | V1/S1, TECH_AB | Locator, schema 16 cột, toàn bộ khóa/value | 15 dòng/14 chứng từ, EUR 3400.000, USD 135.015; runtime còn chờ |
| RT02 | Lát U_AB chính | Bộ lọc nghiệp vụ, khóa và currency | 11/10, EUR 2000.000, USD 135.015 |
| RT03 | Lát U_A chính | Phạm vi và độ phủ | L01–L06, 6/5, không có B200/C300 |
| RT04 | Mất L04 | So tập khóa trước tổng | FAIL thiếu dòng 0 dù net khớp |
| RT05 | L01 -0.005, L02 +0.005 EUR | Delta từng khóa, signed/absolute | FAIL; EUR signed 0.000, absolute 0.010 |
| RT06 | L01 -0.005 EUR, L05 +0.005 USD | Delta riêng currency | FAIL; không bù EUR với USD |
| RT07 | AMOUNT cắt về hai số lẻ | Metadata/value và hợp đồng p/s | FAIL; U_AB EUR 1999.990, USD 135.000 |
| RT08 | Thêm bản sao L02 | Tần suất khóa đầy đủ | FAIL INVALID_KEYS; không SUM DISTINCT |
| RT09 | ITEM L01 = NULL | Thành phần khóa | FAIL trước khi join/so amount |
| RT10 | AMOUNT L02 = NULL | Số known/missing, giá trị từng khóa | FAIL completeness; phần biết EUR U_A 949.625 |
| RT11 | PRODUCT L01 thành `10` | Thuộc tính mã nguyên chuỗi | FAIL dù tiền không đổi |
| RT12 | NOTE L06 NULL thành rỗng | Thuộc tính nullable theo contract | FAIL bảo toàn nội dung; không gọi là lỗi amount |
| RT13 | L05 đổi USD thành EUR | Currency trước delta | FAIL thuộc tính; không trừ khác đơn vị |
| RT14 | TECH_AB có thêm L16/C300 | Tập unexpected, chính sách nguồn | FAIL phạm vi, dừng đọc thêm |
| RT15 | Chỉ preview ba dòng đầu U_A | Độ phủ và giới hạn mẫu | Chưa đạt mức toàn tập; không suy row count toàn object |
| RT16 | Nguồn S2, schema vẫn V1 | Checkpoint và tập khóa/amount | U_A 7/6, EUR 1230.005; U_AB 11/10, EUR 2080.005 |
| RT17 | Append S1 và S2 | Khóa/checkpoint | FAIL; snapshot thay thế không nối cộng dồn |
| RT18 | AMOUNT scale 4 hoặc thêm SUBITEM key | SchemaDiff và contract V2 | Phát hiện drift, chưa tự chấp nhận/triển khai lại |
| RT19 | CURRENCY biến mất | Schema bắt buộc và consumer | Dừng bàn giao amount không còn đơn vị |
| RT20 | Mốc 23:55 hôm trước → 00:15 hôm sau | Thời gian có timezone | Tuổi nguồn 20 phút, không dùng giờ Preview thay nguồn |

Các ca dữ liệu không chứng minh adapter thật đã có hoặc không có lỗi đó. Chúng chứng minh gói kiểm phải đủ sức phát hiện loại sai lệch mà hợp đồng muốn chặn. Lượt runtime cần được chốt riêng theo đúng phiên bản và phạm vi.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc điều bị bỏ sót | Hệ quả | Cách xử lý có căn cứ |
|---|---|---|---|
| Thấy tên đúng rồi import | Chỉ so Business Name, không source path/type | Có thể đọc object khác schema hoặc khác nghĩa | So locator nguồn và contract trước xác nhận |
| Nhập cả schema cho tiện | Không tối thiểu hóa object và phạm vi | Tăng dữ liệu/định nghĩa ngoài nhiệm vụ, khó quản trị | Chọn đúng object đã duyệt; phần khác để ngoài gói |
| Gọi Import là đã nạp dữ liệu | Nhầm repository/runtime với replica | Báo sai về bản sao và freshness | Ghi Data Access riêng và giữ NOT_EXECUTED khi chưa có observed |
| Sửa AMOUNT thành Decimal(17,2) cho giống báo cáo | Nhầm hiển thị với hợp đồng tiếp nhận | L01/L02 mất giá trị, tổng EUR lệch | Giữ nguồn ba số lẻ, chỉ định dạng ở lớp được duyệt |
| Đánh dấu DOCUMENT là số | Dựa vào hình dạng mã | Mất 0 đầu hoặc sai mã dài | Giữ chuỗi, so từng ký tự và khóa đầy đủ |
| Dùng DOCUMENT làm khóa duy nhất | Quên công ty/client/năm/item | Gộp giao dịch hợp lệ, báo trùng giả | Viết grain, kiểm bảy thành phần và khóa chứng từ riêng |
| Bù NULL amount bằng 0 | Muốn phép cộng luôn có số | Tổng phần biết bị gọi là tổng đủ | Giữ missing count và chặn công bố khi thiếu bắt buộc |
| Chỉ so net | Không nhìn khóa, số lần và delta theo dòng | Mất dòng 0 hoặc bù trừ vẫn qua | So hai chiều, frequency, thuộc tính, signed/abs theo currency |
| Lọc observed về A100 trước khi kiểm | Dùng expected làm bộ lọc làm sạch | Dòng ngoài quyền biến mất khỏi bằng chứng | Kiểm unexpected trên toàn observed được phép của ca |
| Validate xanh là nghiệm thu | Nhầm schema/runtime/value | Thay nghĩa hoặc dữ liệu sai không bị phát hiện | Tách cửa schema, identity, checkpoint và so dữ liệu |
| Nhận mọi cột mới | Coi compatible về kỹ thuật là approved về dữ liệu | Thêm dữ liệu ngoài audience hoặc phá contract | Rà nhu cầu/owner/consumer và quyết định version |
| Deploy lại ngay khi lỗi | Không xem dependency/trạng thái từng phần | Consumer hoặc replica chịu tác động không được kiểm | Lập kế hoạch có duyệt, ghi trạng thái và kiểm sau thay đổi |
| Đổi sang tài khoản rộng hơn để đủ dòng | Trộn chênh quyền với lỗi dữ liệu | Kết quả không còn đại diện viewer/nguồn cần thử | Căn chỉnh identity hợp lệ, không mở quyền để làm số khớp |
| So S1 với nguồn live đã S2 | Thiếu checkpoint độc lập | Quy nhầm cập nhật đúng thành lỗi adapter | Chốt cùng mốc hoặc tạo oracle S2 rồi thử lại |

## Bài thực hành

Các bài dùng lại S1, schema và các biến thể độc lập đã công bố. Trước khi mở lời giải, ghi tập khóa, đơn vị tiền và mức kết luận của mình. Không cần tài khoản SAP hay tệp thật.

### Bài 1 — Lập phiếu trước Import and Deploy

Đề xuất đúng tám thông tin phải có trước khi xác nhận import RT_DOC_ITEM_V1. Một đồng nghiệp chỉ gửi ảnh tên “Document Items” trong nguồn và đề nghị chọn tất cả object có cùng tiền tố. Nêu quyết định và phần cần xác nhận, không tự tìm nguồn thay thế.

### Bài 2 — Đếm đúng toàn object và lát chính

Từ S1, tính số dòng/chứng từ của TECH_AB, U_AB lát chính và U_A. Giải thích chênh EUR 3400.000 so với 2000.000 bằng các dòng cụ thể. Vì sao không dùng số dòng preview để kết luận một trong hai phía mất dữ liệu?

### Bài 3 — Scale đẹp nhưng amount đã đổi

Observed của U_AB giữ đủ khóa/currency, nhưng AMOUNT bị cắt một chữ số lẻ theo cách trong oracle. Tính tổng EUR/USD, mô tả lỗi ở cấp dòng và quyết định. Có được chấp nhận vì báo cáo cuối chỉ hiện hai số lẻ không?

### Bài 4 — Tổng khớp nhưng khóa hoặc giá trị sai

Ca A bỏ riêng L04 khỏi U_A. Ca B giữ đủ dòng nhưng L01 = 1000.120 và L02 = 250.380 EUR. Với mỗi ca, nêu phép kiểm bắt được lỗi và kết luận. Không cộng dồn hai ca.

### Bài 5 — Nullable, mã và đơn vị

Ba ca độc lập: AMOUNT L02 = NULL; PRODUCT L01 = `10`; CURRENCY L05 = EUR. Cửa nào thất bại, cần giữ bằng chứng gì, và điều gì tuyệt đối không nên sửa để ép PASS? NOTE L06 = NULL có làm bản gốc thất bại không?

### Bài 6 — Nguồn đổi schema hoặc đổi snapshot

Ca A thêm SUBITEM key tách L02 thành 150.125/100.250 EUR. Ca B giữ schema V1 nhưng dữ liệu chuyển S2. Nêu vì sao tổng/row count có thể đánh lừa; đề xuất hồ sơ cần có trước khi nhận thay đổi. Tính số tiền S2 của U_A và U_AB theo từng currency.

### Bài 7 — Viết kết luận có giới hạn

Bạn đã kiểm oracle và phiếu schema, chưa có tenant hoặc bằng chứng source identity. Viết một kết luận ba đến năm câu phân biệt phần đã làm với phần chưa thực hiện, nêu điều kiện tiếp. Nếu lượt thật nhìn thấy C300 trong TECH_AB, điều gì cần xảy ra trước mọi điều tra thêm?

### Lời giải để tự đối chiếu

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1.** Một bộ tám mục phù hợp: mã/version hợp đồng; tenant/Space ID; locator/type nguồn; connection/type/feature; alias danh tính và phạm vi nguồn được duyệt; technical/business name dự kiến; schema/grain/khóa; owner cùng checkpoint và kế hoạch nghiệm thu. Có thể tách mục theo cách khác nếu vẫn bao phủ đủ. Ảnh Business Name và tiền tố không định danh object; giữ BLOCKED trước import, yêu cầu chủ nguồn xác nhận đúng path/type và đối tượng được duyệt. Không chọn cả schema hoặc object gần giống.

**Bài 2.** TECH_AB có L01–L15, 15 dòng/14 chứng từ; U_AB có L01–L10/L15, 11/10; U_A có L01–L06, 6/5. EUR chênh 1400 là L11=200, L12=300, L13=400, L14=500 thuộc năm/kỳ/trạng thái/client khác lát chính. USD không đổi 135.015. Preview chỉ là một quan sát có điều kiện/giới hạn; cần manifest và tập khóa đúng hợp đồng trước khi quy lỗi mất dữ liệu.

**Bài 3.** EUR còn 1999.990, USD còn 135.000. L01/L02 mỗi dòng mất 0.005 EUR; L05/L09/L15 mỗi dòng mất 0.005 USD. Đây là thay giá trị tại cửa tiếp nhận, không thuần formatting; contract yêu cầu delta 0 tới ba số lẻ nên FAIL. Báo cáo cuối hai số lẻ không cấp phép thay dữ liệu nguồn. Giữ metadata và cặp giá trị hai phía, sửa đúng đường mapping được duyệt rồi thử lại.

**Bài 4.** Ca A còn 5 dòng/4 chứng từ, net vẫn EUR 1200.000/USD 80.005; so tập khóa phát hiện thiếu L04. Ca B giữ 6/5 và các net đúng nhưng L01/L02 lệch -0.005/+0.005 EUR, signed delta = 0.000, abs delta = 0.010; so từng khóa bác bỏ kết luận chi tiết. Cả hai FAIL theo tiêu chí khác nhau, không dùng net khớp để nghiệm thu.

**Bài 5.** AMOUNT L02 NULL thất bại tính đầy đủ: giữ 6/5, EUR 5 dòng/4 amount biết/1 thiếu và phần biết 949.625. PRODUCT mất 0 đầu là sai thuộc tính, dù tiền đúng. L05 đổi currency là sai đơn vị, không được trừ amount EUR với USD hoặc gọi đó là đổi tiền hợp lệ. Không bù NULL thành 0, đổi mã theo nhãn, bỏ dòng hoặc nới dung sai. NOTE L06 NULL được schema và contract cho phép; bản gốc không thất bại vì NOTE này.

**Bài 6.** SUBITEM làm grain mới: tổng L02 không đổi nhưng khóa V1 lặp hai lần; cần contract V2/grain/key, consumer impact và kế hoạch có duyệt. Không khử trùng hoặc gom tùy tiện. S2 là dữ liệu mới cùng schema: U_A có 7/6, EUR 1230.005/USD 80.005; U_AB có 11/10, EUR 2080.005/USD 135.015. U_AB vẫn 11 dòng nhưng L08 mất/L17 thêm/L02 đổi; phải so checkpoint, tập khóa và value. Không append S1+S2 hay tự cập nhật nhãn của kết quả cũ.

**Bài 7.** Ví dụ: “Gói RT-SCHEMA-05/V1 đã mô tả schema và kiểm tính toán S1 cùng các ca lỗi trên dữ liệu tổng hợp. Chưa chạy Import/Deploy/Preview/Validate và chưa xác minh identity hoặc mapping trong tenant SAP. Gói sẵn sàng để đề nghị lượt sandbox trong phạm vi đã duyệt, chưa phải nghiệm thu remote table. Cần locator/identity/checkpoint và observed schema/value hợp lệ để hoàn tất các cửa còn lại.” Nếu xuất hiện C300 ngoài phạm vi thì dừng đọc thêm và phân phối; giữ bằng chứng tối thiểu, báo đúng đầu mối chủ dữ liệu/quản trị truy cập, không thử tài khoản hoặc đường khác để điều tra rộng.

</details>

## Câu hỏi tự kiểm tra

1. Import and Deploy thành công chứng minh điều gì, và chưa chứng minh điều gì về bản sao dữ liệu?
2. Vì sao technical name của remote table không đủ xác định source object?
3. Metadata AMOUNT đúng p/s có đủ nghiệm thu giá trị đọc được không?
4. Vì sao nullable của schema khác với completeness của bộ số nghiệp vụ?
5. Vì sao không thêm currency vào khóa chỉ để làm biến mất một lỗi đổi đơn vị?
6. Validate cấu trúc có phát hiện việc AMOUNT đổi từ net sang gross nhưng cùng kiểu không?
7. Khi chỉ có tổng nhóm, có được ghi đã so từng chứng từ trong remote table không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Nó cung cấp bằng chứng về tạo/triển khai object trong phạm vi và trạng thái cụ thể. Phải xem Data Access riêng; mặc định remote table không đồng nghĩa đã có replica hoặc dữ liệu vừa nạp.
2. Cần cả tenant/space/type/name phía Datasphere và connection/source path/type/version phía nguồn. Hai object giống tên có thể đọc hợp đồng khác.
3. Chưa. Cần so giá trị các ca phần lẻ, dấu, mã dài và biên được phép; lớp chuyển kiểu/consumer có thể làm đổi giá trị dù metadata nhìn hợp lý.
4. Nullable mô tả khả năng biểu diễn; nghiệp vụ có thể yêu cầu AMOUNT của mọi dòng POSTED phải biết trước công bố. NOTE thiếu có thể hợp lệ trong cùng schema.
5. Currency là thuộc tính cần giữ của cùng dòng theo contract. Thêm nó vào khóa sau khi thấy sai khiến một dòng đổi đơn vị bị coi thành khóa khác, không còn đối chiếu đúng mục tiêu ban đầu.
6. Không được dựa vào nó cho thay đổi nghĩa. Cần contract, owner và đối chiếu dữ kiện/chứng từ độc lập; schema giống không bảo đảm semantics giống.
7. Không. Chỉ kết luận ở grain nhóm có bằng chứng; muốn mức dòng phải có lớp chi tiết được phép hoặc điều chỉnh cam kết với chủ hợp đồng.

</details>

## Checklist nghiệm thu trước bàn giao

- [ ] Đúng tenant/space/connection/source path/type, không chỉ Business Name.
- [ ] Feature Remote Tables và điều kiện loại nguồn/adapter được tra theo phiên bản hiện dùng.
- [ ] Hành động import/deploy nằm trong phạm vi được duyệt; phần runtime chưa làm ghi NOT_EXECUTED.
- [ ] Grain, khóa bảy thành phần và khóa chứng từ được xác định trước khi đọc số.
- [ ] Đã so đủ 16 cột: miền kiểu/độ dài/p/s/nullable/key và mapping observed.
- [ ] DOCUMENT dài, ITEM/FISCAL_PERIOD có 0 đầu và PRODUCT `0010`/`10` giữ nguyên chuỗi.
- [ ] AMOUNT ba số lẻ, dấu âm, dòng 0, NOTE NULL/rỗng được đối chiếu đúng hợp đồng.
- [ ] TECH_AB giữ đúng L01–L15; unexpected C300 bị chặn, không lọc sạch khỏi bằng chứng.
- [ ] Toàn object và lát nghiệp vụ có bridge riêng; EUR 3400.000 so với 2000.000 được giải thích.
- [ ] Đã kiểm thiếu/thừa/trùng khóa, từng thuộc tính/value và delta riêng mỗi currency.
- [ ] Cửa completeness giữ số known/missing, không biến tổng phần biết thành tổng được duyệt.
- [ ] Data Access, checkpoint/mốc nguồn, identity và giới hạn preview có bằng chứng riêng.
- [ ] Drift có owner, tác động consumer, contract version và kế hoạch thử lại, không tự nhận tất cả cột mới.
- [ ] Gói bằng chứng tối thiểu, đúng audience, không chứa secret hay dữ liệu thật ngoài phạm vi.

## Tổng kết

Một kết luận tốt không phải “remote table đã có dữ liệu”. Nó phải nói **đúng object nào, schema nào, nguồn/mốc nào, danh tính nào, tập khóa và số đo nào đã được kiểm, cùng ngoại lệ và phần chưa biết**. Khi nền tiếp nhận này rõ ràng, các lớp phân tích phía sau có điểm tựa để truy chứng từ thay vì chỉ so các ô tổng.

## Tài liệu tham khảo

Nguồn dưới đây là tài liệu SAP chính thức. Phần tương tác SAP Help có nơi không trả văn bản trực tiếp; các mệnh đề tương ứng được đối chiếu qua chỉ mục chính thức, còn SAP Learning và các bản SAP-docs liên kết đã được đọc trực tiếp. RT-SCHEMA-05, nguồn DOC_LAB, schema, số tiền, thời điểm và các tiêu chí trong bài là tình huống học tập tự xây dựng, không phải object hoặc kết quả tenant do SAP chứng nhận.

1. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): khái niệm federation/replication, import và kiểm thay đổi remote table.
2. [SAP-docs — Import Remote Tables](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/import-remote-tables-fd04efb.md): trình tự wizard và Import and Deploy cho connection hỗ trợ.
3. [SAP-docs — Review and Edit Imported Table Properties](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/review-and-edit-imported-table-properties-75cea7b.md): định danh, Remote, Columns và phân biệt trạng thái.
4. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US): tra feature theo loại connection, không gộp remote tables với flows/model import.
5. [SAP Help — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html): quan sát đầu ra và giới hạn bằng chứng preview.
6. [SAP — Acquiring, Preparing, and Modeling Data with SAP Datasphere, mục xử lý thay đổi remote tables](https://help.sap.com/doc/aa5cd4412124489490cb864a6139526c/cloud/en-US/678695d903b546e5947af69e56ed42b8.pdf#page=160): phân biệt Refresh trong editor và Validate Remote Tables; chọn tài liệu đúng phiên bản.
7. [SAP Help — Modifying Objects That Have Dependent Objects](https://help.sap.com/docs/sap_datasphere/c8a54ee704e94e15926551293243fd1d/f315863264db489593c7f54f1f7fd83e.html): thay đổi định nghĩa và tác động lên đối tượng phụ thuộc.
8. [SAP HANA Cloud — Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC): precision/scale và các nhóm kiểu số; đây là HANA Database, không phải Data Lake/ASE/SQL Anywhere.
9. [SAP HANA Cloud — TO_DECIMAL](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/to-decimal-function-data-type-conversion): chuyển kiểu số và scale; không coi việc chuyển kiểu là bằng chứng giữ nguyên giá trị.
10. [SAP Help — Monitoring Remote Tables](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/4dd95d7bff1f48b399c8b55dbdd34b9e.html): đọc chế độ và bằng chứng vận hành của remote table/replica; không thay kiểm chứng từ.
