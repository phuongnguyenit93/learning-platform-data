# Nạp dữ liệu vào local table theo khóa đã chốt

> **Trọng tâm bài học:** Duy trì một local table biểu diễn đúng trạng thái hiện hành của dòng chứng từ bằng khóa đầy đủ, ngữ nghĩa ghi và xử lý xóa đã chốt. **Nguyên tắc cốt lõi:** Một lượt nạp chỉ đạt hợp đồng khi tập khóa, phiên bản, thuộc tính và số tiền theo từng currency cùng khớp checkpoint; thông báo thành công hoặc tổng tiền khớp riêng lẻ không đủ.

## Mục tiêu học tập

- **Thiết kế** khóa bảy thành phần của fixture và dùng cặp dòng phản ví dụ để bác bỏ khóa thiếu SOURCE hoặc COMPANY.
- **Phân biệt** current-state với lịch sử, append với upsert và after-image với biến động tiền để dự đoán đúng trạng thái đích.
- **Tính toán** bridge S0 → S1 theo USD/EUR, giải thích xóa dòng âm, dòng bằng 0 và số dòng không đổi dù nội dung đổi.
- **Kiểm chứng** update, insert, delete và replay bằng tập khóa hai chiều, thuộc tính và signed/absolute delta từng khóa.
- **Xử lý** stale update, hồi sinh sau delete, EVENT_ID xung đột và lỗi một phần bằng điều kiện chặn công bố, không sửa số hoặc nhảy checkpoint.
- **Lập** hồ sơ nghiệm thu tách kết quả fixture khỏi bằng chứng runtime SAP và quyền consumer cần xác nhận riêng.

Một lượt nạp thành công có thể làm báo cáo sai ngay cả khi không dòng nào báo lỗi chuyển kiểu. Nếu khóa đích thiếu hệ thống nguồn, hai chứng từ hợp lệ có thể ghi đè nhau. Nếu đích dùng để biểu diễn trạng thái hiện hành nhưng mỗi lần chạy lại đều nối thêm snapshot, số tiền có thể tăng gấp đôi. Nếu chỉ cập nhật và thêm mới, một dòng đã xóa tại nguồn có thể vẫn nằm trong tổng báo cáo.

Bài học này thuộc phần **Kết nối Datasphere** của SAP Data Analytics. Mục tiêu là nối quyết định về khóa, kiểu nạp và trạng thái dữ liệu với bằng chứng đối chiếu từ chứng từ, không chỉ hoàn thành một wizard. Bộ số bên dưới là dữ liệu tổng hợp tự xây dựng; không phải tên bảng, khóa hay chính sách kế toán chuẩn của một hệ thống SAP.

> **Phạm vi:** Chỉ thiết kế lượt nạp và tính kết quả kỳ vọng bằng dữ liệu giả lập. Chương trình tham chiếu chỉ thao tác mảng và Map trong bộ nhớ, không có kết nối mạng hay câu lệnh ghi database. Không tạo local table, chạy flow, đổi quyền, xóa dữ liệu hoặc kiểm thử trên SAP thật trong bài này. Khi triển khai ở sandbox được phép, người có trách nhiệm phải xác nhận lại nguồn, phiên bản, kiểu space, đối tượng và hành vi ghi thực tế.

## 1. Chốt trạng thái muốn lưu trước khi chọn kiểu nạp

### 1.1. Bảng hiện hành và bảng lịch sử là hai hợp đồng khác nhau

Một local table có thể được dùng làm nơi lưu trạng thái mới nhất của mỗi dòng chứng từ hoặc làm kho snapshot/lịch sử. Hai mục đích ấy không dùng cùng khóa và cũng không được cộng tiền như nhau.

| Câu hỏi | Bảng trạng thái hiện hành trong bài | Bảng lịch sử giả định khác |
|---|---|---|
| Một dòng có nghĩa gì? | Một khóa dòng chứng từ đang còn hiệu lực tại checkpoint đã chấp nhận | Một ảnh chụp hoặc một sự kiện của khóa dòng tại một mốc |
| Khóa cần phân biệt | Khóa nghiệp vụ đầy đủ K | K cùng snapshot; hoặc event identity theo hợp đồng sự kiện |
| Chạy lại cùng nội dung | Không tạo thêm dòng hiện hành | Không nhân bản cùng snapshot/event đã ghi nhận |
| Dòng đã bị xóa tại nguồn | Không còn trong tập active của đích sau khi thay đổi được xử lý đúng | Có thể còn bằng chứng lịch sử nhưng không được tính như active |
| Báo cáo cộng NET thế nào? | Theo active set, cùng checkpoint và currency | Chọn rõ snapshot hoặc dựng trạng thái đúng trước khi cộng |
| BATCH_ID có nên nằm trong khóa? | Không, nếu batch chỉ là metadata vận hành | Có thể là một phần định danh snapshot, nhưng phải có quy tắc chống trùng lượt |

Trong case `LOAD-07`, sản phẩm cần là **current-state table**. Các batch ID được ghi trong hồ sơ tải, không biến một giao dịch thành giao dịch mới. Lịch sử sự kiện học tập được giữ riêng trong oracle để chứng minh cách xử lý; nó không được đưa thẳng vào báo cáo doanh thu.

[SAP Learning — Working with Local Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-local-tables_fdc83e9d-e026-4401-afff-d6136b6a5d17) mô tả local table là đối tượng lưu dữ liệu, có thể xác định một hoặc nhiều cột khóa và kiểu cột. Vì vậy, trước khi cấu hình phải ghi rõ định danh đích, các cột khóa và ý nghĩa của dữ liệu được lưu. Tên đối tượng có chữ `CURRENT` không tự làm cho nội dung trở thành trạng thái hiện hành.

### 1.2. Ba quyết định không được gộp thành một

1. **Phạm vi lấy dữ liệu:** nguồn nào, client/ledger/công ty/kỳ nào, trạng thái gì và danh tính nào được phép lấy.
2. **Cách tạo trạng thái đích:** thay toàn bộ một tập đầy đủ, thêm mới bất biến, upsert theo khóa hay xử lý luồng thay đổi có delete.
3. **Cách công bố:** checkpoint nào đã được đối chiếu, ai được thấy dòng nào và ngoại lệ nào còn mở.

Một batch chỉ có kỳ 011 không đủ làm căn cứ xóa toàn bộ một bảng đang chứa cả năm. Một tài khoản ingestion được phép lấy A100/B200 không chứng minh mọi người xem đều được đọc cả hai công ty. Một job đã kết thúc chưa đồng nghĩa checkpoint đó đã qua kiểm dữ liệu.

Hồ sơ tối thiểu cần viết trước lượt thử gồm `TARGET_ID`, `CONTRACT_VERSION`, khóa K, tập nguồn đầy đủ hay chỉ thay đổi, ngữ nghĩa amount, kiểu ghi đã chọn, checkpoint trước–sau và điều kiện chấp nhận. Đừng để lựa chọn mặc định của giao diện quyết định thay cho các mục này.

### 1.3. Sơ đồ các cửa kiểm của LOAD-07

```mermaid
flowchart TD
    A["Chốt current-state, scope P1 và khóa K"] --> B["Kiểm mapping, uniqueness và baseline S0"]
    B --> C{"Đủ hợp đồng và khả năng nạp được xác nhận?"}
    C -->|Không| X["BLOCKED: giữ mốc đã chấp nhận, ghi thiếu bằng chứng"]
    C -->|Có| D["Tính initial S0 và E1 có insert, update, delete"]
    D --> E["Đối chiếu S1 theo khóa hai chiều, version và amount"]
    E --> F{"Đúng tập active và từng currency?"}
    F -->|Không| X
    F -->|Có| G["Kiểm replay, stale update và chống hồi sinh"]
    G --> H{"Các ca biên đạt hợp đồng oracle?"}
    H -->|Không| X
    H -->|Có| I["Lập hồ sơ expected và tách phần runtime, consumer chưa chạy"]
```

Sơ đồ là thứ tự ra quyết định, không phải cấu hình flow hay cam kết transaction SAP. Với bài học này, phép tính tại D–H chỉ chạy trên mảng giả lập; hồ sơ ở I vẫn ghi `SAP_RUNTIME: NOT_EXECUTED`. Khi chưa xác nhận khả năng nguồn–đích ở C, vẫn có thể kiểm phần tính toán độc lập nhưng không coi đó là cho phép nạp thật.

## 2. Phân biệt công cụ và hành vi ghi trong Datasphere

### 2.1. Không dùng từ “merge” cho mọi thao tác

Trong bài, **merge theo khóa** là cách nói khái niệm: giá trị mới thay giá trị cũ của cùng khóa, khóa chưa có được thêm. Nó không phải tên một nút chung của mọi flow. Cũng không đồng nghĩa với tác vụ hợp nhất dữ liệu của local table kiểu file.

| Đường làm việc | Điều cần tra ở tài liệu đúng phiên bản | Không được tự suy ra |
|---|---|---|
| Replication flow | Nguồn/đích, loại nạp hỗ trợ, khóa và cách truyền thay đổi | Mọi connection đều có delete hoặc mọi target có cùng hành vi |
| Transformation flow | Nguồn trong Datasphere, mapping vào local table, load type, Delta Capture và tùy chọn đích | Initial Only luôn xóa sạch bảng hoặc tự xóa khóa vắng mặt |
| Data flow đang có | Write mode của đích, primary key, kiểu nguồn được hỗ trợ | Append, upsert và truncate là ba cách gọi tương đương |
| Nhập CSV thủ công | Đối tượng đích, cách nạp, kiểu cột và giới hạn khi có Delta Capture | Upload một file mới sẽ thực hiện cùng giao thức với CDC |
| Bảng file/object store | Quy trình hiển thị active data và merge riêng của loại lưu trữ | Sao nguyên hướng dẫn cho HANA database space là đủ |

