# Tổ chức chuyển cấu hình cùng kiểm thử sau chuyển theo môi trường

## 1. Mục tiêu và ý nghĩa nghiệp vụ

Trong triển khai SAP, việc **đã import transport thành công** không đồng nghĩa chức năng đã **chạy đúng trên môi trường đích**. Một transport có thể được nhập vào nhầm client, thiếu cấu hình phụ thuộc, có giá trị cấu hình đúng nhưng master data tại môi trường đích chưa được chuẩn bị, hoặc lỗi chỉ xuất hiện khi ghi nhận chứng từ FI sau nghiệp vụ MM. Nếu đội dự án chỉ nhìn trạng thái kỹ thuật *Import successful* rồi tuyên bố bàn giao, sai lệch có thể theo sang giai đoạn cutover, làm ảnh hưởng tồn kho, công nợ, bán hàng, sản xuất hoặc khóa sổ.

Bài thuộc chương **Thay đổi và chuyển đổi** của module `SAP_FUNCTIONAL`: thực hành tổ chức chuyển thay đổi cấu hình SAP qua các môi trường và chứng minh kết quả bằng test nghiệp vụ đa phân hệ, chứng từ nguồn và bút toán FI/CO. Sau bài học, người học có thể:

1. Phân biệt **change request**, **configuration item**, **transport request**, **deployment**, **data migration** và **post-transport validation**.
2. Thiết kế một tuyến **DEV → QAS → PREPROD → PRD** có owner, phê duyệt, lịch nhập, thứ tự phụ thuộc, điều kiện go/no-go và kế hoạch xử lý thất bại.
3. Xác định tính **client-dependent/cross-client**, loại đối tượng **Customizing/Workbench**, cấu hình không chuyển bằng transport thông thường và dữ liệu phải chuẩn bị riêng.
4. Kiểm chứng các kết quả sau chuyển ở **mỗi môi trường** thay vì sao chép chữ ký nghiệm thu từ QAS sang production.
5. Đối chiếu ví dụ thực hành **PO → GR → IR → payment** từ MM sang FI, nhận biết trường hợp tài khoản GR/IR bị chuyển sai dù FI document cân.
6. Lập **biên bản chuyển, smoke test, regression, defect, rollback/forward-fix, business sign-off và evidence** để phục vụ cutover.

Các mã môi trường, số transport và tài khoản trong bài là **dữ liệu mô phỏng để học**. Quy trình CTS/CTS+, Change Request Management (ChaRM), SAP Cloud ALM, gCTS hoặc cơ chế quản lý software collections có khác biệt theo sản phẩm và landscape. Mô tả chuyển request bằng **STMS** phù hợp với nhiều hệ thống SAP ABAP on-premise/private edition, **không được áp y nguyên** cho SAP S/4HANA Cloud Public Edition. Cần tuân thủ quy trình release/change được doanh nghiệp chấp thuận và tài liệu chức năng ứng với release đang vận hành.

## 2. Bản đồ môi trường và vai trò từng chặng

### 2.1. Landscape minh họa

| Môi trường | System/client minh họa | Chức năng chính | Điều kiện và giới hạn |
|---|---|---|---|
| **DEV** | `S1D / 110` | Cấu hình, phát triển mở rộng, unit test và chuẩn bị request | Chỉ thay đổi trong phạm vi được phê duyệt; có thể có client cấu hình và client test riêng |
| **QAS** | `S1Q / 210` | Import chính thức để chạy system test, SIT, regression, negative test | Kiểm test data/role, cả thành công và lỗi; lưu bằng chứng theo bản build |
| **PREPROD** | `S1P / 310` | Dress rehearsal, kiểm quy trình cutover, volume, integration, quyền và vận hành | Môi trường phải phản ánh production đủ gần về cấu hình/interface/dữ liệu mẫu |
| **PRD** | `S1R / 410` | Vận hành thực tế, kiểm tra sau import và theo dõi hypercare | Import có phê duyệt; test phải không làm ảnh hưởng giao dịch, thuế, tiền hoặc tồn kho thật ngoài kế hoạch |

**Tên `PREPROD` trong bài chỉ là một chặng tùy chọn.** Nhiều landscape chỉ có DEV–QAS–PRD, hoặc có nhiều client và nhánh release riêng. Không suy tất cả hệ thống đều có bốn instance độc lập hoặc một transport tự động đi qua đúng bốn chặng. Kiểm thực tế **system ID, client, transport routes, target group, maintenance windows, release branch và cơ chế import**.

### 2.2. Cần chứng minh điều gì tại mỗi môi trường?

| Chặng | Bằng chứng tối thiểu | Điều kiện chuyển tiếp |
|---|---|---|
| DEV | Cấu hình đã đối chiếu baseline, unit test, transport object list, dependency list, peer review | Developer/functional xác nhận request được đóng gói và release hợp lệ |
| QAS | Import log, cấu hình effective, SIT end-to-end, negative scenarios, reconciliation, defect triage | QA/process owner duyệt test case bắt buộc và regression theo phạm vi |
| PREPROD | Dry-run cutover có thời lượng thực tế, transport sequence, interface/job check, quyền, dữ liệu chuẩn bị, rollback decision points | Cutover/release owner và business xác nhận go/no-go cho production |
| PRD | Import evidence, configuration comparison, non-destructive smoke tests, monitoring, sampling chứng từ được phê duyệt, FI/MM/CO đối chiếu | Production acceptance/hypercare handoff với mọi rủi ro tồn đọng có owner |

**Cùng một test script nhưng khác mục đích:** ở QAS có thể tạo hàng loạt chứng từ để phá/kiểm luồng; ở PRD không được tạo PO, GR, hóa đơn, thanh toán hoặc đảo chứng từ thật chỉ để chứng minh việc import. Hãy ưu tiên kiểm cấu hình không phá dữ liệu, **simulate** nếu hệ thống hỗ trợ, so giao dịch hợp pháp đầu tiên theo phê duyệt, hoặc dùng test nghiệp vụ production được cấp quyền với phương án xử lý hậu quả được duyệt.

```mermaid
flowchart LR
  A[Change & baseline approved] --> B[DEV configuration and unit test]
  B --> C[Released transport + dependencies]
  C --> D[QAS import and SIT]
  D --> E{Regression and reconciliation pass?}
  E -- No --> F[Defect, correction transport, retest]
  F --> D
  E -- Yes --> G[PREPROD dry run and cutover gate]
  G --> H{Business go/no-go?}
  H -- No --> I[Hold deployment, resolve blocker]
  H -- Yes --> J[PRD approved import]
  J --> K[Safe smoke, monitoring, first legitimate transaction]
  K --> L[Business acceptance and hypercare]
```

