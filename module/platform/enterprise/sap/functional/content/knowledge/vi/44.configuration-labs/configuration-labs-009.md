# Lập hồ sơ giải pháp gồm yêu cầu, cấu hình, dữ liệu, test case và bằng chứng

## 1. Mục tiêu của bài thực hành

Trong dự án SAP, một giải pháp không được coi là đã sẵn sàng chỉ vì chuyên viên Functional cấu hình xong một màn hình hoặc người dùng thực hiện thành công một giao dịch. Cần chứng minh rằng **yêu cầu đã được hiểu đúng**, **quy tắc cấu hình có chủ sở hữu**, **dữ liệu phục vụ kiểm thử phù hợp**, **kịch bản kiểm thử bao phủ cả ngoại lệ** và **bằng chứng chứng minh kết quả thật**. Năm yếu tố đó phải nối với nhau thành một **hồ sơ giải pháp** có khả năng truy vết.

Bài thuộc chương **Thực hành cấu hình** của **SAP_FUNCTIONAL**. Phạm vi dịch vụ là cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Vì thế, hồ sơ trong bài không chỉ mô tả thiết lập tại MM hoặc QM mà còn kiểm tra **hệ quả chứng từ MM–QM–FI/CO** và các điều kiện bàn giao.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Tạo cấu trúc hồ sơ giải pháp theo chuỗi **requirement → design/configuration → test data → test case → evidence → acceptance**.
2. Chuyển một yêu cầu ngôn ngữ nghiệp vụ thành **quy tắc có điều kiện, đầu vào, kết quả kỳ vọng và ngoại lệ kiểm thử được**.
3. Lập danh mục cấu hình, dữ liệu chủ và chứng từ, xác định **owner, version, phạm vi tổ chức, điều kiện tiên quyết**.
4. Viết SIT/UAT test cases có số liệu đối soát, kiểm tra âm tính, phân quyền và kiểm tra liên phân hệ.
5. Lưu **bằng chứng đáng tin cậy**, liên kết defect và quyết định phê duyệt, đánh giá rủi ro trước khi vận chuyển cấu hình.
6. Bàn giao gói hồ sơ đủ để một người kiểm thử khác có thể **thực hiện lại** mà không cần đoán giả định.

> **Giới hạn môi trường:** SAP ERP/ECC, SAP S/4HANA và các triển khai Fiori/QM/MM/FI có thể khác về giao diện, app, cách xác định tài khoản và kiểm soát workflow. Những ID, ngưỡng, bút toán và dòng kiểm thử bên dưới là **mô hình đào tạo giả định**, không phải mã/chứng từ đã tồn tại trong một hệ thống thực. Bài tập không yêu cầu thay đổi production, không hướng dẫn bỏ qua phân quyền hoặc ghi trực tiếp vào bảng SAP.

## 2. “Hồ sơ giải pháp” phải trả lời những gì?

Hồ sơ giải pháp (*solution dossier*) là tập tài liệu có kiểm soát nhằm chứng minh **một yêu cầu nghiệp vụ được thiết kế, triển khai và kiểm chứng ra sao**. Nó có thể được quản lý bằng công cụ quản trị yêu cầu, hệ thống quản lý test, tài liệu có version hoặc gói bàn giao dự án; **không nhất thiết là một file duy nhất**.

| Thành phần | Câu hỏi phải trả lời | Sản phẩm đầu ra |
|---|---|---|
| **Yêu cầu** | Quy trình nào, điều kiện nào, kết quả nào được kỳ vọng? | Requirement ID, acceptance criteria, owner |
| **Thiết kế/cấu hình** | Điều kiện nghiệp vụ được thực thi ở đâu và theo thiết lập nào? | Configuration register, phương án, quyết định thiết kế |
| **Dữ liệu** | Cần master, tổ chức, chứng từ và các giá trị đầu vào nào? | Data dictionary và test dataset có baseline |
| **Test case** | Hành động nào sẽ chứng minh yêu cầu đạt/chưa đạt? | Test steps, expected results, negative oracle |
| **Bằng chứng** | Từ đâu chứng minh chứng từ và bút toán đã/không phát sinh? | Evidence ID, tài liệu truy vết, kết quả thực tế |
| **Quản trị thay đổi** | Ai duyệt, sửa lỗi nào, vận chuyển phiên bản nào, rollback thế nào? | Defect log, approval, transport/deployment record |

Một lời khẳng định như “QM đã chạy đúng” **không đủ**. Cần truy ra **inspection lot nào**, tham chiếu **goods receipt nào**, quyết định **usage decision** nào và material document nào chứng minh stock đã đổi.

### 2.1. Sơ đồ truy vết hai chiều

~~~mermaid
flowchart LR
    A["RQ: Yêu cầu được duyệt"] --> B["DES/CFG: Thiết kế và cấu hình"]
    B --> C["DATA: Master + giao dịch giả lập"]
    C --> D["TC: SIT/UAT test case"]
    D --> E["EV: Bằng chứng thực tế"]
    E --> F{"Đạt acceptance criteria?"}
    F -->|Có| G["Sign-off + version baseline"]
    F -->|Không| H["Defect + RCA + corrective action"]
    H --> B
    G --> I["Transport / triển khai có kiểm soát"]
~~~

Đường kiểm soát có **hai chiều**:

- **Từ yêu cầu đến test:** mọi yêu cầu quan trọng phải có cấu hình/thiết kế hoặc lý do vì sao không cấu hình, bộ dữ liệu và một hay nhiều test case.
- **Từ chứng từ lỗi về yêu cầu:** một test FAIL phải chỉ ra rule nào, cấu hình nào, dữ liệu nào và evidence nào tạo ra chênh lệch.

Nếu một screenshot không liên kết với test case, user/role, thời điểm và chứng từ, screenshot đó **không đủ thay thế kết luận kiểm thử**.

## 3. Thông tin kiểm soát bắt buộc ở đầu hồ sơ

Trước khi lập danh sách bước cấu hình, ghi một trang **control header**:

| Trường | Ví dụ điền trong bài |
|---|---|
| Solution ID | **SOL-P2P-QM-001** |
| Tên giải pháp | **Kiểm tra chất lượng nhận nguyên vật liệu mua và đối soát FI** |
| Phạm vi | C001 / VN01, MM Purchasing, Inventory Management, QM và FI-AP |
| Phiên bản hồ sơ | **v1.0 – DRAFT FOR SIT** |
| Business owner | Trưởng phòng mua hàng và quản lý chất lượng |
| Functional owner | MM/QM Functional; FI Functional cùng đánh giá ảnh hưởng |
| Test owner | SIT lead, UAT key users theo phân hệ |
| Kiến trúc | Một hệ thống SAP mẫu, không giả định EWM hay middleware |
| Các giả định | VND, EA, stock-valuated PO, không thuế/tỷ giá/phí, QM active |
| Không thuộc phạm vi | Payment run, sản xuất, bán hàng, thuế, hợp nhất và actual costing |
| Phụ thuộc | Master data được duyệt, kỳ FI mở, quyền thực hiện, cấu hình tài khoản |
| Approval gate | Thiết kế → SIT → UAT → transport → kiểm tra sau triển khai |