[SAP Help — Use Replication Flows and Transformation Flows to Load and Write Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/34ae0a2ea6e94483b19f632a2843d56d.html?locale=en-US) định hướng dùng replication flow cùng transformation flow cho các thiết kế nạp/ghi mới. Một data flow cũ đang hoạt động vẫn phải được đọc đúng cấu hình thực tế, không đổi tên công cụ trên sơ đồ rồi coi như hành vi đã thay đổi.

### 2.2. Load type không thay hợp đồng khóa

Theo [SAP Learning — Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2), cần phân biệt nạp ban đầu, nạp ban đầu kèm thay đổi và chỉ thay đổi. Khả năng cụ thể phụ thuộc tổ hợp nguồn–đích. Đích chỉ nhận delta phải có baseline đúng và điểm bắt đầu hợp lệ; nếu baseline chưa tồn tại, vài sự kiện mới không thể tái dựng các dòng cũ chưa từng nhận.

Case này chọn HANA database space cho phần đặc tả bảng. Không áp dụng kết quả oracle như chứng nhận hành vi file space. Đơn vị triển khai phải xác nhận load type, source eligibility và đích hỗ trợ cho chính flow được duyệt.

Theo [SAP Learning — Working with Transformation Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-transformation-flows_fa35d108-2f2f-4fcb-b29f-30109e22bd30), transformation flow đọc đối tượng sẵn trong Datasphere, biến đổi và ghi local table. Với Initial and Delta cần đáp ứng điều kiện Delta Capture của nguồn và đích. Tên “Initial” không có nghĩa mọi khóa cũ vắng trong đầu vào sẽ bị xóa; phải đọc riêng tùy chọn và ràng buộc đích.

### 2.3. Upsert không phải đồng bộ xóa từ snapshot

[SAP Help — Create or Add a Target Table to a Transformation Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/0950746ab4444e5ca6a665ee1b0380a1.html?locale=en-US&state=PRODUCTION&version=cloud) phân biệt xóa nội dung trước nạp với cập nhật/thêm theo primary key. Tùy chọn xóa toàn bộ không dùng được cho mọi loại đích, trong đó có ràng buộc với delta capture table. Mapping cột tương thích cũng là một bước cần kiểm.

Suy luận cho `LOAD-07`: nếu đầu vào chỉ đưa các dòng còn tồn tại trong S1, upsert có thể thay L02 và thêm L15 nhưng **sự vắng mặt của L03 không tự là một lệnh xóa**. Muốn đích bằng S1 phải có giao thức delete được hỗ trợ hoặc một cơ chế thay thế tập đầy đủ được phê duyệt. Không thực hiện anti-join rồi xóa trên mẫu phân trang hoặc tập dữ liệu bị hạn quyền.

[SAP Learning — Working with Data Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-flows_a14b2498-37a6-42e9-aba7-cfd778200f02) giúp đọc các kiểu ghi append, truncate, upsert của đường data flow. Bài dùng chúng để giải thích sai khác kết quả, không đề xuất dựng data flow mới chỉ để tránh kiểm điều kiện của replication/transformation flow.

## 3. Khóa đích: đủ phạm vi, ổn định và kiểm được

### 3.1. Khóa K của fixture

Mỗi dòng đích trong `LOAD-07` được nhận diện bởi:

```text
K = (SOURCE, CLIENT, LEDGER, COMPANY, FISCAL_YEAR, DOCUMENT, ITEM)

Khóa chứng từ D = (SOURCE, CLIENT, LEDGER, COMPANY, FISCAL_YEAR, DOCUMENT)

Không thuộc K: LID, BATCH_ID, PERIOD, STATE, CURRENCY, NET, COST, VERSION.
```

Đây là **hợp đồng của fixture**, không phải công bố khóa chuẩn cho mọi bảng/CDS SAP. Một object nguồn khác phải có hợp đồng khóa từ chính object đó. Không đoán khóa từ tên cột quen thuộc.

- L01 và L02 cùng chứng từ nhưng khác ITEM, nên cả hai phải tồn tại.
- L01 và L06 cùng client/ledger/company/year/document/item nhưng khác SOURCE, nên không được ghi đè nhau.
- L01 và L07 khác COMPANY, dù DOCUMENT và ITEM giống nhau.
- L01 và L11 khác FISCAL_YEAR; lọc năm hiện tại không làm khóa thiếu năm trở nên đúng cho một bảng dùng dài hạn.
- L01 và L14 khác CLIENT. Nếu sau này mở rộng phạm vi client, khóa và chính sách phải tiếp tục đúng.

LID chỉ là nhãn dòng để trao đổi trong bài. Nếu lấy LID làm surrogate key mà không có ràng buộc về K, hai bản sao của một giao dịch có thể nhận hai LID khác nhau và vẫn lọt. Một số tự tăng làm bảng không trùng số kỹ thuật, nhưng chưa chứng minh không trùng giao dịch.

### 3.2. Thuộc tính thay đổi không được biến thành khóa mới để giấu lỗi

NET/COST thay đổi là nội dung mới của cùng khóa. Nếu đưa NET vào khóa, L02 từ 250 thành 280 sẽ thành hai giao dịch. Nếu đưa VERSION vào khóa current-state, mọi lần sửa có thể được cộng thêm. Nếu đưa CURRENCY vào khóa chỉ để hai bản currency khác nhau cùng tồn tại, thiết kế đã bỏ qua lỗi đổi đơn vị của cùng dòng.

Trong hợp đồng này, thay đổi currency của một khóa là ngoại lệ cần chủ dữ liệu xử lý; không tự coi đó là giao dịch mới hoặc thực hiện phép quy đổi. PERIOD/STATE vẫn được lưu và so như thuộc tính. Với luồng thực tế, một thay đổi làm dòng rời bộ lọc có thể yêu cầu xóa khỏi lát hiện hành; cơ chế phải được thiết kế và kiểm riêng, không chỉ bỏ after-image ngoài bộ lọc.

Một cột key không được NULL. Chuỗi rỗng cũng không có nghĩa là một client hay một ITEM hợp lệ trong case. Không tự thay NULL thành `UNKNOWN`, trim mã tùy tiện, chuyển ITEM `001` thành số 1 hoặc nối các cột bằng ký tự có thể có trong giá trị mà không escape. Oracle dùng tuple JSON để giữ ranh giới thành phần; đó là kỹ thuật mã hóa khóa của chương trình học tập, không phải thiết kế physical key được triển khai trong SAP.

### 3.3. Chốt schema và mapping riêng với khóa

| Cột | Kiểu đích dự kiến của case | Kiểm trước tải |
|---|---|---|
| SOURCE | Chuỗi tối đa 10 ký tự | ERP_A/ERP_B được chốt; không dùng tên hiển thị để thay ID |
| CLIENT | Chuỗi 3 ký tự | Giữ `100`; không chuyển số rồi bổ sung zero theo cảm tính |
| LEDGER | Chuỗi 2 ký tự | Giữ `0L` |
| COMPANY | Chuỗi 4 ký tự | A100/B200; không gộp theo tên công ty |
| FISCAL_YEAR | Số nguyên | 2026 theo hợp đồng, không suy từ thời điểm nạp |
| DOCUMENT | Chuỗi tối đa 10 ký tự | D100 không duy nhất ngoài đầy đủ phạm vi |
| ITEM | Chuỗi 3 ký tự | Giữ `001`, `002` |
| PERIOD / STATE | Chuỗi 3 / 6 ký tự | `011`, `POSTED`; mapping đúng cột |
| CURRENCY | Chuỗi 3 ký tự | Đi cùng NET/COST, không đổi nhãn thay đổi tiền |
| NET / COST | DECIMAL(18,2) dự kiến | Hai chữ số lẻ, giữ dấu, chặn giá trị thiếu theo case |
| VERSION | Số nguyên dương giả lập | Thứ tự phiên bản của cùng khóa, không phải timestamp flow |
| LID | Nhãn học tập, không phải K | Chỉ hỗ trợ đọc bảng và báo lỗi |

Cần kiểm cận miền số, scale và giá trị sau mapping trước khi công bố. Fixture nhỏ không chứng minh DECIMAL(18,2) đủ cho mọi doanh nghiệp. Các tổng USD/EUR trong bài được tính riêng; không có tổng tiền chung “USD + EUR”.

## 4. Fixture LOAD-07: hai snapshot và một batch thay đổi

### 4.1. Hợp đồng nguồn, đích và danh tính

| Thành phần | Giá trị đã chốt của tình huống |
|---|---|
| Môi trường | LAB_DSP_QA giả lập, không phải tenant thực |
| Đích | FIN_LOAD / LT_DOC_CURRENT, kiểu HANA database space dự kiến |
| Contract | DOC_CURRENT_V1, active current-state, khóa K bảy thành phần |
| Phạm vi P1 | ERP_A/ERP_B; CLIENT 100; LEDGER 0L; A100/B200; FY 2026; kỳ 011; POSTED |
| Ingestion identity | ING_AB giả lập được duyệt đọc và lưu đúng P1 |
| Consumer | VIEW_A chỉ A100; VIEW_AB A100/B200, sau lớp công bố đã được duyệt |
| Checkpoint | S0 lúc 09:00+07:00, S1 lúc 09:20+07:00 cùng ngày học tập |
| Kiểu tiền | NET/COST có dấu theo currency gốc, hai chữ số lẻ, không quy đổi |
| Dung sai | 0 cent ở từng khóa và nhóm; thiếu/thừa/trùng khóa = 0 |
| Chính sách phiên bản | Mỗi khóa có VERSION tăng; ledger chống lặp và giữ dấu xóa trong oracle |
| Ngoài phạm vi | Gán quyền thật, connector setup, mô phỏng tải lớn, chứng minh SLA hoặc cơ chế transaction SAP |

Các hàng ngoài P1 trong bảng thô dùng để kiểm điều kiện chọn. Khi so **đích đã nạp**, không lọc lại observed về P1 rồi mới kiểm, vì việc đó che mất dữ liệu đã lọt vào đích.

### 4.2. Snapshot thô S0