## 3. Phân loại chính xác thứ gì được chuyển

### 3.1. Configuration, code, master data và transaction data

| Loại tài sản | Ví dụ | Cách quản lý chuyển và chú ý |
|---|---|---|
| **Customizing cấu hình** | Account determination, document types, tolerance/valuation settings, purchasing/sales organization settings | Có thể đưa vào Customizing request theo object/client tương ứng; phải xác minh transportability |
| **Workbench/cross-client** | ABAP object, enhancement/BAdI implementation, class, dictionary object | Workbench request hoặc cơ chế tương đương; dependency activation và regression rộng hơn |
| **Dữ liệu chủ** | Material, vendor/business partner, customer, bank master, profit/cost center | Thường cần phương án data creation/migration/replication riêng; không mặc nhiên đi theo Customizing request |
| **Dữ liệu giao dịch** | PO, GR, logistics invoice, FI documents, payment, stock balance | Thuộc migration/open item/cutover và vận hành; không coi là đối tượng tự động đi theo transport cấu hình |
| **Tích hợp và kết nối** | API destination, certificate, secret, RFC, interface endpoint, communication arrangement | Thường có bước thiết lập riêng theo môi trường và quyền bảo mật; không sao chép mật khẩu/token vào request |
| **Authorization** | Roles, role definitions, user assignments, SoD | Có thể transport một số role definitions nhưng **user assignment và phân quyền thực tế** cần quản trị riêng |
| **Jobs/number ranges/biến môi trường** | Job scheduling, house bank, logical systems, number range intervals | Có thể không nên/chưa thể transport giống Customizing; cần checklist cấu hình bảo vệ theo landscape |

**Không đơn giản hóa thành “toàn bộ SPRO được transport, mọi thứ khác không được”.** Tính client-dependent/cross-client và cơ chế vận chuyển phụ thuộc **đối tượng cấu hình cụ thể**. Một số thay đổi Customizing có cơ chế ghi transport khác, một số là cross-client; tham số nào có giá trị riêng cho DEV/QAS/PRD phải áp dụng theo runbook sau khi import chứ không đưa cứng giá trị DEV sang production.

### 3.2. Client-dependent và cross-client ảnh hưởng gì?

- **Client-dependent:** một số bản ghi cấu hình được phân biệt theo client. Import vào system nhưng chọn **sai client đích** có thể khiến test client vẫn sử dụng cấu hình cũ; cần đối chiếu client trong import log và màn hình đọc cấu hình.
- **Cross-client:** đối tượng/thiết lập có thể có hiệu lực ngoài một client; thay đổi thử nghiệm trên DEV hoặc import vào QAS cần hiểu phạm vi tác động. Không suy rằng nhập request vào client riêng sẽ cô lập mọi cross-client change.
- **Repository/workbench:** object được activation/transport trong hệ thống; trạng thái import log không thay thế kiểm syntax, runtime, authorization và interface tương ứng.
- **Target-dependent:** credentials, endpoints, logical system, tax/legal settings, plants/company codes, exchange rates hoặc các bảng kỹ thuật có thể phải được chuẩn bị **theo từng target**; copy nguyên cấu hình DEV có nguy cơ gửi dữ liệu production vào dịch vụ test hoặc ngược lại.

### 3.3. Dấu hiệu một request đóng gói chưa đủ

1. Transport chỉ chứa setting account determination nhưng **không chứa phụ thuộc valuation grouping** đã duyệt.
2. Workbench object mới tham chiếu table/config chưa tồn tại ở target.
3. Bản cấu hình có đầy đủ nhưng **material valuation class** chưa được tạo/migrate sang target.
4. Mapping trong middleware/API, certificates hoặc role assignments chưa chuẩn bị.
5. Account number đã thiết lập nhưng **G/L master / reconciliation settings** liên quan ở target không đúng.
6. Trong target đã tồn tại **transport khác sửa cùng object**, tạo rủi ro overwrite khi import sau.

Để tránh sai sót, xây **dependency graph theo change**, ghi owner, transport, import order, test assertion và bước có thể kiểm trước khi chuyển vào PRD.

## 4. Tình huống mô phỏng: thay cấu hình account determination MM–FI

### 4.1. Yêu cầu nghiệp vụ được phê duyệt

Doanh nghiệp giả định thay cấu hình nhập kho vật tư tồn kho tại plant `P100` để **ghi đúng Inventory và GR/IR** trong quy trình PO → GR → IR. Đây là bài học quản trị thay đổi, không phải chỉ hướng dẫn sửa một transaction.

| Thuộc tính | Giá trị tình huống |
|---|---|
| Change request | `CHG-P2P-2027-01` |
| Phạm vi | Company code `1000`, plant `P100`, storage location `RM01`, valuation grouping theo thiết kế dự án |
| Vendor | `SUP-015` |
| Material | `RM-GEAR-01`, đơn vị `EA`, giả định đã có material/valuation data hợp lệ |
| PO/item mô phỏng | `4500099700/10`, **100 EA × 100.000 VND/EA** |
| GR lần 1 | **60 EA**, net **6.000.000 VND**, movement `101` |
| IR lần 1 | Invoice **60 EA**, net **6.000.000 VND**, thuế đầu vào giả lập **600.000 VND** |
| VAT trong case | **10% và giả định được khấu trừ**, chỉ dùng để tính bút toán thử, không là kết luận pháp lý về thuế thực tế |
| Gross invoice | **6.600.000 VND** |
| Sổ và tiền tệ | Company code `1000`, `VND`, không có tỷ giá, cước, chiết khấu hoặc chênh lệch giá |
| Đơn vị stock đầu kỳ để test | `0 EA` tại `P100/RM01`, không có giao dịch khác trong fixture |
| G/L Inventory mong đợi | `150100` |
| G/L GR/IR mong đợi | `191100` |
| G/L GR/IR sai được dùng để dựng defect | `191199` |
| Kỳ test | **01/2027**, sandbox với kỳ đã mở; số PO khác nhau giữa các môi trường/lần chạy là bình thường |

**Hạch toán minh họa** giả định vật tư sử dụng **valuated GR**, giá trị receipt trong ví dụ bằng giá PO, không có price variance, và bút toán FI được tạo theo quy trình đã phê duyệt. SAP thực tế có thể sử dụng price control và account modifiers khác; không sao chép G/L number trên sang hệ thống ngoài bài tập.

### 4.2. Bộ chứng từ chuẩn dùng để đối chiếu mọi chặng