Đừng để trạng thái “v1.0” gây hiểu nhầm đã chạy SIT. **Trạng thái tài liệu** (DRAFT/REVIEWED/APPROVED) phải tách khỏi **trạng thái kiểm thử** (NOT RUN/PASS/FAIL/BLOCKED).

### 3.1. Đóng phạm vi để người kiểm thử không tự suy diễn

Ghi rõ:

- **Company code, plant, purchasing organization, storage location, valuation area**, ledger và currency.
- Phân hệ nào sở hữu từng sự kiện: MM cho PO/GR/invoice, QM cho kiểm tra/UD, FI cho accounting postings.
- Điều kiện kích hoạt: **GR tham chiếu PO**, material–plant có inspection setup phù hợp, invoice tham chiếu GR.
- **Đầu ra bắt buộc** ở từng bước: PO history, material document, inspection lot, results, UD, stock posting, FI accounting document khi nghiệp vụ có định giá.
- Các bước **không kỳ vọng**: PO được tạo không nhất thiết tạo FI posting; UD không tự là chứng từ thanh toán; sample kiểm tra không được suy ra tự động là lượng scrap.

## 4. Bộ dữ kiện thực hành xuyên suốt

Giả định nhóm dự án cần thiết kế một luồng **mua nguyên vật liệu → nhận hàng vào quality inspection → kiểm tra → quyết định stock posting → đối chiếu hóa đơn nhà cung cấp**. Đây là **một tình huống duy nhất**, không cộng dồn các bộ số độc lập bên dưới.

### 4.1. Dữ liệu nghiệp vụ đã chốt

| Thuộc tính | Giá trị giả định |
|---|---|
| Company code / plant | **C001 / VN01** |
| Purchasing organization / storage location | **P001 / 0001** |
| Company code currency | **VND** |
| Vật tư, đơn vị cơ sở | **RM-410**, **EA** |
| Supplier | **SUP-410** |
| Purchase order | **4500004101**, item **10** |
| PO quantity và unit price | **100 EA × 200.000 VND/EA** |
| PO net amount | **20.000.000 VND** |
| First goods receipt | **60 EA** vào **15/01/2027**, movement thông dụng **101** tham chiếu PO |
| Material document | **5000004101 / 2027 / 001** (ID minh họa) |
| Batch tại GR | **B27-410** |
| QM inspection | **Inspection origin 01**, lot **IL-4101** (mã giả định) |
| Sample | **10 EA**, giả định **không phá hủy mẫu** |
| Kết quả thực hành được duyệt | Từ tổng 60 EA: **50 EA** chuyển unrestricted, **10 EA** chuyển blocked qua stock posting được phép |
| Supplier invoice | **60 EA × 200.000 VND/EA = 12.000.000 VND** |
| Invoice number | **5100004101 / 2027** (mã giả định) |
| FI giả định | Valuated stock, PO/GR invoice theo chuẩn MM/FI đã thiết lập; không VAT, phí, discount, FX hoặc price difference |
| Thanh toán | **Chưa thanh toán**; AP còn mở sau invoice |
| Số tồn trước chuỗi | **0 EA** RM-410 trong phạm vi plant/storage location/batch đang xét |

**Điểm cốt lõi về số lượng:** PO 100 EA nhưng mới GR **60 EA**, vì vậy theo giả định chưa có GR/return khác thì **40 EA vẫn chưa nhận**. QM stock posting **không tạo thêm 60 EA**: nó đổi **loại tồn** của chính 60 EA đã nhận. Mẫu 10 EA được lấy để kiểm tra không làm giảm stock trong bài toán vì giả định không phá hủy và không có goods movement tiêu hao mẫu.

### 4.2. Kết quả số học dùng làm oracle

~~~text
PO net              = 100 EA x 200.000 VND/EA = 20.000.000 VND
GR received         =  60 EA x 200.000 VND/EA = 12.000.000 VND
PO not yet received = 100 EA - 60 EA          = 40 EA

After GR, before QM stock posting:
  Quality inspection stock                    = 60 EA
  Unrestricted-use stock                       =  0 EA
  Blocked stock                                =  0 EA

After approved QM stock posting:
  Quality inspection stock                    =  0 EA
  Unrestricted-use stock                       = 50 EA
  Blocked stock                                = 10 EA
  Total RM-410 stock in scope                  = 60 EA

Supplier invoice amount                       = 12.000.000 VND
AP open after invoice (not paid)              = 12.000.000 VND
~~~

Theo giả định **valuated GR** và account assignment phù hợp, có thể dùng bridge minh họa:

| Sự kiện | Tác động dự kiến ở FI theo bản chất | Giới hạn diễn giải |
|---|---|---|
| PO phát hành | Chưa có định khoản hàng tồn thực tế chỉ vì tạo PO | Commitment/CO nếu có phải ghi riêng |
| GR 60 EA | Giá trị inventory tăng **12.000.000 VND**, đối ứng GR/IR phù hợp | Tài khoản chính xác tùy valuation/account determination |
| QM UD/stock posting | Chuyển stock type 50/10 EA, tổng vật tư vẫn 60 EA | Không tự giả định có FI posting mới cho thay đổi stock type trong cùng valuation scope |
| MM Invoice Verification | GR/IR và AP được phản ánh với **12.000.000 VND** theo kịch bản không chênh giá/thuế | Phải kiểm tra FI document; không coi MIRO screen saved là bằng chứng post |
| Chưa thanh toán | AP vẫn là khoản nợ mở theo FI | Không có payment/clearing document trong phạm vi |

**Thông số là target để kiểm thử, không phải số chứng từ chắc chắn do SAP sinh.** Nếu number range thực tế tạo ID khác, ghi số thực vào evidence nhưng giữ **business references**. Không “ép” số chứng từ thực tế khớp mã ví dụ.

## 5. Chuyển yêu cầu thành tiêu chí nghiệm thu

Viết yêu cầu bằng ngôn ngữ kiểm tra được. Mỗi dòng phải có **RQ ID, business rule, precondition, kết quả mong đợi và mức ưu tiên**.