Mọi dòng có LEDGER `0L`. Các số NET/COST hiển thị dưới đây có đơn vị của cột CURRENCY. Giá trị nguyên được hiểu là có `.00`; oracle ghi dạng chuỗi hai chữ số lẻ.

| LID | SOURCE | CLIENT | COMPANY | FY | DOCUMENT | ITEM | PERIOD | STATE | CURRENCY | NET | COST | VERSION |
|---|---|---|---|---:|---|---|---|---|---|---:|---:|---:|
| L01 | ERP_A | 100 | A100 | 2026 | D100 | 001 | 011 | POSTED | USD | 1000 | 600 | 1 |
| L02 | ERP_A | 100 | A100 | 2026 | D100 | 002 | 011 | POSTED | USD | 250 | 150 | 1 |
| L03 | ERP_A | 100 | A100 | 2026 | D101 | 001 | 011 | POSTED | USD | -100 | -60 | 1 |
| L04 | ERP_A | 100 | A100 | 2026 | D102 | 001 | 011 | POSTED | USD | 0 | 0 | 1 |
| L05 | ERP_A | 100 | A100 | 2026 | D103 | 001 | 011 | POSTED | EUR | 300 | 180 | 1 |
| L06 | ERP_B | 100 | A100 | 2026 | D100 | 001 | 011 | POSTED | USD | 400 | 250 | 1 |
| L07 | ERP_A | 100 | B200 | 2026 | D100 | 001 | 011 | POSTED | USD | 500 | 300 | 1 |
| L08 | ERP_A | 100 | B200 | 2026 | D104 | 001 | 011 | POSTED | USD | -50 | -30 | 1 |
| L09 | ERP_A | 100 | B200 | 2026 | D105 | 001 | 011 | POSTED | EUR | 200 | 120 | 1 |
| L10 | ERP_A | 100 | C300 | 2026 | D106 | 001 | 011 | POSTED | USD | 900 | 540 | 1 |
| L11 | ERP_A | 100 | A100 | 2025 | D100 | 001 | 011 | POSTED | USD | 700 | 420 | 1 |
| L12 | ERP_A | 100 | A100 | 2026 | D107 | 001 | 012 | POSTED | USD | 800 | 480 | 1 |
| L13 | ERP_A | 100 | A100 | 2026 | D108 | 001 | 011 | DRAFT | USD | 600 | 360 | 1 |
| L14 | ERP_A | 200 | A100 | 2026 | D100 | 001 | 011 | POSTED | USD | 70 | 42 | 1 |

S0 thô có 14 dòng. P1 giữ L01–L09, đúng 9 dòng/9 khóa/8 chứng từ. VIEW_A sau công bố giữ L01–L06, 6 dòng/5 chứng từ. Không đưa L10 vào đích rồi dùng slicer C300 để che nó.

### 4.3. Bộ số chuẩn S0

| Phạm vi / currency | Dòng | Chứng từ | NET | COST | MARGIN = NET − COST | NET dương | NET âm | Tổng trị tuyệt đối NET |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A100 / USD | 5 | 4 | 1550 | 940 | 610 | 1650 | -100 | 1750 |
| A100 / EUR | 1 | 1 | 300 | 180 | 120 | 300 | 0 | 300 |
| B200 / USD | 2 | 2 | 450 | 270 | 180 | 500 | -50 | 550 |
| B200 / EUR | 1 | 1 | 200 | 120 | 80 | 200 | 0 | 200 |

Theo currency, toàn P1 có USD NET/COST/MARGIN = **2000/1210/790**, EUR = **500/300/200**. Số chứng từ theo nhóm được tính từ khóa D đầy đủ, không từ `COUNT(DISTINCT DOCUMENT)` riêng lẻ. D100/ERP_A/A100 khác D100/ERP_B/A100 và D100/ERP_A/B200.

### 4.4. Batch E1 tạo S1

Đây là giao thức sự kiện **tự thiết kế cho oracle**, không phải các cột kỹ thuật nội bộ hay mã thao tác mà mọi adapter SAP phải trả. `SEQ`, `EVENT_ID`, `OP`, `VERSION` là tên học tập. Giá trị U là after-image thay thế, không phải khoản tiền cộng thêm.

| SEQ | EVENT_ID | OP | Khóa qua LID | VERSION mới | Nội dung thay đổi |
|---:|---|---|---|---:|---|
| 101 | E101 | U | L02 | 2 | NET 250 → 280, COST 150 → 168 |
| 102 | E102 | D | L03 | 2 | Xóa khỏi active set; giữ metadata phiên bản xóa trong oracle |
| 103 | E103 | I | L15 mới | 1 | ERP_A/100/0L/A100/2026/D109/001; 011/POSTED/USD; NET 120, COST 72 |
| 104 | E104 | U | L05 | 2 | EUR NET 300 → 320, COST 180 → 192 |
| 105 | E105 | U | L01 | 2 | NET/COST vẫn 1000/600; chỉ tăng phiên bản theo dữ kiện nguồn |

Các dòng còn lại giữ nguyên. S1 không còn L03 và có L15; vẫn có **9 dòng/9 khóa/8 chứng từ** trong P1. Riêng VIEW_A vẫn 6 dòng/5 chứng từ. Do đó row count bằng S0 không đủ chứng minh nội dung đúng.

| Phạm vi / currency | Dòng | Chứng từ | NET S1 | COST S1 | MARGIN S1 |
|---|---:|---:|---:|---:|---:|
| A100 / USD | 5 | 4 | 1800 | 1090 | 710 |
| A100 / EUR | 1 | 1 | 320 | 192 | 128 |
| B200 / USD | 2 | 2 | 450 | 270 | 180 |
| B200 / EUR | 1 | 1 | 200 | 120 | 80 |

Bridge tiền toàn P1:

```text
USD NET: 2000 + (280 - 250) - (-100) + 120 = 2250
USD COST: 1210 + (168 - 150) - (-60) + 72 = 1360
EUR NET: 500 + (320 - 300) = 520
EUR COST: 300 + (192 - 180) = 312

USD margin S1 = 2250 - 1360 = 890
EUR margin S1 = 520 - 312 = 208
```

Dấu trừ trước dòng L03 âm rất quan trọng. Xóa một khoản -100 làm NET tăng 100; không có nghĩa nguồn đã tạo thêm một giao dịch +100. Phải giải thích bằng đúng tập khóa và sự kiện xóa.

## 5. Quyết định cách ghi và các kết quả sai có thể dự đoán

### 5.1. Initial vào đích rỗng

Lượt `RUN_INIT_S0` có baseline rỗng được xác nhận, đọc đủ P1/S0 và mapping K/amount hợp lệ. Đầu ra kỳ vọng là đúng 9 khóa, không thiếu/thừa/trùng, các nhóm tiền như mục 4.3. Đích đã tồn tại không được mặc định là rỗng; phải có readback trạng thái trước nạp được phép.

Nếu batch có hai dòng cùng K, không được để thứ tự đọc ngẫu nhiên quyết định dòng thắng. Đưa batch vào trạng thái chưa chấp nhận, giữ khóa lỗi cùng lý do; chủ dữ liệu xác định là retry giống hệt, hai phiên bản có thứ tự hay xung đột. `DISTINCT` toàn dòng không xử lý hai payload khác nhau, còn lấy MAX(NET) làm mất ý nghĩa cập nhật.

### 5.2. Append chỉ đúng khi hợp đồng thật sự bất biến

Một tập giao dịch append-only cần chứng minh từng khóa mới chưa từng có, sự kiện cũ không được gửi lại như giao dịch mới và không có sửa/xóa phải phản ánh. Case hiện tại có update và delete, nên append snapshot không phù hợp.

| Biến thể độc lập sau S0 | Dòng vật lý | Khóa K phân biệt | USD NET | EUR NET | Kết luận |
|---|---:|---:|---:|---:|---|
| Đích đúng S1 | 9 | 9 | 2250 | 520 | Chuẩn cần đạt |
| Nối cả S1 sau S0 trong mảng minh họa | 18 | 10 | 4250 | 1020 | Sai current-state; 8 khóa xuất hiện hai lần |
| Upsert các active row S1 vào S0, không xử lý delete | 10 | 10 | 2150 | 520 | L03 vẫn còn; đủ uniqueness nhưng sai active set |
| Nạp S0 hai lần kiểu nối mảng | 18 | 9 | 4000 | 1000 | Replay tạo bản sao |
| Bỏ L04 khỏi S1 | 8 | 8 | 2250 | 520 | Tiền khớp nhưng thiếu chứng từ bằng 0 |

Các phép nối ở bảng là **đầu ra sai giả lập**, không khẳng định một local table có primary key thực sẽ lưu được dòng vi phạm. Khi ràng buộc physical chặn trùng, job có thể lỗi thay vì tạo 18 dòng; phải kiểm log và trạng thái thật. Cả hai tình huống đều không cho phép ghi nhận lượt nạp đạt hợp đồng.

### 5.3. Upsert theo K giữ đúng định danh nhưng chưa đủ

Ghi after-image L02 phải thay 250/150 bằng 280/168, không cộng 280 vào 250. L15 thêm một khóa; L01 tăng phiên bản nhưng không đổi tiền. L03 cần được xử lý theo ngữ nghĩa xóa đã xác nhận. Trong batch E1, số lượng sự kiện là 5 nhưng số dòng đích cuối không tăng 5.

Nếu nạp snapshot S1 bằng upsert mà bỏ delete, L03 âm còn trong đích. Toàn P1 có USD 2150 thay vì 2250; không sửa bằng cách cộng bù 100 vào một dòng tổng. Truy vết phải cho thấy khóa L03 còn hiện diện ngoài expected active set. Đây là lý do kiểm tập khóa hai chiều đứng trước kiểm tiền.

### 5.4. Thay toàn bộ một snapshot chỉ an toàn khi biết tập đầy đủ