| Bước | Expected result | Chứng cứ |
|---|---|---|
| Tạo PO | PO 100 EA, net 10.000.000 VND; **chưa có FI/AP** chỉ vì tạo PO | PO item, price, plant/vendor |
| GR `101` nhận 60 EA | Stock +**60 EA**; Nợ Inventory `150100` **6.000.000** / Có GR/IR `191100` **6.000.000** | Material document và FI document từ GR |
| IR 60 EA | Nợ GR/IR `191100` **6.000.000** + Nợ Input VAT **600.000** / Có Vendor/AP **6.600.000** | Logistics invoice, FI document, AP open item |
| Sau GR1 và IR1 | GR/IR của PO/item **net 0** trên `191100`; Inventory tăng **6.000.000**, stock **60 EA**, AP open **6.600.000** | G/L line items, PO history, stock, vendor line items |
| Payment hợp lệ (nếu test riêng) | Nợ Vendor/AP **6.600.000** / Có Bank/bank clearing **6.600.000**; invoice được clear đúng | Payment/clearing document và bank reference |

Không gộp **số gross invoice 6,6 triệu** vào Inventory 6 triệu: **600.000 VND thuế đầu vào giả lập** được hạch toán riêng. Tài khoản vendor/AP phát sinh tại invoice, không phát sinh từ thao tác tạo PO. Để kiểm GR/IR, cần cả **tài khoản G/L, PO item, năm, currency, FI document và clearing reference**, không chỉ net account sum toàn công ty.

### 4.3. Gói thay đổi và quan hệ phụ thuộc

| ID mô phỏng | Đối tượng / kết quả phải có | Phụ thuộc | Hình thức/chặng kiểm |
|---|---|---|---|
| `DEVK900321` | Cấu hình valuation grouping gắn `P100` theo policy phê duyệt | Master/org structure, valuation configuration đã tồn tại | Customizing request; kiểm plant/grouping key trong target |
| `DEVK900322` | Automatic account determination cho các khóa liên quan, đảm bảo Inventory `150100`, GR/IR `191100` trong **đúng case** | Cấu hình từ `DEVK900321` và G/L master ở target | Customizing request; kiểm effective keys & posting |
| `DEVK900323` | Extension/validation log hoặc hỗ trợ kiểm interface được phê duyệt trong change này (nếu có) | Logic mapping đã được xác nhận từ hai request trước | Workbench hoặc delivery mechanism tương ứng |
| `DATA-P2P-01` | Material/BP/test PO data cho QAS/PREPROD | Không được coi là transport configuration | Data provisioning riêng; ID khác theo môi trường |
| `ROLE-P2P-01` | Test user, role, company/plant authorization | Cấu hình role và assignments tại target | Security provisioning; kiểm positive/negative cases |

**Giả định thứ tự của bài:** release và import `DEVK900321` trước `DEVK900322`; `DEVK900323` sau nếu cần. Trong hệ thống thật, việc `WRX` chọn account không nhất thiết phụ thuộc **valuation class** giống logic `BSX`; phải tra đúng **account determination keys, valuation grouping, chart of accounts, account modifiers và loại bút toán**. Thứ tự trên được quy định theo **tập cấu hình thay đổi giả lập** để luyện quản trị dependency, không phải khẳng định mọi GR/IR đều phụ thuộc chính xác cùng loại khóa vật tư.

Đừng gộp các thay đổi ngoài phạm vi vào transport “tiện tay”. Một request có 20 object từ nhiều quy trình khác nhau khó regression và rollback an toàn hơn một tập thay đổi có owner và phụ thuộc rõ.

## 5. Từ change request đến import: chuỗi kiểm soát bắt buộc

### 5.1. Trước khi bắt đầu cấu hình ở DEV

Business process owner phê duyệt **as-is, to-be, business requirement, expected G/L, company code/plant scope, compliance và ảnh hưởng liên phân hệ**. SAP functional lập **impact assessment**:

- **MM:** plant, purchasing, material valuation, GR/return, GR-based invoice verification.
- **FI:** G/L master, Inventory, GR/IR, AP, VAT, posting period, reconciliation accounts.
- **CO:** cost objects hoặc price difference/consumption account nếu bị ảnh hưởng.
- **SD/PP/WM/EWM:** kiểm hậu quả khi vật tư được xuất kho, backflush, giao hàng hoặc các posting dùng chung account determination.
- **Security/Basis/Integration:** transport route, table locks, role, RFC/API, batch jobs và monitoring.

Cần phê duyệt **target design**, không chỉ phê duyệt “sửa 191199 thành 191100”. Nếu business requirement chưa rõ, một import thành công vẫn có thể bị từ chối tại UAT vì sai chính sách kế toán.

### 5.2. Trước khi release request ở DEV

1. Định danh **mã request, change ID, owner, type, target, objects** và tất cả dependent changes.
2. Review cấu hình effective cùng functional FI/MM; kiểm cross-client/client-dependent objects.
3. Chạy unit test với dữ liệu mới: **GR1 60 EA**, **IR1 60 EA**, đối chiếu `150100`, `191100`, AP/VAT.
4. Kiểm các validation/roles, kỳ kế toán, logic số lượng, valuation class/valuation grouping đúng case.
5. Thống nhất cách vận chuyển biến môi trường, G/L master và dữ liệu chủ; chuẩn bị chứng từ test QAS riêng.
6. Tạo baseline: trước/sau thay đổi, screenshot/config export được phép, object list, dependency map, transport sequence, test report.
7. Có review/approval và release request theo quyền. **Không tự phát lệnh release/import trên production** ngoài lịch thay đổi được duyệt.

### 5.3. Checklist trước import QAS/PREPROD/PRD

| Checkpoint | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Target | Đúng system/client/route/release branch? | Change plan, target SID/client |
| Version | Đúng request release và đúng request sequence? | Transport list, object list, dependency |
| Authorization | Ai được import và ai được phê duyệt? | Change approval, role/SoD record |
| Collision | Có request khác sửa cùng customizing object/ABAP object không? | Conflict comparison, transport history |
| Readiness | Target có G/L master, valuation grouping, roles, period, interface prerequisites? | Target precheck records |
| Freeze | Có cutover/change freeze và business blackout window phù hợp? | Freeze approval, schedule |
| Data | Có phương án trích/chuyển master/open transactions riêng với cấu hình? | Data migration/test data plan |
| Recovery | Có snapshot/log/backup theo quy trình và **forward-fix/restore approach** khả thi? | Recovery runbook đã kiểm |

## 6. Import không đồng nghĩa nghiệm thu: xem ba lớp bằng chứng