| RQ | Yêu cầu nghiệp vụ | Acceptance criteria | Mức |
|---|---|---|---|
| **RQ01** | PO được phát hành hợp lệ trước khi GR | PO 4500004101/10 có supplier, material, plant, qty, price và release status được duyệt | Must |
| **RQ02** | GR chỉ được post với tham chiếu PO phù hợp | Có material document ghi **60 EA** và PO history nhận **60 EA**; không có duplicate | Must |
| **RQ03** | Nhận hàng tạo kiểm tra QM khi điều kiện active | Có inspection lot origin **01**, link đúng GR/PO, material, plant, batch | Must |
| **RQ04** | Stock ban đầu được quản lý ở quality inspection | Sau GR và trước quyết định, **60 EA quality inspection**, không đếm là unrestricted | Must |
| **RQ05** | QM ghi nhận kết quả kiểm tra có tham chiếu | Đủ kết quả đặc tính bắt buộc, sample 10 EA và status record hợp lệ | Must |
| **RQ06** | UD được thực hiện bởi vai trò đúng | Có UD code, người thực hiện, thời gian và reason theo policy; role không hợp lệ không tự duyệt | Must |
| **RQ07** | Stock posting đúng phân bổ được duyệt | 50 EA unrestricted + 10 EA blocked, **quality 0**, tổng **60 EA** | Must |
| **RQ08** | Invoice khớp GR/PO được ghi nhận | Invoice 60 EA/12 triệu; có chứng từ FI-AP hợp lệ, không chênh giá hoặc thuế theo giả định | Must |
| **RQ09** | AP và GR/IR đối soát đúng | AP 12 triệu còn mở; GR/IR được đối soát với receipt/invoice hợp lệ | Must |
| **RQ10** | Không cho xuất dùng blocked stock trái thiết kế | Người dùng không thể chuyển 10 EA blocked sang unrestricted hoặc xuất bán trái rule/role | Must |
| **RQ11** | Retry hoặc đảo nghiệp vụ không tạo lượng/giá trị trùng | Có original/reversal reference và số ròng đúng, hoặc xử lý retry idempotent | Must |
| **RQ12** | Dữ liệu và chứng từ có audit trail kiểm chứng được | Test case nối tới material doc, lot, UD, FI doc, user/timestamp và status | Must |

**Đặt tên “Must” không tự tạo ra chức năng SAP.** RQ10, RQ11 cần xác nhận cách hệ thống ngăn movement/kiểm soát quyền và giao diện trong phạm vi triển khai. Nếu chưa có cơ chế, ghi gap và trình chủ nghiệp vụ duyệt phương án trước khi test PASS.

### 5.1. Ví dụ một yêu cầu chưa đạt và bản viết lại

**Yêu cầu mơ hồ:** “Hàng nhập phải được QM kiểm tra và đưa vào kho hợp lệ.”

**Yêu cầu kiểm thử được:** “Khi material RM-410 ở plant VN01 có inspection type phù hợp và GR 60 EA được post từ PO 4500004101/10, hệ thống phải tạo inspection lot origin 01 tham chiếu đúng GR. Trước stock posting, 60 EA thuộc quality inspection. Sau khi người có quyền ra quyết định và stock posting 50/10 được hoàn tất, 50 EA phải thuộc unrestricted, 10 EA thuộc blocked, tổng stock vẫn 60 EA. Các material documents và trạng thái phải truy được từ lot và PO.”

Giải pháp không phải “thêm nhiều chữ”, mà là **chỉ rõ trigger, rule, dữ liệu, trạng thái và bằng chứng**.

## 6. Hồ sơ cấu hình: ghi cái gì thay vì chụp toàn bộ SPRO?

Một cấu hình chỉ có ý nghĩa khi biết **vì sao, áp dụng cho đâu, phụ thuộc gì và có ảnh hưởng tới chứng từ nào**. Hồ sơ nên ghi **thiết lập cần xác minh**, không mặc định mọi bước đều phải thay đổi trong dự án.

| CFG | Phân hệ/nhóm thiết lập | Ý nghĩa trong tình huống | Rule liên quan | Bằng chứng cấu hình |
|---|---|---|---|---|
| **CFG01** | Enterprise structure / purchasing | C001, VN01, P001, storage location và tổ chức mua đúng mapping | RQ01–RQ02 | Assignment/config snapshot có version |
| **CFG02** | Material master / plant QM view | Inspection type cho GR mua hàng active và điều kiện tạo lot | RQ03–RQ04 | Material–plant settings, ngày hiệu lực |
| **CFG03** | QM inspection plan, master inspection characteristics | Đặc tính cần kiểm tra, operation, sampling và validity | RQ05 | Plan/characteristic key, status, valid-from |
| **CFG04** | QM sampling procedure | Sample 10 EA trong dataset, điều kiện đánh giá phù hợp | RQ05 | Sampling parameters và quy tắc xác định sample |
| **CFG05** | QM usage decision/catalog/stock posting | UD code và stock posting choices được cho phép | RQ06–RQ07 | Decision rule/status và stock posting log |
| **CFG06** | MM movement và stock type | GR 101 theo PO và chuyển stock type qua chứng từ liên quan | RQ02, RQ04, RQ07 | Movement/stock controls đúng mô hình |
| **CFG07** | MM invoice verification | GR-based IV, PO/GR reference và tolerances | RQ08–RQ09 | Invoice verification rules và block design |
| **CFG08** | FI/MM valuation và account determination | Định giá receipt, GR/IR và AP cho vật tư/nhà cung cấp | RQ08–RQ09 | GL mappings, FI posting evidence |
| **CFG09** | Roles/authorization | Người post GR, record results, UD, stock posting, invoice | RQ06, RQ10, RQ12 | Role matrix, authorization test record |
| **CFG10** | Integration/processing controls nếu có | Chống double-post, retry/reversal và message trace | RQ11 | Interface key, target document, replay log |

Các giá trị cụ thể của **inspection type, inspection plan, stock posting, field selection, posting account và tolerance key** phải lấy từ hệ thống mục tiêu và được owner xác nhận; **không tự đoán** rằng một transaction code đơn lẻ đủ đại diện cấu hình. Nếu dự án không có middleware, ghi CFG10 là **internal posting / no external interface** và test chống lặp ở mức nghiệp vụ phù hợp.

### 6.1. Mẫu ghi một configuration decision

~~~yaml
# Mẫu nhật ký thiết kế dự án, không phải payload/API SAP chuẩn.
configId: CFG02
requirementIds: [RQ03, RQ04]
module: SAP_QM
businessObject: MATERIAL_PLANT_INSPECTION_SETUP
scope:
  plant: VN01
  material: RM-410
requiredBehavior: CREATE_LOT_ON_PO_GOODS_RECEIPT_WHEN_CONDITIONS_APPLY
selectedDesign: QM_INSPECTION_ORIGIN_01
currentValue: TO_BE_VERIFIED_IN_TARGET
targetValue: TO_BE_APPROVED
dependencies: [CFG01, CFG03, CFG04, CFG06]
owner: QM_FUNCTIONAL
approvalStatus: DRAFT
transportOrChangeRef: NOT_ASSIGNED
evidenceRef: EV-CFG02
~~~