Một cơ chế thay thế toàn bộ có thể tái lập S1 từ snapshot đầy đủ đúng scope, nhưng phải bảo vệ phạm vi xóa, bằng chứng tính đủ và điểm công bố. Trong bài chỉ mô phỏng bằng `S1.map(...)`; không có lệnh truncate/delete thật.

Không chọn xóa trước nạp chỉ vì dễ giải quyết uniqueness. Nếu đầu vào bị thiếu trang, bị lọc theo VIEW_A thay vì ING_AB, hoặc nguồn đọc thất bại sau khi trả một phần, thay thế có thể làm mất dữ liệu B200 hay một phần A100. Với target không hỗ trợ tùy chọn đó, không tìm cách gỡ Delta Capture hoặc bỏ bảo vệ để làm cho chạy được. Chuyển thiết kế cho người phụ trách, dùng đường nạp được hỗ trợ và kế hoạch phục hồi đã duyệt.

### 5.5. Delta Capture không phải một CSV sự kiện tùy ý

[SAP Help — Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html) mô tả active records khác phần theo dõi thay đổi, điều kiện khóa và các giới hạn của bảng delta nội bộ. Không dùng cột nội bộ đó như API xuất dữ liệu hay tự dựng một cơ chế CDC không được hỗ trợ. Việc bài học dùng E1 không có nghĩa E1 có thể được upload để thực hiện cùng hành vi trong tenant.

Khi đọc số đích cần xác định đang đọc active records hay một đối tượng có lịch sử/change markers. Một bản ghi xóa có thể cần được giữ nội bộ để truyền thay đổi nhưng không thuộc tập active của báo cáo. Không cộng amount của lịch sử cùng active set.

## 6. Replay, đến muộn và lỗi một phần: chốt điều phải chứng minh

### 6.1. Hai lần gửi không nhất thiết là hai giao dịch

`RUN_DELTA_1` nhận E1 và làm đích thành S1. Một retry nhận cùng E1 phải giữ cùng trạng thái active theo hợp đồng idempotent của tình huống. Không dùng BATCH_ID mới để hợp thức hóa bản sao; danh tính giao dịch vẫn là K, còn sự kiện được nhận diện riêng.

Idempotent ở đây nghĩa là **cùng đầu vào hợp lệ, áp lại trên trạng thái đã chấp nhận không làm đổi kết quả nghiệp vụ**. Nó không chứng minh hệ thống giao sự kiện exactly-once, không bảo đảm transaction của mọi flow, cũng không tự giải quyết sự kiện cũ đến sau sự kiện mới.

### 6.2. After-image cũ không được ghi đè bản mới

Sau E1, L02 phải là VERSION 2, NET 280. Nếu một sự kiện mới mang lại VERSION 1, NET 250, upsert thuần theo khóa có thể không đủ để biết đó là cũ. Chính sách VERSION trong oracle từ chối trường hợp ấy; đây là **quy tắc tự thiết kế**, không phải tính năng so VERSION mặc định của Datasphere.

Cần chốt thứ tự/cursor mà đường nguồn hỗ trợ và cách xử lý recovery. Không lấy timestamp flow làm phiên bản nghiệp vụ: một payload cũ được retry sau có thời gian tải mới hơn nhưng không phải dữ liệu mới hơn.

### 6.3. Giữ metadata xóa khi cần chống hồi sinh

L03 bị xóa ở VERSION 2. Nếu chỉ xóa nó khỏi Map mà quên mọi dấu vết, một insert cũ VERSION 1 có thể làm nó xuất hiện lại. Oracle giữ `versions[K] = 2` dù active row đã vắng. Metadata đó chỉ là mô hình học tập cho yêu cầu chống hồi sinh; thời hạn giữ, cấu trúc và recovery phải được thiết kế theo nền tảng/nguồn thực.

Delete chỉ có khóa không thể bị lọc bằng NET/CURRENCY đang vắng mà vẫn mong truyền đúng. Với nguồn thật phải kiểm điều kiện lọc delta được hỗ trợ. Khi một dòng chuyển ra ngoài kỳ/trạng thái đang theo dõi, cần test xem target được rút khỏi active set thế nào; không bỏ sự kiện vì after-image không còn POSTED rồi khẳng định đã đồng bộ.

### 6.4. “Đã xử lý 4/5 sự kiện” chưa phải checkpoint S1

Giả sử một lượt giả lập áp được E101–E104 nhưng chưa xác nhận E105. Tiền có thể đã khớp S1 nhưng version L01 và trạng thái hoàn tất batch chưa đủ bằng chứng. Giữ checkpoint đã chấp nhận trước đó trong hồ sơ; không tự sửa log, nhảy cursor hoặc đổi nhãn thời điểm nguồn thành S1.

[SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) cung cấp trạng thái và thông tin lượt chạy. Khi metrics không có hoặc chưa xuất hiện, ghi rõ thiếu bằng chứng thay vì suy ra số dòng đã nạp. Không chạy chồng cùng flow để tìm một thông báo thành công; người vận hành phải xác nhận lượt cũ đã kết thúc và chọn cách phục hồi phù hợp.

Oracle bên dưới áp sự kiện lên bản sao trong bộ nhớ và chỉ trả trạng thái nếu cả hàm thành công. **Đây không phải bằng chứng flow SAP rollback nguyên batch khi thất bại.** Runtime thực phải được kiểm bằng trạng thái dữ liệu, log/cursor được phép và quy trình recovery của đúng công cụ.

## 7. Oracle tự chứa: tính trạng thái và đối chiếu theo khóa

Chương trình JavaScript sau không đọc tệp, không gọi mạng và không ghi hệ thống. Nó tính kỳ vọng S0/S1, mô phỏng upsert thiếu delete, replay và một số đầu ra sai. `applyEvents` là mô hình nghiệp vụ của case, **không phải mã triển khai nạp SAP**. Không sao chép nó để thay cơ chế delta chính thức của nền tảng.

Đơn vị nội bộ là cent dưới dạng BigInt. `compare` kiểm uniqueness và thuộc tính trước khi tính chênh lệch; không lọc observed theo expected, không cộng USD với EUR. VERSION được so vì hợp đồng có cửa trạng thái, còn LID không thuộc định danh hay đại lượng so.