### Lớp A — Technical deployment evidence

Ở landscape vận hành CTS truyền thống, Basis/Release owner kiểm transport queue, import history/log và return codes, object activation, errors/warnings, target client và sequence trong công cụ như **STMS**. Return code **0** thường biểu thị import không có thông báo lỗi; **4** là cảnh báo cần phân tích; **8 hoặc cao hơn** thường chỉ lỗi cần xử lý. Đây là **quy ước phổ biến trong công cụ transport**, không phải một công thức go-live thay được việc đọc log của hệ thống thực tế. Một RC0/RC4 được review chưa phải business pass.

### Lớp B — Effective configuration evidence

Functional consultant xác nhận **cấu hình thực sự có hiệu lực trong client đích**: valuation grouping, G/L account determination, master/reference object, relevant settings, posting period và role. Dùng giao diện hoặc công cụ kiểm cấu hình được phép; không chỉ đọc object list trong request để suy các giá trị đã đúng sau import.

### Lớp C — Business process evidence

Chạy các test theo chặng: smoke không phá dữ liệu, SIT/E2E chi tiết trong QAS/PREPROD, và kiểm giao dịch production hợp pháp theo runbook. Với tình huống P2P, xác minh:

```text
GR 60 EA:
  Dr Inventory 150100 = 6.000.000 VND
  Cr GR/IR    191100 = 6.000.000 VND

IR 60 EA:
  Dr GR/IR    191100 = 6.000.000 VND
  Dr Input VAT       =   600.000 VND
  Cr Vendor/AP       = 6.600.000 VND

After GR + IR:
  Stock from case     = +60 EA
  Inventory from case = +6.000.000 VND
  GR/IR 191100 net    = 0
  Vendor/AP open      = 6.600.000 VND
```

**Ba lớp phải đi cùng nhau.** Nếu technical import log xanh nhưng hạch toán IR sang G/L `191199`, vẫn là **business fail**. Nếu P2P test pass trên QAS nhưng PRD import nhầm client, vẫn chưa chấp nhận PRD. Nếu G/L đúng nhưng invoice bị lỗi permission không được phép post, phải phân loại dữ liệu/role/logic riêng và giải thích tác động.

## 7. Test matrix sau chuyển theo từng môi trường

### 7.1. Phân tầng kiểm thử

| Mã test | Assertion | DEV | QAS | PREPROD | PRD |
|---|---|---|---|---|---|
| `CFG-01` | Đúng valuation grouping, target plant, BSX/WRX account assignment theo baseline | Unit check | Full check | Full check | Read-only approved check |
| `CFG-02` | G/L master, material valuation data, BP/test role sẵn sàng | Fixture check | Full check | Full check | Read-only readiness |
| `MM-01` | GR `101` 60 EA tạo material doc, stock +60, FI Inventory Dr6m / GRIR Cr6m | Unit | SIT | Dress rehearsal | Chỉ chứng từ thực hợp pháp được duyệt |
| `IV-01` | IR cho 60 EA, tax và AP 6,6m, GRIR offset đúng `191100` | Unit | SIT | Dress rehearsal | Theo dõi invoice hợp pháp đầu tiên hoặc simulate được phép |
| `AP-01` | Payment được phê duyệt, vendor item cleared và bank clearing phù hợp | Optional sandbox | E2E | Cutover dry run | **Không tạo payment thử tự do** |
| `NEG-01` | Hóa đơn vượt received qty bị block/exception theo business rule | Local negative test | Full negative | Selected negative | Không thử phá kiểm soát production |
| `REG-01` | Các material/valuation classes và plant liên quan không bị đổi sai | Targeted | Full scope | High-risk scope | Monitoring/sample chứng từ hợp pháp |
| `AUTH-01` | User có quyền đúng thao tác; user không được phân quyền bị chặn | Role check | Positive/negative | Business user rehearsal | Read-only/authorized checks |
| `INT-01` | Downstream stock, CO, interface và monitoring không lỗi | Mock/local | Full integration | Cutover integration | Monitor queue/jobs sau import |

**Ý nghĩa “Full/Selected” trong bảng:** phạm vi phải được ký duyệt dựa trên impact assessment, không phải bảo đảm mọi nghiệp vụ tương tự đều có thể kiểm hết. Ở PRD cần **non-destructive smoke và giám sát nghiệp vụ đầu tiên hợp pháp**. Nếu không có giao dịch thật ngay sau cutover, báo cáo phải ghi **pending first-transaction verification**, owner và deadline; không bịa kết quả test sản xuất.

### 7.2. Mẫu test case có khả năng tái hiện

```text
Test ID: IV-01
Change: CHG-P2P-2027-01
Target: S1Q client 210
Transport set: DEVK900321 -> DEVK900322 -> DEVK900323 (nếu có)
Build/config snapshot: [log thực]
Preconditions:
  PO hợp lệ, GR 60 EA đã post, chưa có IR/payment.
  Material/BP/valuation/account setup đúng baseline.
Steps:
  1. Kiểm PO/item và GR material document.
  2. Nhập invoice cho 60 EA, net 6.000.000 VND,
     VAT giả lập 600.000 VND.
  3. Simulate, kiểm accounting lines, sau đó post khi được phép.
  4. Mở FI document và kiểm account-level GR/IR, vendor line item.
Expected:
  Dr 191100 6m + Dr VAT 0,6m / Cr AP 6,6m.
  Sau GR+IR: GR/IR 191100 net 0 cho PO/item,
  stock 60 EA, AP open 6,6m.
Actual/evidence:
  [Số material/FI/logistics docs, year, company code,
   user, posting date, log/screenshot; Pass/Fail]
```

Với hệ thống thật, ghi thêm document year, currency type, movement, reversal, G/L clearing status và tax code nếu liên quan. Một số document đã post trong QAS không được “chỉnh tay” để retest cho giống expected: nên dùng **fixture mới** hoặc reversal hợp lệ để tránh double count và giữ audit trail.

## 8. Kịch bản lỗi độc lập: xác định sai tầng kiểm soát

**Các ca A–F dưới đây là những kịch bản độc lập** xuất phát từ baseline mục 4. Không giả định các lỗi xảy ra đồng thời và không cộng số tài chính giữa các ca.

### Ca A — Import `DEVK900322` trước cấu hình nền `DEVK900321`

Ở QAS, nhóm import request account determination `DEVK900322` trước khi valuation grouping của `DEVK900321` có hiệu lực đúng target. Result import có thể vẫn không báo lỗi cú pháp nghiêm trọng, nhưng cấu hình thực tế không khớp **key tổ chức** dự kiến.