Lưu ý **currentValue** và **targetValue** không được điền bịa khi chưa đọc cấu hình thực tế. Các mã trên là **mã quản trị hồ sơ** để truy vết, không phải trường cấu hình SAP sẵn có.

### 6.2. Ma trận tác động trước khi vận chuyển

| Đối tượng | Có thể chịu ảnh hưởng của thay đổi | Cách kiểm tra |
|---|---|---|
| Material/plant cùng nhóm | Inspection type active có thể tác động tới GR mới | Regression với vật tư ngoài scope được chấp thuận |
| Inspection plan version | Kế hoạch có hiệu lực theo ngày, status và operation | Kiểm tra valid-from/valid-to, release của plan |
| PO/GR đã tồn tại | Có thể đã lưu dữ liệu chứng từ/lot từ cấu hình cũ | Không suy rằng transport sẽ tái tạo lot lịch sử |
| FI account determination | Có thể ảnh hưởng các movement mới, GL/valuation khác | SIT thêm ví dụ valuated/non-valuated có phê duyệt |
| Workflow/role | Người dùng có thể mất/được thêm quyền stock posting hoặc UD | Test role tích cực và tiêu cực |
| Tích hợp và báo cáo | Các thông điệp/trường/cấu trúc kết quả có thể đổi | Kiểm tra target, refresh, lỗi mapping và rollback plan |

**Quy tắc thay đổi:** phải tách **ngăn sai lệch trong giao dịch mới** với **xử lý chứng từ đã phát sinh**. Sửa master/configuration không tự điều chỉnh mọi material/FI documents lịch sử.

## 7. Hồ sơ dữ liệu: master, giao dịch và đầu ra

### 7.1. Master data và giá trị nền

| DATA | Loại | Thuộc tính cần chuẩn bị | Kiểm tra trước khi chạy |
|---|---|---|---|
| **DATA01** | Company/plant/storage location | C001/VN01/0001, local currency VND | Quan hệ tổ chức và valuation được chấp thuận |
| **DATA02** | Material master | RM-410, base UoM EA, plant VN01, procurement/valuation/QM data | Không bị block, inspection setup phù hợp |
| **DATA03** | Supplier/BP master | SUP-410, company/purchasing org view, payment terms | Có quyền giao dịch, công nợ và tax setup hợp lệ |
| **DATA04** | QM master data | Inspection plan, characteristics, sampling, decision catalog | Validity/status và cách chọn plan được kiểm chứng |
| **DATA05** | Pricing/accounting setup | Giá 200.000 VND/EA, định giá receipt, GL/GRIR/AP | GL và FI posting period mở theo kịch bản |
| **DATA06** | User/role | Buyer, GR clerk, QM inspector, UD approver, invoice clerk, read-only | Tách quyền và user test, không dùng tất cả bằng superuser |

### 7.2. Transaction data và khóa tham chiếu

| DATA | Input hoặc output | Khóa kiểm chứng | Kết quả cần lưu |
|---|---|---|---|
| **DATA07** | PO input | 4500004101/10, C001/VN01/P001 | 100 EA, 200.000 VND/EA, released |
| **DATA08** | GR event | Material document/year/item + PO item | 60 EA, batch B27-410, material document đã post |
| **DATA09** | QM inspection lot | Lot number + origin + GR reference | Lot origin 01, status/results linked |
| **DATA10** | QM stock posting | Lot/UD + movement document reference | Unrestricted 50, blocked 10, quality 0 |
| **DATA11** | MM invoice | Invoice document/year, PO/GR reference | 60 EA, 12.000.000 VND; FI/AP reference |
| **DATA12** | FI accounting result | Accounting document, company code, fiscal year, ledger, line item | Inventory/GRIR/AP theo giả định, AP còn mở |

**Tách giá trị cố định khỏi ID do SAP tự sinh.** PO và chứng từ ví dụ là nhãn đào tạo. Khi chạy test thật, người kiểm thử có thể dùng một PO khác và ghi **actual IDs** vào nhật ký; điều kiện số lượng, tiền tệ, status và tham chiếu phải giữ giống dataset được duyệt.

### 7.3. Tiêu chuẩn dữ liệu sạch

1. Không dùng vật tư có tồn đầu kỳ khác **0 EA** nếu test đang kiểm bảo toàn lượng theo bộ dữ kiện, trừ khi chụp baseline và tính phần chênh ròng.
2. Nếu PO đã có GR hoặc invoice trước test, ghi rõ prior history; **không giả định** open quantity vẫn 100 EA.
3. Với batch-managed material, mọi báo cáo stock phải cùng **material–plant–storage location–batch–stock type**.
4. Khi so FI, dùng cùng **company code, ledger, currency type và fiscal period**; không cộng tiền VND với document currency khác.
5. Nếu inspection sample bị hủy/phá hủy hoặc được post movement riêng, phải đổi baseline và expected stock; **không dùng lại oracle 60 EA** của tình huống không phá hủy.
6. Dữ liệu UAT/SIT phải tránh thông tin nhạy cảm thật của khách hàng/nhà cung cấp nếu không được phép; dùng dữ liệu được cấp quyền hoặc ẩn danh có kiểm soát.

## 8. Thiết kế bộ kiểm thử SIT và UAT

### 8.1. Phân biệt mục đích

**SIT (System Integration Testing)** kiểm chứng liên kết MM Purchasing → Inventory Management → QM → FI, kể cả trạng thái posted, mapping giá trị, lỗi cấu hình và rollback/reversal. **UAT (User Acceptance Testing)** kiểm chứng người sử dụng có thể vận hành quy trình được phê duyệt, đọc exception, có đúng quyền ra quyết định và đạt tiêu chí nghiệp vụ.

SIT có thể do IT/Functional thực hiện với business review; UAT nên có chủ nghiệp vụ/key user xác nhận. **Không gán PASS cho UAT chỉ vì SIT đã PASS**: cùng đầu ra kỹ thuật có thể không phù hợp cách vận hành hoặc quyền thực tế.

### 8.2. Ma trận test case đã thiết kế

Mỗi test thực thi với **dataset độc lập hoặc trạng thái được reset có kiểm soát**. Các dòng sau nêu **expected**, chưa phải kết quả chạy thật.