```javascript
"use strict";
const fields = ["lid","source","client","ledger","company","year","document",
  "item","period","state","currency","net","cost","version"];
const kf = ["source","client","ledger","company","year","document","item"];
const df = kf.slice(0,-1);
const key = r => JSON.stringify(kf.map(f=>r[f]));
const doc = r => JSON.stringify(df.map(f=>r[f]));
const clone = r => ({...r});
function assert(ok,msg) { if(!ok) throw new Error(msg); }
function cents(v) {
  assert(typeof v==="string" && /^-?\d+\.\d{2}$/.test(v),"AMOUNT_FORMAT_OR_NULL");
  const neg=v.startsWith("-"), t=neg?v.slice(1):v;
  const [a,b]=t.split("."); return (BigInt(a)*100n+BigInt(b))*(neg?-1n:1n);
}
const abs = n => n<0n?-n:n;
const printable = x => JSON.stringify(x,(_,v)=>typeof v==="bigint"?v.toString():v);
function eq(a,b,msg) { assert(printable(a)===printable(b),msg); }
function valid(rows, unique=true) {
  const seen=new Set();
  for(const r of rows) {
    for(const f of kf) assert(r[f]!==null && r[f]!==undefined && r[f]!=="","NULL_KEY");
    for(const f of ["source","client","ledger","company","document","item"])
      assert(typeof r[f]==="string","KEY_TYPE");
    assert(Number.isInteger(r.year)&&r.year>0,"YEAR");
    assert(typeof r.currency==="string"&&["USD","EUR"].includes(r.currency),"CURRENCY");
    assert(typeof r.period==="string"&&typeof r.state==="string","ATTR_TYPE");
    assert(Number.isInteger(r.version)&&r.version>0,"VERSION");
    cents(r.net); cents(r.cost);
    const k=key(r); assert(!unique||!seen.has(k),"DUPLICATE_KEY"); seen.add(k);
  }
}
const raw = [
 ["L01","ERP_A","100","0L","A100",2026,"D100","001","011","POSTED","USD","1000.00","600.00",1],
 ["L02","ERP_A","100","0L","A100",2026,"D100","002","011","POSTED","USD","250.00","150.00",1],
 ["L03","ERP_A","100","0L","A100",2026,"D101","001","011","POSTED","USD","-100.00","-60.00",1],
 ["L04","ERP_A","100","0L","A100",2026,"D102","001","011","POSTED","USD","0.00","0.00",1],
 ["L05","ERP_A","100","0L","A100",2026,"D103","001","011","POSTED","EUR","300.00","180.00",1],
 ["L06","ERP_B","100","0L","A100",2026,"D100","001","011","POSTED","USD","400.00","250.00",1],
 ["L07","ERP_A","100","0L","B200",2026,"D100","001","011","POSTED","USD","500.00","300.00",1],
 ["L08","ERP_A","100","0L","B200",2026,"D104","001","011","POSTED","USD","-50.00","-30.00",1],
 ["L09","ERP_A","100","0L","B200",2026,"D105","001","011","POSTED","EUR","200.00","120.00",1],
 ["L10","ERP_A","100","0L","C300",2026,"D106","001","011","POSTED","USD","900.00","540.00",1],
 ["L11","ERP_A","100","0L","A100",2025,"D100","001","011","POSTED","USD","700.00","420.00",1],
 ["L12","ERP_A","100","0L","A100",2026,"D107","001","012","POSTED","USD","800.00","480.00",1],
 ["L13","ERP_A","100","0L","A100",2026,"D108","001","011","DRAFT","USD","600.00","360.00",1],
 ["L14","ERP_A","200","0L","A100",2026,"D100","001","011","POSTED","USD","70.00","42.00",1]
].map(a=>Object.fromEntries(fields.map((f,i)=>[f,a[i]])));
const inScope = r => ["ERP_A","ERP_B"].includes(r.source)&&r.client==="100"
  &&r.ledger==="0L"&&["A100","B200"].includes(r.company)&&r.year===2026
  &&r.period==="011"&&r.state==="POSTED";
const s0=raw.filter(inScope).map(clone);
const byLid=id=>clone(s0.find(r=>r.lid===id));
const l15={...byLid("L01"),lid:"L15",document:"D109",net:"120.00",cost:"72.00"};
const after02={...byLid("L02"),net:"280.00",cost:"168.00",version:2};
const after05={...byLid("L05"),net:"320.00",cost:"192.00",version:2};
const after01={...byLid("L01"),version:2};
const s1=s0.filter(r=>r.lid!=="L03").map(r=>r.lid==="L02"?after02:
  r.lid==="L05"?after05:r.lid==="L01"?after01:clone(r)).concat([clone(l15)]);
function controls(rows,allowDuplicate=false) {
  valid(rows,!allowDuplicate); const g=new Map();
  for(const r of rows) {
    const group=JSON.stringify([r.company,r.currency]);
    if(!g.has(group))g.set(group,{rows:0,docs:new Set(),net:0n,cost:0n,pos:0n,neg:0n,abs:0n});
    const x=g.get(group),n=cents(r.net);x.rows++;x.docs.add(doc(r));
    x.net+=n;x.cost+=cents(r.cost);x.pos+=n>0n?n:0n;x.neg+=n<0n?n:0n;x.abs+=abs(n);
  }
  return {rows:rows.length,keys:new Set(rows.map(key)).size,
    docs:new Set(rows.map(doc)).size,groups:[...g].sort().map(([k,x])=>
      ({group:JSON.parse(k),rows:x.rows,docs:x.docs.size,net:x.net,cost:x.cost,
        margin:x.net-x.cost,pos:x.pos,neg:x.neg,abs:x.abs}))};
}
function money(rows,c) {
  return rows.filter(r=>r.currency===c).reduce((a,r)=>
    [a[0]+cents(r.net),a[1]+cents(r.cost)],[0n,0n]);
}
function compare(expected,observed) {
  try { valid(expected);valid(observed); }
  catch(e) { return {pass:false,blocked:e.message}; }
  const em=new Map(expected.map(r=>[key(r),r])),om=new Map(observed.map(r=>[key(r),r]));
  const missing=[...em.keys()].filter(k=>!om.has(k));
  const unexpected=[...om.keys()].filter(k=>!em.has(k));
  const changed=[],deltaByCurrency={};
  for(const [k,e]of em) {
    const o=om.get(k); if(!o)continue;
    const attrs=["period","state","currency","version"].filter(f=>e[f]!==o[f]);
    if(attrs.length)changed.push({key:k,attrs});
    if(e.currency!==o.currency)continue;
    const n=cents(o.net)-cents(e.net),c=cents(o.cost)-cents(e.cost);
    if(n!==0n||c!==0n)changed.push({key:k,net:n,cost:c});
    const d=deltaByCurrency[e.currency]??={net:0n,netAbs:0n,cost:0n,costAbs:0n};
    d.net+=n;d.netAbs+=abs(n);d.cost+=c;d.costAbs+=abs(c);
  }
  return {pass:!missing.length&&!unexpected.length&&!changed.length,
    missing,unexpected,changed,deltaByCurrency};
}
function baseline(rows) {
  valid(rows);return {active:new Map(rows.map(r=>[key(r),clone(r)])),
    versions:new Map(rows.map(r=>[key(r),r.version])),seen:new Map()};
}
function applyEvents(state,events) {
  // Clone-before-apply chỉ là tính nguyên khối của mô hình trong bộ nhớ.
  const next={active:new Map([...state.active].map(([k,v])=>[k,clone(v)])),
    versions:new Map(state.versions),seen:new Map(state.seen)};
  let prev=-Infinity;const ids=new Set();
  for(const e of events) {
    assert(Number.isInteger(e.seq)&&e.seq>prev,"BATCH_ORDER");prev=e.seq;
    assert(typeof e.id==="string"&&!ids.has(e.id),"BATCH_EVENT_ID");ids.add(e.id);
    assert(["I","U","D"].includes(e.op),"OP");
    const signature=printable(e);
    if(next.seen.has(e.id)) {
      assert(next.seen.get(e.id)===signature,"EVENT_ID_CONFLICT");continue;
    }
    const r=e.row,k=key(r); // D dùng cùng định danh khóa của fixture.
    assert(Number.isInteger(e.version)&&e.version>(next.versions.get(k)??0),"STALE_VERSION");
    if(e.op==="D") {
      assert(next.active.has(k),"DELETE_WITHOUT_BASELINE");next.active.delete(k);
    } else {
      valid([r]);assert(r.version===e.version,"VERSION_MAPPING");
      assert(inScope(r),"EVENT_SCOPE_CHANGE_REQUIRES_SEPARATE_DESIGN");
      assert(e.op!=="U"||next.active.has(k),"UPDATE_WITHOUT_BASELINE");
      assert(e.op!=="I"||!next.active.has(k),"INSERT_ALREADY_EXISTS");
      const old=next.active.get(k);
      assert(!old||old.currency===r.currency,"CURRENCY_CHANGE");
      next.active.set(k,clone(r));
    }
    next.versions.set(k,e.version);next.seen.set(e.id,signature);
  }
  valid([...next.active.values()]);return next;
}
const events=[
 {seq:101,id:"E101",op:"U",version:2,row:after02},
 {seq:102,id:"E102",op:"D",version:2,row:byLid("L03")},
 {seq:103,id:"E103",op:"I",version:1,row:l15},
 {seq:104,id:"E104",op:"U",version:2,row:after05},
 {seq:105,id:"E105",op:"U",version:2,row:after01}
];
const init=baseline(s0),loaded=applyEvents(init,events);
const active=[...loaded.active.values()];
assert(compare(s1,active).pass,"DELTA_FINAL_STATE");
const replay=applyEvents(loaded,events);
assert(compare(s1,[...replay.active.values()]).pass,"REPLAY_STATE");
eq(replay.versions.size,loaded.versions.size,"REPLAY_VERSION_LEDGER");
eq(controls(s0).rows,9,"S0_ROWS");eq(controls(s0).docs,8,"S0_DOCS");
eq(money(s0,"USD"),[200000n,121000n],"S0_USD");
eq(money(s0,"EUR"),[50000n,30000n],"S0_EUR");
eq(money(s1,"USD"),[225000n,136000n],"S1_USD");
eq(money(s1,"EUR"),[52000n,31200n],"S1_EUR");
eq(controls(s1).rows,9,"S1_ROWS");eq(controls(s1).docs,8,"S1_DOCS");
const appended=s0.concat(s1);eq(controls(appended,true).keys,10,"APPEND_KEYS");
eq(money(appended,"USD")[0],425000n,"APPEND_NET_USD");
assert(compare(s1,appended).blocked==="DUPLICATE_KEY","APPEND_REJECTED");
const upsert=new Map(s0.map(r=>[key(r),clone(r)]));
for(const r of s1)upsert.set(key(r),clone(r));
const noDelete=[...upsert.values()];eq(noDelete.length,10,"NO_DELETE_ROWS");
eq(money(noDelete,"USD"),[215000n,130000n],"NO_DELETE_MONEY");
assert(compare(s1,noDelete).unexpected.includes(key(byLid("L03"))),"DELETE_CHECK");
const missingZero=s1.filter(r=>r.lid!=="L04");
eq(money(missingZero,"USD"),money(s1,"USD"),"ZERO_NET_UNCHANGED");
assert(!compare(s1,missingZero).pass,"MISSING_ZERO");
const offset=s1.map(r=>r.lid==="L01"?{...r,net:"1025.00"}:
  r.lid==="L02"?{...r,net:"255.00"}:clone(r));
const offsetCheck=compare(s1,offset);assert(!offsetCheck.pass,"OFFSET_REJECT");
eq(offsetCheck.deltaByCurrency.USD.net,0n,"OFFSET_SIGNED");
eq(offsetCheck.deltaByCurrency.USD.netAbs,5000n,"OFFSET_ABS");
const cross=s1.map(r=>r.lid==="L01"?{...r,net:"1010.00"}:
  r.lid==="L05"?{...r,net:"310.00"}:clone(r));
const crossCheck=compare(s1,cross);eq(crossCheck.deltaByCurrency.USD.net,1000n,"USD_DELTA");
eq(crossCheck.deltaByCurrency.EUR.net,-1000n,"EUR_DELTA");
assert(!compare(s1,s1.concat([clone(s1[0])])).pass,"DUPLICATE");
assert(!compare(s1,s1.map(r=>r.lid==="L02"?{...r,net:null}:r)).pass,"NULL_AMOUNT");
assert(!compare(s1,s1.concat([raw.find(r=>r.lid==="L10")])).pass,"OUT_OF_SCOPE");
assert(!compare(s1,s1.map(r=>r.lid==="L02"?{...r,currency:"EUR"}:r)).pass,"WRONG_CURRENCY");
function mustFail(fn,label) { let failed=false;try{fn();}catch{failed=true;}assert(failed,label); }
mustFail(()=>applyEvents(loaded,[{seq:106,id:"LATE02",op:"U",version:1,row:byLid("L02")}]),"LATE_UPDATE");
mustFail(()=>applyEvents(loaded,[{seq:106,id:"OLD03",op:"I",version:1,row:byLid("L03")}]),"NO_RESURRECTION");
mustFail(()=>applyEvents(loaded,[{...events[0],row:{...after02,net:"999.00"}}]),"EVENT_ID_CONFLICT");
mustFail(()=>applyEvents(init,[events[1],events[0]]),"ORDER_CHECK");
assert(compare(s0,[...init.active.values()]).pass,"BASELINE_NOT_MUTATED");
const noSource = r=>JSON.stringify(kf.filter(f=>f!=="source").map(f=>r[f]));
const noCompany = r=>JSON.stringify(kf.filter(f=>f!=="company").map(f=>r[f]));
assert(new Set(s0.map(noSource)).size===8,"SOURCE_REQUIRED");
assert(new Set(s0.map(noCompany)).size===8,"COMPANY_REQUIRED");
console.log(printable({result:"FIXTURE_PASS_NOT_SAP_RUNTIME",s0:controls(s0),s1:controls(s1),
  offset:offsetCheck.deltaByCurrency,cross:crossCheck.deltaByCurrency,
  replay:{rows:replay.active.size,versionKeys:replay.versions.size,events:replay.seen.size}}));
```