- **Bằng chứng:** request/object list, import timestamp, dependency map, cấu hình valuation grouping trong `S1Q/210`, effective account determination.
- **Triệu chứng:** GR không ghi Inventory/GRIR đúng tài khoản, hoặc post fail; không mặc định mọi hệ thống sẽ rơi vào đúng một trạng thái.
- **Xử lý:** dừng SIT liên quan, xác nhận thứ tự và va chạm object, đưa dependency còn thiếu qua change process; sau đó kiểm lại effective values và chạy **GR/IR retest + regression**. Không chỉ đổi trạng thái technical import thành Passed.
- **Ngăn lặp:** giữ **ordered transport set** trong runbook và kiểm prerequisites trước chặng tiếp theo.

### Ca B — Request vào đúng system nhưng sai client

`DEVK900321/322` được báo import vào `S1Q` nhưng có setting client-dependent cần ở client `210`, trong khi log/queue cho thấy thao tác ở client khác. `S1Q/210` vẫn có cấu hình trước change.

- Kiểm target client và thực trạng table/config key; một số đối tượng cross-client có thể bị tác động dù import nhầm client, nên cần phân loại theo object.
- **Không kết luận “QAS đã nhận transport” chỉ từ SID `S1Q`**. Retest chỉ hợp lệ sau khi cấu hình đúng client được xác minh.
- Phương án khắc phục phải do Basis/change owner đánh giá đúng công cụ/route; không tự copy table trực tiếp giữa clients để đi tắt kiểm soát.

### Ca C — Cấu hình đúng nhưng material master chưa chuẩn bị

Target QAS đã có valuation grouping và G/L account determination mới, nhưng `RM-GEAR-01` chưa có valuation/material data đúng plant theo thiết kế. GR bị lỗi hoặc hạch toán khác vì **dữ liệu chủ không đúng**, không nhất thiết chứng minh transport config sai.

- Kiểm material/valuation view, plant, valuation class, UoM, G/L master và BP/vendor; compare với prerequisite đã duyệt.
- Xác định đúng **data provisioning owner**. Không thêm material data phát sinh tùy tiện trong PRD để “sửa nhanh” khi chưa có phê duyệt.
- Sau khi sửa fixture/master data theo quy trình, chạy lại GR, IR và regression để chứng minh config có hiệu lực.

### Ca D — FI document cân nhưng GR/IR sai tài khoản

GR1 đã post **Có `191100` 6.000.000**, nhưng IR1 sau import lại **Nợ `191199` 6.000.000**; tax Input VAT Nợ **600.000**, vendor AP Có **6.600.000**. Hệ thống vẫn cân tổng Nợ/Có.

| Chỉ tiêu | Expected sau GR1/IR1 | Actual trong ca D |
|---|---|---|
| Stock từ case | +60 EA | +60 EA |
| Inventory debit | 6.000.000 VND | 6.000.000 VND |
| `191100` | Net **0** | **Có 6.000.000 VND** |
| `191199` | **0** | **Nợ 6.000.000 VND** |
| Vendor/AP open | 6.600.000 VND | 6.600.000 VND |
| FI document cân | Có | Có, **nhưng mapping sai** |

Nguyên nhân có thể là account determination key, config bị overwrite bởi request khác, BAdI/extension, phạm vi plant/company code hoặc dữ liệu master; phải tìm **root cause thực** chứ không suy duy nhất từ số account. **Tổng net hai G/L bằng 0 không chứng minh GR/IR đối chiếu được theo G/L và PO item.** Mở defect, kiểm source document, FI lines, config effective và lịch import; rerun trên fixture mới sau correction transport. Không bù journal FI tự do chỉ để đưa tổng hai account về 0.

### Ca E — QAS pass nhưng PREPROD chứa request ghi đè đến sau

QAS đã chạy SIT thành công trên transport set `DEVK900321 → DEVK900322`, nhưng PREPROD được import thêm một **request khác sửa cùng account determination key** sau hai request này. Kết quả cuối không còn bằng baseline QAS.

- So **transport history theo thời gian, object collision, effective config values và build/config fingerprint** ở hai environments.
- Test evidence QAS **không chứng minh** PREPROD pass khi bản cấu hình hiệu lực khác.
- Quyết định: khóa change set, xác định request đúng, review bản ghi đè, correction transport theo quy trình; sau khi config được khôi phục phải chạy lại targeted SIT/regression trong PREPROD.
- Với production, cần **transport freeze và release branch governance** để tránh một hotfix ngoài phạm vi lấn kết quả UAT.

### Ca F — PRD import hoàn tất nhưng smoke test không đạt

Sau import có kiểm soát vào PRD, nhóm đọc-only phát hiện `P100` đang tham chiếu sai valuation grouping hoặc G/L. Đây là **production validation failure** dù import log hiển thị thành công.

1. Dừng tuyên bố “cutover complete”; thông báo cutover commander, FI/MM owner, Basis, release/incident team.
2. **Ngăn hoặc giới hạn** posting chịu tác động theo quy trình khẩn cấp, không tạo thêm chứng từ nếu chưa xác định rủi ro.
3. Kiểm log, effective config, object collision, phạm vi plant/company code, dữ liệu hiện đã post và các interface queued.
4. Tại **decision gate**, đánh giá forward-fix, hold, restore theo playbook, có owner/phê duyệt; mỗi lựa chọn phải xét dữ liệu đã phát sinh.
5. Chỉ resume khi cấu hình, kiểm soát và reconciliation đã được xác nhận với evidence. Ghi lại incident/cutover log và giám sát giao dịch đầu tiên hợp pháp.

**Transport rollback không giống hoàn tác một giao dịch:** đã import một thay đổi ABAP/customizing thường không có nút “undo” bảo đảm khôi phục toàn bộ trạng thái. Khôi phục có thể cần **correction transport/re-import một baseline được kiểm chứng** hoặc restore landscape theo plan kỹ thuật được phép; phải xét dữ liệu/bút toán/queue đã chạy trong thời gian lỗi. Không tự đảo PO/GR/IR/payment production chỉ vì cần thử lại.

## 9. Lập lịch cutover và kiểm soát điểm dừng

### 9.1. Cửa sổ chuyển đổi minh họa theo thời điểm tương đối