| TC | Yêu cầu | Kịch bản và dữ liệu | Expected result / negative oracle |
|---|---|---|---|
| **TC01** | RQ01 | Tạo/release PO 100 EA × 200.000 | PO hợp lệ 20 triệu; chưa mặc nhiên có FI stock posting |
| **TC02** | RQ02 | GR 60 EA tham chiếu PO item 10 | Material doc 60 EA, PO history đúng, không post trùng |
| **TC03** | RQ03 | GR khi inspection active | Lot origin 01, link đúng material/plant/PO/GR/batch |
| **TC04** | RQ04 | Sau GR trước UD | Quality 60, unrestricted 0, blocked 0 trong scope |
| **TC05** | RQ05 | Record characteristic results trên sample 10 EA | Results gắn lot/operation/characteristic, status đúng |
| **TC06** | RQ06 | Người có quyền ra UD theo policy | UD code, approver/time và quyết định được lưu |
| **TC07** | RQ07 | Stock posting 50 EA unrestricted, 10 EA blocked | Quality 0, unrestricted 50, blocked 10; tổng 60 |
| **TC08** | RQ08 | Invoice đúng 60 EA × 200.000 | Invoice/FI posting 12 triệu, đúng tham chiếu GR/PO |
| **TC09** | RQ09 | Đọc FI/PO history sau invoice | AP open 12 triệu, GR/IR đối soát theo thiết kế |
| **TC10** | RQ10 | Cố issue 10 EA từ blocked stock bằng role không được phép | Bị từ chối ở bước quy định; không có material doc trái phép |
| **TC11** | RQ06 | User thiếu quyền cố ra UD | Không thực hiện UD trái quyền; giữ log/lý do |
| **TC12** | RQ03 | GR khi material–plant không đủ điều kiện inspection | Không kỳ vọng lot **theo kịch bản đó**; kiểm chứng stock và FI theo rule riêng |
| **TC13** | RQ05 | Thiếu một characteristic bắt buộc | UD/posting bị kiểm soát đúng policy; không tự suy được hard block nếu không thiết kế |
| **TC14** | RQ07 | Stock posting chưa hoàn tất sau UD | Không tự báo stock unrestricted 50 nếu thiếu material movement |
| **TC15** | RQ08 | Invoice quantity 65 EA trong khi GR 60 EA | Tolerance/block/posting behavior theo rule đã phê duyệt, không mặc định luôn chặn |
| **TC16** | RQ08 | Invoice price 210.000 thay vì 200.000 VND/EA | Phân loại chênh giá **600.000 VND** cho 60 EA, kiểm tra tolerance/price difference |
| **TC17** | RQ11 | Đảo GR khi chưa/có downstream tương ứng | Chỉ đảo hợp lệ; original/reversal refs và stock/FI ròng đúng |
| **TC18** | RQ11 | Retry event đã commit qua interface nếu có | Không tạo duplicate target document, giữ correlation |
| **TC19** | RQ09 | FI posting date vào kỳ đóng | Posting bị kiểm soát theo thiết lập; không có FI doc post trái kỳ |
| **TC20** | RQ12 | User view-only mở chứng từ nguồn và output | Xem được theo quyền nhưng không thực hiện thay đổi |
| **TC21** | RQ07 | Chuyển một phần stock theo từng lần được phép | Tổng ròng đúng, không double-post và status còn chờ đúng |
| **TC22** | RQ12 | Kiểm tra document flow và evidence sau toàn chuỗi | Truy được PO → GR → lot/UD/stock → invoice → FI |

**Các negative/boundary test ngoài dataset chuẩn phải có chứng từ và baseline riêng.** TC16 tính đơn giản: 60 × (210.000 − 200.000) = **600.000 VND**, tỷ lệ 5% theo PO unit price. Expected chính xác “post, block hay reject” phải lấy từ tolerance design/approval trước khi thực thi, không tự đưa ra câu trả lời cố định.

### 8.3. Mẫu một test case hoàn chỉnh: TC07

| Trường | Nội dung TC07 |
|---|---|
| Mục tiêu | Chứng minh **RQ07**: QM stock posting bảo toàn lượng GR |
| Precondition | TC02, TC03, TC05, TC06 đạt; inspection lot hợp lệ; quality stock 60 EA; không có movement khác |
| Role thực hiện | Người có quyền stock posting theo role matrix |
| Input | Lot IL-4101, material RM-410, plant VN01, batch B27-410; unrestricted **50 EA**, blocked **10 EA** |
| Action 1 | Mở lot và kiểm tra UD/status hiện hành |
| Action 2 | Thực hiện stock posting được phép cho hai lượng |
| Action 3 | Đọc chứng từ kho sinh ra và báo cáo stock cùng timestamp |
| Expected stock | Quality **0 EA**, unrestricted **50 EA**, blocked **10 EA** |
| Expected quantity invariant | 0 + 50 + 10 = **60 EA**, bằng GR net quantity |
| Expected evidence | Lot/UD ref, material document(s), before/after stock, user/time |
| Negative oracle | Không có posting 60 EA lần thứ hai; không có unrestricted 60 EA khi chỉ được duyệt 50 |
| Verdict | **NOT RUN** cho tới khi có bằng chứng thực tế; không báo PASS từ số minh họa |

### 8.4. BDD mô tả đúng hành vi

~~~gherkin
Feature: Kiểm tra và giải phóng tồn sau GR mua hàng
  # Scenario dữ liệu đào tạo, không phải script thực thi SAP chuẩn.

  Scenario: Chuyển stock theo quyết định QM đã duyệt
    Given C001 VN01 có RM-410 batch B27-410
      And GR tham chiếu PO được post 60 EA
      And inspection lot origin 01 có kết quả/UD hợp lệ
      And quality inspection stock còn 60 EA
    When người có quyền post 50 EA sang unrestricted
      And post 10 EA sang blocked theo thiết kế đã duyệt
    Then quality inspection stock còn 0 EA
      And unrestricted stock là 50 EA
      And blocked stock là 10 EA
      And tổng ròng các stock type vẫn là 60 EA
      And material documents tham chiếu được lot và event

  Scenario: Người không có quyền không được tự giải phóng tồn
    Given người dùng không có authorization cho action được bảo vệ
    When người đó thử post quality inspection sang unrestricted
    Then hệ thống từ chối action theo rule đã triển khai
      And không phát sinh material document được post trái phép
      And lượng ở từng stock type vẫn như baseline
~~~

## 9. Thiết kế bằng chứng: chứng minh kết quả thay vì kể lại

### 9.1. Một bằng chứng hợp lệ phải chứa gì?