Kết quả quan trọng là `FIXTURE_PASS_NOT_SAP_RUNTIME`. P1/S1 có 9 active rows nhưng ledger phiên bản giữ 10 khóa vì L03 đã bị xóa. Năm EVENT_ID được ghi nhận; chạy lại E1 không tạo thêm active row. Một ledger có 10 khóa không được dùng làm `COUNT(*)` của bảng hiện hành.

`controls(..., true)` chỉ phục vụ xem đầu ra sai có dòng trùng. `compare` không bật chế độ đó: khóa trùng bị chặn trước phép so theo cặp. `deltaByCurrency` giữ signed/absolute delta riêng cho mỗi currency; EUR -10 và USD +10 không được gọi là chênh bằng 0.

Oracle chưa bao quát multi-event phức tạp, thay đổi khóa, chuyển scope, đổi schema, tập delta bị thiếu, reset cursor hoặc consistency xuyên nhiều bảng. Những mục ấy vẫn là cổng phải thiết kế/kiểm riêng khi yêu cầu triển khai có chúng. Đừng lấy một chương trình kiểm fixture làm cam kết delivery/ordering của SAP.

## 8. Quy trình lượt nạp có thể nghiệm thu

### 8.1. Preflight trước khi cho phép người vận hành chạy

1. Xác nhận định danh nguồn và đích, bản triển khai, contract và phạm vi P1 của đúng lượt; không chỉ tên hiển thị.
2. Chốt target hiện rỗng hay đã có S0, ai sở hữu dữ liệu đang nằm ở đó và có consumer nào đang dùng.
3. Kiểm schema, K, primary key dự kiến, amount/currency, mapping và khả năng hỗ trợ load type của cả đường.
4. Chứng minh snapshot đầy đủ hoặc baseline/cursor delta hợp lệ. Nếu thiếu một trang, thời điểm nguồn chưa chốt hoặc chưa biết lượt cũ còn chạy, giữ BLOCKED.
5. Chốt hành vi với duplicate/NULL/conflicting payload, delete, retry, sự kiện cũ và thay đổi ngoài scope. Không tự làm sạch đầu vào rồi quên báo ngoại lệ.
6. Xác nhận quyền ingestion, quyền lưu bản sao và quyền đọc consumer tách riêng; không dùng tài khoản rộng hơn để làm kết quả trông đủ.
7. Ghi checkpoint được chấp nhận hiện tại và cách kiểm trước khi chuyển consumer. Kế hoạch khôi phục không được chỉ có câu “chạy lại”.

Đây là danh sách phê duyệt của case. Nó không giao quyền thao tác SAP thật cho người đọc bài và không yêu cầu cấp thêm quyền log hay database.

### 8.2. Bridge đối chiếu qua ba trạng thái

| Điểm kiểm | Điều cần quan sát | Bộ số của case | Cửa kết luận |
|---|---|---|---|
| T0 trước nạp | Rỗng hay S0; schema/K/version/identity | Initial: rỗng; delta: S0 9/8, USD 2000/1210, EUR 500/300 | Không đúng baseline thì chưa chạy theo kế hoạch |
| T1 đầu vào đã chốt | Snapshot đầy đủ hoặc E1 hợp lệ; không trùng/xung đột | E1 5 sự kiện, gồm 1 insert, 3 update và 1 delete | Đầu vào được chấp nhận không đồng nghĩa đích đã đạt |
| T2 sau nạp active | Khóa, phiên bản/thuộc tính, NET/COST/currency | S1 9/8, USD 2250/1360, EUR 520/312 | So hai chiều theo K trước nhóm tiền |
| T3 lớp tiêu thụ | Danh tính và phạm vi VIEW_A/VIEW_AB trên cùng S1 | VIEW_A 6/5; USD 1800/1090, EUR 320/192 | Ingestion đạt không thay bằng chứng quyền consumer |

Ký hiệu `9/8` trong bridge là dòng/chứng từ, không phải số insert/update. Lượt thử thật cần ghi observed bên cạnh expected và liên kết RUN_ID; bài chỉ cung cấp expected.

### 8.3. Thứ tự kiểm output

- Kiểm manifest nguồn/đích/checkpoint/identity có thuộc cùng lượt không.
- Kiểm uniqueness/NULL của K và độ hợp lệ của amount trước khi join so sánh.
- So missing và unexpected theo K hai chiều; giữ L04 bằng 0 trong kiểm độ phủ.
- So từng thuộc tính theo hợp đồng, nhất là currency, period, state và version cần xác nhận.
- So NET/COST từng khóa rồi tổng theo COMPANY/CURRENCY, tổng dương/âm/absolute; không bù chéo currency.
- So lớp báo cáo ở cùng checkpoint và phạm vi người xem; không dùng output ING_AB thay output VIEW_A.
- Chỉ cập nhật last accepted checkpoint khi các cửa bắt buộc đều đạt; phần chưa chạy có trạng thái riêng.

Nếu đích báo duplicate violation, không tắt khóa để nạp lại. Nếu một tổng nhỏ hơn expected, không vội mở quyền; xác nhận tập dòng và snapshot trước. Nếu gặp dòng ngoài phạm vi được duyệt, ngừng đọc thêm/phân phối, giữ bằng chứng tối thiểu và báo đúng chủ phụ trách.

## 9. Sản phẩm mẫu: hồ sơ LOAD-07 đã điền

### 9.1. Phiếu thiết kế và kết quả kỳ vọng

```text
CASE_ID: LOAD-07
TARGET: LAB_DSP_QA / FIN_LOAD / LT_DOC_CURRENT
CONTRACT: DOC_CURRENT_V1 / CURRENT_ACTIVE
KEY: SOURCE, CLIENT, LEDGER, COMPANY, FISCAL_YEAR, DOCUMENT, ITEM
READ_SCOPE: P1; ingestion ING_AB (mô phỏng)
BASELINE: S0 / 09:00+07:00 / 9 active rows, 8 documents
NEXT: S1 / 09:20+07:00 / 9 active rows, 8 documents
INPUT_KIND: E1; 5 events; I=1, U=3, D=1
EXPECTED_USD: NET 2250.00; COST 1360.00; MARGIN 890.00
EXPECTED_EUR: NET 520.00; COST 312.00; MARGIN 208.00
DELETE_EVIDENCE: L03 absent from active set; version marker retained by oracle
REPLAY_EVIDENCE: E1 replay keeps active state S1; no new active key
CONSUMER_A: A100 only; 6 rows, 5 documents; USD 1800/1090; EUR 320/192
DESIGN_DECISION: chọn hướng nạp thay đổi có delete nếu nguồn/đích đủ điều kiện;
                 nếu chưa đủ điều kiện, giữ chưa xác minh, không thay bằng append
FIXTURE_CALCULATION: đã có oracle và bộ số tham chiếu
SAP_RUNTIME: NOT_EXECUTED
IDENTITY_AND_FLOW_VALIDATION: chưa có bằng chứng runtime
RELEASE_DECISION: chưa công bố hoặc nghiệm thu sản xuất
```

### 9.2. Ba quyết định thiết kế và lý do

**Giữ khóa bảy thành phần, tách nhãn vận hành.** L01/L06 và L01/L07 là các cặp phản ví dụ cụ thể cho khóa thiếu SOURCE hoặc COMPANY. BATCH_ID, EVENT_ID, LID và VERSION có vai trò khác nhau; đưa chúng vào K current-state sẽ thay câu hỏi dữ liệu.

**Không dùng append snapshot để duy trì current-state.** Case có update và delete, vì vậy đường nạp phải tạo đúng active set S1. Việc row count vẫn bằng 9 không đủ; L03 phải vắng, L15 phải hiện một lần và L02 phải mang giá trị mới. Hướng nạp được chọn còn cần xác nhận kỹ thuật của nền tảng, không tự viết giao thức E1 vào nội bộ SAP.

**Tách chấp nhận input, state và consumer.** E1 hợp lệ chưa chứng minh flow đã áp đủ. Đích đúng chưa chứng minh VIEW_A không thấy B200. Mỗi cửa có expected/observed và chủ xác nhận riêng, nên một ảnh “Completed” hoặc một tổng khớp không thay thế toàn hồ sơ.

### 9.3. Ngoại lệ và điều kiện chấp nhận

| Given: đầu vào đã chốt | When: phép kiểm | Then: bắt buộc và giới hạn |
|---|---|---|
| Baseline S0 đúng và E1 đủ 5 sự kiện | Tính trạng thái active và so K/thuộc tính/amount | S1 đủ 9 khóa/8 chứng từ, L03 vắng, L15 một lần; USD 2250/1360, EUR 520/312; chỉ PASS fixture |
| Trạng thái đã là S1 và nhận lại cùng E1 | Kiểm event identity và state theo hợp đồng oracle | Không đổi tập active, không tạo batch row mới; không suy ra exactly-once runtime |
| Chỉ có S1 snapshot và cơ chế upsert, chưa có delete | So active set S1 với đích còn L03 | Từ chối: 10 dòng, USD 2150; không cộng bù 100 vào tổng, không tự xóa từ tập mẫu |
| Kết quả NET khớp nhưng thiếu L04 hoặc bù trừ L01/L02 | So khóa và delta từng dòng | Từ chối độ phủ hoặc giá trị; không dùng net khớp để nghiệm thu current-state |