| Mốc | Hoạt động | Owner | Exit condition |
|---|---|---|---|
| `D-7` | Freeze danh sách change, phụ thuộc, test scope, defect severity | Change manager + business | Change set v1 được phê duyệt, các blocker có owner |
| `D-3` | Dress rehearsal trên PREPROD; thử thứ tự import, thời lượng, interface, reconciliation | Basis + functional + QA | Dry-run report và lỗi được giải quyết/waive đúng quyền |
| `D-1` | Xác nhận dữ liệu chuẩn bị, G/L, vật tư, users/roles, jobs, backup/recovery readiness | Data + Security + Basis | Go/no-go checklist đầy đủ |
| `D0 T-60` | Tắt/mở job, business blackout theo runbook; chốt source transactions nếu có | Operations/cutover commander | Có timestamp freeze và xác nhận hệ thống |
| `D0 T0` | Import `DEVK900321` → `DEVK900322` → `DEVK900323` nếu thuộc scope | Basis/release owner | Transport log và object verification |
| `D0 T+30` | Configuration verification, interface health, read-only smoke | SAP functional + Basis | Không còn critical config/import exceptions |
| `D0 T+60` | Kiểm business readiness: posting period, roles, FI/MM/CO cross-check | Business + FI/MM owner | Quyết định resume giao dịch theo gate |
| `D+1` | Giám sát chứng từ thật đầu tiên, GR/IR/AP/stock, queue/bank nếu có | Ops + Finance | Handoff hypercare, issue log và owner rõ |

Các mốc thời lượng là **ký hiệu lịch mô phỏng, không phải cam kết 30 hay 60 phút**. Thực tế phải đo trong rehearsal, tính vào dependencies, xử lý lỗi, timezone, thời gian kiểm soát giao dịch tồn và kế hoạch backup. Nếu một task kéo dài quá cutoff, cutover commander chủ động **hold** theo runbook thay vì bỏ qua kiểm thử.

### 9.2. Trình tự có thể đọc thành runbook

```text
CHG-P2P-2027-01 | S1R/410 | phiên bản runbook đã phê duyệt

PRECHECK:
  - approved change + target SID/client confirmed
  - object/dependency and collision check passed
  - G/L, valuation, master and role prerequisites verified
  - business blackout / interface/job instructions approved
  - recovery decision tree and escalation contacts present

IMPORT:
  1. DEVK900321 (valuation grouping)
  2. verify effective grouping, log
  3. DEVK900322 (account determination)
  4. verify BSX/WRX mapping, log
  5. DEVK900323 only if approved/in-scope

POST-IMPORT:
  - compare effective config to signed baseline
  - verify target client, roles, jobs, interface connections
  - run approved non-destructive smoke checks
  - record pass/fail, timestamps and decision owner

GO/NO-GO:
  - resume only if mandatory controls pass
  - if blocking failure: hold, assess affected transactions,
    choose correction/recovery via authorized incident process
```

### 9.3. Điểm dừng không được lách

Một số điều kiện nên được xác định là **hard stop** trong scope:

- Import request sai system/client hoặc object dependencies thiếu chưa giải thích.
- G/L account determination khác baseline cho giao dịch tài chính quan trọng.
- Quyền thanh toán/duyệt hoặc phân quyền truy cập vượt quyền được duyệt.
- Interface đang hướng tới endpoint sai và có rủi ro gửi dữ liệu nhạy cảm/đơn hàng thanh toán nhầm.
- Không thể đối chiếu số dư stock, FI, AP hoặc dữ liệu giao dịch đã chuyển mà vẫn dự kiến mở nghiệp vụ.
- Không có phương án recovery/escalation và owner phê duyệt go/no-go.

Đây là khung đào tạo; cutover committee phải xác định **ngưỡng cụ thể, mức severity, các ngoại lệ hợp lệ và khả năng containment** theo nghiệp vụ thật. Việc chậm lịch không tự cho phép hạ mức độ nghiêm trọng hoặc bỏ qua đối chiếu.

## 10. Hệ thống chứng cứ và ma trận truy vết thay đổi

### 10.1. Traceability từ yêu cầu tới vận hành

| Trường | Giá trị/cách ghi minh họa | Dùng để làm gì |
|---|---|---|
| Business requirement | `REQ-P2P-GL-01`: Inventory `150100`, GR/IR `191100` | Xác định expected chính thức |
| Change ID | `CHG-P2P-2027-01` | Liên kết approval, risk, deployment |
| Transport IDs / order | `DEVK900321`, `DEVK900322`, `DEVK900323` nếu có | Kiểm thiếu/đảo thứ tự |
| Target | `S1Q/210`, `S1P/310`, `S1R/410` | Đúng system/client |
| Config baseline | Valuation grouping, account determination effective keys | Chứng minh cấu hình thật sau import |
| Prerequisites | G/L master, material, BP, roles, period, interfaces | Phân biệt lỗi config với lỗi dữ liệu |
| Test IDs | `CFG-01`, `MM-01`, `IV-01`, `REG-01`, `AUTH-01` | Đo coverage theo rủi ro |
| Execution IDs | Test run ID, user, build, posting date, document number/year | Tái hiện chứng cứ |
| Defect references | Lỗi A–F nếu xuất hiện trong run thực | Gắn root cause, retest và owner |
| Approval/go-no-go | Business owner, FI controller, QA, Basis, release manager | Rõ thẩm quyền chấp nhận |
| Hypercare | Monitoring owner, exception criteria, first-transaction status | Kiểm trạng thái sau mở hệ thống |

### 10.2. Biên bản sau import phải có số thực tế

**Biên bản kỹ thuật:**

- System/client, import start/end, transport sequence, return codes, warnings/errors, activation status, import operator.
- Object/config diff so với baseline, request collision, các bước manual environment-specific đã hoàn thành.

**Biên bản nghiệp vụ:**

- Test run IDs và đúng **posting period**, stock/accounting document IDs, FI amount, status.
- Với P2P: stock tăng **60 EA**, Inventory **Nợ 6 triệu**, GR/IR **Có 6 triệu khi GR**, **Nợ 6 triệu khi IR**, AP **Có 6,6 triệu**, VAT **Nợ 600 nghìn**.
- Ghi rõ `191100` về net 0 trong case, `191199` không nhận sai dòng. Trong hệ thống có quản lý open items, kiểm thêm **open-item clearing**, không lấy net 0 thay bằng chứng đã clear từng dòng.
- Chữ ký hoặc approval của **FI/MM process owner**; nếu case chưa thể chạy trên PRD, ghi `PENDING-FIRST-REAL-TRANSACTION` thay vì `PASS`.

### 10.3. Mẫu record machine-readable minh họa