| Thuộc tính | Nội dung tối thiểu |
|---|---|
| **Evidence ID** | Ví dụ EV-TC07-AFTER |
| **Liên kết** | Solution ID, requirement ID, testcase ID, test cycle |
| **Người/môi trường** | Tester, user role, environment/client, application |
| **Thời điểm** | Test execution timestamp, ngày posting và kỳ |
| **Dữ liệu nhận dạng** | Company/plant, PO/item, material document/year/item, lot, invoice/FI doc |
| **Actual result** | Số lượng, số tiền, stock type, trạng thái và message thực |
| **Cặp before/after** | Baseline và tình trạng sau giao dịch, nếu test kiểm tra thay đổi |
| **Nguồn tin cậy** | Chứng từ đã post, báo cáo có filter, log trạng thái, workflow history |
| **Kiểm soát tệp** | Người tạo, lần cập nhật, version, nơi lưu có quyền và tham chiếu |
| **Kết luận** | PASS/FAIL/BLOCKED, giải thích lệch và Defect ID nếu có |

Screenshot từ màn hình “Saved successfully” **không thay thế** kiểm chứng material document hoặc FI accounting document **đã post**. Một bằng chứng chất lượng có thể là **bộ nhiều thành phần**: màn hình nguồn, màn hình kết quả, document flow, FI line items và report snapshot.

### 9.2. Danh mục bằng chứng cho toàn chuỗi

| Evidence ID | Liên kết | Bằng chứng bắt buộc | Điều xác nhận |
|---|---|---|---|
| **EV01** | TC01/RQ01 | PO header/item + release status | 100 EA × 200.000, C001/VN01/SUP-410 |
| **EV02** | TC02/RQ02 | Material document + PO history | GR 60 EA đã post; PO open 40 EA |
| **EV03** | TC03/RQ03 | Inspection lot + GR reference | Origin 01, RM-410, plant, batch |
| **EV04** | TC04/RQ04 | Stock report trước UD với filters/time | Quality 60 EA, unrestricted 0 |
| **EV05** | TC05/RQ05 | Results/characteristics status | Ghi nhận sample/required characteristics |
| **EV06** | TC06/RQ06 | UD code + actor/time/audit | Người duyệt và quyết định hợp lệ |
| **EV07** | TC07/RQ07 | Material documents stock posting + report sau | 50 EA unrestricted, 10 EA blocked, quality 0 |
| **EV08** | TC08/RQ08 | MM invoice document + accounting link | 60 EA/12 triệu đã ghi sổ phù hợp |
| **EV09** | TC09/RQ09 | FI-AP open item + GR/IR reconciliation | AP 12 triệu còn mở |
| **EV10** | TC10–TC11/RQ06,RQ10 | Unauthorized action + no-side-effect evidence | Không có UD/stock movement trái quyền |
| **EV11** | TC17–TC19/RQ09,RQ11 | Reversal/retry/closed-period logs | Chống trùng và không post trái kỳ |
| **EV12** | TC22/RQ12 | End-to-end document flow + execution report | Có dấu vết xuyên MM–QM–FI |

**Đây là danh mục evidence cần thu thập, không phải bằng chứng đã được tạo.** Việc điền “EV07” trong hồ sơ không có nghĩa chứng từ stock posting đã thật sự tồn tại. Trong test report phải ghi rõ **NOT COLLECTED** cho mục chưa chạy.

### 9.3. Nguyên tắc lưu bằng chứng

- Tên tài liệu nên nhất quán, chẳng hạn **SOL-P2P-QM-001_TC07_EV07_AFTER_v1**, nhưng **tên tệp chỉ là quy ước**; phải lưu địa chỉ/tham chiếu thực trong công cụ quản lý hồ sơ.
- Ẩn thông tin cá nhân, số tài khoản ngân hàng, mã truy cập hoặc dữ liệu nhạy cảm không cần thiết; vẫn giữ khóa chứng từ đủ để kiểm tra bởi người được cấp quyền.
- Lưu screenshot báo cáo cùng **filter, company code, plant, fiscal period, currency, stock type và timestamp**.
- Khi sửa dữ liệu và chạy lại test, giữ bằng chứng **lần thất bại và lần retest**; không ghi đè file FAIL bằng PASS làm mất audit trail.
- Không chỉnh sửa ảnh chụp để thay số; khi cần làm rõ, ghi annotation có kiểm soát, lưu bản nguồn.

## 10. Ma trận truy vết yêu cầu – cấu hình – dữ liệu – test – bằng chứng

Một **Requirements Traceability Matrix (RTM)** giúp phát hiện yêu cầu chưa có kiểm thử và test không có lý do tồn tại.

| Requirement | Thiết kế/cấu hình | Dataset | Test case | Evidence dự kiến | Owner xác nhận |
|---|---|---|---|---|---|
| **RQ01** | CFG01, CFG07 | DATA01–03, DATA07 | TC01 | EV01 | MM buyer lead |
| **RQ02** | CFG01, CFG06 | DATA07–08 | TC02 | EV02 | MM Inventory lead |
| **RQ03** | CFG02, CFG03, CFG06 | DATA02, DATA04, DATA08–09 | TC03, TC12 | EV03 | QM lead |
| **RQ04** | CFG02, CFG06 | DATA08–09 | TC04 | EV04 | Warehouse/QM lead |
| **RQ05** | CFG03, CFG04 | DATA04, DATA09 | TC05, TC13 | EV05 | QM inspector lead |
| **RQ06** | CFG05, CFG09 | DATA06, DATA09 | TC06, TC11 | EV06, EV10 | QM authority |
| **RQ07** | CFG05, CFG06 | DATA08–10 | TC07, TC14, TC21 | EV07 | QM & warehouse |
| **RQ08** | CFG07, CFG08 | DATA05, DATA07–08, DATA11 | TC08, TC15–TC16 | EV08 | MM-IV & FI |
| **RQ09** | CFG07, CFG08 | DATA11–12 | TC09, TC19 | EV09, EV11 | FI controller |
| **RQ10** | CFG06, CFG09 | DATA06, DATA10 | TC10 | EV10 | Security & warehouse |
| **RQ11** | CFG06, CFG10 | DATA08, DATA10–12 | TC17–TC18 | EV11 | Integration & MM |
| **RQ12** | CFG09, CFG10 | DATA07–12 | TC20, TC22 | EV12 | Test lead |

**Đọc RTM theo hai chiều:** nếu RQ09 chưa có EV09, khả năng kiểm chứng FI còn thiếu; nếu một file evidence không có TC/RQ liên quan, phải hỏi bằng chứng đó dùng chứng minh điều gì. RTM chỉ chứng minh **coverage trên giấy**; trạng thái hoàn tất phải lấy từ test execution thực.

## 11. Quản lý test execution, defect và thay đổi

### 11.1. Trạng thái kiểm thử được sử dụng

| Status | Cách dùng |
|---|---|
| **NOT RUN** | Test case đã được thiết kế, chưa thực hiện |
| **IN PROGRESS** | Đang chạy; chưa đủ evidence để kết luận |
| **PASS** | Actual khớp **mọi acceptance criteria** bắt buộc, có evidence |
| **FAIL** | Actual khác expected đã phê duyệt, tạo defect hoặc exception |
| **BLOCKED** | Không chạy được vì dữ liệu, quyền, môi trường hoặc phụ thuộc |
| **NOT APPLICABLE** | Được duyệt rằng kịch bản không thuộc kiến trúc thực tế |