Ngoại lệ kỹ thuật: chưa chứng minh source/target đủ điều kiện delta, chưa xác nhận identity/cursor, chưa chạy recovery thật. Ngoại lệ dữ liệu: batch trùng, amount NULL, currency thay hoặc stale version phải giữ hồ sơ riêng. Không đổi expected sau khi thấy observed chỉ để đủ điều kiện “đạt”.

Nếu nguồn nghiệp vụ có quyền sửa hồi tố sang kỳ khác hoặc xóa sau khi hết hạn retention, hợp đồng cần bổ sung. Sự thiếu thông tin ấy là giới hạn thiết kế, không phải lý do giả định mọi delta luôn đầy đủ.

## 10. Ma trận kiểm thử

Mỗi ca dưới đây bắt đầu từ trạng thái được chỉ định, không cộng dồn biến thể nếu không được nói rõ.

| Ca | Đầu vào/thay đổi | Kỳ vọng kiểm chứng |
|---|---|---|
| L07-01 | Initial P1/S0 vào đích rỗng giả lập | 9 khóa/8 chứng từ; các nhóm S0 đúng |
| L07-02 | K bỏ SOURCE | L01/L06 va chạm; chỉ còn 8 khóa theo định nghĩa sai; không chấp nhận |
| L07-03 | K bỏ COMPANY | L01/L07 va chạm; không ghi đè giao dịch công ty khác |
| L07-04 | Batch có hai payload khác nhau cùng K | Chặn trước khi nạp, không chọn dòng theo thứ tự tùy ý |
| L07-05 | E1 đầy đủ sau S0 | Đúng S1; row count bằng S0 nhưng tập khóa/phiên bản khác |
| L07-06 | Replay đúng E1 sau S1 | State không đổi theo oracle |
| L07-07 | EVENT_ID cũ nhưng payload khác | Xung đột; không nhận như retry hợp lệ |
| L07-08 | L02 VERSION 1 đến sau VERSION 2 | Chặn stale theo hợp đồng; không trở về 250 |
| L07-09 | L03 VERSION 1 quay lại sau delete VERSION 2 | Không hồi sinh active row; giữ dấu phiên bản xóa |
| L07-10 | Upsert S1 không có delete | 10 dòng/9 chứng từ; L03 thừa, USD 2150/1300 |
| L07-11 | Append S0 và S1 trong output sai | 18 dòng/10 khóa/9 chứng từ; USD 4250, EUR 1020 |
| L07-12 | Bỏ L04 ở S1 | 8 dòng/7 chứng từ; net/cost không đổi nhưng độ phủ FAIL |
| L07-13 | L01 NET +25, L02 NET -25 USD | Signed delta 0, abs delta 50 USD; FAIL giá trị |
| L07-14 | L01 +10 USD và L05 -10 EUR | Hai delta riêng; không có delta tiền chung bằng 0 |
| L07-15 | L02 NET NULL hoặc currency EUR | Chặn chất lượng hoặc khác thuộc tính trước khi kết luận tiền |
| L07-16 | Đích chứa thêm L10/C300 | Unexpected key; không lọc nó khỏi observed để so |
| L07-17 | Chỉ nhận một phần E1 nhưng metrics tiền đã khớp | Chưa chấp nhận checkpoint; cần version/cursor/trạng thái hoàn tất |
| L07-18 | VIEW_A được so bằng output ING_AB | Sai ngữ cảnh; chốt danh tính/đường đọc riêng |

## Lỗi thường gặp và cách sửa

Mỗi hàng tách cách làm sai hoặc nguyên nhân, dấu hiệu/hệ quả và hành động sửa; các lỗi dưới đây không được chữa bằng thay đổi dữ liệu để ép tổng khớp.

| Cách làm sai / nguyên nhân | Biểu hiện / hệ quả cụ thể | Cách sửa theo hợp đồng |
|---|---|---|
| Dùng DOCUMENT/ITEM làm K | Va chạm hệ nguồn/công ty/năm/client | Lấy khóa từ hợp đồng nguồn đầy đủ rồi đo uniqueness |
| Dùng BATCH_ID để tránh duplicate | Retry thành giao dịch mới | Tách metadata lượt khỏi khóa current-state |
| Đưa NET hoặc VERSION vào K | Update biến thành thêm dòng, tổng bị cộng lặp | Dùng K ổn định, so thuộc tính và phiên bản riêng |
| Gọi upsert là cộng delta tiền | After-image 280 bị cộng lên 250 | Chốt after-image hay biến động trước khi tính |
| Tin upsert tự xóa khóa vắng | L03 âm còn trong tổng, USD thiếu 100 so S1 | Kiểm delete protocol hoặc phương án thay tập đầy đủ được duyệt |
| Xóa theo anti-join với mẫu preview | Mất các khóa không nằm trong mẫu hoặc không được phép thấy | Chặn thao tác; cần bằng chứng tập đầy đủ/cùng scope |
| Dọn trùng bằng MAX(NET) | Chọn số tiền lớn, không phải bản mới đúng | Xác định event/version/order và xung đột với chủ dữ liệu |
| Thay NULL tiền bằng 0 | Che thiếu giá trị và làm tổng trông đầy đủ | Chặn hoặc tách cờ thiếu theo contract, giữ nguyên bằng chứng |
| So tổng mà bỏ dòng 0 | Mất L04 vẫn không đổi tiền | So missing/unexpected và khóa chứng từ trước tiền |
| Bù EUR với USD | Hai lỗi đơn vị che nhau | Delta riêng từng currency, sai currency phải FAIL |
| Ghi last accepted theo giờ bấm Run | Lượt thất bại mang nhãn mốc mới | Liên kết checkpoint nguồn với output đã được chấp nhận |
| Dùng identity rộng quyền làm chuẩn consumer | Đích ingest đúng nhưng người xem có thể sai phạm vi | Kiểm đường công bố riêng dưới danh tính được duyệt |

## Bài thực hành

### Bài 1. Chọn khóa và chứng minh bằng phản ví dụ

Từ bảng S0, giải thích vì sao DOCUMENT/ITEM chưa đủ. Chỉ ra hai cặp dòng cần SOURCE và COMPANY. Nếu chỉ kiểm mẫu A100 từ ERP_A, việc không thấy trùng có chứng minh có thể bỏ hai thành phần này không?

<details>
<summary>Tự đối chiếu Bài 1</summary>

L01/L06 cùng DOCUMENT D100/ITEM001 trong A100 nhưng khác ERP_A/ERP_B. L01/L07 cùng ERP_A/D100/001 nhưng khác A100/B200. Khóa K có bảy thành phần phân biệt chúng. Mẫu chỉ có ERP_A/A100 không chứa phản ví dụ nên không chứng minh khóa rút gọn đúng ở phạm vi rộng hoặc tương lai. Trong S0/P1 có 9 khóa K; bỏ SOURCE hoặc COMPANY đều còn 8 khóa theo phép mã hóa sai. Phải nhận khóa từ hợp đồng nguồn và kiểm dữ liệu, không suy từ một lát mẫu thuận tiện.

</details>

### Bài 2. Tính bridge S0 → S1

Không chạy oracle trước. Tính NET/COST USD, EUR của toàn P1/S1; giải thích tác động xóa L03 có số âm. Vì sao vẫn 9 dòng và 8 chứng từ không chứng minh snapshot chưa đổi?

<details>
<summary>Tự đối chiếu Bài 2</summary>

USD NET = 2000 +30 +100 +120 =2250; COST =1210 +18 +60 +72 =1360. EUR NET/COST =520/312. Margin là 890 USD và 208 EUR, không cộng hai tiền. Delete L03 loại -100/-60 nên tổng tăng tương ứng 100/60; đó không phải giao dịch dương mới. L03 rời active set, L15 vào, nên số dòng/chứng từ không đổi dù nội dung đã đổi. L02/L05 phải mang số mới và L01 version2, các khóa còn lại giữ nguyên.

</details>

### Bài 3. Chọn hành vi ghi

Một nhóm đề xuất nạp snapshot S1 bằng Append vì “S0 đã chạy tốt”. Nhóm khác đề xuất upsert toàn S1 vào S0 nhưng không có thông tin xóa. Dự đoán số dòng/khóa và tiền USD/EUR của hai kết quả. Phương án nào đủ để nghiệm thu current-state?

<details>
<summary>Tự đối chiếu Bài 3</summary>

Append giả lập tạo 18 dòng/10 khóa/9 chứng từ, USD NET4250 và EUR1020; có 8 khóa lặp. Physical PK có thể làm job lỗi thay vì lưu output đó, nhưng vẫn chưa đạt. Upsert S1 không delete tạo 10 dòng/10 khóa/9 chứng từ, USD NET/COST2150/1300 và EUR520/312; L03 vẫn còn. Không phương án nào đủ nghiệm thu current-state. Phải có cơ chế delete được hỗ trợ hoặc thay tập đầy đủ an toàn được phê duyệt; không sửa tổng, tắt khóa hoặc tự xóa từ một mẫu.

</details>

### Bài 4. Replay và sự kiện cũ

Sau khi S1 được chấp nhận, E1 đến lại nguyên vẹn. Một ca độc lập khác gửi L02/version1 bằng EVENT_ID mới; ca thứ ba gửi L03/version1 sau delete/version2. Nêu kỳ vọng của oracle và điều vẫn phải xác minh trên nền tảng thực.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Replay nguyên E1 giữ đúng S1, 9 active rows, ledger phiên bản 10 khóa, 5 event IDs; không sinh dòng current-state mới. Sự kiện L02 cũ bị STALE_VERSION; L03 cũ không được hồi sinh vì ledger vẫn giữ version2 dù active row đã vắng. Đó là chính sách của mô hình học tập, không phải bảo đảm tự động của mọi Datasphere upsert. Runtime cần xác nhận ordering/cursor, retry behavior, commit/recovery và cơ chế ngăn payload cũ ghi đè. EVENT_ID trùng nhưng payload khác phải là xung đột, không phải retry hợp lệ.

</details>

### Bài 5. Tổng đúng nhưng dữ liệu sai