```yaml
changeId: CHG-P2P-2027-01
target:
  system: S1Q
  client: "210"
transportSequence:
  - DEVK900321
  - DEVK900322
  - DEVK900323
effectiveConfig:
  plant: P100
  expectedInventoryGL: "150100"
  expectedGrIrGL: "191100"
testRun:
  id: RUN-P2P-QAS-001
  fiscalPeriod: "2027-01"
  quantityEa: 60
  grNetVnd: 6000000
  irNetVnd: 6000000
  inputVatVnd: 600000
  vendorApGrossVnd: 6600000
  grIrNetExpectedVnd: 0
  status: PENDING_EVIDENCE
  evidenceRef: "[test-system link, only when available]"
decision:
  status: PENDING
  owner: "[approved reviewer]"
```

Đây chỉ là **schema training**; không dùng YAML này làm tài liệu audit nếu chưa ghi ID chứng từ thật, kết quả/approvals thật và bảo đảm truy cập. Trạng thái `PENDING` là chủ ý, **không được tự chuyển thành PASS vì số expected đã được viết ra**.

## 11. Các mẫu lỗi trong điều phối và cách khắc phục

| Dấu hiệu quan sát | Giả thuyết cần kiểm | Không nên làm | Hành động có cơ sở |
|---|---|---|---|
| Import log thành công nhưng QAS post sai G/L | Wrong client, missing dependency, overwrite config, wrong master key | Ghi manual journal bù thay vì sửa root cause | So effective config, PO/GR/IR/FI lines, correction transport |
| DEV pass, QAS fail | Khác master/roles/period, transport thiếu object | Đổ lỗi “QAS hỏng” mà không kiểm data | Diff prerequisites, config & runtime |
| QAS pass, PREPROD fail | New overwriting transport, khác endpoint, migration lệch | Copy kết luận QAS sang PREPROD | Compare config fingerprint and run history, retest |
| Production chỉ mới có RC0 nhưng team báo complete | Chưa chạy business smoke | Đóng cutover record | Run safe config checks, business acceptance |
| Sau import interface gửi dữ liệu sai target | Destination/certificate/partner mapping môi trường sai | Chạy lại hàng loạt message | Tạm dừng queue theo quyền, kiểm endpoints và idempotency |
| FI/GRIR net 0 nhưng account detail sai | Cặp G/L sai bù nhau | Clear tất cả để làm sạch | Reconcile theo G/L, PO item và posting period |
| Test data bị copy từ QAS sang PRD | Không tách data migration và config, sai quy trình | Tạo PO/GR giả trong PRD | Dừng, đánh giá transaction impact, recovery có phê duyệt |
| Request sửa lần hai sau UAT nhưng không retest | Bằng chứng trước fix không còn khớp build | Dùng UAT sign-off cũ | Re-run impacted cases, update approval/change set |

### Khi cần khắc phục gấp trên PRD

1. **Containment trước:** xác định ai đang post chứng từ vào luồng bị ảnh hưởng, có thể tạm chặn hoạt động/quyền/job nào theo chính sách để không tăng số giao dịch sai.
2. **Preserve evidence:** lưu transport log, config snapshot, source document references, middleware queue, thời điểm và affected scope trước khi sửa.
3. **Chọn recovery path đúng trạng thái:** nếu chưa có giao dịch phát sinh, correction transport có thể đơn giản hơn; nếu đã phát sinh, cần kế hoạch xử lý chứng từ và đối chiếu riêng.
4. **Approval + execution:** Basis/IT triển khai, business/Finance xác nhận, security/compliance tham gia nếu ảnh hưởng quyền hoặc pháp lý.
5. **Revalidate:** sau khắc phục cần technical check, functional smoke, reconciliation, negative/permission checks liên quan và regression có trọng tâm.
6. **Record:** ghi exception report, timeline, root cause, transport/change ID, corrective/preventive actions và hypercare handoff.

## 12. Bài tập thực hành

Sử dụng dữ liệu và policy trong mục 4–7; các kịch bản A–F ở mục 8 là **độc lập**. Người học có thể mô phỏng trên sandbox hoặc lập bảng chứng cứ, **không cần/không nên chạy transport hay posting trên PRD thật** để làm bài.

### Bài 1 — Lập kế hoạch chuyển thay đổi

1. Mô tả khác nhau giữa configuration transport, workbench object, master data provisioning và migration open transactions.
2. Lập bảng yêu cầu của `DEVK900321`, `DEVK900322`, `DEVK900323` cùng dependency và thứ tự import sang QAS.
3. Với `S1Q/210`, `S1P/310`, `S1R/410`, đưa ra **technical evidence, functional evidence và gate** riêng của từng chặng.
4. Nêu ba lý do một import **RC0** vẫn không đủ để sign-off nghiệp vụ.

### Bài 2 — Đối chiếu FI/MM sau transport

1. Tính bút toán Nợ/Có của GR 60 EA và IR 60 EA, số stock, Inventory, GR/IR và AP trước/sau.
2. Trong ca D, `191100` dư bên nào, bao nhiêu; `191199` dư bên nào, bao nhiêu? Vì sao kế toán FI tự cân nhưng nghiệp vụ sai?
3. Liệt kê tối thiểu sáu bằng chứng từ PO đến FI account line để xác nhận fix thành công trên fixture mới.

### Bài 3 — Xác định lớp lỗi

Từng trường hợp độc lập:

- Transport account được import trước dependency valuation grouping.
- Request đúng system nhưng sai client của phần config client-dependent.
- Master material chưa được tạo đúng plant/valuation class, trong khi effective config đúng.
- PREPROD bị import một request khác ghi đè account determination sau QAS sign-off.

Với từng ca, nêu **điểm phát hiện, owner, phương pháp xác minh và điều kiện retest**. Giải thích vì sao không nên gọi tất cả các trường hợp trên là lỗi “transport không vào” một cách chung chung.

### Bài 4 — Quyết định go/no-go production

Giả sử tại PRD sau import:

- Log của `DEVK900321`/`DEVK900322` đã được Basis kiểm và không có lỗi import nghiêm trọng.
- Functional read-only check thấy account determination của `P100` vẫn trỏ `191199`, **khác baseline `191100`**.
- Chưa có PO/GR/IR nào từ luồng thay đổi được post sau cutover.
- Finance yêu cầu mở posting ngay vì deadline đóng sổ.

Hãy đưa quyết định **go/no-go** theo tiêu chí bài, nêu các hành động containment, root cause/recovery, bằng chứng cần ghi và người có quyền chấp nhận. Không đề xuất post giao dịch thật để kiểm tiếp khi rule chính đã sai.

### Bài 5 — Soạn biên bản hậu kiểm

Thiết kế một report có các cột:

```text
Change | Transport | Target system/client | Import order |
Import result | Effective config | Test case/run/build |
PO + material/FI/logistics doc refs | Posting period |
Expected vs actual | Defect/status | Evidence link |
Owner | Approval | Go/no-go | Hypercare action
```

Nêu tiêu chí để **QAS pass** nhưng **PRD vẫn pending**, và cách ghi một smoke check chưa thể chạy nếu chưa có giao dịch hợp pháp đầu tiên. Đề xuất ít nhất ba regression checks ngoài đúng happy path GR1/IR1.

## 13. Đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sau khi đã giải bài và chọn phương án chuyển đổi</summary>

### Bài 1

- `DEVK900321` định nghĩa valuation grouping theo plant, `DEVK900322` cấu hình account determination phù hợp với grouping và G/L, `DEVK900323` là extension/validation có điều kiện. Thứ tự bài: **321 → 322 → 323**, sau đó mới xét đủ prerequisite master/data/role để test.
- QAS cần **SIT và reconciliation**, PREPROD cần **rehearsal/operational gate**, PRD cần **import evidence + effective config + non-destructive smoke + monitoring**. Mỗi môi trường có **target client và snapshot** riêng.
- RC0 không chứng minh đúng client, không chứng minh effective configuration đúng baseline và không chứng minh FI/MM posting đúng. Master data/roles/endpoints còn là prerequisites cần kiểm riêng.

### Bài 2

- GR: **Nợ Inventory `150100` 6.000.000 / Có GR/IR `191100` 6.000.000**, stock +**60 EA**.
- IR: **Nợ GR/IR `191100` 6.000.000 + Nợ VAT đầu vào 600.000 / Có Vendor/AP 6.600.000**. Sau IR theo baseline: `191100` net **0**, stock **60 EA**, Inventory +**6.000.000**, AP open **6.600.000**.
- Ca D: `191100` **Có 6.000.000**, `191199` **Nợ 6.000.000**; tổng hai account net 0 nhưng từng account không đúng, nên chưa đạt.
- Bằng chứng: PO/item, material document/year/item `101`, FI document GR, logistics invoice/year, FI document IR và G/L lines, vendor AP open item, import/config evidence, test run/client/build.

### Bài 3

- Thiếu dependency: kiểm import order, grouping effective và accounting keys; owner **Basis + MM/FI**; sửa dependency rồi rerun.
- Sai client: kiểm target client và type client-dependent/cross-client; owner **Basis/change manager**, xác minh lại config đúng client trước test.
- Master material chưa sẵn: **data owner + MM functional** chuẩn bị hợp lệ, không gán tất cả cho transport; retest trên fixture mới sau sửa dữ liệu.
- PREPROD bị ghi đè: kiểm collision và request history, **release/change manager + functional** xử lý config đúng, retest trong PREPROD; QAS sign-off cũ không phủ kết quả mới.

### Bài 4

- **NO-GO/HOLD** cho nghiệp vụ bị ảnh hưởng theo exit gate: effective G/L `191199` khác `191100` đã duyệt, dù import log không lỗi.
- Containment: chưa cho post luồng liên quan; thông báo cutover commander, FI/MM/Basis; preserve logs/config; điều tra client, dependencies, overwriting request và target records.
- Recovery: review correction transport hoặc phương án restore được duyệt, kiểm effective config `191100`, chạy smoke an toàn, nhận approval trước resume. Finance không thể đơn phương bỏ qua hard control chỉ vì deadline.

### Bài 5

- QAS pass là bằng chứng **của `S1Q/210` và build đã test**, không chứng minh `S1R/410` có cùng config. PRD chỉ pass khi import/effective config/smoke đã được xác minh ở PRD.
- Nếu chưa có chứng từ thật phù hợp, đặt case `PENDING-FIRST-REAL-TRANSACTION` với **owner, trigger, deadline, cách theo dõi** thay vì giả `Passed`.
- Regression: thử nhóm vật tư/valuation class khác, plant khác thuộc phạm vi, reverse GR/IR, price difference, VAT/AP hoặc role negative test phù hợp với impact assessment.

</details>

## 14. Checklist trước và sau chuyển

- [ ] Có **business requirement, configuration baseline, change ID, owner, approval, test assertions** đúng phạm vi.
- [ ] Landscape và target SID/client, client-dependent/cross-client scope và transport route được xác minh.
- [ ] Phân biệt Customizing, Workbench, master data, transactions, interfaces, roles, number ranges và dữ liệu cần xử lý thủ công.
- [ ] Mỗi transport có object list, dependencies, sequence, conflict/overwrite assessment và transport release evidence.
- [ ] DEV đã unit test; QAS đã SIT/negative/regression và FI/MM đối chiếu theo G/L/PO item.
- [ ] PREPROD (nếu có) đã thực hiện rehearsal, thử thời lượng import, jobs/interfaces/roles, recovery decisions.
- [ ] PRD có freeze/approval, cửa sổ import, người thực hiện, log và decision point rõ ràng.
- [ ] Import status và return code được **đọc và giải thích**, không dùng RC0/RC4 làm tiêu chí hoàn thành nghiệp vụ duy nhất.
- [ ] Effective config trong client đích khớp baseline, G/L master/material/BP/period và endpoint sẵn sàng.
- [ ] Smoke test production không tự tạo chứng từ tài chính giả, không chạy thanh toán trái quy trình.
- [ ] Bút toán mẫu có **Inventory `150100` Nợ 6m**, **GR/IR `191100` Có 6m ở GR, Nợ 6m ở IR**, **AP Có 6,6m**, stock +60 EA.
- [ ] Regression bao phủ account determination liên quan, reversal, VAT/AP, role, interface và data load theo impact.
- [ ] Khi có fail, defect/incident được ghi; xử lý root cause, retest trên fixture mới, không bù số hoặc ghi đè dữ liệu để che lỗi.
- [ ] Recovery/forward-fix có decision owner; không xem transport rollback như nút undo bảo đảm an toàn.
- [ ] Go/no-go, outstanding risk, first-real-transaction check, hypercare owner và lịch bàn giao đều có dấu vết.

**Nguyên tắc kết luận:** chuyển cấu hình thành công là một chuỗi gồm **đúng thay đổi → đúng transport và thứ tự → đúng target system/client → đúng cấu hình có hiệu lực → đúng chứng từ và bút toán sau chuyển**. Nếu thiếu mắt xích kiểm chứng nào, phải ghi trạng thái còn chờ hoặc thất bại tương ứng; không dùng một import log màu xanh để thay kết quả nghiệm thu liên phân hệ.