Không đổi FAIL thành PASS chỉ bằng cách sửa expected sau khi thấy actual. Nếu yêu cầu cần thay đổi, phải có **change request và phiên bản requirement mới**, sau đó đánh giá ảnh hưởng test và bằng chứng cũ.

### 11.2. Nhật ký defect nên ghi gì?

| Trường | Ví dụ minh họa, **không phải lỗi đã xảy ra** |
|---|---|
| Defect ID | DFT-410-01 |
| Liên kết | RQ07 / CFG05 / TC07 |
| Expected | Unrestricted 50, blocked 10, quality 0 |
| Actual giả lập | Unrestricted 60, blocked 0, quality 0 |
| Mức độ | Cần business owner đánh giá vì có thể giải phóng hàng sai chất lượng |
| Nghi ngờ | Sai tham số stock posting, user thao tác sai hoặc mapping của UD |
| Evidence | EV07-ACTUAL, document IDs và thời điểm |
| Hành động | Khoanh vùng stock đã di chuyển, đánh giá ảnh hưởng trước khi sửa |
| Retest | Tạo dataset/test run độc lập; chứng minh không double-post |
| Approval | QM owner + warehouse owner + MM Functional |

Ví dụ DFT-410-01 cho thấy một kiểm thử có thể phát hiện **rủi ro nghiệp vụ trọng yếu** ngay cả khi tổng stock vẫn **60 EA**. Do đó kiểm tra tổng số lượng **chưa đủ**; phải kiểm tra phân loại stock và quyền duyệt.

### 11.3. Tài liệu vận chuyển cấu hình và rollback

Một gói thay đổi nên có:

1. **Change request ID**, yêu cầu liên quan, business impact và người phê duyệt.
2. **Danh sách objects/transport** theo hệ thống DEV–QAS–PRD hoặc quy trình tương đương, thứ tự phụ thuộc và phiên bản.
3. **Pre-transport checks:** cấu hình hiện hành, dữ liệu chủ, phiên bản plan, role, các chứng từ open/posted có thể chịu tác động.
4. **Post-transport smoke tests:** chạy các test đại diện cho luồng thành công, quyền, ngoại lệ và đối soát FI/MM.
5. **Phương án rollback/compensating action:** xác định cấu hình có thể khôi phục không, đối tượng đã post sau change có cần xử lý riêng không.
6. **Cutover và sign-off:** môi trường, thời gian, người thực hiện, bằng chứng và điều kiện stop/go.

**Không hứa “rollback transport sẽ xóa các chứng từ đã post sau đó”.** Khôi phục cấu hình không đảo các nghiệp vụ FI/MM đã commit. Phải đánh giá riêng các chứng từ phát sinh giữa lúc triển khai và lúc quyết định rollback.

## 12. Kế hoạch nghiệm thu và quyết định go/no-go

### 12.1. Điều kiện đầu vào SIT/UAT

- Cấu hình mục tiêu được review, các trường còn **TO BE APPROVED** đã có quyết định.
- Master data đủ hiệu lực: material–plant, supplier, QM plan, sampling, pricing, FI GL và kỳ.
- Test users có role đúng; không dùng một superuser để thay bằng chứng SoD.
- Datasets độc lập, không có stock history làm lệch baseline không kiểm soát.
- Test cases, expected results, RTM và danh mục evidence được chốt phiên bản.
- Các phụ thuộc interface/transport đã hoàn tất theo thứ tự được phê duyệt.

### 12.2. Điều kiện ra và biên bản ký xác nhận

| Điều kiện | Quy tắc ra quyết định |
|---|---|
| Coverage | Tất cả requirement Must có test và evidence hợp lệ hoặc có exception được phê duyệt |
| Kết quả | Test Must không còn FAIL/BLOCKED ảnh hưởng quy trình trọng yếu khi go-live |
| Sai lệch | Không có unexplained variance về stock, FI/AP hoặc trạng thái QM |
| Phân quyền | Người thiếu quyền không thể bypass UD/stock posting theo quy tắc |
| Audit | Chứng từ nguồn–đích và trước/sau được lưu với số thực, timestamp và owner |
| Defect | Mọi lỗi còn mở có severity, owner, workaround và quyết định chấp thuận rủi ro |
| Cutover | Transport, smoke test, rollback/compensation và người trực hỗ trợ được xác nhận |

**Go/no-go là quyết định được phê duyệt**, không phải phép tính tự động từ số lượng test PASS. Một lỗi phát hành stock bị sai phân loại có thể buộc NO-GO dù phần lớn test khác PASS.

## 13. Chẩn đoán khi hồ sơ có số liệu không khớp

| Triệu chứng | Vấn đề ở đâu? | Bước kiểm tra |
|---|---|---|
| PO 100 EA nhưng GR chỉ 60 EA | Có thể là **partial receipt hợp lệ** | PO history, open quantity và tolerance, không báo lỗi mặc định |
| GR 60 EA nhưng không có lot | Inspection setup hoặc điều kiện QM chưa thỏa | Material QM view, lot origin, movement/plant/batch, plan validity |
| Lot có UD nhưng stock vẫn quality 60 | UD không đồng nghĩa stock posting hoàn thành | Stock posting status, material docs và stock report filters |
| Sau stock posting unrestricted 50, blocked 10 nhưng tổng báo 120 | Báo cáo cộng trùng GR và transfer hoặc sai grain | Net movements theo material document/item và stock type |
| Invoice 12 triệu nhưng FI/AP không thấy | Invoice có thể parked/blocked/error hoặc khác kỳ | Invoice posting status, FI accounting link, company code/period |
| GR/IR chưa clear sau invoice | Có partial invoice, amount difference, account rule hoặc timing | PO history, invoice docs, FI lines, GR/IR report |
| FI có hai accounting documents từ một attempt | Retry không idempotent hoặc khác event | Source event/correlation ID, original/reversal/target docs |
| User không có quyền vẫn chuyển stock | Role/backend authorization hoặc đường interface chưa kiểm soát | Truy user, log, movement document và design |
| QAS PASS nhưng PRD FAIL | Master/config, role, effective dates hoặc transport lệch | So change version, dependencies, organizational data |
| Evidence chụp số đúng nhưng thiếu lọc batch | Không đủ chứng minh stock của ca | Chụp lại với material–plant–storage location–batch–stock type |

**Nguyên tắc RCA:** bắt đầu bằng **chứng từ và trạng thái thực tế**. Đừng chỉnh cấu hình tùy hứng để ép kết quả giống oracle nếu oracle được viết sai hoặc dữ liệu test không còn đúng precondition.