Tạo hai quan sát độc lập từ S1: (a) bỏ L04; (b) tăng NET L01 thêm25 USD, giảm L02 đi25 USD. Chỉ ra phép kiểm tối thiểu bác bỏ từng quan sát. Có thể dùng tổng trị tuyệt đối NET để thay so delta từng khóa không?

<details>
<summary>Tự đối chiếu Bài 5</summary>

(a) Thiếu khóa L04, chỉ còn8 dòng/7 chứng từ; mọi nhóm tiền giữ nguyên. Phải FAIL độ phủ. (b) Đủ9 khóa nhưng hai số NET sai; signed delta USD0, abs delta theo khóa50 USD, nên FAIL giá trị. Tổng trị tuyệt đối NET của hai dòng dương cũng không đổi khi chuyển25 giữa chúng. Vì thế tổng NET, tổng absolute NET và số dòng cùng khớp vẫn không chứng minh amount từng khóa đúng. Không nhầm absolute NET với tổng trị tuyệt đối của delta theo khóa.

</details>

### Bài 6. Xóa từ mẫu và scope

Người chạy chỉ xem được VIEW_A/S1 rồi đề nghị xóa khỏi đích mọi khóa không nằm trong mẫu đó, vì muốn “đích giống nguồn”. Đích hiện có P1/S0 cho A100/B200. Viết quyết định và ba bằng chứng cần bổ sung, không đề xuất cấp quyền rộng hơn.

<details>
<summary>Tự đối chiếu Bài 6</summary>

Dừng đề xuất xóa: VIEW_A không là tập nguồn đầy đủ cho đích ING_AB/P1. Thiếu B200 trong mẫu là đúng scope viewer, không là bằng chứng B200 đã bị xóa tại nguồn. Cần (1) hợp đồng phạm vi ingestion/target của lượt và người xác nhận, (2) bằng chứng snapshot đầy đủ hoặc delete feed đúng checkpoint từ đường đã duyệt, (3) trạng thái baseline/cursor và kế hoạch recovery/công bố do người phụ trách xác nhận. Giữ quyền hiện có; chuyển yêu cầu tới đúng owner để lấy bằng chứng tối thiểu được phép, không dùng tài khoản admin để điều tra thêm.

</details>

### Bài 7. Viết kết luận có giới hạn

Oracle đã PASS, chưa có kết quả flow SAP hay xác nhận identity. Một hình log giả lập nói Completed nhưng không ghi checkpoint nguồn. Viết kết luận tối đa năm câu về việc có thể và chưa thể nghiệm thu.

<details>
<summary>Tự đối chiếu Bài 7</summary>

“Đã kiểm phần tính toán của DOC_CURRENT_V1 trên fixture LOAD-07. P1/S1 kỳ vọng9 dòng/8 chứng từ, USD2250/1360 và EUR520/312; replay E1 giữ trạng thái theo oracle. Chưa có bằng chứng identity, checkpoint nguồn, khả năng delta và output runtime của đúng flow. Hình Completed không đủ nghiệm thu current-state hoặc quyền VIEW_A. Chỉ tiếp tục thử trên sandbox được phép sau khi các cửa đầu vào được xác nhận và có expected/observed theo RUN_ID.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một surrogate key luôn tăng chưa chứng minh giao dịch không trùng?
2. Tại sao thêm BATCH_ID vào khóa đích có thể làm replay trông hợp lệ nhưng sai báo cáo?
3. Upsert after-image 280 khác với nhận một khoản tăng30 ở điểm nào?
4. Không thấy một khóa trong snapshot có khi nào đủ để xóa? Cần điều kiện gì trước kết luận đó?
5. Hai batch đều9 dòng/8 chứng từ và cùng net có bảo đảm cùng trạng thái không?
6. Vì sao VERSION của một dòng bị xóa có thể vẫn cần giữ trong mô hình xử lý sự kiện?
7. Oracle PASS khác runtime PASS và consumer PASS như thế nào?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Nó phân biệt row kỹ thuật, không ràng buộc tính duy nhất của K nghiệp vụ. Một giao dịch lặp có thể nhận hai số surrogate khác nhau.
2. Retry mang batch khác trở thành khóa khác, tạo thêm amount trong current-state. Batch là metadata tải hoặc định danh snapshot theo hợp đồng riêng, không mặc nhiên là thành phần K hiện hành.
3. After-image thay giá trị cũ bằng280; biến động +30 phải áp lên baseline đúng250. Trộn hai ngữ nghĩa có thể thành530 hoặc cộng thiếu. Phải chốt payload semantics trước load.
4. Chỉ cân nhắc khi có tập đầy đủ, cùng scope/key/checkpoint, bằng chứng nguồn không lỗi/hạn quyền/phân trang và phương án xóa/thay thế đã được duyệt, hỗ trợ bởi nền tảng. Mẫu preview/VIEW_A không đủ.
5. Không. Các khóa có thể khác, các giá trị có thể bù nhau hoặc chỉ phiên bản/thuộc tính sai. Cần so tập hai chiều và từng khóa trong ngữ cảnh cố định.
6. Nó ngăn payload cũ làm sống lại khóa đã xóa. Đây là yêu cầu thiết kế của oracle; runtime cần cơ chế ordering/tombstone/recovery tương ứng, không suy từ việc có primary key.
7. Oracle PASS chỉ kiểm fixture và thuật toán mô phỏng. Runtime PASS cần output và logs/cursor/danh tính của đúng hệ được phép. Consumer PASS còn cần bằng chứng đúng phạm vi/ngữ nghĩa của người xem trên cùng checkpoint; không suy từ tài khoản ingestion.

</details>

## Checklist nghiệm thu

- [ ] Đích và contract ghi rõ current-state hay lịch sử; không để BATCH_ID thay câu hỏi dữ liệu.
- [ ] K bảy thành phần được chốt từ hợp đồng fixture; source/target mapping giữ đúng kiểu và phạm vi.
- [ ] Primary key dự kiến, uniqueness của batch và baseline được kiểm riêng; không tắt khóa để vượt lỗi.
- [ ] After-image, delete, initial/full và delta có ngữ nghĩa rõ; công cụ/load type đủ điều kiện đã được xác nhận hoặc còn bị chặn.
- [ ] S0 P1 có đúng9 khóa/8 chứng từ và các nhóm tiền chuẩn, L04 vẫn hiện diện.
- [ ] S1 có L02/L05 mới, L01/version2, L03 vắng và L15 một lần; row count không thay so nội dung.
- [ ] Replay, EVENT_ID xung đột, stale update, hồi sinh sau delete và lỗi một phần có ca riêng.
- [ ] So missing/unexpected/duplicate/NULL trước delta; không lọc observed cho giống expected.
- [ ] USD/EUR và signed/absolute delta giữ riêng, amount/cost/currency được so từng khóa.
- [ ] Quyền ingestion, lưu bản sao và consumer được xác nhận độc lập; không mở rộng quyền để làm số khớp.
- [ ] Last accepted checkpoint gắn với dữ liệu đã đối chiếu, không theo giờ bấm Run hoặc log thành công đơn lẻ.
- [ ] Fixture, thiết kế, runtime và phần chưa kiểm có trạng thái riêng; không chứa secret hay dữ liệu SAP thật.

## Ghi nhớ

Điều cần mang sang lượt nạp tiếp theo không chỉ là một cấu hình flow, mà là lời giải thích có thể kiểm lại: **khóa nào được giữ, khóa nào thay đổi, khóa nào rời active set và số tiền có đơn vị thay đổi vì sao**. Khi thiếu bằng chứng ở một cửa, giữ ngoại lệ và trạng thái chưa chấp nhận thay vì làm cho tổng trông đúng.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức cho hành vi sản phẩm. Fixture, K, E1, version ledger, ngưỡng0 cent, mã lượt và quy trình nghiệm thu trong bài là thiết kế học tập tự xây dựng. SAP Learning được đọc trực tiếp; các mục SAP Help tương tác không hiện văn bản được đối chiếu qua nội dung lập chỉ mục chính thức. Chọn đúng sản phẩm, phiên bản, kiểu space và đối tượng khi áp dụng.

1. [SAP Learning — Working with Local Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-local-tables_fdc83e9d-e026-4401-afff-d6136b6a5d17): local table, kiểu cột, khóa và cấu hình Delta Capture; không thay hợp đồng khóa nguồn cụ thể.
2. [SAP Help — Use Replication Flows and Transformation Flows to Load and Write Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/34ae0a2ea6e94483b19f632a2843d56d.html?locale=en-US): định hướng công cụ cho các thiết kế nạp/ghi mới.
3. [SAP Learning — Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2): các loại nạp và điều kiện theo nguồn–đích; không suy mọi nguồn có cùng khả năng.
4. [SAP Learning — Working with Transformation Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-transformation-flows_fa35d108-2f2f-4fcb-b29f-30109e22bd30): biến đổi trong nền tảng và ghi local table, load type và Delta Capture.
5. [SAP Help — Create or Add a Target Table to a Transformation Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/0950746ab4444e5ca6a665ee1b0380a1.html?locale=en-US&state=PRODUCTION&version=cloud): mapping, primary key, upsert và giới hạn tùy chọn xóa trước nạp.
6. [SAP Learning — Working with Data Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-flows_a14b2498-37a6-42e9-aba7-cfd778200f02): append/truncate/upsert của đường data flow, phân biệt với delta load.
7. [SAP Help — Add or Create a Target Table in a Data Flow](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/0fa780568975458dbd90d11d1d81f2d9.html?locale=en-US&state=PRODUCTION&version=cloud): thuộc tính đích data flow và cập nhật theo primary key; chỉ tra khi đường thực tế là data flow.
8. [SAP Help — Capturing Delta Changes in Your Local Table](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/154bdffb35814d5481d1f6de143a6b9e.html): active records, delta capture và giới hạn bảng/cột nội bộ; không dùng làm API bên ngoài.
9. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): trạng thái lượt chạy, log và giới hạn metrics; không thay đối chiếu dữ liệu nghiệp vụ.