## 14. Bài tập thực hành và tự đối chiếu

### Đề bài

**Câu 1.** Trình bày năm nhóm bắt buộc của hồ sơ giải pháp. Vì sao chỉ có screenshot cấu hình là chưa đủ?

**Câu 2.** Với PO 100 EA × 200.000 VND, GR 60 EA, tính PO net, GR value và lượng PO chưa nhận. Việc nhận 60 EA có nhất thiết là lỗi không?

**Câu 3.** Sau GR 60 EA, quyết định stock posting 50 EA unrestricted, 10 EA blocked và sample 10 EA không phá hủy: tồn quality, unrestricted, blocked và tổng còn bao nhiêu?

**Câu 4.** QM lưu UD ACCEPT nhưng stock report vẫn quality 60 EA. Ghi ba chứng từ/trạng thái cần đối chiếu trước khi đánh FAIL cho RQ07.

**Câu 5.** Một invoice 60 EA × 210.000 VND/EA tham chiếu GR 60 EA ở PO price 200.000. Tính chênh tiền và tỷ lệ; vì sao không tự kết luận luôn được post hay luôn bị block?

**Câu 6.** Một tester báo TC07 PASS chỉ dựa trên dòng message “Posting successful”, không lưu material document và báo cáo stock sau. Tại sao verdict không đáng tin?

**Câu 7.** Nếu transport đã lên production rồi rollback về cấu hình cũ, có thể tuyên bố toàn bộ FI/material documents post giữa hai thời điểm tự trở về trạng thái cũ không?

**Câu 8.** Requirement RQ09 có test TC09 nhưng EV09 chưa được thu thập. RTM đã đủ để phê duyệt go-live chưa?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **Yêu cầu, cấu hình/thiết kế, dữ liệu, test case, bằng chứng**; thêm approval/change control để bàn giao. Screenshot config không chứng minh trigger, role, FI posting hay stock thực tế đúng.
2. PO = **20.000.000 VND**; GR 60 EA = **12.000.000 VND**; chưa nhận **40 EA**. Partial receipt có thể hợp lệ theo PO/GR rule, chưa đủ bằng chứng lỗi.
3. Quality **0 EA**, unrestricted **50 EA**, blocked **10 EA**, tổng **60 EA**, vì chuyển stock type không tạo stock mới và sample không phá hủy.
4. Inspection lot/UD status; stock posting status; material document tham chiếu UD và stock report đúng batch/plant/timestamp.
5. Chênh = **60 × (210.000 − 200.000) = 600.000 VND**, tỷ lệ **5%**. Hành vi post, warning, payment block hoặc reject phụ thuộc tolerance/GR-based IV/đặc tả đã duyệt.
6. Chưa đủ **evidence của nghiệp vụ**. Phải đọc material docs, stock by type và quantity invariant, trạng thái FI nếu có; nếu không có bằng chứng, test vẫn NOT VERIFIED/BLOCKED theo quy định báo cáo chứ không tự PASS.
7. **Không.** Restore customizing không tự đảo posted documents. Cần phân loại impacted transactions, original/reversal references, điều chỉnh FI/MM và kế hoạch compensating action được duyệt.
8. **Chưa.** Có coverage ở mức thiết kế nhưng chưa có execution evidence. Phải thu EV09 hoặc có ngoại lệ được business owner phê duyệt theo điều kiện nghiệm thu, rồi mới cân nhắc sign-off.

</details>

## 15. Khung hồ sơ giải pháp có thể tái sử dụng

Một biểu mẫu ngắn, để nhóm Functional điền cho bất kỳ quy trình MM, SD, PP, QM hoặc FI/CO:

~~~text
SOLUTION DOSSIER
1. DOCUMENT CONTROL
   - Solution ID, version, status, owners, reviewer, date, approval
2. BUSINESS SCOPE
   - Company code, plant, ledger, org, business event, in/out scope
3. REQUIREMENTS REGISTER
   - RQ ID, trigger, condition, expected, exception, priority, owner
4. DESIGN & CONFIGURATION
   - CFG ID, current/target setup, dependency, rule, transport, approval
5. MASTER & TRANSACTION DATA
   - DATA ID, material/BP/GL, document keys, quantity, currency, date
6. TEST PLAN / TEST CASES
   - TC ID, RQ link, precondition, steps, expected, negative oracle
7. EVIDENCE REGISTER
   - EV ID, TC link, actual documents, result, time, role, screenshot/log
8. TRACEABILITY MATRIX
   - RQ -> CFG -> DATA -> TC -> EV -> owner / status
9. DEFECT & CHANGE CONTROL
   - Defect ID, severity, RCA, fix, test/retest, transport, approvals
10. SIGN-OFF & CUTOVER
   - Coverage, residual risk, go/no-go, rollback, smoke test evidence
~~~

### Checklist trước khi bàn giao

- [ ] Mỗi RQ có **owner, rule kiểm chứng được, acceptance criteria** và ngoại lệ.
- [ ] Mỗi CFG có **phạm vi, current/target, phụ thuộc và người phê duyệt**.
- [ ] Bộ dữ liệu có **material, BP, chứng từ, UoM, tiền tệ, kỳ và trạng thái đầu vào**.
- [ ] Test case có **positive, negative, boundary và phân quyền** đúng mức rủi ro.
- [ ] Expected result phân biệt **draft, posted, blocked, released, reversed và cleared**.
- [ ] SIT/UAT không chỉ kiểm tra thông báo màn hình mà đọc **chứng từ nguồn–đích**.
- [ ] Bằng chứng có **filter, actual document ID, before/after, role, timestamp** và nơi lưu.
- [ ] Có **RTM hai chiều**, không còn yêu cầu Must thiếu test/evidence khi sign-off.
- [ ] Defect và retry/reversal được đánh giá **side effect** lên MM/QM/FI/CO.
- [ ] Có lịch sử **review, change, transport, regression, risk acceptance và rollback**.
- [ ] Người khác có thể lấy hồ sơ và **thực thi lại** mà không phải suy diễn quy tắc.

**Kết luận:** Hồ sơ giải pháp SAP Functional tốt không phải tập ảnh cấu hình dài nhất, mà là **chuỗi lập luận có thể kiểm tra**: *người dùng cần gì → quy tắc nào giải quyết → dữ liệu nào kích hoạt → test nào chứng minh → chứng từ nào là bằng chứng → ai duyệt kết quả*. Khi sáu câu hỏi đó được trả lời nhất quán, nhóm dự án có thể triển khai, xử lý ngoại lệ, đối soát tài chính–logistics và duy trì giải pháp mà không đánh mất nguồn gốc quyết định.
